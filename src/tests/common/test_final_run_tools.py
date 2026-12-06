import importlib.util
import json
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from getwork import fileio, paths
from getwork.docembed import cli
from getwork.embed.client import EmbeddingInfo
from getwork.embed.fake import FakeEmbeddingClient
from getwork.relabel.records import RELABEL_KEYS
from getwork.taxonomy.model import Cluster, make_taxonomy, save_taxonomy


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

plan = load_script("plan_tree", FINAL_RUN_DIR)
TAX = make_taxonomy([Cluster(0, "Cloud", ("AWS",))], noise=(), alias_table_version="sha256:t", meta={})
CHUNK = 2


class IdentityClient(FakeEmbeddingClient):
    """A deterministic fake that reports the identity the pipeline embeds with."""

    def __init__(self) -> None:
        super().__init__(dim=plan.EMBED_INFO[2])

    @property
    def info(self) -> EmbeddingInfo:
        return EmbeddingInfo(*plan.EMBED_INFO)


def _write_structured(root: Path, n_resumes: int = 600, n_postings: int = 300) -> Path:
    for source, n in (("resumes", n_resumes), ("postings", n_postings)):
        path = root / source / f"{source}_structured.parquet"
        path.parent.mkdir(parents=True)
        pq.write_table(pa.table({"id": [f"{source[0]}-{i}" for i in range(n)]}), path)
    return root


def test_plan_structured_counts(tmp_path: Path) -> None:
    root = _write_structured(tmp_path / "structured")
    counts = plan.plan_structured(root)
    assert counts["n_texts"] == 1800 and counts["taxonomy_embed_texts"] == 1000
    assert (counts["n_resumes"], counts["n_postings"]) == (600, 300)
    assert counts["chunks"] == {"resumes": 6, "postings": 4, "total": 10}
    assert counts["naming_calls_max"] == 43
    assert plan.plan_structured(root, fit_rounds=0, overlap_rounds=0)["naming_calls_max"] == 10
    assert plan.plan_structured(root, fit_rounds=1, overlap_rounds=0)["naming_calls_max"] == 21
    (root / "postings" / "postings_structured.parquet").unlink()
    with pytest.raises(FileNotFoundError, match="postings_structured.parquet"):
        plan.plan_structured(root)


def test_plan_cli_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _write_structured(tmp_path / "structured")
    assert plan.main(["structured", "--structured-dir", str(root)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "n_texts: 1800" in lines and "chunks.total: 10" in lines
    assert "chunks.resumes: 6" in lines and "naming_calls_max: 43" in lines
    assert plan.main(["structured", "--structured-dir", str(root), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == plan.plan_structured(root)
    assert plan.main(["structured", "--structured-dir", str(tmp_path / "none")]) == 2
    assert capsys.readouterr().err.startswith("error:")


def _record(id_: str, source: str) -> dict:
    record = dict.fromkeys(RELABEL_KEYS)
    record.update(
        id=id_, source=source, title=f"Engineer {id_}", years_experience=3.0, skills=["AWS"],
        skill_clusters=[{"skill": "AWS", "cluster": "Cloud", "via": "lookup"}],
        alias_table_version="sha256:t", taxonomy_version=TAX.version, relabel_mode="llm",
        relabel_model="m1", relabel_backend="local")
    return record


def _embedded_tree(tmp_path: Path) -> Path:
    root, processed = tmp_path / "art", tmp_path / "proc"
    save_taxonomy(paths.taxonomy_dir(root) / "taxonomy.json", TAX)
    for source, n in (("resumes", 3), ("postings", 2)):
        rows = [_record(f"{source[0]}-{i}", source) for i in range(n)]
        fileio.write_jsonl_atomic(
            paths.relabeled_dir(root, source) / f"{source}_relabeled.jsonl", rows)
    assert cli.main(["build", "--artifacts-dir", str(root), "--processed-dir", str(processed)]) == 0
    return root


def _embed(root: Path) -> None:
    assert cli.main(["embed", "--artifacts-dir", str(root), "--chunk-size", str(CHUNK)],
                    client=IdentityClient(), environ={}) == 0


def _snapshot(root: Path) -> list[tuple[str, int]]:
    return sorted((str(p), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file())


def test_plan_embed_counts_and_cache(tmp_path: Path) -> None:
    root = _embedded_tree(tmp_path)
    before = plan.plan_embed(root, chunk=CHUNK)
    assert set(before["systems"]) == {"resumes/Full", "resumes/B2", "postings/Full", "postings/B2"}
    assert before["systems"]["resumes/Full"] == {
        "n_texts": 3, "n_chunks": 2, "chunks_cached": 0, "texts_to_embed": 3, "batch_requests": 2}
    assert before["total"] == {"n_texts": 10, "n_chunks": 6, "chunks_cached": 0,
                               "texts_to_embed": 10, "batch_requests": 6}
    _embed(root)
    snapshot = _snapshot(root)
    after = plan.plan_embed(root, chunk=CHUNK)
    assert after["total"]["chunks_cached"] == after["total"]["n_chunks"] == 6
    assert after["total"]["texts_to_embed"] == 0 and after["total"]["batch_requests"] == 0
    assert _snapshot(root) == snapshot
    victim = sorted((root / "documents" / "resumes" / "_embed_cache").glob("chunk_*.npy"))[0]
    victim.unlink()
    one_missing = plan.plan_embed(root, chunk=CHUNK)["total"]
    assert one_missing["n_chunks"] - one_missing["chunks_cached"] == 1
    assert plan.main(["embed", "--tree", str(root)]) == 0


FORBIDDEN_STRINGS = ("make_llm(", "voyager_batch", "openai", "require_user_run", ".env", "VOYAGER_API_KEY")
FINAL_RUN_SCRIPTS = ("pin_queries.py", "plan_tree.py", "check_final.py")


def test_tools_are_offline_and_secret_free(tmp_path: Path) -> None:
    for name in FINAL_RUN_SCRIPTS:
        source = (FINAL_RUN_DIR / name).read_text(encoding="utf-8")
        found = [s for s in FORBIDDEN_STRINGS if s in source]
        assert not found, f"{name} contains {found}"
    root = _write_structured(tmp_path / "structured")
    assert plan.plan_structured(root)["n_texts"] == 1800
