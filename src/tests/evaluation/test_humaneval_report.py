from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from pathlib import Path

import pytest
from humaneval_helpers import RUBRIC_HASH, write_judge_rows

from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import cmd_report, judgesrc, layout, report_md, store

pytestmark = pytest.mark.usefixtures("offline")

R2P, P2R = "resume_to_posting", "posting_to_resume"
PER_QUERY, N_QUERIES, PILOT_QUERIES = 10, 6, 2
PAIRS = [f"p{i:02d}" for i in range(PER_QUERY * N_QUERIES)]
FINAL_MODELS = {s.name: s.model for s in judgesrc.DEFAULT_SOURCES}


def _shift(values: list[int], every: int, by: int = 1) -> list[int]:
    return [(v + by) % 3 if i % every == 0 else v for i, v in enumerate(values)]


def _judge_maps() -> dict[str, dict[str, int]]:
    base = [(i + i // 4) % 3 for i in range(len(PAIRS))]
    shifts = {"gemma": (base, 0), "granite": (base, 4), "llama": (base, 3),
              "kimi": (base, 5), "mimo": (base, 6)}  # fmt: skip
    return {n: dict(zip(PAIRS, _shift(v, e, 2) if e else v)) for n, (v, e) in shifts.items()}


def _key(judges: dict[str, dict[str, int]]) -> dict:
    final = judgesrc.combine("gemma+granite", judges, PAIRS)
    queries = []
    for i in range(N_QUERIES):
        pool = PAIRS[PER_QUERY * i : PER_QUERY * (i + 1)]
        top = {"B1+": pool, "B2": pool[::-1], "Full": pool[3:] + pool[:3]}
        queries.append({"direction": R2P if i % 2 == 0 else P2R, "query_id": f"q{i}",
                        "end": PER_QUERY * (i + 1), "pool": pool, "top": top})  # fmt: skip
    return {
        "schema": 1, "rubric_hash": RUBRIC_HASH, "queries": queries,
        "systems": {"B1+": "B1+", "B2": "B2", "Full": "Full"},
        "pairs": [{"pair_id": p, "position": i, "final_label": final[p]} for i, p in enumerate(PAIRS)],
    }  # fmt: skip


def _write_labels(out: Path, author: str, labels: dict[str, int]) -> None:
    with store.LabelStore(out, author, PAIRS) as s:
        for i, (pair, label) in enumerate(labels.items()):
            s.append(pair, label, 20 + i % 7)


def _write_judges(root: Path, run_dir: Path, judges: dict, *, missing: dict[str, int]) -> None:
    for source in judgesrc.DEFAULT_SOURCES:
        labels = judges[source.name]
        lacking = missing.get(source.name, 0)
        have = {p: v for p, v in labels.items() if p not in set(PAIRS[:lacking])}
        for file in source.files:
            write_judge_rows(root / file, source.model, have if file == source.files[0] else {},
                             RUBRIC_HASH)  # fmt: skip


class Setup:
    def __init__(self, tmp_path: Path, *, missing: dict[str, int] | None = None) -> None:
        self.out, self.root = tmp_path / "human_eval", tmp_path / "repo"
        self.key_file = tmp_path / "key" / "human_key.json"
        self.run_dir = tmp_path / "key" / "judge_run"
        self.judges = _judge_maps()
        self.key = _key(self.judges)
        self.out.mkdir(parents=True)
        rows = [{"pair_id": p, "resume_id": "r-1", "posting_id": "j-1"} for p in PAIRS]
        (self.out / layout.BLIND_FILE).write_text("".join(json.dumps(r) + "\n" for r in rows))
        pilot = {"queries": PILOT_QUERIES, "pairs": PER_QUERY * PILOT_QUERIES}
        (self.out / layout.SET_FILE).write_text(json.dumps({"n": len(PAIRS), "pilot": pilot}))
        self.key_file.parent.mkdir(parents=True)
        self.key_file.write_text(json.dumps(self.key))
        final = judgesrc.combine("gemma+granite", self.judges, PAIRS)
        values = [final[p] for p in PAIRS]
        self.authors = {"ana": dict(zip(PAIRS, _shift(values, 7))),
                        "bo": dict(zip(PAIRS, _shift(values, 5, 2)))}  # fmt: skip
        for author, labels in self.authors.items():
            _write_labels(self.out, author, labels)
        _write_judges(self.root, self.run_dir, self.judges, missing=missing or {})

    def args(self, **over: object) -> argparse.Namespace:
        values = {
            "out_dir": self.out, "key_file": self.key_file, "judge_run_dir": None, "root": self.root,
            "judges": cmd_report.DEFAULT_JUDGES, "half": "all", "draws": 30, "seed": 0,
            "allow_partial": False, "pilot": False,
        }  # fmt: skip
        return argparse.Namespace(**{**values, **over})

    def result(self) -> dict:
        assert cmd_report.run(self.args()) == 0
        return json.loads((self.out / layout.AGREEMENT_FILE).read_text())


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> dict:
    setup = Setup(tmp_path_factory.mktemp("report"))
    return setup.result()


def test_report_sections_and_numbers(made: dict) -> None:
    text = report_md.render_report(made)
    headings = re.findall(r"^## (.*)$", text, flags=re.M)
    assert headings == ["Decision", "Setup", "Authors against each other", "Judges against authors",
                        "Ranking metrics", "Fallback rule (D-13)", "Notes"]  # fmt: skip
    assert f"decision: {made['decision']}" in text
    assert "what if kimi had been the pair" in text.lower()
    assert "B2 = B2 record, Full = Full summary" in text
    block = made["author_vs_author"]
    low, high = block["kappa_ci"]
    assert f"{block['kappa']:.3f} [{low:.3f}, {high:.3f}]" in text
    assert f"{100 * block['pct_agree']:.1f}%" in text
    for name in made["judges"]:
        assert re.search(rf"^\| {name} \|", text, flags=re.M)
    for rule in ("gemma + granite", "gemma + kimi", "gemma + llama"):
        assert re.search(rf"^\| {re.escape(rule)} \|", text, flags=re.M)
    for gap in ("B2-B1+", "Full-B2", "Full-B1+"):
        assert gap in text
    assert "tau" in text and "nDCG@10" in text
    blank = copy.deepcopy(made)
    blank["author_vs_author"]["kappa"] = None
    blank["author_vs_author"]["kappa_ci"] = None
    assert "n/a" in report_md.render_report(blank)
    blank["metrics"] = None
    assert "Not computed" in report_md.render_report(blank)


def test_report_notes(made: dict) -> None:
    def notes(result: dict) -> str:
        return report_md.render_report(result).split("## Notes")[1]

    clean = copy.deepcopy(made)
    clean["powered"] = True
    base = notes(clean)
    assert "a few queries" in base and "pool of the three systems" in base
    assert not any(w in base for w in ("underpowered", "partly labeled", "incomplete queries"))
    assert "underpowered" in notes(made)
    partly = copy.deepcopy(clean)
    partly["n_labeled"]["ana"] = partly["n_exported"] - 1
    assert "partly labeled" in notes(partly)
    incomplete = copy.deepcopy(clean)
    incomplete["n_complete_queries"][R2P] = 0
    assert "incomplete queries" in notes(incomplete)


def test_cmd_report_writes_outputs(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    setup = Setup(tmp_path)
    assert cmd_report.run(setup.args()) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("decision: ")
    result = json.loads((setup.out / layout.AGREEMENT_FILE).read_text())
    assert lines[0] == f"decision: {result['decision']}"
    assert (setup.out / layout.REPORT_FILE).read_text().startswith("# Human evaluation report")
    assert not list(setup.out.glob(".*.tmp"))
    assert set(result["judges"]) == set(FINAL_MODELS)


def test_cmd_report_refusals(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    (setup.out / "human" / "ana.jsonl").replace(tmp_path / "ana.bak")
    with pytest.raises(ValueError, match="two authors"):
        cmd_report.run(setup.args())
    (tmp_path / "ana.bak").replace(setup.out / "human" / "ana.jsonl")
    _write_labels(setup.out, "cy", setup.authors["ana"])
    with pytest.raises(ValueError, match="two authors"):
        cmd_report.run(setup.args())
    (setup.out / "human" / "cy.jsonl").unlink()
    path = setup.out / "human" / "ana.jsonl"
    path.write_text("".join(path.read_text().splitlines(keepends=True)[:-5]))
    with pytest.raises(ValueError, match=r"not labeled 5 of 60.*breaks blindness"):
        cmd_report.run(setup.args())
    setup.key_file.unlink()
    with pytest.raises(FileNotFoundError, match="human-eval select"):
        cmd_report.run(setup.args(allow_partial=True))


def test_cmd_report_partial_and_judges(tmp_path: Path) -> None:
    setup = Setup(tmp_path)
    path = setup.out / "human" / "bo.jsonl"
    path.write_text("".join(path.read_text().splitlines(keepends=True)[:45]))
    assert cmd_report.run(setup.args(allow_partial=True)) == 0
    partial = json.loads((setup.out / layout.AGREEMENT_FILE).read_text())
    assert partial["n_common"] == 45 and partial["n_labeled"] == {"ana": 60, "bo": 45}
    assert cmd_report.run(setup.args(allow_partial=True, judges="gemma,granite")) == 0
    only = json.loads((setup.out / layout.AGREEMENT_FILE).read_text())
    assert set(only["judges"]) == {"gemma", "granite"} and set(only["rules"]) == {"gemma+granite"}
    with pytest.raises(ValueError, match="granite"):
        cmd_report.run(setup.args(allow_partial=True, judges="gemma,llama"))


def test_missing_judge_labels_named(tmp_path: Path) -> None:
    setup = Setup(tmp_path, missing={"kimi": 7})
    failed = {p: 1 for p in PAIRS[:3]}
    kimi_file = setup.root / judgesrc.DEFAULT_SOURCES[3].files[0]
    with open(kimi_file, "a", encoding="utf-8") as f:
        write_judge_rows(kimi_file.parent / "x.jsonl", FINAL_MODELS["kimi"], failed, RUBRIC_HASH,
                         status="failed")  # fmt: skip
        f.write((kimi_file.parent / "x.jsonl").read_text())
    with pytest.raises(ValueError) as error:
        cmd_report.run(setup.args())
    text = str(error.value)
    assert "kimi" in text and "kimi-k3-1-pro" in text and "7 of 60" in text
    assert "judge_human_pairs.sh" in text
    assert not (setup.out / layout.AGREEMENT_FILE).exists()
    assert not (setup.out / layout.REPORT_FILE).exists()
    assert cmd_report.run(setup.args(judges="gemma,granite")) == 0


def test_judge_run_rows_complete_coverage(tmp_path: Path) -> None:
    setup = Setup(tmp_path, missing={"kimi": 7})
    extra = setup.run_dir / "kimi" / "judges" / "judge-a.jsonl"
    write_judge_rows(extra, FINAL_MODELS["kimi"], {p: setup.judges["kimi"][p] for p in PAIRS[:7]},
                     RUBRIC_HASH)  # fmt: skip
    assert cmd_report.run(setup.args()) == 0
    result = json.loads((setup.out / layout.AGREEMENT_FILE).read_text())
    assert result["judges"]["kimi"]["vs"]["ana"]["n"] == 60


def _sha(out: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (out / "human").glob("*.jsonl")}


def _pilot_setup(tmp_path: Path, *, upto: int = 20) -> Setup:
    setup = Setup(tmp_path)
    for author in setup.authors:
        path = eval_layout.human_path(setup.out, author)
        path.write_text("".join(path.read_text().splitlines(keepends=True)[:upto]))
    return setup


def test_pilot_report_is_blind_and_read_only(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    setup = _pilot_setup(tmp_path)
    for target in (setup.key_file.parent, setup.root):
        for path in sorted(target.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
    before = _sha(setup.out)
    assert cmd_report.run(setup.args(pilot=True)) == 0
    assert _sha(setup.out) == before
    assert not (setup.out / layout.AGREEMENT_FILE).exists()
    text = (setup.out / layout.PILOT_REPORT_FILE).read_text()
    out = capsys.readouterr().out
    assert "20" in out and "hours" in out and "kappa" in out
    for name in (*FINAL_MODELS, "kimi-k3-1-pro"):
        assert name not in text and name not in out
    assert "median" in text and "projected" in text and "kappa" in text and "agreement" in text
    # 60 pairs in total, so the projection is median * 60 / 3600
    assert "hours for 60 pairs" in text


def test_pilot_report_refusals(tmp_path: Path) -> None:
    setup = _pilot_setup(tmp_path, upto=19)
    with pytest.raises(ValueError, match="pilot"):
        cmd_report.run(setup.args(pilot=True))
    for over in ({"half": "first"}, {"allow_partial": True}):
        with pytest.raises(ValueError, match="--pilot"):
            cmd_report.run(setup.args(pilot=True, **over))
