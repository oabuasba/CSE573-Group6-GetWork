from __future__ import annotations

import json
from pathlib import Path

import pytest

from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import session, store

pytestmark = pytest.mark.usefixtures("offline")

ORDER = [f"p-{i}" for i in range(1, 7)]


def _open(out: Path, order: list[str] = ORDER):
    label_store = store.LabelStore(out, "ann", ORDER)
    return label_store, session.Session(order, label_store)


def _rows(out: Path) -> list[str]:
    return eval_layout.human_path(out, "ann").read_text().splitlines()


def test_label_advances_and_restart(tmp_path: Path) -> None:
    st, s = _open(tmp_path)
    assert (s.current, s.number, s.current_label) == ("p-1", 1, None)
    s.label(1)
    s.label(2)
    assert s.current == "p-3" and s.number == 3
    with pytest.raises(ValueError):
        s.label(3)
    assert len(_rows(tmp_path)) == 2
    st.close()
    st, s = _open(tmp_path)
    assert s.current == "p-3"
    st.close()


def test_done_state(tmp_path: Path) -> None:
    st, s = _open(tmp_path)
    for _ in ORDER:
        s.label(0)
    assert s.current is None and s.number == 0
    with pytest.raises(ValueError):
        s.label(0)
    assert s.progress().labeled == 6
    st.close()


def test_front_slice_then_continue(tmp_path: Path) -> None:
    st, s = _open(tmp_path, ORDER[:3])
    assert s.progress().total == 3
    for value in (0, 1, 2):
        s.label(value)
    assert s.current is None
    st.close()
    first = _rows(tmp_path)
    st, s = _open(tmp_path)
    assert s.current == "p-4" and s.progress().total == 6
    s.label(1)
    assert _rows(tmp_path)[:3] == first
    st.close()


def test_skip_defers_and_revisit(tmp_path: Path) -> None:
    st, s = _open(tmp_path, ORDER[:4])
    s.skip()
    assert s.current == "p-2"
    s.label(1)
    s.skip()
    assert s.current == "p-4"
    s.label(1)
    assert s.current == "p-1" and s.number == 1
    s.skip()
    assert s.current == "p-3"
    assert s.progress().skipped == 2
    st.close()
    st, s = _open(tmp_path, ORDER[:4])
    assert s.current == "p-3" and st.skipped == ["p-3", "p-1"]
    s.label(2)
    assert s.current == "p-1" and s.progress().skipped == 1
    st.close()
    st = store.LabelStore(tmp_path, "ann", ORDER)
    st.set_skipped(["p-6", "p-1"])
    s = session.Session(ORDER[:4], st)
    assert s.current == "p-1"
    s.label(0)
    assert s.current is None and st.skipped == ["p-6"]
    st.close()


def test_undo_walks_back_and_forward(tmp_path: Path) -> None:
    st, s = _open(tmp_path)
    assert s.undo() is False
    s.label(0)
    s.label(1)
    s.label(2)
    assert s.current == "p-4"
    assert s.undo() and s.current == "p-3" and s.current_label == 2
    assert s.undo() and s.current == "p-2" and s.current_label == 1
    s.label(2)
    assert s.current == "p-3" and s.current_label == 2
    s.label(0)
    assert s.current == "p-4"
    assert len(_rows(tmp_path)) == 5
    assert st.labels["p-2"] == 2 and st.labels["p-3"] == 0
    assert s.undo() and s.undo() and s.undo() and not s.undo()
    st.close()


def test_progress_counts(tmp_path: Path) -> None:
    st, s = _open(tmp_path)
    assert s.progress() == session.Progress(labeled=0, total=6, skipped=0)
    for _ in range(3):
        s.label(1)
    s.skip()
    assert s.progress() == session.Progress(labeled=3, total=6, skipped=1)
    assert all(set(json.loads(row)) == {"pair_id", "author", "label"} for row in _rows(tmp_path))
    st.close()
