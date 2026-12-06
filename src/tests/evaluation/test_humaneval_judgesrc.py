from __future__ import annotations

import json
from pathlib import Path

import pytest

from getwork.evaluation.humaneval import judgesrc

pytestmark = pytest.mark.usefixtures("offline")

HASH = "sha256:aaaaaaaaaaaa"
MODEL = "gemma4-31b-it"


def _row(pair_id: str, label: int | None, *, model: str = MODEL, status: str = "ok",
         rubric_hash: str = HASH) -> dict:  # fmt: skip
    return {
        "pair_id": pair_id, "judge": "judge-a", "model": model, "family": "google",
        "rubric_version": "judge_v1", "rubric_hash": rubric_hash, "status": status,
        "label": label, "seniority_mismatch": False, "effective_label": label,
        "rationale": "x", "truncated": False, "failure_reason": None,
    }  # fmt: skip


def _write(path: Path, rows: list[dict], *, torn: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows) + torn, encoding="utf-8")


def _source(**kwargs: tuple[Path, ...]) -> judgesrc.JudgeSource:
    return judgesrc.JudgeSource("g", MODEL, "google", **kwargs)  # type: ignore[arg-type]


def test_read_source_filters_rows(tmp_path: Path) -> None:
    _write(
        tmp_path / "a.jsonl",
        [
            _row("p-ok", 2),
            _row("p-failed", None, status="failed"),
            _row("p-other-hash", 1, rubric_hash="sha256:other"),
            _row("p-before-torn", 0),
        ],
        torn='{"pair_id": "p-torn", "mod',
    )
    source = _source(files=(Path("a.jsonl"),), extra=(Path("missing_extra.jsonl"),))
    assert judgesrc.read_source(source, HASH, tmp_path) == {"p-ok": 2, "p-before-torn": 0}


def test_read_source_file_order(tmp_path: Path) -> None:
    _write(tmp_path / "extra.jsonl", [_row("p-1", 2)])
    _write(tmp_path / "first.jsonl", [_row("p-1", 0), _row("p-2", 1)])
    _write(tmp_path / "second.jsonl", [_row("p-2", 2), _row("p-3", 0)])
    source = _source(
        files=(Path("first.jsonl"), Path("second.jsonl")), extra=(Path("extra.jsonl"),)
    )
    assert judgesrc.read_source(source, HASH, tmp_path) == {"p-1": 2, "p-2": 1, "p-3": 0}


def test_read_source_model_mismatch(tmp_path: Path) -> None:
    _write(tmp_path / "a.jsonl", [_row("p-1", 1, model="other-model")])
    with pytest.raises(ValueError, match=r"a\.jsonl.*p-1.*other-model.*gemma4-31b-it"):
        judgesrc.read_source(_source(files=(Path("a.jsonl"),)), HASH, tmp_path)
    _write(tmp_path / "b.jsonl", [_row("p-1", 3)])
    with pytest.raises(ValueError, match=r"b\.jsonl"):
        judgesrc.read_source(_source(files=(Path("b.jsonl"),)), HASH, tmp_path)


def test_read_source_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="nope.jsonl"):
        judgesrc.read_source(_source(files=(Path("nope.jsonl"),)), HASH, tmp_path)


def test_default_sources_table() -> None:
    table = {s.name: (s.model, s.family, s.files, s.extra) for s in judgesrc.DEFAULT_SOURCES}
    assert list(table) == ["gemma", "llama", "granite", "kimi", "mimo"]
    assert table["gemma"] == (
        "gemma4-31b-it", "google",
        (Path("eval/preliminary_results/judges/judge-a.jsonl"),
         Path("eval/plus/labels/judges/judge-a.jsonl")), (),
    )  # fmt: skip
    assert table["llama"][:2] == ("llama4-maverick-17b", "meta")
    assert table["granite"][2][1] == Path("eval/plus/labels/judges/judge-c.jsonl")
    assert table["kimi"][:3] == (
        "kimi-k3-1-pro", "moonshot", (Path("eval/plus/judges/kimi-k3-1-pro/judges/judge-a.jsonl"),)
    )
    assert table["mimo"][:2] == ("mimo-v2-6-pro", "xiaomi")
    assert judgesrc.FINAL_RULE == "gemma+granite"
    assert set(judgesrc.PAIR_RULES) == {"gemma+granite", "gemma+kimi", "gemma+llama"}


def test_human_sources(tmp_path: Path) -> None:
    sources = judgesrc.human_sources(tmp_path)
    assert [s.name for s in sources] == [s.name for s in judgesrc.DEFAULT_SOURCES]
    for source, default in zip(sources, judgesrc.DEFAULT_SOURCES):
        assert source.extra == (tmp_path / source.name / "judges" / "judge-a.jsonl",)
        assert source.files == default.files


def test_read_sources_requires_final_judges(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown judge"):
        judgesrc.read_sources(["gemma", "granite", "nobody"], HASH, tmp_path)
    for names in (["gemma", "kimi"], ["granite"]):
        with pytest.raises(ValueError, match="required"):
            judgesrc.read_sources(names, HASH, tmp_path)


def test_combine_min_of_two() -> None:
    maps = {"gemma": {"a": 2, "b": 1, "c": 0}, "kimi": {"a": 1, "b": 2}}
    assert judgesrc.combine("gemma+kimi", maps, ["a", "b", "c", "d"]) == {"a": 1, "b": 1}
    with pytest.raises(ValueError, match="unknown rule"):
        judgesrc.combine("x+y", maps, ["a"])
    with pytest.raises(ValueError, match="granite"):
        judgesrc.combine("gemma+granite", maps, ["a"])
