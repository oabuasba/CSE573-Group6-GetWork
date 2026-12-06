import importlib.util
import json
import sys
from pathlib import Path

import pytest

from getwork.evaluation import judges


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts" / "python"


def load_script(name: str, folder: Path):
    if str(SCRIPTS / "eval_plus") not in sys.path:
        sys.path.insert(0, str(SCRIPTS / "eval_plus"))
    spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


FINAL_RUN_DIR = SCRIPTS / "final_run"

pytestmark = pytest.mark.usefixtures("offline")

check = load_script("check_final", FINAL_RUN_DIR)
HASH = judges.load_rubric().hash
GEMMA, GRANITE = "gemma4-31b-it", "granite41-30b"
RESUMES, POSTINGS = ["r-1", "r-2"], ["p-1", "p-2"]
SCORES = {"nDCG@10": 0.5, "P@10": 0.25, "MRR": 0.125}


def _write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _pair_ids(direction: str, system: str, query: str) -> list[str]:
    return [f"pair-{direction[0]}-{system}-{query}-{i}" for i in range(10)]


def _topk() -> dict:
    queries = {"resume_to_posting": RESUMES, "posting_to_resume": POSTINGS}
    return {d: {s: {q: _pair_ids(d, s, q) for q in qs} for s in check.SYSTEMS}
            for d, qs in queries.items()}


def _judge_rows(model: str, judge: str, pairs: list[str], rubric_hash: str = HASH) -> list[dict]:
    return [{"pair_id": p, "judge": judge, "model": model, "family": "f", "rubric_version": "judge_v1",
             "rubric_hash": rubric_hash, "status": "ok", "label": 2, "seniority_mismatch": False,
             "effective_label": 2, "rationale": "", "truncated": False, "failure_reason": None}
            for p in pairs]


def _write_rows(store: Path, name: str, rows: list[dict]) -> None:
    path = store / "judges" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _build(tmp_path: Path, *, skip_granite: int = 0) -> tuple[Path, Path]:
    final, store = tmp_path / "final", tmp_path / "labels"
    topk = _topk()
    _write(final / "topk.json", topk)
    _write(final / "run.json", {"rubric_hash": HASH})
    _write(final / "sets.json", {"stages": {"test": {"resumes": RESUMES, "postings": POSTINGS}}})
    _write(final / "pool_postings.json", {"ids": POSTINGS})
    _write(final / "rubric_frozen.json", {"rubric_hash": HASH})
    _write(final / "job.json", {"judges": [
        {"id": "judge-a", "model": GEMMA, "family": "google"},
        {"id": "judge-c", "model": GRANITE, "family": "ibm"}]})
    directions = {d: {"systems": {}, "unlabeled_pairs": 0} for d in check.DIRECTIONS}
    directions["both"] = {"systems": {s: dict(SCORES) for s in check.SYSTEMS}}
    _write(final / "results.json", {"rubric_hash": HASH, "directions": directions})
    pooled = sorted({p for ds in topk.values() for qs in ds.values() for ids in qs.values() for p in ids})
    _write_rows(store, "judge-a", _judge_rows(GEMMA, "judge-a", pooled))
    _write_rows(store, "judge-c", _judge_rows(GRANITE, "judge-c", pooled[skip_granite:]))
    return final, store


def _mutate(path: Path, change) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_check_final_ok_and_problems(tmp_path: Path) -> None:
    final, store = _build(tmp_path)
    assert check.problems(final, store) == []

    (final / "job.json").rename(tmp_path / "job.moved")
    assert check.problems(final, store) == ["missing file: job.json"]
    (tmp_path / "job.moved").rename(final / "job.json")

    _mutate(final / "results.json", lambda d: d.update(rubric_hash="sha256:other"))
    assert any("rubric hash mismatch" in p for p in check.problems(final, store))
    _mutate(final / "results.json", lambda d: d.update(rubric_hash=HASH))

    _mutate(final / "topk.json", lambda d: d["resume_to_posting"].pop("Full"))
    assert any("resume_to_posting" in p and "systems" in p for p in check.problems(final, store))
    final, store = _build(tmp_path)

    _mutate(final / "topk.json", lambda d: d["posting_to_resume"]["B2"].update({"p-9": d["posting_to_resume"]["B2"].pop("p-1")}))
    assert any("posting_to_resume B2" in p and "pinned" in p for p in check.problems(final, store))
    final, store = _build(tmp_path)

    _mutate(final / "results.json", lambda d: d["directions"]["posting_to_resume"].update(unlabeled_pairs=3))
    found = check.problems(final, store)
    assert len(found) == 1 and "unlabeled_pairs" in found[0] and "re-run eval" in found[0]

    final, store = _build(tmp_path, skip_granite=4)
    found = check.problems(final, store)
    assert len(found) == 1 and GRANITE in found[0] and "4 pooled pairs" in found[0]


def test_check_cli_exit_codes_and_comparison(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    final, store = _build(tmp_path)
    confirm = tmp_path / "confirm.json"
    _write(confirm, {"directions": {"both": {"systems": {
        "B1+": {"nDCG@10": 0.1, "P@10": 0.2, "MRR": 0.3},
        "B2 record": {"nDCG@10": 0.819, "P@10": 0.343, "MRR": 0.57},
        "Chosen": {"nDCG@10": 0.809, "P@10": 0.332, "MRR": 0.586}}}}})
    args = ["--final-dir", str(final), "--label-store", str(store), "--compare", str(confirm)]
    assert check.main(args) == 0
    out = capsys.readouterr().out
    for system in check.SYSTEMS:
        assert system in out
    assert "0.500" in out and "0.250" in out and "0.125" in out
    assert "0.819" in out and "0.809" in out and "B2 record" in out and "Chosen" in out
    assert out.splitlines()[-1] == "queries are the same; the corpus, taxonomy and candidate set are not"

    assert check.main([*args[:-1], str(tmp_path / "none.json")]) == 0
    assert "confirmation" not in capsys.readouterr().out

    _mutate(final / "results.json", lambda d: d["directions"]["resume_to_posting"].update(unlabeled_pairs=1))
    assert check.main(args) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines and all(line.startswith("problem: ") for line in lines)
