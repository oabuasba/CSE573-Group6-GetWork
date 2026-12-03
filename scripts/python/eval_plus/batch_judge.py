"""Judge the unlabeled pairs of experiment jobs through the Voyager Batch API.

Instead of keeping a terminal open for hours of direct calls, `submit` uploads the pairs as batch
jobs and returns; Voyager runs them on spare capacity (https://docs.rc.asu.edu/ai/api/batches).
`collect` later downloads the results into the same label store experiment.py uses, as rows in
the exact format of `evaluate judge`, so every report works unchanged and every label is reused.

  submit JOB.json [JOB.json ...]   rank the jobs, take the union of their unlabeled pairs (minus
                                   pairs already waiting in another open batch), write one batch
                                   file per judge model (split when large), upload, create batches
  status                           show each batch's progress
  collect [--wait] [--finish]      write finished results into the label store; --wait polls until
                                   all batches end; --finish then runs each job with experiment.py,
                                   which retries any pair the batch did not label with direct
                                   calls and writes the leaderboards
  cancel                           cancel this submission's unfinished batches

Requests are built exactly as `evaluate judge` builds them (judges.build_prompt, temperature 0,
max_tokens 512, the strict verdict schema, the default reasoning setting per model). A reply
that does not parse becomes a failed row and is retried by --finish with direct calls (which,
like evaluate judge, re-ask with the parse error).

State: eval/plus/batches/<name>/state.json (default name: the latest submission). Credentials:
VOYAGER_API_KEY and VOYAGER_BASE_URL from the environment, or --env-file .env when you pass it.

  uv run python scripts/python/eval_plus/batch_judge.py submit scripts/python/eval_plus/jobs/fusion.json --dry-run
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/batch_judge.py submit scripts/python/eval_plus/jobs/fusion.json --env-file .env
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/batch_judge.py collect --wait --finish --env-file .env
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import _common as c
import experiment
from getwork.evaluation import defaults, judges
from getwork.evaluation.judges import PairText
from getwork.llm.voyager import SCHEMA_NAME

ROOT = Path("eval/plus/batches")
MAX_REQUESTS_PER_FILE = 20000   # Voyager allows 50,000
MAX_BYTES_PER_FILE = 150_000_000  # Voyager allows 200 MB
MAX_RUNNING = 10                 # Voyager: batches running at once per key
ENDED = ("completed", "failed", "expired", "cancelled", "missing")  # missing: Voyager has no such batch (404)


# ---------------------------------------------------------------- helpers

def submissions(root: Path, kind: str | None = "experiment") -> list[tuple[Path, dict]]:
    """Submissions under root of one kind ("experiment" = this script; batch_tasks.py writes
    "pairs", "probes" and "embed"; kind None = all). Other state files, such as the smoke test's,
    are ignored."""
    out = []
    for path in root.glob("*/state.json"):
        try:
            st = c.read_json(path)
        except ValueError:
            continue
        if isinstance(st, dict) and isinstance(st.get("parts"), list) and (
                kind is None or st.get("kind", "experiment") == kind):
            out.append((path, st))
    return out


def latest(root: Path) -> Path:
    subs = sorted(submissions(root), key=lambda ps: ps[1].get("created", ""))
    if not subs:
        c.fail(f"no submissions under {root}")
    return subs[-1][0]


def state_path(args: argparse.Namespace) -> Path:
    return args.root / args.name / "state.json" if args.name else latest(args.root)


def pending_elsewhere(root: Path, skip: Path | None = None) -> dict[str, set[str]]:
    """model -> pair ids already sent in a batch that is not collected yet."""
    out: dict[str, set[str]] = {}
    for path, st in submissions(root):
        if skip is not None and path.resolve() == skip.resolve():
            continue
        for part in st["parts"]:
            if not part.get("collected") and part.get("batch_id") and part.get("status") != "missing":
                out.setdefault(part["model"], set()).update(part["pairs"])
    return out


def request_body(model: str, system: str, user: str, reasoning: str = "auto", max_tokens: int = 512) -> dict:
    """reasoning: "auto" = the judges' default for the model (evaluate judge's rule), "omit" = do not send,
    or none/low/medium/high."""
    body = {"model": model, "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": SCHEMA_NAME, "schema": judges.VERDICT_SCHEMA, "strict": True}}}
    effort = defaults.resolve_reasoning(model, reasoning)
    if effort is not None:
        body["reasoning_effort"] = effort
    return body


def judge_row(part: dict, st: dict, pid: str, *, verdict=None, reason: str | None = None) -> dict:
    base = {"pair_id": pid, "judge": part["judge_id"], "model": part["model"], "family": part["family"],
            "rubric_version": st["rubric"]["version"], "rubric_hash": st["rubric"]["hash"]}
    if verdict is None:
        return {**base, "status": "failed", "label": None, "seniority_mismatch": None, "effective_label": None,
                "rationale": None, "truncated": False, "failure_reason": reason}
    return {**base, "status": "ok", "label": verdict.label, "seniority_mismatch": verdict.seniority_mismatch,
            "effective_label": judges.effective_label(verdict), "rationale": verdict.rationale,
            "truncated": bool(st["truncated"].get(pid)), "failure_reason": None}


def parse_line(line: dict) -> tuple[object | None, str | None]:
    """(verdict, None) or (None, failure reason) for one output or error line."""
    response = line.get("response") or {}
    status = response.get("status_code")
    if line.get("error") or status != 200:
        return None, "rejected" if status and 400 <= int(status) < 500 else "unavailable"
    try:
        content = response["body"]["choices"][0]["message"]["content"]
        return judges.parse_verdict(content), None
    except (KeyError, IndexError, TypeError, ValueError):
        return None, "invalid_reply"


def make_client(args: argparse.Namespace, client):
    if client is not None:
        return client
    c.require_user_run(f"batch_judge.py {args.action}")
    import voyager_batch

    return voyager_batch.client_from_env(args.env_file)


# ---------------------------------------------------------------- actions

def submit(args: argparse.Namespace, client=None) -> int:
    name = args.name or time.strftime("b-%Y%m%d-%H%M%S")
    folder = args.root / name
    if (folder / "state.json").exists():
        c.fail(f"{folder} already has a submission; pick another --name")
    plan_args = argparse.Namespace(base=args.base, select_file=args.select_file, label_store=args.label_store)
    missing: dict[str, tuple[str, str]] = {}
    per_model: dict[str, dict[str, int]] = {}
    rubric = judges_ = None
    for job in args.jobs:
        plan = experiment.plan_job(job, plan_args)
        if rubric is not None and plan["rubric"].hash != rubric.hash:
            c.fail("the jobs use different rubrics; submit them separately")
        if judges_ is not None and plan["judges"] != judges_:
            c.fail("the jobs use different judges; submit them separately")
        rubric, per_model, judges_ = plan["rubric"], plan["per_model"], plan["judges"]
        missing.update(plan["missing"])
        print(f"job {plan['name']}: {len(plan['pair_docs'])} pooled pairs, {len(plan['missing'])} without a label")
    waiting = pending_elsewhere(args.root)
    todo = {m: sorted(p for p in missing if p not in per_model[m] and p not in waiting.get(m, set()))
            for _, m, _ in judges_}
    skipped = {m: sum(1 for p in missing if p in waiting.get(m, set())) for m in todo}
    print(f"union: {len(missing)} pairs; requests: " + ", ".join(f"{m}={len(v)}" for m, v in todo.items())
          + (f" (already waiting in open batches: {skipped})" if any(skipped.values()) else ""))
    if not any(todo.values()):
        print("nothing to submit")
        return 0
    if sum(len(v) for v in todo.values()) > args.max_requests:
        c.fail(f"{sum(len(v) for v in todo.values())} requests exceed --max-requests {args.max_requests}")
    need = {p for v in todo.values() for p in v}
    texts = {"resumes": c.read_texts(args.processed_dir, "resumes", {missing[p][0] for p in need}),
             "postings": c.read_texts(args.processed_dir, "postings", {missing[p][1] for p in need})}
    folder.mkdir(parents=True, exist_ok=True)
    st = {"name": name, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "jobs": [str(j) for j in args.jobs],
          "select_file": str(args.select_file), "label_store": str(args.label_store), "base": str(args.base),
          "out_root": str(args.out_root),
          "rubric": {"version": rubric.version, "hash": rubric.hash}, "truncated": {}, "parts": []}
    for judge_id, model, family in judges_:
        lines, size, part_pairs, index = [], 0, [], 0

        def flush() -> None:
            nonlocal lines, size, part_pairs, index
            if not lines:
                return
            path = folder / f"{judge_id}_{index:02d}.jsonl"
            path.write_text("".join(lines), encoding="utf-8")
            st["parts"].append({"judge_id": judge_id, "model": model, "family": family, "file": str(path),
                                "pairs": part_pairs, "n": len(part_pairs), "bytes": size})
            lines, size, part_pairs, index = [], 0, [], index + 1

        for pid in todo[model]:
            r, j = missing[pid]
            system, user, truncated = judges.build_prompt(rubric, PairText(pid, texts["resumes"][r], texts["postings"][j]),
                                                          args.max_chars)
            st["truncated"][pid] = st["truncated"].get(pid, False) or truncated
            line = json.dumps({"custom_id": pid, "method": "POST", "url": "/v1/chat/completions",
                               "body": request_body(model, system, user)}) + "\n"
            if lines and (len(lines) >= MAX_REQUESTS_PER_FILE or size + len(line.encode()) > MAX_BYTES_PER_FILE):
                flush()
            lines.append(line)
            size += len(line.encode())
            part_pairs.append(pid)
        flush()
    for part in st["parts"]:
        print(f"  {Path(part['file']).name}: {part['n']} requests, {part['bytes'] / 1e6:.1f} MB")
    if len(st["parts"]) > MAX_RUNNING:
        print(f"note: {len(st['parts'])} batches; Voyager runs at most {MAX_RUNNING} per key at once, "
              "the rest queue", file=sys.stderr)
    if args.dry_run:
        c.write_json(folder / "plan.json", {k: v for k, v in st.items() if k != "truncated"})
        print(f"dry run: request files in {folder}, nothing uploaded")
        return 0
    api = make_client(args, client)
    for part in st["parts"]:
        with open(part["file"], "rb") as f:
            uploaded = api.files.create(file=f, purpose="batch")
        batch = api.batches.create(input_file_id=uploaded.id, endpoint="/v1/chat/completions",
                                   completion_window=args.window,
                                   metadata={"purpose": f"getwork judge {part['judge_id']} {name}"})
        part.update({"input_file_id": uploaded.id, "batch_id": batch.id, "status": batch.status, "collected": False})
        c.write_json(folder / "state.json", st)  # saved after each part, so nothing is lost if one fails
        print(f"  submitted {batch.id} ({part['model']}, {part['n']} requests): {batch.status}")
    print(f"state: {folder / 'state.json'}\nnext: batch_judge.py status / collect --wait --finish")
    return 0


def refresh(api, st: dict) -> None:
    for part in st["parts"]:
        if part.get("batch_id") and not part.get("collected"):
            try:
                b = api.batches.retrieve(part["batch_id"])
            except Exception as exc:  # a batch Voyager no longer knows must not stop the others
                if getattr(exc, "status_code", None) != 404:
                    raise
                part.update({"status": "missing", "counts": None, "output_file_id": None, "error_file_id": None})
                print(f"note: Voyager has no batch {part['batch_id']} ({part.get('label', part.get('model'))}); "
                      "marked missing, its work can be resubmitted", file=sys.stderr)
                continue
            part["status"] = b.status
            counts = getattr(b, "request_counts", None)
            part["counts"] = ({"completed": counts.completed, "failed": counts.failed, "total": counts.total}
                              if counts is not None else None)
            part["output_file_id"] = getattr(b, "output_file_id", None)
            part["error_file_id"] = getattr(b, "error_file_id", None)


def print_status(st: dict) -> None:
    print(f"submission {st['name']} ({st['created']}), jobs: {', '.join(Path(j).stem for j in st['jobs'])}")
    for part in st["parts"]:
        mark = "collected" if part.get("collected") else part.get("status")
        print(f"  {part.get('batch_id')} {part['model']:22} {part['n']:6} requests  {mark}  {part.get('counts') or ''}")


def status(args: argparse.Namespace, client=None) -> int:
    path = state_path(args)
    st = c.read_json(path)
    refresh(make_client(args, client), st)
    c.write_json(path, st)
    print_status(st)
    return 0


def collect_part(api, st: dict, part: dict, store: Path) -> dict:
    lines = []
    for key in ("output_file_id", "error_file_id"):
        if part.get(key):
            lines += [json.loads(x) for x in api.files.content(part[key]).text.splitlines() if x.strip()]
    rows, seen = [], set()
    for line in lines:
        pid = line.get("custom_id")
        if pid not in part["pairs"] or pid in seen:
            continue
        seen.add(pid)
        verdict, reason = parse_line(line)
        rows.append(judge_row(part, st, pid, verdict=verdict, reason=reason))
    out = store / "judges" / f"{part['judge_id']}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    ok = sum(r["status"] == "ok" for r in rows)
    part["collected"] = True
    part["result"] = {"ok": ok, "failed": len(rows) - ok, "no_reply": len(part["pairs"]) - len(rows)}
    return part["result"]


def collect(args: argparse.Namespace, client=None) -> int:
    path = state_path(args)
    st = c.read_json(path)
    api = make_client(args, client)
    store = Path(st["label_store"])
    deadline = time.time() + args.timeout
    while True:
        refresh(api, st)
        for part in st["parts"]:
            if part.get("batch_id") and not part.get("collected") and part["status"] in ENDED:
                res = collect_part(api, st, part, store)
                print(f"  collected {part['batch_id']} ({part['model']}, {part['status']}): {res}")
        c.write_json(path, st)
        open_parts = [p for p in st["parts"] if p.get("batch_id") and not p.get("collected")]
        if not open_parts or not args.wait:
            break
        if time.time() > deadline:
            print(f"timeout: {len(open_parts)} batches still running; run collect again later")
            break
        print(f"[{time.strftime('%H:%M:%S')}] waiting on " + ", ".join(
            f"{p['model']} {p['status']} {p.get('counts') or ''}" for p in open_parts), flush=True)
        time.sleep(args.poll)
    print_status(st)
    if open_parts:
        return 0
    if args.finish:
        for job in st["jobs"]:
            print(f"\n######## {job}")
            experiment.main([job, "--select-file", st["select_file"], "--label-store", st["label_store"],
                             "--base", st["base"], "--workers", str(args.workers),
                             "--out-root", st.get("out_root", "eval/plus/experiments"),
                             "--env-file", args.env_file or ".env"],
                            client_factory=args.client_factory)
    return 0


def cancel(args: argparse.Namespace, client=None) -> int:
    path = state_path(args)
    st = c.read_json(path)
    api = make_client(args, client)
    for part in st["parts"]:
        if part.get("batch_id") and not part.get("collected"):
            b = api.batches.cancel(part["batch_id"])
            part["status"] = b.status
            print(f"  cancel {part['batch_id']}: {b.status}")
    c.write_json(path, st)
    print("finished requests are kept: run collect to store them")
    return 0


def main(argv: list[str] | None = None, *, client=None, client_factory=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("submit", "status", "collect", "cancel"))
    ap.add_argument("jobs", nargs="*", type=Path, help="job files (submit only)")
    ap.add_argument("--name", default=None, help="submission name (default: new for submit, latest otherwise)")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--select-file", type=Path, default=Path("eval/plus/select/sets.json"))
    ap.add_argument("--label-store", type=Path, default=experiment.LABEL_STORE)
    ap.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    ap.add_argument("--out-root", type=Path, default=Path("eval/plus/experiments"), help="leaderboards of --finish")
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--max-requests", type=int, default=40000)
    ap.add_argument("--window", default="24h", help="completion window, 1h to 7d")
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--finish", action="store_true")
    ap.add_argument("--poll", type=int, default=60)
    ap.add_argument("--timeout", type=int, default=6 * 3600)
    ap.add_argument("--workers", type=int, default=4, help="direct-call workers for --finish retries")
    ap.add_argument("--env-file", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    args.client_factory = client_factory
    if args.action == "submit" and not args.jobs:
        c.fail("submit needs at least one job file")
    return {"submit": submit, "status": status, "collect": collect, "cancel": cancel}[args.action](args, client)


if __name__ == "__main__":
    raise SystemExit(main())
