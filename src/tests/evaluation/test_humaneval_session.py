from __future__ import annotations

from pathlib import Path

import pytest

from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import session, store

pytestmark = pytest.mark.usefixtures("offline")

ORDER = [f"p-{i}" for i in range(1, 7)]


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _open(out: Path, order: list[str] = ORDER, clock: FakeClock | None = None):
    label_store = store.LabelStore(out, "ann", ORDER)
    return label_store, session.Session(order, label_store, clock or FakeClock())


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


def test_progress_and_eta(tmp_path: Path) -> None:
    clock = FakeClock()
    st, s = _open(tmp_path, clock=clock)
    assert (s.progress().median_seconds, s.progress().eta_seconds) == (None, None)
    for seconds in (10, 30, 20):
        clock.now += seconds
        s.label(1)
    progress = s.progress()
    assert (progress.labeled, progress.total, progress.skipped) == (3, 6, 0)
    assert progress.median_seconds == 20 and progress.eta_seconds == 60
    st.close()


def test_seconds_cap(tmp_path: Path) -> None:
    clock = FakeClock()
    st, s = _open(tmp_path, clock=clock)
    clock.now += 2000
    s.label(1)
    clock.now -= 100
    s.label(1)
    clock.now += 12.4
    s.label(1)
    assert st.seconds == {"p-1": 900, "p-2": 0, "p-3": 12}
    st.close()
