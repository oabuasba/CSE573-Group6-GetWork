from __future__ import annotations

import json
from pathlib import Path

import pytest
from humaneval_helpers import RUBRIC_HASH, SYSTEMS, make_inputs

from getwork import paths
from getwork.evaluation import human, pairs
from getwork.evaluation.humaneval import judgesrc, layout

pytestmark = pytest.mark.usefixtures("offline")


def test_layout_paths_validate_author(tmp_path: Path) -> None:
    assert layout.blind_path(tmp_path) == tmp_path / "pairs_blind_human.jsonl"
    assert layout.skipped_path(tmp_path, "omar") == tmp_path / "human" / "omar.skipped.json"
    assert layout.lock_path(tmp_path, "omar") == tmp_path / "human" / "omar.lock"
    for bad in ("Omar", "a" * 21, "judge"):
        with pytest.raises(ValueError):
            layout.skipped_path(tmp_path, bad)
        with pytest.raises(ValueError):
            layout.lock_path(tmp_path, bad)
    (tmp_path / "human").mkdir()
    (tmp_path / "human" / "omar.jsonl").write_text("")
    layout.skipped_path(tmp_path, "omar").write_text("[]")
    layout.lock_path(tmp_path, "omar").write_text("")
    assert human.list_authors(tmp_path) == ["omar"]


def test_defaults() -> None:
    assert layout.DEFAULT_N == 400
    assert layout.DEFAULT_PILOT_QUERIES == 2
    assert layout.DEFAULT_FINAL_DIR == Path("eval/final")
    assert layout.DEFAULT_SYSTEM_MAP == {"B1+": "B1+", "B2": "B2", "Full": "Full"}


def test_parse_system_map() -> None:
    assert layout.parse_system_map(None) == layout.DEFAULT_SYSTEM_MAP
    assert layout.parse_system_map("") == layout.DEFAULT_SYSTEM_MAP
    assert layout.parse_system_map("B2=B2 record,Full=Chosen") == {
        "B1+": "B1+", "B2": "B2 record", "Full": "Chosen",
    }  # fmt: skip
    assert layout.parse_system_map(None) is not layout.DEFAULT_SYSTEM_MAP
    for bad in ("B3=x", "B2=", "B2", "B2=a,B2=b"):
        with pytest.raises(ValueError):
            layout.parse_system_map(bad)


def _write_blind(out_dir: Path, lines: list[str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    layout.blind_path(out_dir).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _row(pair_id: str, **extra: str) -> str:
    return json.dumps({"pair_id": pair_id, "resume_id": "r-1", "posting_id": "j-1", **extra})


def test_read_blind_ok(tmp_path: Path) -> None:
    _write_blind(tmp_path, [_row("p-b"), "", _row("p-a")])
    rows = layout.read_blind(tmp_path)
    assert [r["pair_id"] for r in rows] == ["p-b", "p-a"]
    assert all(set(r) == {"pair_id", "resume_id", "posting_id"} for r in rows)


def test_read_blind_rejects(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match=r"pairs_blind_human\.jsonl.*human-eval select"):
        layout.read_blind(tmp_path)
    cases = {
        "invalid": ([_row("p-a"), "{not json"], "line 2"),
        "extra": ([_row("p-a", label="1")], "keys"),
        "duplicate": ([_row("p-a"), _row("p-a")], "duplicate"),
        "empty": ([""], "empty"),
    }
    for name, (lines, message) in cases.items():
        out = tmp_path / name
        _write_blind(out, lines)
        with pytest.raises(ValueError, match=message):
            layout.read_blind(out)


def test_read_json_object(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="missing.json"):
        layout.read_json_object(tmp_path / "missing.json")
    path = tmp_path / "list.json"
    path.write_text("[1]")
    with pytest.raises(ValueError, match="object"):
        layout.read_json_object(path)
    path.write_text('{"a": 1}')
    assert layout.read_json_object(path) == {"a": 1}


def test_make_inputs_shape(tmp_path: Path) -> None:
    data = make_inputs(tmp_path, legacy=True)
    topk = json.loads(data.topk.read_text())
    pooled: set[str] = set()
    for systems in topk.values():
        assert set(systems) == set(SYSTEMS)
        queries = systems["B1+"]
        assert len(queries) == 8
        for query in queries:
            pool = set().union(*(systems[s][query] for s in SYSTEMS))
            assert 12 <= len(pool) <= 26
            assert all(len(set(systems[s][query])) == 10 for s in SYSTEMS)
            pooled |= pool
    assert len(pooled) >= 150
    for name in ("run.json", "rubric_frozen.json", "pool_postings.json"):
        assert (data.final_dir / name).exists()
    by_id = {p: (r, j) for p, r, j in data.pairs}
    assert all(pairs.make_pair_id(0, *by_id[p]) == p for p in pooled)
    assert data.new_pairs and data.new_pairs <= pooled
    assert set(data.labels["gemma"]) == set(data.labels["granite"]) == pooled
    for name in ("llama", "kimi", "mimo"):
        assert not data.new_pairs & set(data.labels[name])
    for source in judgesrc.DEFAULT_SOURCES:
        assert all((data.root / f).exists() for f in source.files)
        read = judgesrc.read_source(source, rubric_hash=RUBRIC_HASH, root=data.root)
        assert read == data.labels[source.name]
    assert data.cut_pair in pooled
    assert paths.processed_parquet(data.processed_dir, "resumes").exists()
    legacy = json.loads((data.root / "eval/plus/experiments/confirm_test/topk.json").read_text())
    assert set(legacy["resume_to_posting"]) == {"B1+", "B2", "B2 record", "Full", "Chosen"}
    assert data.legacy_args is not None and "--system-map" in data.legacy_args
    assert legacy["resume_to_posting"]["B2 record"] == topk["resume_to_posting"]["B2"]
    assert legacy["resume_to_posting"]["B2"] != topk["resume_to_posting"]["B2"]

