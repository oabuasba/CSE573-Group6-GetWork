"""Synthetic final-run folder, processed tables and judge files for the human-eval tests."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from getwork import paths
from getwork.evaluation import judges, pairs
from getwork.evaluation.humaneval import judgesrc

RUBRIC_HASH: str = judges.load_rubric().hash
SEED = 0
N_RESUMES_TOTAL = 28
N_POSTINGS_TOTAL = 24
TOP_K = 10
SYSTEMS: tuple[str, ...] = ("B1+", "B2", "Full")
CUT_CHARS = 20001
FINAL_DIR = Path("eval/final")
LEGACY_TOPK = Path("eval/plus/experiments/confirm_test/topk.json")
LEGACY_BASE = Path("eval/preliminary_results")
LEGACY_MAP = "B2=B2 record,Full=Chosen"
NEW_PAIR_MODULUS = 5
NEW_PAIR_RESIDUES = (0, 1)
FINAL_JUDGES = ("gemma", "granite")


def write_judge_rows(
    path: Path,
    model: str,
    labels: Mapping[str, int],
    rubric_hash: str,
    *,
    status: str = "ok",
    truncated: bool = False,
) -> None:
    family = next((s.family for s in judgesrc.DEFAULT_SOURCES if s.model == model), "test")
    is_ok = status == "ok"
    rows = [
        {
            "pair_id": pair_id, "judge": "judge-a", "model": model, "family": family,
            "rubric_version": "judge_v1", "rubric_hash": rubric_hash, "status": status,
            "label": label if is_ok else None, "seniority_mismatch": False if is_ok else None,
            "effective_label": label if is_ok else None, "rationale": "x" if is_ok else None,
            "truncated": truncated, "failure_reason": None if is_ok else "error",
        }
        for pair_id, label in labels.items()
    ]  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


@dataclass(frozen=True)
class Inputs:
    root: Path
    final_dir: Path
    topk: Path
    legacy_args: list[str] | None
    processed_dir: Path
    seed: int
    pairs: list[tuple[str, str, str]]
    labels: dict[str, dict[str, int]]
    new_pairs: set[str]
    cut_pair: str | None


def _resume_id(i: int) -> str:
    return f"r-{i:05d}"


def _posting_id(i: int) -> str:
    return f"j-{i:04d}"


def _window(candidates: list[str], start: int) -> list[str]:
    return [candidates[(start + k) % len(candidates)] for k in range(TOP_K)]


def _query_lists(candidates: list[str], index: int) -> dict[str, list[str]]:
    first_shift = 2 + index % 4
    second_shift = first_shift + 2 + index % 3
    start = 3 * index
    return {
        "B1+": _window(candidates, start),
        "B2": _window(candidates, start + first_shift),
        "Full": _window(candidates, start + second_shift),
    }


def _decoy_lists(candidates: list[str], index: int) -> dict[str, list[str]]:
    start = 3 * index + 11
    return {"B2": _window(candidates, start), "Full": _window(candidates, start + 4)}


def _pair_id(resume: str, posting: str) -> str:
    return pairs.make_pair_id(SEED, resume, posting)


def _build_topk(n_resumes: int, n_postings: int, *, decoys: bool) -> dict:
    resumes = [_resume_id(i) for i in range(1, N_RESUMES_TOTAL + 1)]
    postings = [_posting_id(i) for i in range(1, N_POSTINGS_TOTAL + 1)]
    topk: dict[str, dict] = {"resume_to_posting": {}, "posting_to_resume": {}}
    for name, count, direction in (
        ("resume", n_resumes, "resume_to_posting"),
        ("posting", n_postings, "posting_to_resume"),
    ):
        for index in range(count):
            is_resume = name == "resume"
            query = resumes[index] if is_resume else postings[index]
            docs = postings if is_resume else resumes
            keys = [(query, d) if is_resume else (d, query) for d in docs]
            ids = [_pair_id(*key) for key in keys]
            lists = _query_lists(ids, index)
            if decoys:
                lists = {
                    "B1+": lists["B1+"], "B2 record": lists["B2"], "Chosen": lists["Full"],
                    **_decoy_lists(ids, index),
                }  # fmt: skip
            for system, top in lists.items():
                topk[direction].setdefault(system, {})[query] = top
    return topk


def _write_json(path: Path, content: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")


def _write_run_files(folder: Path) -> None:
    _write_json(folder / "run.json", {"seed": SEED, "tree": "artifacts_trial/v8"})
    _write_json(folder / "rubric_frozen.json", {"rubric_hash": RUBRIC_HASH})
    postings = [_posting_id(i) for i in range(1, N_POSTINGS_TOTAL + 1)]
    _write_json(folder / "pool_postings.json", {"ids": postings})


def _write_processed(processed_dir: Path) -> str:
    cut_resume = _resume_id(1)
    for source, ids in (
        ("resumes", [_resume_id(i) for i in range(1, N_RESUMES_TOTAL + 1)]),
        ("postings", [_posting_id(i) for i in range(1, N_POSTINGS_TOTAL + 1)]),
    ):
        texts = [
            "x" * CUT_CHARS if doc_id == cut_resume else f"source text {doc_id} " + "word " * 60
            for doc_id in ids
        ]
        path = paths.processed_parquet(processed_dir, source)
        path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table({"id": ids, "text_clean": texts}), path)
    return cut_resume


def _pooled(topk: dict) -> list[str]:
    ids: set[str] = set()
    for systems in topk.values():
        for system in SYSTEMS:
            for top in systems[system].values():
                ids.update(top)
    return sorted(ids)


def _judge_labels(pooled: list[str], new_pairs: set[str]) -> dict[str, dict[str, int]]:
    gemma = {p: (i + i // 3) % 3 for i, p in enumerate(pooled)}
    granite = {p: (g + 1) % 3 if i % 4 == 0 else g for i, (p, g) in enumerate(gemma.items())}
    others = {
        "llama": {p: (2 * i + i // 5) % 3 for i, p in enumerate(pooled)},
        "kimi": {p: (g + 2) % 3 if i % 5 == 2 else g for i, (p, g) in enumerate(gemma.items())},
        "mimo": {p: (i // 2) % 3 for i, p in enumerate(pooled)},
    }
    labels = {"gemma": gemma, "granite": granite}
    for name, mapping in others.items():
        labels[name] = {p: v for p, v in mapping.items() if p not in new_pairs}
    return labels


def _write_judge_files(root: Path, pooled: list[str], labels: dict[str, dict[str, int]]) -> None:
    odd = {p for i, p in enumerate(pooled) if i % 2 == 1}
    for source in judgesrc.DEFAULT_SOURCES:
        mapping = labels[source.name]
        if source.name in FINAL_JUDGES:
            splits = [
                {p: v for p, v in mapping.items() if p not in odd},
                {p: v for p, v in mapping.items() if p in odd},
            ]
        else:
            splits = [mapping] + [{}] * (len(source.files) - 1)
        for file, part in zip(source.files, splits):
            write_judge_rows(root / file, source.model, part, RUBRIC_HASH)


def make_inputs(
    tmp_path: Path, *, n_resumes: int = 8, n_postings: int = 8, legacy: bool = False
) -> Inputs:
    root = tmp_path / "repo"
    final_dir = root / FINAL_DIR
    topk = _build_topk(n_resumes, n_postings, decoys=False)
    _write_json(final_dir / "topk.json", topk)
    _write_run_files(final_dir)
    processed_dir = root / "data" / "processed"
    cut_resume = _write_processed(processed_dir)
    pooled = _pooled(topk)
    new_pairs = {p for i, p in enumerate(pooled) if i % NEW_PAIR_MODULUS in NEW_PAIR_RESIDUES}
    labels = _judge_labels(pooled, new_pairs)
    _write_judge_files(root, pooled, labels)
    all_pairs = sorted(
        (_pair_id(_resume_id(r), _posting_id(p)), _resume_id(r), _posting_id(p))
        for r in range(1, N_RESUMES_TOTAL + 1)
        for p in range(1, N_POSTINGS_TOTAL + 1)
    )
    legacy_args = None
    if legacy:
        legacy_dir = root / LEGACY_TOPK.parent
        _write_json(legacy_dir / "topk.json", _build_topk(n_resumes, n_postings, decoys=True))
        _write_run_files(root / LEGACY_BASE)
        legacy_args = [
            "--final-dir", str(legacy_dir), "--base-dir", str(root / LEGACY_BASE),
            "--system-map", LEGACY_MAP,
        ]  # fmt: skip
    cut_pair = next((p for p, r, _ in all_pairs if r == cut_resume and p in set(pooled)), None)
    return Inputs(
        root=root, final_dir=final_dir, topk=final_dir / "topk.json", legacy_args=legacy_args,
        processed_dir=processed_dir, seed=SEED, pairs=all_pairs, labels=labels,
        new_pairs=new_pairs, cut_pair=cut_pair,
    )  # fmt: skip
