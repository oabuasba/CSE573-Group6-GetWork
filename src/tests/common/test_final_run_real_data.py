import importlib.util
import json
import sys
from itertools import islice
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from getwork import fileio
from getwork.docembed import serialize
from getwork.evaluation import loading
from getwork.taxonomy.model import load_taxonomy


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts" / "python"
FINAL_RUN_DIR = SCRIPTS / "final_run"
TREE = REPO_ROOT / "data" / "pipeline_run_v7"
STRUCTURED = REPO_ROOT / "data" / "structured"
PROCESSED = REPO_ROOT / "data" / "processed"
PRELIMINARY = REPO_ROOT / "eval" / "preliminary_results"
DOCS_PER_SOURCE = 500
NEEDED = (TREE / "documents", STRUCTURED, PROCESSED, PRELIMINARY)

pytestmark = pytest.mark.usefixtures("offline")


def load_script(name: str, folder: Path):
    if str(SCRIPTS / "eval_plus") not in sys.path:
        sys.path.insert(0, str(SCRIPTS / "eval_plus"))
    spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def require_repository_data() -> None:
    missing = [str(p) for p in NEEDED if not p.is_dir()]
    if missing:
        pytest.skip(f"repository data absent: {missing}")


def _structured_ids(source: str) -> list[str]:
    path = STRUCTURED / source / f"{source}_structured.parquet"
    return pq.read_table(path, columns=["id"]).column("id").to_pylist()


def test_pins_exist_and_fresh_draw_differs() -> None:
    pin = load_script("pin_queries", FINAL_RUN_DIR)
    sets = fileio.read_json(PRELIMINARY / "sets.json")
    pool = fileio.read_json(PRELIMINARY / "pool_postings.json")["ids"]
    resume_ids, posting_ids = _structured_ids("resumes"), _structured_ids("postings")
    assert (len(resume_ids), len(posting_ids)) == (28779, 8416)
    pin.check_pins(sets, pool, resume_ids, posting_ids)
    labels = loading.read_first_labels(PROCESSED, resume_ids)
    diff = pin.fresh_draw_diff(sets, pool, labels, posting_ids)
    assert diff["pool_equal"] is True
    for stage in ("test", "dev", "human"):
        posting = diff["stages"][stage]["postings"]
        assert posting["same"] == posting["of"]
    resumes = diff["stages"]["test"]["resumes"]
    assert resumes["same"] < 30 and resumes["of"] == 30


def _first_documents(source: str) -> list[dict]:
    path = TREE / "documents" / source / f"{source}_documents.jsonl"
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in islice(f, DOCS_PER_SOURCE)]


def test_summary_text_on_real_documents() -> None:
    reserialize = load_script("reserialize", SCRIPTS / "eval_plus")
    order = load_taxonomy(TREE / "taxonomy" / "taxonomy.json").cluster_names()
    for source in ("resumes", "postings"):
        documents = _first_documents(source)
        assert len(documents) == DOCS_PER_SOURCE
        for doc in documents:
            built = serialize.serialize_full_summary(doc["title"], doc["level"], doc["skill_clusters"], order)
            assert built == reserialize.render("summary", doc, order, {})


def test_plan_on_real_structured_counts() -> None:
    plan = load_script("plan_tree", FINAL_RUN_DIR)
    counts = plan.plan_structured(STRUCTURED)
    assert (counts["n_resumes"], counts["n_postings"]) == (28779, 8416)
    assert counts["n_texts"] == 74390
    assert counts["chunks"]["total"] == 292
