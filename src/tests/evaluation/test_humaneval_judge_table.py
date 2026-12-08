"""scripts/python/human_eval/judge_table.py on synthetic fixtures; offline and read only."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from getwork.evaluation.humaneval import judgesrc, layout
from humaneval_helpers import write_judge_rows

pytestmark = pytest.mark.usefixtures("offline")

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/python/human_eval/judge_table.py"
HASH, OTHER_HASH = "sha256:87ecca1b14a7", "sha256:cccccccccccc"
PAIRS = ("p-a", "p-b", "p-c")
MODELS = {s.name: s.model for s in judgesrc.DEFAULT_SOURCES}
KIMI_EXTRA = Path("eval/plus/labels/judges/judge-k.jsonl")


def _load():
    spec = importlib.util.spec_from_file_location("judge_table", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["judge_table"] = module
    spec.loader.exec_module(module)
    return module


def _write_inputs(root: Path) -> None:
    for source in judgesrc.DEFAULT_SOURCES:
        for path in source.files:
            write_judge_rows(root / path, source.model, {}, HASH)
    key = {
        "rubric_hash": HASH,
        "queries": [{"direction": "resume_to_posting", "end": 2},
                    {"direction": "posting_to_resume", "end": 3}],
        "pairs": [{"pair_id": p, "position": i, "final_label": i % 3} for i, p in enumerate(PAIRS)],
    }  # fmt: skip
    (root / "eval/human_eval_key").mkdir(parents=True)
    (root / "eval/human_eval_key/human_key.json").write_text(json.dumps(key))
    (root / "eval/human_eval").mkdir(parents=True)
    blind = [{"pair_id": p, "resume_id": "r", "posting_id": "j"} for p in ("p-c", "p-a", "p-b")]
    (root / "eval/human_eval" / layout.BLIND_FILE).write_text(
        "".join(json.dumps(row) + "\n" for row in blind)
    )
    run = root / "eval/human_eval_key/judge_run"
    gemma_default = root / judgesrc.DEFAULT_SOURCES[0].files[0]
    write_judge_rows(run / "gemma/judges/judge-a.jsonl", MODELS["gemma"], {"p-a": 2, "p-b": 1}, HASH)
    write_judge_rows(gemma_default, MODELS["gemma"], {"p-a": 0, "p-c": 0}, HASH)
    write_judge_rows(run / "granite/judges/judge-a.jsonl", MODELS["granite"], {"p-a": 1}, OTHER_HASH)
    llama_run = run / "llama/judges/judge-a.jsonl"
    write_judge_rows(llama_run, MODELS["llama"], {"p-b": 1}, HASH, status="failed")
    write_judge_rows(root / KIMI_EXTRA, MODELS["kimi"], {"p-c": 2}, HASH)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_table_rows_follow_blind_order_with_effective_labels(tmp_path: Path, capsys) -> None:
    _write_inputs(tmp_path)
    out = tmp_path / "out/table.csv"
    assert _load().main(["--out", str(out)]) == 0
    rows = _read_csv(out)
    assert list(rows[0]) == ["position", "pair_id", "direction", "final_label",
                             "gemma", "granite", "kimi", "llama", "mimo"]  # fmt: skip
    assert [r["pair_id"] for r in rows] == ["p-c", "p-a", "p-b"]
    r2p, p2r = "resume_to_posting", "posting_to_resume"
    assert [r["direction"] for r in rows] == [p2r, r2p, r2p]
    assert [r["final_label"] for r in rows] == ["2", "0", "1"]
    # judge_run rows win over the default files; other hashes and failed rows stay empty
    assert [r["gemma"] for r in rows] == ["0", "2", "1"]
    assert [r["granite"] for r in rows] == ["", "", ""]
    assert [r["llama"] for r in rows] == ["", "", ""]
    assert [r["kimi"] for r in rows] == ["2", "", ""]
    err = capsys.readouterr().err.strip()
    coverage = "gemma 3, granite 0, kimi 1, llama 0, mimo 0"
    assert err == f"judge_table: 3 pairs; labeled per judge: {coverage}"


def test_rationale_columns_and_stdout(tmp_path: Path, capsys) -> None:
    _write_inputs(tmp_path)
    assert _load().main(["--rationale"]) == 0
    text = capsys.readouterr().out
    rows = list(csv.DictReader(text.splitlines()))
    assert "gemma_rationale" in rows[0] and "mimo_rationale" in rows[0]
    assert rows[0]["kimi_rationale"] == "x" and rows[0]["mimo_rationale"] == ""


def test_no_extra_drops_kimi_plus_labels(tmp_path: Path, capsys) -> None:
    _write_inputs(tmp_path)
    other = tmp_path / "empty.jsonl"
    write_judge_rows(other, MODELS["kimi"], {}, HASH)
    assert _load().main(["--extra", f"kimi={other}", "--out", str(tmp_path / "t.csv")]) == 0
    assert [r["kimi"] for r in _read_csv(tmp_path / "t.csv")] == ["", "", ""]


def test_bad_extra_is_rejected(tmp_path: Path) -> None:
    _write_inputs(tmp_path)
    with pytest.raises(ValueError, match="unknown judge"):
        _load().main(["--extra", "gpt=x.jsonl"])
