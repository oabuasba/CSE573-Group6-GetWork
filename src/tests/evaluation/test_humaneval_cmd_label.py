from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest
from humaneval_helpers import Inputs, make_inputs

from getwork.evaluation import human, judges
from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import cmd_label, layout, store

pytestmark = pytest.mark.usefixtures("offline")

N_PAIRS = 8
PILOT = 3
SENTINEL = "SENTINEL_ANSWER"
ANSWER_FILES = ("human_key", "judgesrc", "labels_judge", "pool_rankings", "topk", "final_label",
                "judge_run", "humanmetrics")  # fmt: skip
LABELER_SOURCES = ("cmd_label", "tui", "render", "session", "store")


class Terminal:
    def __init__(self, keys: list[str]) -> None:
        self.keys, self.frames = list(keys), []

    def read_key(self) -> str:
        return self.keys.pop(0) if self.keys else "q"

    def write(self, text: str) -> None:
        self.frames.append(text)

    @property
    def screen(self) -> str:
        return "".join(self.frames)


def _folder(tmp_path: Path, *, cut_first: bool = False) -> tuple[Path, Inputs]:
    data = make_inputs(tmp_path, n_resumes=20, n_postings=20)
    chosen = sorted(data.pairs)[:N_PAIRS]
    if cut_first:
        assert data.cut_pair is not None
        chosen = [p for p in data.pairs if p[0] == data.cut_pair] + [p for p in chosen if p[0] != data.cut_pair]
        chosen = chosen[:N_PAIRS]
    out = tmp_path / "human_eval"
    out.mkdir()
    rows = [{"pair_id": p, "resume_id": r, "posting_id": j} for p, r, j in chosen]
    (out / layout.BLIND_FILE).write_text("".join(json.dumps(r) + "\n" for r in rows))
    rubric = judges.load_rubric()
    (out / layout.RUBRIC_FILE).write_text(rubric.text)
    manifest = {"schema": 1, "n": N_PAIRS, "seed": 0, "order": "query-blocks", "rubric_version": rubric.version,
                "rubric_hash": rubric.hash, "max_chars": 20000, "pilot": {"queries": 1, "pairs": PILOT}}  # fmt: skip
    (out / layout.SET_FILE).write_text(json.dumps(manifest))
    return out, data


def _args(out: Path, data: Inputs, *extra: str, author: str = "ann") -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    cmd_label.add_parser(parser.add_subparsers(dest="command"))
    return parser.parse_args(["label", "--author", author, "--out-dir", str(out),
                              "--processed-dir", str(data.processed_dir), *extra])  # fmt: skip


def _run(out: Path, data: Inputs, keys: list[str], *extra: str, author: str = "ann") -> tuple[Terminal, str]:
    terminal = Terminal(keys)
    code = cmd_label.run(_args(out, data, *extra, author=author), read_key=terminal.read_key,
                         write=terminal.write, size=lambda: (100, 30), isatty=lambda: True)  # fmt: skip
    assert code == 0
    return terminal, ""


def _file(out: Path, author: str = "ann") -> Path:
    return eval_layout.human_path(out, author)


def test_status_without_tty(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    out, data = _folder(tmp_path)
    _run(out, data, ["0", "1", "2", "q"])
    capsys.readouterr()
    before = _file(out).read_bytes()
    holder = store.LabelStore(out, "ann", [r["pair_id"] for r in layout.read_blind(out)])
    try:
        assert cmd_label.run(_args(out, data, "--status"), isatty=lambda: False) == 0
        line = capsys.readouterr().out.strip()
        assert line.startswith(f"author ann: labeled 3 of {N_PAIRS}, skipped 0, median ")
        assert "per pair, ETA" in line
        assert cmd_label.run(_args(out, data, "--status", "--pilot")) == 0
        assert f"labeled 3 of {PILOT}" in capsys.readouterr().out
        assert cmd_label.run(_args(out, data, "--status", "--limit", "5")) == 0
        assert "labeled 3 of 5" in capsys.readouterr().out
    finally:
        holder.close()
    assert _file(out).read_bytes() == before


def test_requires_tty(tmp_path: Path) -> None:
    out, data = _folder(tmp_path)
    with pytest.raises(ValueError, match="--status"):
        cmd_label.run(_args(out, data), isatty=lambda: False)
    assert not (out / "human").exists()
    with pytest.raises(SystemExit) as exit_info:
        _args(out, data, "--pilot", "--limit", "2")
    assert exit_info.value.code == 2


def test_scripted_session_writes_labels(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    out, data = _folder(tmp_path)
    terminal, _ = _run(out, data, ["0", "1", "2", "1", "0", "2", "1", "0"])
    assert "Pair 1/8" in terminal.screen
    labels = human.read_human_labels(out, "ann")
    order = [r["pair_id"] for r in layout.read_blind(out)]
    assert [labels[p] for p in order] == [0, 1, 2, 1, 0, 2, 1, 0]
    assert f"labeled {N_PAIRS} of {N_PAIRS} for author ann in {_file(out)}" in capsys.readouterr().out


def test_pilot_then_continue_keeps_rows(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    out, data = _folder(tmp_path)
    _run(out, data, ["1"] * (PILOT + 3), "--pilot")
    printed = capsys.readouterr().out
    assert "pilot slice complete (3 pairs); run the same command without --pilot to continue." in printed
    pilot_bytes = _file(out).read_bytes()
    assert len(pilot_bytes.splitlines()) == PILOT

    terminal, _ = _run(out, data, ["2"] * N_PAIRS)
    assert f"Pair {PILOT + 1}/{N_PAIRS}" in terminal.frames[1]
    assert _file(out).read_bytes().startswith(pilot_bytes)
    assert len(human.read_human_labels(out, "ann")) == N_PAIRS
    assert "pilot slice complete" not in capsys.readouterr().out


def test_long_text_is_cut_like_the_judges(tmp_path: Path) -> None:
    out, data = _folder(tmp_path, cut_first=True)
    terminal, _ = _run(out, data, ["G", "q"])
    assert judges.CUT_MARKER in terminal.screen
    assert "x" * 20001 not in terminal.screen


def test_input_checks(tmp_path: Path) -> None:
    out, data = _folder(tmp_path)
    for bad in ("Omar", "o" * 21, "judge"):
        with pytest.raises(ValueError):
            cmd_label.run(_args(out, data, author=bad), isatty=lambda: True)
    (out / layout.RUBRIC_FILE).write_text("another rubric")
    with pytest.raises(ValueError, match="does not match"):
        cmd_label.run(_args(out, data), isatty=lambda: True)
    (out / layout.RUBRIC_FILE).write_text(judges.load_rubric().text)

    row = json.loads((out / layout.BLIND_FILE).read_text().splitlines()[0])
    lines = (out / layout.BLIND_FILE).read_text().splitlines()
    lines[0] = json.dumps({**row, "resume_id": "r-missing"})
    (out / layout.BLIND_FILE).write_text("\n".join(lines) + "\n")
    with pytest.raises(KeyError, match="r-missing"):
        cmd_label.run(_args(out, data), isatty=lambda: True)
    assert not (out / "human").exists()

    (out / layout.BLIND_FILE).unlink()
    with pytest.raises(FileNotFoundError, match="human-eval select"):
        cmd_label.run(_args(out, data), isatty=lambda: True)


def test_blindness_sentinel(tmp_path: Path) -> None:
    out, data = _folder(tmp_path)
    for name in ("human_key.json", "judges/judge-a.jsonl", "labels_judge.parquet",
                 "pool_rankings_test.parquet", "judge_run/x/pairs_test.parquet"):  # fmt: skip
        for folder in (out, out.parent):
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(SENTINEL.encode())
    terminal, _ = _run(out, data, ["?", "?", "j", "k", "1", "s", "u", "2"] + ["1"] * 20)
    assert terminal.frames and SENTINEL not in terminal.screen


def test_labeler_sources_do_not_name_answer_files() -> None:
    folder = Path(cmd_label.__file__).parent
    for name in LABELER_SOURCES:
        text = (folder / f"{name}.py").read_text()
        for word in ANSWER_FILES:
            assert word not in text, (name, word)
