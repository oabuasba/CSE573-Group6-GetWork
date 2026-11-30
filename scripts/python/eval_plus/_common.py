"""Shared helpers for the eval_plus scripts: run folders, labels, per-query scores, LLM calls.

Offline helpers only read files. The LLM and embedding helpers build real clients from the
user's environment (the same settings the evaluate and doc-embed commands use) and are reached
only from scripts the user runs with USER_RUN_VOYAGER=1.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from getwork.evaluation import judge_run, judges, metrics, pairs, stats
from getwork.llm.client import LLMClient, LLMRequest, PermanentLLMError
from getwork.llm.retry import CallStats, RetryConfig, Throttle
from getwork.llm.validated import complete_validated

REPO = Path(__file__).resolve().parents[3]
DIRECTIONS = ("resume_to_posting", "posting_to_resume")
QUERY_SIDE = {"resume_to_posting": "resumes", "posting_to_resume": "postings"}
SYSTEMS = ("B1+", "B2", "Full")
GAPS = (("Full", "B2"), ("B2", "B1+"), ("Full", "B1+"))
USER_RUN_VAR = "USER_RUN_VOYAGER"


def fail(message: str, code: int = 2) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(code)


def require_user_run(what: str) -> None:
    if os.environ.get(USER_RUN_VAR) != "1":
        fail(f"{what} makes real Voyager calls and is user-run only; set {USER_RUN_VAR}=1 "
             f"yourself (try --dry-run first)")


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- run folders and labels

@dataclass(frozen=True)
class EvalRun:
    """One evaluate --out-dir: the test sets, the pooled rankings and the frozen rubric."""

    out_dir: Path
    seed: int
    queries: dict[str, list[str]]  # direction -> test query ids
    rankings: object  # pyarrow.Table of pool_rankings_test.parquet
    rubric_hash: str | None

    @classmethod
    def load(cls, out_dir: Path, stage: str = "test") -> "EvalRun":
        out_dir = Path(out_dir)
        manifest = read_json(out_dir / "run.json")
        sets = read_json(out_dir / "sets.json")["stages"][stage]
        frozen = out_dir / "rubric_frozen.json"
        rubric_hash = read_json(frozen)["rubric_hash"] if frozen.exists() else None
        rankings_path = out_dir / f"pool_rankings_{stage}.parquet"
        if not rankings_path.exists():
            fail(f"{rankings_path} not found (run evaluate pool --stage {stage})")
        return cls(
            out_dir=out_dir, seed=int(manifest["seed"]),
            queries={"resume_to_posting": list(sets["resumes"]),
                     "posting_to_resume": list(sets["postings"])},
            rankings=pq.read_table(rankings_path), rubric_hash=rubric_hash,
        )

    def top(self, direction: str, k: int = metrics.TOP_K) -> dict[str, dict[str, list[str]]]:
        """system -> query -> pair ids of the first k ranks, in rank order."""
        out: dict[str, dict[str, list[tuple[int, str]]]] = {}
        cols = ("system", "direction", "query_id", "rank", "doc_id")
        wanted = set(self.queries[direction])
        for system, d, query, rank, doc in zip(*(self.rankings.column(c).to_pylist() for c in cols)):
            if d != direction or query not in wanted or rank > k:
                continue
            pid = pairs.make_pair_id(self.seed, *pairs.pair_key(direction, query, doc))
            out.setdefault(system, {}).setdefault(query, []).append((rank, pid))
        return {s: {q: [p for _, p in sorted(v)] for q, v in byq.items()} for s, byq in out.items()}

    def pair_docs(self) -> dict[str, tuple[str, str]]:
        """pair id -> (resume id, posting id) for every pooled test pair."""
        out = {}
        cols = ("direction", "query_id", "doc_id")
        for d, query, doc in zip(*(self.rankings.column(c).to_pylist() for c in cols)):
            key = pairs.pair_key(d, query, doc)
            out[pairs.make_pair_id(self.seed, *key)] = key
        return out


def judge_files(out_dir: Path) -> list[Path]:
    folder = Path(out_dir) / "judges"
    return sorted(folder.glob("*.jsonl")) if folder.is_dir() else []


def read_rows(paths_: Iterable[Path]) -> list[dict]:
    rows: list[dict] = []
    for path in paths_:
        rows.extend(judge_run.read_all_rows(path))
    return rows


def ok_labels(rows: Iterable[dict], *, model: str, rubric_hash: str) -> dict[str, int]:
    """pair id -> effective label of the ok rows of one model under one rubric."""
    picked = [r for r in rows if r.get("model") == model]
    best = judge_run.best_rows(picked, rubric_hash)
    return {p: int(r["effective_label"]) for p, r in best.items() if r.get("status") == "ok"}


def min_labels(a: Mapping[str, int], b: Mapping[str, int]) -> dict[str, int]:
    """The project's lower-label rule (label = min of the two judges) on the shared pairs."""
    return {p: min(a[p], b[p]) for p in a.keys() & b.keys()}


def median_labels(raters: Sequence[Mapping[str, int]]) -> dict[str, int]:
    """Per pair the median label of the raters that labeled it (ties at even counts round down)."""
    shared = set.intersection(*(set(r) for r in raters)) if raters else set()
    out = {}
    for p in shared:
        values = sorted(r[p] for r in raters)
        out[p] = values[(len(values) - 1) // 2]
    return out


def labels_table(out_dir: Path) -> dict[str, int]:
    path = Path(out_dir) / "labels_judge.parquet"
    if not path.exists():
        fail(f"{path} not found (run evaluate judge)")
    t = pq.read_table(path)
    return dict(zip(t.column("pair_id").to_pylist(), t.column("label").to_pylist()))


# ---------------------------------------------------------------- per-query scores and tests

def per_query(top: Mapping[str, Mapping[str, list[str]]], labels: Mapping[str, int],
              queries: Sequence[str], pool_top: Mapping[str, Mapping[str, list[str]]] | None = None,
              ) -> tuple[dict[str, dict[str, dict[str, float]]], int]:
    """system -> query -> metric -> value, and the number of unlabeled top-10 pairs.

    The ideal ranking comes from every pooled pair of the query in pool_top (default: top),
    so scores of systems from different runs stay comparable when pool_top is their union.
    """
    pool_top = top if pool_top is None else pool_top
    out: dict[str, dict[str, dict[str, float]]] = {s: {} for s in top}
    missing = 0
    for q in queries:
        pooled = {p for byq in pool_top.values() for p in byq.get(q, [])}
        missing += sum(1 for p in pooled if p not in labels)
        ideal = metrics.ideal_labels(labels[p] for p in pooled if p in labels)
        for system, byq in top.items():
            if q in byq:
                out[system][q] = metrics.query_metrics([labels.get(p) for p in byq[q]], ideal)
    return out, missing


def vector(scores: Mapping[str, Mapping[str, float]], metric: str, queries: Sequence[str]) -> np.ndarray:
    return np.array([scores[q][metric] for q in queries], dtype=float)


def paired_gap(a: np.ndarray, b: np.ndarray, *, n: int = 10000, seed: int = 0) -> dict:
    diffs = a - b
    mean, lo, hi = stats.bootstrap_ci(diffs, n_boot=n, seed=seed)
    return {"diff": mean, "ci": [lo, hi], "p": stats.randomization_test(diffs, n_perm=n, seed=seed),
            "n": int(len(diffs))}


def unpaired_diff(a: np.ndarray, b: np.ndarray, *, n: int = 10000, seed: int = 0) -> dict:
    """mean(a) - mean(b) for two independent samples: bootstrap CI and a permutation p value."""
    rng = np.random.default_rng(seed)
    observed = float(a.mean() - b.mean())
    boots = np.array([rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(n)])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    both = np.concatenate([a, b])
    count = 0
    for _ in range(n):
        rng.shuffle(both)
        if abs(both[: len(a)].mean() - both[len(a):].mean()) >= abs(observed) - 1e-12:
            count += 1
    return {"diff": observed, "ci": [float(lo), float(hi)], "p": (1 + count) / (1 + n),
            "n_a": int(len(a)), "n_b": int(len(b))}


def fleiss_kappa(ratings: Sequence[Sequence[int]], categories: Sequence[int] = (0, 1, 2)) -> float | None:
    """Fleiss kappa for items rated by the same number of raters; None when undefined."""
    if not ratings:
        return None
    n_raters = len(ratings[0])
    if n_raters < 2 or any(len(r) != n_raters for r in ratings):
        return None
    counts = np.array([[sum(1 for x in r if x == c) for c in categories] for r in ratings], float)
    p_items = ((counts * (counts - 1)).sum(axis=1)) / (n_raters * (n_raters - 1))
    p_bar = p_items.mean()
    p_cat = counts.sum(axis=0) / counts.sum()
    p_e = float((p_cat ** 2).sum())
    return None if p_e >= 1 else float((p_bar - p_e) / (1 - p_e))


def kappa(a: Mapping[str, int], b: Mapping[str, int]) -> dict:
    shared = sorted(a.keys() & b.keys())
    xa, xb = [a[p] for p in shared], [b[p] for p in shared]
    return {
        "n": len(shared),
        "agree": (sum(x == y for x, y in zip(xa, xb)) / len(shared)) if shared else None,
        "kappa": stats.cohen_kappa(xa, xb) if shared else None,
        "kappa_quadratic": stats.cohen_kappa(xa, xb, weights="quadratic") if shared else None,
    }


def fmt(x: object, digits: int = 3) -> str:
    if x is None:
        return "n/a"
    if isinstance(x, float):
        return f"{x:.{digits}f}"
    return str(x)


def fmt_p(p: float | None) -> str:
    if p is None:
        return "n/a"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


# ---------------------------------------------------------------- texts

def read_texts(processed_dir: Path, source: str, ids: Iterable[str]) -> dict[str, str]:
    t = pq.read_table(Path(processed_dir) / source / f"{source}_clean.parquet",
                      columns=["id", "text_clean"])
    wanted = set(ids)
    return {i: x for i, x in zip(t.column("id").to_pylist(), t.column("text_clean").to_pylist())
            if i in wanted}


def read_documents(artifacts_dir: Path, source: str) -> dict[str, dict]:
    path = Path(artifacts_dir) / "documents" / source / f"{source}_documents.jsonl"
    with open(path, encoding="utf-8") as f:
        return {d["id"]: d for d in map(json.loads, f)}


# ---------------------------------------------------------------- LLM calls (user-run)

def make_llm(model: str, env_file: str = ".env") -> tuple[LLMClient, str]:
    """A real client for model from the user's settings; (client, backend)."""
    from getwork.llm import factory

    bundle = factory.make_client(backend=None, model=model, env_file=Path(env_file),
                                 environ=os.environ)
    return bundle.client, bundle.backend


class JsonAsker:
    """One model, schema-first JSON replies with a plain-JSON fallback (as the judges do)."""

    def __init__(self, client: LLMClient, model: str, *, schema: dict | None,
                 parse: Callable[[str], object], max_tokens: int = 512,
                 temperature: float | None = 0.0, reasoning_effort: str | None = None) -> None:
        self.client, self.model, self.schema, self.parse = client, model, schema, parse
        self.max_tokens, self.temperature, self.reasoning_effort = max_tokens, temperature, reasoning_effort
        self._fallback = False
        self._lock = threading.Lock()

    def ask(self, system: str, user: str) -> object:
        with self._lock:
            schema = None if self._fallback else self.schema
        request = LLMRequest(system=system, user=user, model=self.model,
                             temperature=self.temperature, max_tokens=self.max_tokens,
                             reasoning_effort=self.reasoning_effort, response_schema=schema)
        try:
            return self._call(request)
        except PermanentLLMError:
            if request.response_schema is None:
                raise
        with self._lock:
            self._fallback = True
        return self._call(replace(request, response_schema=None))

    def _call(self, request: LLMRequest) -> object:
        return complete_validated(self.client, request, self.parse, cfg=RetryConfig(),
                                  throttle=Throttle(), sleep=__import__("time").sleep,
                                  stats=CallStats())


def judge_asker(client: LLMClient, model: str, *, temperature: float | None = 0.0) -> JsonAsker:
    from getwork.evaluation import defaults

    return JsonAsker(client, model, schema=judges.VERDICT_SCHEMA, parse=judges.parse_verdict,
                     temperature=temperature, reasoning_effort=defaults.resolve_reasoning(model))


def cut(text: str, max_chars: int = 20000) -> str:
    return text if len(text) <= max_chars else text[:max_chars] + "\n" + judges.CUT_MARKER


def judge_user_text(resume: str, posting: str, *, posting_first: bool = False,
                    max_chars: int = 20000) -> str:
    r, p = cut(resume, max_chars), cut(posting, max_chars)
    if posting_first:
        return f"POSTING:\n{p}\n\nRESUME:\n{r}"
    return f"RESUME:\n{r}\n\nPOSTING:\n{p}"


def run_resumable(items: Sequence[dict], work: Callable[[dict], dict], *, out_path: Path,
                  workers: int = 4, label: str = "") -> list[dict]:
    """Run work(item) for items whose "key" is not yet ok in out_path (JSONL, appended)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done: dict[str, dict] = {}
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("status") == "ok" or row["key"] not in done:
                    done[row["key"]] = row
    todo = [it for it in items if done.get(it["key"], {}).get("status") != "ok"]
    print(f"[{label}] {len(items)} items, {len(items) - len(todo)} already done, {len(todo)} to run",
          file=sys.stderr)
    lock = threading.Lock()
    finished = 0

    def one(item: dict) -> dict:
        try:
            row = {"key": item["key"], "status": "ok", **work(item)}
        except Exception as exc:  # one failed item must not stop the run; it is retried next time
            row = {"key": item["key"], "status": "failed", "error": type(exc).__name__,
                   "detail": str(exc)[:200]}
        return row

    with open(out_path, "a", encoding="utf-8") as f, ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, it) for it in todo]
        for fut in as_completed(futures):
            row = fut.result()
            with lock:
                f.write(json.dumps(row, sort_keys=True) + "\n")
                f.flush()
                done[row["key"]] = row
                finished += 1
                if finished % 25 == 0 or finished == len(todo):
                    print(f"[{label}] {finished}/{len(todo)}", file=sys.stderr)
    return [done[it["key"]] for it in items if it["key"] in done]
