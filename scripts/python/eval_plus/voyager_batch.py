"""Voyager Batch API smoke test: judge a few already-labeled pairs through /v1/batches.

ASU Voyager supports the OpenAI Batch API (https://docs.rc.asu.edu/ai/api/batches): upload a JSONL
file of requests (POST /v1/files, purpose=batch), create a batch (POST /v1/batches), poll it, and
download the output file. Batches run on spare capacity, so they can wait a while on a busy model.

This script sends N judge requests (the project's judge_v1 prompt, same model settings as
`evaluate judge`) for test pairs that model has already labeled, waits for the batch, and compares
each batch verdict with the stored label. It proves the batch path end to end before any large
job is moved to it.

Credentials: VOYAGER_API_KEY and VOYAGER_BASE_URL from the environment. The script does not read
.env unless you pass --env-file .env yourself.

  uv run python scripts/python/eval_plus/voyager_batch.py submit --n 3 --dry-run   # writes the JSONL only
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/voyager_batch.py submit --n 3
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/voyager_batch.py wait      # poll + compare
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import _common as c
from getwork.evaluation import defaults, judges

STATE = Path("eval/plus/batches/smoke/state.json")


def client_from_env(env_file: str | None):
    from openai import OpenAI

    from getwork.llm.settings import load_backend_settings

    s = load_backend_settings(os.environ, Path(env_file) if env_file else None, "voyager", None)
    return OpenAI(base_url=s.base_url, api_key=s.api_key, timeout=1800, max_retries=5)


def build_requests(n: int, model: str, base: Path, processed: Path,
                   effort: str = "auto", max_tokens: int = 512) -> tuple[list[dict], dict[str, int]]:
    rubric = judges.load_rubric(None)
    rows = c.read_rows(c.judge_files(base))
    # a model with no earlier labels (a judge candidate) is compared with llama's stored labels
    known = c.ok_labels(rows, model=model, rubric_hash=rubric.hash) or c.ok_labels(
        rows, model=defaults.DEFAULT_JUDGE_MODELS[1], rubric_hash=rubric.hash)
    pair_docs = c.EvalRun.load(base).pair_docs()
    picked = sorted(p for p in pair_docs if p in known)[:n]
    texts = {"resumes": c.read_texts(processed, "resumes", {pair_docs[p][0] for p in picked}),
             "postings": c.read_texts(processed, "postings", {pair_docs[p][1] for p in picked})}
    reasoning = defaults.resolve_reasoning(model, effort)
    requests = []
    for p in picked:
        r, j = pair_docs[p]
        body = {
            "model": model, "temperature": 0, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": rubric.text},
                         {"role": "user", "content": c.judge_user_text(texts["resumes"][r], texts["postings"][j])}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "verdict", "schema": judges.VERDICT_SCHEMA, "strict": True}},
        }
        if reasoning is not None:
            body["reasoning_effort"] = reasoning
        requests.append({"custom_id": p, "method": "POST", "url": "/v1/chat/completions", "body": body})
    return requests, {p: known[p] for p in picked}


def open_batches(root: Path = Path("eval/plus/batches")) -> int:
    """Batches submitted from this repo that are not finished or collected (all scripts' state files)."""
    n = 0
    for path in root.glob("*/state.json"):
        try:
            st = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for part in st.get("parts", []) if isinstance(st, dict) else []:
            if part.get("batch_id") and not part.get("collected") and part.get("status") not in (
                    "completed", "failed", "expired", "cancelled", "missing"):
                n += 1
        if (isinstance(st, dict) and st.get("batch_id") and not st.get("finished")
                and not (path.parent / "output.jsonl").exists()):
            n += 1  # a smoke test that has not been waited on
    return n


def submit(args: argparse.Namespace) -> int:
    if args.state.exists():
        c.fail(f"{args.state} already records a batch; pass a new --state (for example "
               f"eval/plus/batches/smoke-<model>/state.json) so no earlier record is replaced")
    requests, expected = build_requests(args.n, args.model, args.base, args.processed_dir, args.reasoning_effort,
                                        args.max_tokens)
    if not args.dry_run and open_batches() >= 10:
        c.fail("10 batches are already open (Voyager's per-key limit); collect one first. "
               "Nothing was submitted and no running batch was touched.")
    folder = args.state.parent
    folder.mkdir(parents=True, exist_ok=True)
    jsonl = folder / "requests.jsonl"
    jsonl.write_text("".join(json.dumps(r) + "\n" for r in requests), encoding="utf-8")
    print(f"wrote {len(requests)} requests for {args.model} to {jsonl}")
    if args.dry_run:
        return 0
    c.require_user_run("voyager_batch.py submit")
    client = client_from_env(args.env_file)
    uploaded = client.files.create(file=open(jsonl, "rb"), purpose="batch")
    batch = client.batches.create(input_file_id=uploaded.id, endpoint="/v1/chat/completions",
                                  completion_window=args.window,
                                  metadata={"purpose": "getwork batch smoke test"})
    c.write_json(args.state, {"batch_id": batch.id, "input_file_id": uploaded.id, "model": args.model,
                              "expected": expected, "submitted_at": time.time()})
    print(f"submitted batch {batch.id} (file {uploaded.id}), status {batch.status}; state in {args.state}")
    return 0


def wait(args: argparse.Namespace) -> int:
    c.require_user_run("voyager_batch.py wait")
    state = c.read_json(args.state)
    client = client_from_env(args.env_file)
    deadline = time.time() + args.timeout
    while True:
        b = client.batches.retrieve(state["batch_id"])
        counts = getattr(b, "request_counts", None)
        print(f"[{time.strftime('%H:%M:%S')}] {b.id}: {b.status} {counts}", flush=True)
        if b.status in ("completed", "failed", "expired", "cancelled"):
            break
        if time.time() > deadline:
            print("still running; run `wait` again later (the batch keeps going on Voyager)")
            return 0
        time.sleep(args.poll)
    if b.status != "completed" or not b.output_file_id:
        if getattr(b, "error_file_id", None):
            print(client.files.content(b.error_file_id).text[:2000])
        print(f"batch ended as {b.status}", file=sys.stderr)
        return 1
    out = client.files.content(b.output_file_id).text
    (args.state.parent / "output.jsonl").write_text(out, encoding="utf-8")
    c.write_json(args.state, {**state, "finished": True})
    print("\n| Pair | Stored label | Batch label | Seniority | Rationale |\n|---|---|---|---|---|")
    same = total = 0
    for line in out.splitlines():
        row = json.loads(line)
        pid = row["custom_id"]
        try:
            choice = row["response"]["body"]["choices"][0]
            content = choice["message"]["content"]
            if not content:  # e.g. a reasoning model that spent the whole budget thinking
                used = (row["response"]["body"].get("usage") or {}).get("completion_tokens")
                print(f"| {pid} | {state['expected'][pid]} | no answer | | finish_reason={choice.get('finish_reason')}, "
                      f"{used} tokens used (raise --max-tokens or drop this model) |")
                continue
            v = judges.parse_verdict(content)
            got = judges.effective_label(v)
            total += 1
            same += got == state["expected"][pid]
            print(f"| {pid} | {state['expected'][pid]} | {got} | {v.seniority_mismatch} | {v.rationale[:90]} |")
        except Exception as exc:  # report a bad line, keep the others
            print(f"| {pid} | {state['expected'][pid]} | error: {type(exc).__name__} | | {str(row)[:90]} |")
    print(f"\n{same}/{total} batch labels equal the stored labels; output saved to {args.state.parent / 'output.jsonl'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("submit", "wait"))
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--model", default=defaults.DEFAULT_JUDGE_MODELS[1], help="default llama4-maverick-17b (the fast judge)")
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    ap.add_argument("--state", type=Path, default=STATE)
    ap.add_argument("--window", default="24h")
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--reasoning-effort", default="auto", choices=("auto", "omit", "none", "low", "medium", "high"))
    ap.add_argument("--poll", type=int, default=20)
    ap.add_argument("--timeout", type=int, default=900, help="stop polling after this many seconds")
    ap.add_argument("--env-file", default=None, help="only if you want it: e.g. .env")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    return submit(args) if args.action == "submit" else wait(args)


if __name__ == "__main__":
    raise SystemExit(main())
