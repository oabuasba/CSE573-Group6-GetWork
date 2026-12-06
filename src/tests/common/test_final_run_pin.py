import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

from getwork import fileio
from getwork.evaluation import judges, sampling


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

pin = load_script("pin_queries", FINAL_RUN_DIR)
PARAMS = sampling.SampleParams(seed=0, pool_cap=8, dev_resumes=2, dev_postings=2,
                               test_resumes=3, test_postings=3, human_resumes=1, human_postings=1)
LABELS = ["Eng", "Data"]


def _resume_labels(n: int) -> dict[str, str | None]:
    return {f"r-{i:03d}": LABELS[i % 2] for i in range(n)}


def _postings(n: int = 12) -> list[str]:
    return [f"p-{i:03d}" for i in range(n)]


def _write_source(root: Path, *, n_resumes: int = 20, rubric_hash: str | None = None) -> dict:
    sets = sampling.build_sets(resume_labels=_resume_labels(n_resumes), posting_ids=_postings(),
                               params=PARAMS)
    source = root / "source"
    fileio.write_json_atomic(source / "sets.json", {k: v for k, v in sets.items() if k != "pool"})
    fileio.write_json_atomic(source / "pool_postings.json", {"ids": sets["pool"]})
    fileio.write_json_atomic(source / "rubric_frozen.json", {
        "frozen_at": "2026-01-01T00:00:00Z", "rubric_hash": rubric_hash or judges.load_rubric().hash,
        "rubric_version": "judge_v1"})
    return sets


def _write_tree(root: Path, *, n_resumes: int = 30, version: str = "ser_v1+summary",
                order: str = "record", posting_ids: list[str] | None = None,
                resume_order: str | None = None) -> Path:
    tree = root / "tree"
    ids = {"resumes": [f"r-{i:03d}" for i in range(n_resumes)], "postings": posting_ids or _postings()}
    for source, source_ids in ids.items():
        folder = tree / "documents" / source
        folder.mkdir(parents=True)
        (folder / f"{source}_documents.jsonl").write_text(
            "".join(json.dumps({"id": i}) + "\n" for i in source_ids), encoding="utf-8")
        summary = {"serialization_version": version,
                   "b2_order": resume_order if (source == "resumes" and resume_order) else order,
                   "level_bands": [2.0, 5.0], "alias_table_version": "sha256:a",
                   "taxonomy_version": "sha256:t", "n_documents": len(source_ids)}
        fileio.write_json_atomic(folder / f"{source}_documents_summary.json", summary)
    return tree


def _write_processed(root: Path, n_resumes: int = 30) -> Path:
    processed = root / "processed"
    path = processed / "resumes" / "resumes_clean.parquet"
    path.parent.mkdir(parents=True)
    labels = _resume_labels(n_resumes)
    labels["r-001"] = None
    frame = pd.DataFrame({"id": list(labels), "first_label": list(labels.values())})
    frame.to_parquet(path, index=False)
    return processed


def _run(root: Path, tree: Path, processed: Path) -> int:
    return pin.main(["--tree", str(tree), "--from", str(root / "source"),
                     "--out", str(root / "final"), "--processed-dir", str(processed)])


def _setup(root: Path, **tree_args: object) -> tuple[dict, Path, Path]:
    sets = _write_source(root)
    return sets, _write_tree(root, **tree_args), _write_processed(root)


def test_pin_writes_final_folder(tmp_path: Path) -> None:
    sets, tree, processed = _setup(tmp_path)
    assert _run(tmp_path, tree, processed) == 0
    out = tmp_path / "final"
    assert sorted(p.name for p in out.iterdir()) == sorted(pin.OUTPUT_FILES)
    new_sets = fileio.read_json(out / "sets.json")
    assert new_sets["stages"] == sets["stages"]
    assert fileio.read_json(out / "pool_postings.json")["ids"] == sets["pool"]
    assert (new_sets["n_resumes_total"], new_sets["n_resumes_labeled"],
            new_sets["n_resumes_unlabeled"]) == (30, 29, 1)
    assert (new_sets["n_postings_total"], new_sets["n_pool"]) == (12, len(sets["pool"]))
    assert new_sets["pinned_from"] == str(tmp_path / "source")
    run = fileio.read_json(out / "run.json")
    assert run["seed"] == 0 and run["rubric_hash"] == judges.load_rubric().hash
    assert run["queries_from"] == str(tmp_path / "source") and run["tree"] == str(tree)
    assert run["judges"] == ["gemma4-31b-it", "granite41-30b"]
    assert run["systems"] == pin.SYSTEMS
    assert run["tree_stamps"] == {
        "alias_table_version": "sha256:a", "taxonomy_version": "sha256:t",
        "serialization_version": "ser_v1+summary", "b2_order": "record",
        "level_bands": [2.0, 5.0], "n_resumes": 30, "n_postings": 12}
    assert set(run["fresh_draw"]["stages"]) == {"dev", "test", "human"}


def test_job_content(tmp_path: Path) -> None:
    _, tree, processed = _setup(tmp_path)
    assert _run(tmp_path, tree, processed) == 0
    job = fileio.read_json(tmp_path / "final" / "job.json")
    assert job == pin.final_job("final", tree)
    assert job["name"] == "final" and job["reference"] == "B2" and "rubric_file" not in job
    assert job["judges"] == [
        {"id": "judge-a", "model": "gemma4-31b-it", "family": "google"},
        {"id": "judge-c", "model": "granite41-30b", "family": "ibm"}]
    assert job["systems"] == {name: {"tree": str(tree), "system": name} for name in ("B1+", "B2", "Full")}


def _case(tmp_path: Path, name: str, *, rubric_hash: str | None = None, **tree_args: object
          ) -> tuple[Path, Path, Path]:
    root = tmp_path / name
    root.mkdir()
    _write_source(root, rubric_hash=rubric_hash)
    return root, _write_tree(root, **tree_args), _write_processed(root)


def _drop_resume(tree: Path, resume_id: str) -> None:
    path = tree / "documents" / "resumes" / "resumes_documents.jsonl"
    kept = [line for line in path.read_text(encoding="utf-8").splitlines()
            if json.loads(line)["id"] != resume_id]
    path.write_text("".join(line + "\n" for line in kept), encoding="utf-8")


def test_pin_refusals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sets = sampling.build_sets(resume_labels=_resume_labels(20), posting_ids=_postings(), params=PARAMS)
    pinned = sets["stages"]["test"]["resumes"][0]
    cases = {
        "resume": ({}, [f"test resumes: 1 missing, first ['{pinned}']", "nothing is substituted"]),
        "pool": ({"posting_ids": [i for i in _postings() if i != sets["pool"][0]]}, ["pool postings: 1 missing"]),
        "grouped": ({"order": "grouped"}, ["'grouped'", "'record'"]),
        "headers": ({"version": "ser_v1"}, ["'ser_v1'", "'ser_v1+summary'"]),
        "differ": ({"resume_order": "grouped"}, ["differ"]),
        "rubric": ({"rubric_hash": "sha256:other"}, ["judge_v1"]),
    }
    for name, (kwargs, expected) in cases.items():
        root, tree, processed = _case(tmp_path, name, **kwargs)
        if name == "resume":
            _drop_resume(tree, pinned)
        assert _run(root, tree, processed) == 2, name
        err = capsys.readouterr().err
        assert err.startswith("error:") and all(text in err for text in expected), name
        assert not (root / "final").exists(), name


def test_pin_refuses_existing_output_and_empty_tree(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root, tree, processed = _case(tmp_path, "existing")
    (root / "final").mkdir()
    (root / "final" / "job.json").write_text("{}", encoding="utf-8")
    assert _run(root, tree, processed) == 2
    assert "job.json already exists" in capsys.readouterr().err
    assert [p.name for p in (root / "final").iterdir()] == ["job.json"]

    root, _, processed = _case(tmp_path, "empty")
    assert _run(root, root / "nothing", processed) == 2
    assert "final_run.sh tree" in capsys.readouterr().err


def test_fresh_draw_diff() -> None:
    sets = sampling.build_sets(resume_labels=_resume_labels(20), posting_ids=_postings(), params=PARAMS)
    same = pin.fresh_draw_diff(sets, sets["pool"], _resume_labels(20), _postings())
    assert same["pool_equal"]
    assert all(c["same"] == c["of"] for sides in same["stages"].values() for c in sides.values())

    big = _resume_labels(400)
    diff = pin.fresh_draw_diff(sets, sets["pool"], big, _postings())
    fresh = sampling.build_sets(resume_labels=big, posting_ids=_postings(), params=PARAMS)
    assert diff["pool_equal"]
    for stage in ("dev", "test", "human"):
        assert diff["stages"][stage]["postings"] == {"same": len(sets["stages"][stage]["postings"]),
                                                     "of": len(sets["stages"][stage]["postings"])}
        expected = set(sets["stages"][stage]["resumes"]) & set(fresh["stages"][stage]["resumes"])
        assert diff["stages"][stage]["resumes"]["same"] == len(expected)
    assert any(diff["stages"][s]["resumes"]["same"] < diff["stages"][s]["resumes"]["of"]
               for s in ("dev", "test", "human"))


def test_output_is_runner_input(tmp_path: Path) -> None:
    experiment = load_script("experiment", SCRIPTS / "eval_plus")
    sets, tree, processed = _setup(tmp_path)
    assert _run(tmp_path, tree, processed) == 0
    seed, queries, pool = experiment.load_queries("test", tmp_path / "final", tmp_path / "none.json")
    assert seed == 0 and pool == sets["pool"]
    assert queries == {"resume_to_posting": sets["stages"]["test"]["resumes"],
                       "posting_to_resume": sets["stages"]["test"]["postings"]}
    assert experiment.job_judges(fileio.read_json(tmp_path / "final" / "job.json")) == [
        ("judge-a", "gemma4-31b-it", "google"), ("judge-c", "granite41-30b", "ibm")]
