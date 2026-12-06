"""End to end: select, scripted labeling by two authors, the pilot report, the final report."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

import pytest
from humaneval_helpers import RUBRIC_HASH, Inputs, make_inputs, write_judge_rows

from getwork.evaluation import agreement
from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import cli, cmd_label, judgesrc, layout

pytestmark = pytest.mark.usefixtures("offline")

REPO = Path(__file__).resolve().parents[3]
PACKAGE = REPO / "src/getwork/evaluation/humaneval"
N = 80
SHIFT_EVERY = 5
EXTRA_AFTER_PILOT = 10
PAIRS_PER_SHIFT_GROUP = 5
NEW_JUDGES = ("llama", "kimi", "mimo")
FORBIDDEN_IMPORT = re.compile(
    r"^\s*(?:from|import)\s+(?:getwork\.llm|openai|dotenv|requests|urllib|httpx|socket)\b", re.M
)
USER_RUN_HINT = "ENV_FILE=.env"  # the printed prefix the user types; select never reads a secrets file
RUNBOOK_HEADINGS = ("Quick start", "Pilot first", "Judge calls", "Stopping early",
                    "Blindness rules", "Reading the report")  # fmt: skip


@dataclass(frozen=True)
class Flow:
    data: Inputs
    out: Path
    key_file: Path

    def key(self) -> dict:
        return json.loads(self.key_file.read_text())

    def order(self) -> list[str]:
        return [json.loads(line)["pair_id"] for line in layout.blind_path(self.out).read_text().splitlines()]


class Terminal:
    def __init__(self, keys: list[str]) -> None:
        self.keys = list(keys)

    def read_key(self) -> str:
        return self.keys.pop(0) if self.keys else "q"


def _select(tmp_path: Path) -> Flow:
    data = make_inputs(tmp_path, n_resumes=20, n_postings=20)
    flow = Flow(data=data, out=tmp_path / "human_eval", key_file=tmp_path / "key" / "human_key.json")
    argv = ["select", "--n", str(N), "--out-dir", str(flow.out), "--key-file", str(flow.key_file),
            "--root", str(data.root), "--processed-dir", str(data.processed_dir),
            "--final-dir", str(data.final_dir)]  # fmt: skip
    assert cli.main(argv) == 0
    return flow


def _complete_judges(flow: Flow) -> None:
    final = {e["pair_id"]: e["final_label"] for e in flow.key()["pairs"]}
    run_dir = flow.key_file.parent / layout.JUDGE_RUN_DIR
    models = {s.name: s.model for s in judgesrc.DEFAULT_SOURCES}
    for offset, name in enumerate(NEW_JUDGES):
        labels = {p: (v + offset) % 3 if i % 4 == 0 else v for i, (p, v) in enumerate(final.items())}
        write_judge_rows(run_dir / name / "judges" / "judge-a.jsonl", models[name], labels, RUBRIC_HASH)


def _author_labels(flow: Flow) -> dict[str, dict[str, int]]:
    final = {e["pair_id"]: e["final_label"] for e in flow.key()["pairs"]}
    shifted = {p: (v + 1) % 3 if i % SHIFT_EVERY == 0 else v for i, (p, v) in enumerate(final.items())}
    return {"aa": final, "bb": shifted}


def _label(flow: Flow, author: str, labels: dict[str, int], *flags: str) -> None:
    out_dir = flow.out
    done = set(_read_done(out_dir, author))
    keys = [str(labels[p]) for p in flow.order() if p not in done]
    terminal = Terminal(keys)
    args = cmd_label.argparse.Namespace(author=author, out_dir=out_dir, processed_dir=flow.data.processed_dir,
                                        status=False, pilot="--pilot" in flags,
                                        limit=next((int(f) for f in flags if f.isdigit()), None))  # fmt: skip
    code = cmd_label.run(args, read_key=terminal.read_key, write=lambda _: None,
                         size=lambda: (100, 30), isatty=lambda: True)  # fmt: skip
    assert code == 0


def _read_done(out_dir: Path, author: str) -> list[str]:
    path = eval_layout.human_path(out_dir, author)
    if not path.exists():
        return []
    return [json.loads(line)["pair_id"] for line in path.read_text().splitlines() if line]


def _report(flow: Flow, *flags: str) -> int:
    return cli.main(["report", "--out-dir", str(flow.out), "--key-file", str(flow.key_file),
                     "--root", str(flow.data.root), "--draws", "50", *flags])  # fmt: skip


def _result(flow: Flow) -> dict:
    return json.loads((flow.out / layout.AGREEMENT_FILE).read_text())


def test_parser_defaults() -> None:
    parser = cli.build_parser()
    assert parser.prog == "human-eval"
    select = parser.parse_args(["select"])
    assert (select.n, select.pilot_queries, select.max_chars) == (400, 2, 20000)
    assert select.key_file == Path("eval/human_eval_key/human_key.json")
    assert select.out_dir == Path("eval/human_eval")
    report = parser.parse_args(["report"])
    assert (report.draws, report.judges) == (2000, "gemma,llama,granite,kimi,mimo")
    for command in ("select", "label", "report"):
        assert command in parser.format_help()
    assert cli.main(["label"]) == 2
    assert cli.main(["select", "--no-such-option"]) == 2


def test_main_error_exit_code(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    code = cli.main(["select", "--final-dir", str(tmp_path / "missing"), "--out-dir", str(tmp_path / "o"),
                     "--key-file", str(tmp_path / "k" / "key.json")])  # fmt: skip
    assert code == 2
    assert capsys.readouterr().err.startswith("error: ")
    code = cli.main(["select", "--n", "0", "--out-dir", str(tmp_path / "o"), "--final-dir", str(tmp_path)])
    assert code == 2


def test_script_entry_declared() -> None:
    scripts = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]["scripts"]
    assert scripts["human-eval"] == "getwork.evaluation.humaneval.cli:main"


def test_full_flow_with_pilot(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    flow = _select(tmp_path)
    _complete_judges(flow)
    authors = _author_labels(flow)
    pilot = json.loads((flow.out / layout.SET_FILE).read_text())["pilot"]["pairs"]
    for author, labels in authors.items():
        _label(flow, author, labels, "--pilot")
    pilot_bytes = {a: eval_layout.human_path(flow.out, a).read_bytes() for a in authors}
    assert all(len(b.splitlines()) == pilot for b in pilot_bytes.values())
    assert _report(flow, "--pilot") == 0
    assert (flow.out / layout.PILOT_REPORT_FILE).exists()
    for author, labels in authors.items():
        _label(flow, author, labels)
        assert eval_layout.human_path(flow.out, author).read_bytes().startswith(pilot_bytes[author])
    capsys.readouterr()
    assert _report(flow) == 0
    result = _result(flow)
    assert result["n_common"] == N
    assert round(100 * result["author_vs_author"]["pct_agree"], 1) == 80.0
    assert result["metrics"] is not None
    assert sum(result["n_complete_queries"].values()) == result["n_queries"]
    rule = result["fallback"][judgesrc.FINAL_RULE]
    assert result["decision"] == agreement.fallback_decision(rule["author_kappa"], rule["human_judge_kappa"])


def test_stop_early_partial(tmp_path: Path) -> None:
    flow = _select(tmp_path)
    _complete_judges(flow)
    pilot = json.loads((flow.out / layout.SET_FILE).read_text())["pilot"]["pairs"]
    for author, labels in _author_labels(flow).items():
        _label(flow, author, labels, str(pilot + EXTRA_AFTER_PILOT))
    assert _report(flow) == 2
    assert _report(flow, "--allow-partial") == 0
    result = _result(flow)
    assert result["n_common"] == pilot + EXTRA_AFTER_PILOT
    assert 0 < sum(result["n_complete_queries"].values()) < result["n_queries"]
    notes = (flow.out / layout.REPORT_FILE).read_text().split("## Notes")[1]
    assert "partly labeled" in notes and "incomplete queries" in notes


def test_package_has_no_network_or_secret_access() -> None:
    files = sorted(PACKAGE.glob("*.py"))
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert not FORBIDDEN_IMPORT.search(text), path.name
        code = text.replace(USER_RUN_HINT, "")
        assert ".env" not in code and "VOYAGER" not in code, path.name


def test_readme_runbook() -> None:
    text = (PACKAGE / "README.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## (.*)$", text, flags=re.M)
    assert all(h in headings for h in RUNBOOK_HEADINGS)
    for needle in ("human-eval select", "label --author", "label --author NAME --pilot", "report --pilot",
                   "USER_RUN_JUDGE=1 ENV_FILE=.env", "judge_human_pairs.sh", "--final-dir",
                   "400", "nothing is relabeled", "no agent runs", "Linux, macOS or WSL",
                   "gemma and granite"):  # fmt: skip
        assert needle in text, needle
    assert re.search(r"about\s+100\s+new\s+pairs\s+per\s+model.*llama,\s+kimi\s+and\s+mimo", text, flags=re.S | re.I)
    assert "humaneval/README.md" in (REPO / "src/getwork/evaluation/README.md").read_text(encoding="utf-8")
