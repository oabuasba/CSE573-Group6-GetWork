"""More Voyager Batch API work: other judges and rubrics, judge probes, and document embeddings.

Three kinds of submission, each written so the existing scripts pick the results up unchanged:

  submit-pairs --dir DIR --slot judge-a=MODEL:FAMILY [--slot judge-b=...] [--rubric-file F] [--limit N]
      Judge the test pairs of a run folder made by clone_eval_dir.py (third judge, another rubric,
      a repeat run). Rows go to DIR/judges/<slot>.jsonl in the `evaluate judge` format, so
      judge_panel.py and `evaluate labels` read them. Pairs already ok in that file are skipped.
  submit-probes [--mode all] [--n 100]
      The judge_probes.py items (swap, repeat, negative, ablate) with the same seeds and prompts.
      Rows go to the probe files judge_probes.py resumes from, so running it afterwards finds every
      item done and only writes the summary.
  submit-embed TREE [TREE ...]
      The document texts of prepared trees (prepare_trees.sh) whose embeddings are not cached yet.
      Results are written into each tree's doc-embed cache, chunk by chunk, exactly where
      `doc-embed embed` looks, so that command then finds everything cached. Identical chunks of
      several trees are embedded once.

  status | collect [--wait] | cancel     act on every open submission of these kinds (or --name)

Credentials: VOYAGER_API_KEY and VOYAGER_BASE_URL from the environment, or --env-file .env.

  uv run python scripts/python/eval_plus/batch_tasks.py submit-embed artifacts_trial/v7_b2record --dry-run
"""

from __future__ import annotations

import argparse
import base64
import json
import time
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

import _common as c
import batch_judge as bj
import judge_probes
from getwork.docembed import documents
from getwork.embed import cache
from getwork.embed.client import EmbeddingInfo, l2_normalize
from getwork.evaluation import defaults, judge_run, judges
from getwork.evaluation.judges import PairText

KINDS = ("pairs", "probes", "embed")
EMBED_MODEL, EMBED_DIM, EMBED_CHUNK, EMBED_SUB = "qwen3-embedding-8b", 4096, 256, 32
EMBED_SYSTEMS = (("Full", "text_full"), ("B2", "text_b2"))


# ---------------------------------------------------------------- shared

class FileWriter:
    """Request lines of one model and endpoint, split into files within Voyager's limits."""

    def __init__(self, folder: Path, st: dict, label: str, model: str, endpoint: str, extra: dict) -> None:
        self.folder, self.st, self.label, self.model, self.endpoint, self.extra = folder, st, label, model, endpoint, extra
        self.lines, self.size, self.ids, self.index = [], 0, [], 0

    def add(self, custom_id: str, body: dict) -> None:
        self.add_group([(custom_id, body)])

    def add_group(self, requests: list[tuple[str, dict]]) -> None:
        """Requests that must land in the same file (the sub-requests of one embedding chunk)."""
        lines = [json.dumps({"custom_id": cid, "method": "POST", "url": self.endpoint, "body": body}) + "\n"
                 for cid, body in requests]
        size = sum(len(x.encode()) for x in lines)
        if self.lines and (len(self.lines) + len(lines) > bj.MAX_REQUESTS_PER_FILE
                           or self.size + size > bj.MAX_BYTES_PER_FILE):
            self.flush()
        self.lines += lines
        self.size += size
        self.ids += [cid for cid, _ in requests]

    def flush(self) -> None:
        if not self.lines:
            return
        path = self.folder / f"{self.label}_{self.index:02d}.jsonl"
        path.write_text("".join(self.lines), encoding="utf-8")
        self.st["parts"].append({"label": self.label, "model": self.model, "endpoint": self.endpoint,
                                 "file": str(path), "pairs": self.ids, "n": len(self.ids), "bytes": self.size,
                                 **self.extra})
        self.lines, self.size, self.ids, self.index = [], 0, [], self.index + 1


def new_state(args: argparse.Namespace, kind: str) -> tuple[Path, dict]:
    name = args.name or time.strftime(f"{kind}-%Y%m%d-%H%M%S")
    if args.name is None:  # two submits in one second get distinct names
        base, n = name, 1
        while (args.root / name).exists():
            name, n = f"{base}-{n}", n + 1
    folder = args.root / name
    if (folder / "state.json").exists():
        c.fail(f"{folder} already has a submission; pick another --name")
    folder.mkdir(parents=True, exist_ok=True)
    return folder, {"name": name, "kind": kind, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "parts": [], "meta": {}}


def upload(args: argparse.Namespace, client, folder: Path, st: dict) -> int:
    for part in st["parts"]:
        print(f"  {Path(part['file']).name}: {part['n']} requests, {part['bytes'] / 1e6:.1f} MB ({part['model']})")
    if not st["parts"]:
        print("nothing to submit")
        if not any(folder.iterdir()):
            folder.rmdir()
        return 0
    running = sum(1 for _, other in bj.submissions(args.root, None) for p in other["parts"]
                  if p.get("batch_id") and not p.get("collected") and p.get("status") not in bj.ENDED)
    if running + len(st["parts"]) > bj.MAX_RUNNING:
        msg = (f"{running} batches are open and this adds {len(st['parts'])}; Voyager runs at most "
               f"{bj.MAX_RUNNING} per key at once")
        if not args.dry_run and not args.allow_queue:
            c.fail(msg + " (collect some first, or pass --allow-queue to submit anyway)")
        print("note: " + msg)
    if args.dry_run:
        c.write_json(folder / "plan.json", {k: v for k, v in st.items() if k != "meta"})
        print(f"dry run: request files in {folder}, nothing uploaded")
        return 0
    api = bj.make_client(args, client)
    for part in st["parts"]:
        with open(part["file"], "rb") as f:
            uploaded = api.files.create(file=f, purpose="batch")
        batch = api.batches.create(input_file_id=uploaded.id, endpoint=part["endpoint"],
                                   completion_window=args.window,
                                   metadata={"purpose": f"getwork {st['kind']} {part['label']} {st['name']}"})
        part.update({"input_file_id": uploaded.id, "batch_id": batch.id, "status": batch.status, "collected": False})
        c.write_json(folder / "state.json", st)
        print(f"  submitted {batch.id} ({part['label']}, {part['n']} requests): {batch.status}")
    print(f"state: {folder / 'state.json'}\nnext: batch_tasks.py status / collect --wait")
    return 0


def open_ids(root: Path, kind: str, key: str = "pairs") -> set[str]:
    """custom ids of uncollected parts of this kind (so the same work is never sent twice)."""
    out: set[str] = set()
    for _, st in bj.submissions(root, kind):
        for part in st["parts"]:
            if part.get("batch_id") and not part.get("collected") and part.get("status") != "missing":
                out.update(f"{part['label']}|{x}" for x in part[key])
    return out


def done_keys(path: Path, field: str = "key") -> set[str]:
    if not path.exists():
        return set()
    return {r[field] for r in map(json.loads, filter(str.strip, path.read_text(encoding="utf-8").splitlines()))
            if r.get("status") == "ok"}


def download_lines(api, part: dict, folder: Path):
    """Every output and error line of a finished part, streamed through a file (outputs can be large)."""
    for key in ("output_file_id", "error_file_id"):
        if not part.get(key):
            continue
        path = folder / f"{Path(part['file']).stem}.{key.split('_')[0]}.jsonl"
        content = api.files.content(part[key])
        if hasattr(content, "write_to_file"):
            content.write_to_file(path)
        else:
            path.write_text(content.text, encoding="utf-8")
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)
        path.unlink()


# ---------------------------------------------------------------- pairs (other judges, rubrics, repeats)

def submit_pairs(args: argparse.Namespace, client=None) -> int:
    rubric = judges.load_rubric(args.rubric_file)
    table = pq.read_table(args.dir / "pairs_test.parquet", columns=["pair_id", "resume_id", "posting_id"]).to_pylist()
    table.sort(key=lambda r: r["pair_id"])
    end = None if args.limit is None else args.offset + args.limit
    table = table[args.offset:end]
    slots = {}
    for item in args.slot or []:
        slot, _, rest = item.partition("=")
        model, _, family = rest.partition(":")
        if slot not in defaults.DEFAULT_JUDGE_IDS or not model or not family:
            c.fail(f"--slot needs judge-a=MODEL:FAMILY or judge-b=MODEL:FAMILY, got {item!r}")
        if model.casefold() in {m.casefold() for m in defaults.DEFAULT_ALSO_USED_MODELS}:
            c.fail(f"{model} is the pipeline model; a judge must differ from it")
        slots[slot] = (model, family)
    if not slots:
        slots = {s: (m, f) for s, m, f in zip(defaults.DEFAULT_JUDGE_IDS, defaults.DEFAULT_JUDGE_MODELS,
                                               defaults.DEFAULT_JUDGE_FAMILIES)}
    folder, st = new_state(args, "pairs")
    st.update({"dir": str(args.dir), "rubric": {"version": rubric.version, "hash": rubric.hash}, "truncated": {}})
    texts = {"resumes": c.read_texts(args.processed_dir, "resumes", {r["resume_id"] for r in table}),
             "postings": c.read_texts(args.processed_dir, "postings", {r["posting_id"] for r in table})}
    waiting = open_ids(args.root, "pairs")
    for slot, (model, family) in slots.items():
        dest = args.dir / "judges" / f"{slot}.jsonl"
        ok = {p for p, r in judge_run.read_judge_rows(dest, rubric.hash).items() if r["status"] == "ok"}
        label = f"{slot}-{model}"
        w = FileWriter(folder, st, label, model, "/v1/chat/completions",
                       {"judge_id": slot, "family": family, "dest": str(dest),
                        "reasoning_effort": args.reasoning_effort})
        for r in table:
            pid = r["pair_id"]
            if pid in ok or f"{label}|{pid}" in waiting:
                continue
            system, user, truncated = judges.build_prompt(rubric, PairText(pid, texts["resumes"][r["resume_id"]],
                                                                          texts["postings"][r["posting_id"]]), args.max_chars)
            st["truncated"][pid] = st["truncated"].get(pid, False) or truncated
            w.add(pid, bj.request_body(model, system, user, args.reasoning_effort, args.max_tokens))
        w.flush()
        print(f"{slot} {model}: {len(table)} test pairs, {len(ok & {r['pair_id'] for r in table})} already ok "
              f"under {rubric.version}")
    return upload(args, client, folder, st)


def collect_pairs(api, st: dict, part: dict, folder: Path) -> dict:
    rows, seen = [], set()
    wanted = set(part["pairs"])
    for line in download_lines(api, part, folder):
        pid = line.get("custom_id")
        if pid in wanted and pid not in seen:
            seen.add(pid)
            verdict, reason = bj.parse_line(line)
            rows.append(bj.judge_row(part, st, pid, verdict=verdict, reason=reason))
    dest = Path(part["dest"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    ok = sum(r["status"] == "ok" for r in rows)
    return {"ok": ok, "failed": len(rows) - ok, "no_reply": len(wanted) - len(rows)}


# ---------------------------------------------------------------- probes

def submit_probes(args: argparse.Namespace, client=None) -> int:
    rubric = judges.load_rubric(args.rubric_file)
    run = c.EvalRun.load(args.base)
    rows_all = c.read_rows(c.judge_files(args.base))
    # items are always chosen with the default judges' labels, so every judged model sees the same items
    select_hash = judges.load_rubric(args.select_rubric_file).hash
    select_labels = {m: c.ok_labels(rows_all, model=m, rubric_hash=select_hash) for m in defaults.DEFAULT_JUDGE_MODELS}
    models = [m.strip() for m in args.models.split(",") if m.strip()] if args.models else list(defaults.DEFAULT_JUDGE_MODELS)
    pargs = argparse.Namespace(n=args.n, artifacts_dir=args.artifacts_dir, processed_dir=args.processed_dir)
    modes = judge_probes.parse_modes(args.mode)
    # the same items and seeds as judge_probes.main, so a later direct run sees exactly these items
    plans = judge_probes.item_plans(modes, pargs, run, {m: v for m, v in select_labels.items() if v}, args.seed)
    folder, st = new_state(args, "probes")
    st.update({"rubric": {"version": rubric.version, "hash": rubric.hash}, "probe_dir": str(args.probe_dir)})
    items = [it for v in plans.values() for it in v]
    r_texts = c.read_texts(args.processed_dir, "resumes", {it["resume_id"] for it in items})
    p_texts = c.read_texts(args.processed_dir, "postings", {it["posting_id"] for it in items})
    waiting = open_ids(args.root, "probes")
    for model in models:  # one file per model (modes share it), to stay within Voyager's 10 running batches
        label = f"probes-{model}"
        w = FileWriter(folder, st, label, model, "/v1/chat/completions", {})
        for mode, mode_items in plans.items():
            done = done_keys(args.probe_dir / mode / f"{model}.jsonl")
            for it in mode_items:
                cid = f"{mode}|{it['key']}"
                if it["key"] in done or f"{label}|{cid}" in waiting:
                    continue
                resume = it.get("resume_override") or r_texts[it["resume_id"]]
                user = c.judge_user_text(resume, p_texts[it["posting_id"]], posting_first=(mode == "swap"),
                                         max_chars=args.max_chars)
                w.add(cid, bj.request_body(model, rubric.text, user, args.reasoning_effort, args.max_tokens))
                st["meta"][cid] = {k: it.get(k) for k in ("pair_id", "resume_id", "posting_id")} | {
                    "removed": it.get("removed", [])}
        w.flush()
    print(f"probes: {', '.join(f'{m}={len(v)}' for m, v in plans.items())} items x {len(models)} models")
    return upload(args, client, folder, st)


def collect_probes(api, st: dict, part: dict, folder: Path) -> dict:
    rows: dict[str, list[dict]] = {}
    seen: set[str] = set()
    wanted = set(part["pairs"])
    for line in download_lines(api, part, folder):
        cid = line.get("custom_id")
        if cid not in wanted or cid in seen:
            continue
        seen.add(cid)
        mode, _, key = cid.partition("|")
        verdict, reason = bj.parse_line(line)
        if verdict is None:
            row = {"key": key, "status": "failed", "error": reason, "detail": "batch"}
        else:
            row = {"key": key, "status": "ok", **st["meta"][cid], "model": part["model"], "mode": mode,
                   "rubric_hash": st["rubric"]["hash"], "label": verdict.label,
                   "seniority_mismatch": verdict.seniority_mismatch,
                   "effective_label": judges.effective_label(verdict), "rationale": verdict.rationale}
        rows.setdefault(mode, []).append(row)
    ok = 0
    for mode, mode_rows in rows.items():
        dest = Path(st["probe_dir"]) / mode / f"{part['model']}.jsonl"
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "a", encoding="utf-8") as f:
            for row in mode_rows:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        ok += sum(r["status"] == "ok" for r in mode_rows)
    n = sum(len(v) for v in rows.values())
    return {"ok": ok, "failed": n - ok, "no_reply": len(wanted) - n}


# ---------------------------------------------------------------- embeddings

def embed_info() -> dict:
    return EmbeddingInfo(EMBED_MODEL, "voyager", EMBED_DIM).as_dict()


def submit_embed(args: argparse.Namespace, client=None) -> int:
    info = embed_info()
    chunks: dict[str, dict] = {}  # chunk file name -> {"texts", "paths"}
    for tree in args.trees:
        if not all((tree / "documents" / s / f"{s}_documents.jsonl").is_file() for s in ("resumes", "postings")):
            c.fail(f"{tree} has no document files yet (its build has not reached doc-embed build); finish the build first")
        for source in ("resumes", "postings"):
            docs = documents.read_documents(root=tree, source=source)
            cdir = tree / "documents" / source / "_embed_cache"
            for system, field in EMBED_SYSTEMS:
                texts = [d[field] for d in docs.values()]
                for i in range(0, len(texts), EMBED_CHUNK):
                    chunk = texts[i:i + EMBED_CHUNK]
                    path = cache._chunk_path(cdir, i // EMBED_CHUNK, info, chunk)
                    if path.is_file():
                        continue
                    entry = chunks.setdefault(path.name, {"texts": chunk, "paths": []})
                    entry["paths"].append(str(path))
    folder, st = new_state(args, "embed")
    st["trees"] = [str(t) for t in args.trees]
    waiting = open_ids(args.root, "embed")
    w = FileWriter(folder, st, "embed", EMBED_MODEL, "/v1/embeddings", {})
    n_texts = 0
    for name, entry in sorted(chunks.items()):
        if f"embed|{name}" in waiting:
            continue
        subs = [entry["texts"][j:j + EMBED_SUB] for j in range(0, len(entry["texts"]), EMBED_SUB)]
        st["meta"][name] = {"paths": entry["paths"], "n": len(entry["texts"]), "subs": len(subs)}
        w.add_group([(f"{name}|{k}", {"model": EMBED_MODEL, "input": sub, "encoding_format": "base64"})
                     for k, sub in enumerate(subs)])
        n_texts += len(entry["texts"])
    w.flush()
    for part in st["parts"]:  # each part lists the chunks whose sub-requests it carries (all of them)
        part["chunks"] = sorted({cid.split("|")[0] for cid in part["pairs"]})
        part["pairs"] = part["chunks"]  # open_ids() dedupes by chunk
    print(f"embed: {len(chunks)} chunks missing over {len(args.trees)} trees, {n_texts} texts, "
          f"{sum(p['n'] for p in st['parts'])} requests of up to {EMBED_SUB} texts")
    return upload(args, client, folder, st)


def decode(item: dict) -> np.ndarray:
    emb = item["embedding"]
    if isinstance(emb, str):
        return np.frombuffer(base64.b64decode(emb), dtype=np.float32)
    return np.asarray(emb, dtype=np.float32)


def write_chunk(meta: dict, parts: dict[int, np.ndarray]) -> bool:
    rows = l2_normalize(np.concatenate([parts[k] for k in range(meta["subs"])]))
    if rows.shape != (meta["n"], EMBED_DIM):
        return False
    for path in meta["paths"]:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        cache._save_chunk(Path(path), rows)
    return True


def collect_embed(api, st: dict, part: dict, folder: Path) -> dict:
    """Each chunk is written to the cache as soon as all its sub-requests arrived, then dropped from
    memory, so memory holds only the chunks still incomplete (not the whole ~1.5 GB output)."""
    got: dict[str, dict[int, np.ndarray]] = {}
    written = bad = 0
    wanted = set(part["chunks"])
    for line in download_lines(api, part, folder):
        name, _, sub = line.get("custom_id", "").partition("|")
        response = line.get("response") or {}
        if name not in wanted or line.get("error") or response.get("status_code") != 200:
            continue
        data = sorted(response["body"]["data"], key=lambda d: d["index"])
        got.setdefault(name, {})[int(sub)] = np.stack([decode(d) for d in data])
        meta = st["meta"][name]
        if len(got[name]) == meta["subs"]:
            if write_chunk(meta, got.pop(name)):
                written += 1
            else:
                bad += 1
    # chunks with a missing sub-request are left uncached; doc-embed embed computes them directly
    return {"chunks_written": written, "chunks_missing": len(wanted) - written}


# ---------------------------------------------------------------- status / collect / cancel

def chosen(args: argparse.Namespace) -> list[tuple[Path, dict]]:
    subs = [s for kind in KINDS for s in bj.submissions(args.root, kind)]
    if args.name:
        subs = [s for s in subs if s[1]["name"] == args.name]
        if not subs:
            c.fail(f"no submission named {args.name}")
    return [s for s in subs if any(p.get("batch_id") and not p.get("collected") for p in s[1]["parts"])] or (
        subs if args.name else [])


COLLECT = {"pairs": collect_pairs, "probes": collect_probes, "embed": collect_embed}


def status_or_collect(args: argparse.Namespace, client=None) -> int:
    subs = chosen(args)
    if not subs:
        print("no open submissions")
        return 0
    api = bj.make_client(args, client)
    deadline = time.time() + args.timeout
    while True:
        still = 0
        for path, st in subs:
            bj.refresh(api, st)
            if args.action == "collect":
                for part in st["parts"]:
                    if part.get("batch_id") and not part.get("collected") and part["status"] in bj.ENDED:
                        part["result"] = COLLECT[st["kind"]](api, st, part, path.parent)
                        part["collected"] = True
                        print(f"  collected {part['batch_id']} ({st['kind']} {part['label']}): {part['result']}")
            c.write_json(path, st)
            still += sum(1 for p in st["parts"] if p.get("batch_id") and not p.get("collected"))
        if args.action != "collect" or not args.wait or not still or time.time() > deadline:
            break
        print(f"[{time.strftime('%H:%M:%S')}] {still} batches still running", flush=True)
        time.sleep(args.poll)
    for _, st in subs:
        print(f"{st['kind']} submission {st['name']} ({st['created']})")
        for part in st["parts"]:
            mark = "collected" if part.get("collected") else part.get("status")
            print(f"  {part.get('batch_id')} {part['label']:34} {part['n']:6} requests  {mark}  "
                  f"{part.get('result') or part.get('counts') or ''}")
    return 0


def cancel(args: argparse.Namespace, client=None) -> int:
    api = bj.make_client(args, client)
    for path, st in chosen(args):
        for part in st["parts"]:
            if part.get("batch_id") and not part.get("collected"):
                part["status"] = api.batches.cancel(part["batch_id"]).status
                print(f"  cancel {part['batch_id']}: {part['status']}")
        c.write_json(path, st)
    return 0


def main(argv: list[str] | None = None, *, client=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("submit-pairs", "submit-probes", "submit-embed", "status", "collect", "cancel"))
    ap.add_argument("trees", nargs="*", type=Path, help="submit-embed: prepared artifact trees")
    ap.add_argument("--dir", type=Path, help="submit-pairs: a run folder made by clone_eval_dir.py")
    ap.add_argument("--slot", action="append", help="submit-pairs: judge-a=MODEL:FAMILY (default both default judges)")
    ap.add_argument("--rubric-file", type=Path, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--max-tokens", type=int, default=512,
                    help="submit-pairs: reply budget (raise it for models whose reasoning cannot be turned off)")
    ap.add_argument("--reasoning-effort", default="auto", choices=("auto", "omit", "none", "low", "medium", "high"),
                    help="submit-pairs: reasoning setting sent with each request (auto = the judges' default)")
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--mode", default="all", help="submit-probes: all or a comma list (see judge_probes.py)")
    ap.add_argument("--select-rubric-file", type=Path, default=None,
                    help="submit-probes: rubric whose earlier labels choose the items (default judge_v1.md)")
    ap.add_argument("--models", default=None, help="submit-probes: models to judge with (default the two judges)")
    ap.add_argument("--n", type=int, default=100, help="submit-probes: items per mode")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--probe-dir", type=Path, default=Path("eval/plus/probes/judge"))
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--artifacts-dir", type=Path, default=Path("data/pipeline_run_v7"))
    ap.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    ap.add_argument("--max-chars", type=int, default=20000)
    ap.add_argument("--root", type=Path, default=bj.ROOT)
    ap.add_argument("--name", default=None)
    ap.add_argument("--window", default="24h")
    ap.add_argument("--wait", action="store_true")
    ap.add_argument("--poll", type=int, default=60)
    ap.add_argument("--timeout", type=int, default=6 * 3600)
    ap.add_argument("--env-file", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-queue", action="store_true", help="submit past 10 open batches")
    args = ap.parse_args(argv)
    if args.action == "submit-pairs":
        if args.dir is None or not (args.dir / "pairs_test.parquet").exists():
            c.fail("submit-pairs needs --dir with pairs_test.parquet (make it with clone_eval_dir.py)")
        return submit_pairs(args, client)
    if args.action == "submit-probes":
        return submit_probes(args, client)
    if args.action == "submit-embed":
        if not args.trees:
            c.fail("submit-embed needs at least one tree")
        return submit_embed(args, client)
    if args.action == "cancel":
        return cancel(args, client)
    return status_or_collect(args, client)


if __name__ == "__main__":
    raise SystemExit(main())
