"""Offline checks of the human-eval selection against the committed repo data (read-only)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from getwork.evaluation import judges
from getwork.evaluation.humaneval import cmd_select, judgesrc, layout, selection

REPO = Path(__file__).resolve().parents[3]
CONFIRM = REPO / "eval/plus/experiments/confirm_test"
BASE = REPO / "eval/preliminary_results"
PROCESSED = REPO / "data/processed"
RESUMES = PROCESSED / "resumes/resumes_clean.parquet"
SYSTEM_MAP = "B2=B2 record,Full=Chosen"
FINAL_RESULTS = REPO / "eval/final/results.json"
N_QUERIES_PER_DIRECTION = 30
POOL_RANGE = (16, 26)
NEW_CALL_RANGE = (50, 160)
NEW_CALL_JUDGES = ("llama", "kimi", "mimo")

pytestmark = pytest.mark.skipif(
    not (RESUMES.exists() and (REPO / "eval/plus").is_dir() and BASE.is_dir()),
    reason="data/processed or eval/plus is not in this checkout",
)


def _confirm_pools() -> list[selection.QueryPool]:
    return selection.read_query_pools(CONFIRM / "topk.json", layout.parse_system_map(SYSTEM_MAP))


def _dry_run(tmp_path: Path, capsys: pytest.CaptureFixture, *, final_dir: Path, extra: list[str]) -> str:
    parser = argparse.ArgumentParser()
    cmd_select.add_parser(parser.add_subparsers(dest="command"))
    args = parser.parse_args([
        "select", "--dry-run", "--out-dir", str(tmp_path / "out"),
        "--key-file", str(tmp_path / "key" / "human_key.json"), "--root", str(REPO),
        "--processed-dir", str(PROCESSED), "--final-dir", str(final_dir), *extra,
    ])  # fmt: skip
    assert cmd_select.run(args) == 0
    assert not (tmp_path / "out").exists() and not (tmp_path / "key").exists()
    return capsys.readouterr().out


def _summary(text: str, pattern: str) -> re.Match[str]:
    match = re.search(pattern, text, flags=re.M)
    assert match, text
    return match


def test_query_pools_resolve_on_repo_data() -> None:
    pools = _confirm_pools()
    assert len(pools) == 2 * N_QUERIES_PER_DIRECTION
    for direction in {p.direction for p in pools}:
        assert sum(p.direction == direction for p in pools) == N_QUERIES_PER_DIRECTION
    assert all(POOL_RANGE[0] <= len(p.pool) <= POOL_RANGE[1] for p in pools)

    run = json.loads((BASE / "run.json").read_text())
    postings = json.loads((BASE / "pool_postings.json").read_text())["ids"]
    resumes = pq.read_table(RESUMES, columns=["id"]).column("id").to_pylist()
    resolved = selection.resolve_pairs(selection.pair_origins(pools), int(run["seed"]), resumes, postings)
    by_id = {p.pair_id: p for p in resolved}
    pooled = {pair for pool in pools for pair in pool.pool}
    assert set(by_id) == pooled

    blind = [json.loads(line) for line in (BASE / "pairs_blind_test.jsonl").read_text().splitlines()]
    shared = [row for row in blind if row["pair_id"] in by_id]
    assert shared
    for row in shared:
        found = by_id[row["pair_id"]]
        assert (found.resume_id, found.posting_id) == (row["resume_id"], row["posting_id"])


def test_judge_sources_match_repo_files() -> None:
    rubric_hash = judges.load_rubric().hash
    names = [source.name for source in judgesrc.DEFAULT_SOURCES]
    maps = judgesrc.read_sources(names, rubric_hash, REPO)
    pooled = {pair for pool in _confirm_pools() for pair in pool.pool}
    for name in judgesrc.REQUIRED_JUDGES:
        assert pooled <= set(maps[name]), name


def test_select_dry_run_on_repo_data(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    extra = ["--base-dir", str(BASE), "--system-map", SYSTEM_MAP]
    text = _dry_run(tmp_path, capsys, final_dir=CONFIRM, extra=extra)
    assert _summary(text, r"^pairs: (\d+)$").group(1) == "400"
    counts = {d: int(n) for d, n in re.findall(r"(\w+) (\d+)(?:,|$)", _summary(text, r"^queries per direction: (.*)$").group(1))}
    assert 18 <= sum(counts.values()) <= 21
    assert abs(counts["posting_to_resume"] - counts["resume_to_posting"]) <= 1
    pilot = int(_summary(text, r"^pilot: \d+ queries, (\d+) pairs$").group(1))
    assert 30 <= pilot <= 60
    calls = {n: int(c) for n, c in re.findall(r"(\w+) (\d+)", _summary(text, r"^new judge calls per judge: (.*)$").group(1))}
    assert calls["gemma"] == 0 and calls["granite"] == 0
    for name in NEW_CALL_JUDGES:
        assert NEW_CALL_RANGE[0] <= calls[name] <= NEW_CALL_RANGE[1], (name, calls)


@pytest.mark.skipif(not FINAL_RESULTS.exists(), reason="eval/final/results.json is absent")
def test_select_dry_run_on_final_run_output(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    text = _dry_run(tmp_path, capsys, final_dir=REPO / "eval/final", extra=[])
    assert _summary(text, r"^pairs: (\d+)$").group(1) == "400"
    calls = {n: int(c) for n, c in re.findall(r"(\w+) (\d+)", _summary(text, r"^new judge calls per judge: (.*)$").group(1))}
    assert calls["gemma"] == 0 and calls["granite"] == 0
