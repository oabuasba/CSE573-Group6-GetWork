from __future__ import annotations

from dataclasses import dataclass

import pytest

from getwork.evaluation.humaneval import render, tui

LONG = "\n".join(f"line {i}" for i in range(120))
TEXTS = {"pair-A": (LONG, LONG), "pair-B": (LONG, LONG)}
RUBRIC = "RUBRIC BODY"
SIZE = (80, 24)


@dataclass
class FakeProgress:
    labeled: int = 0
    total: int = 2
    skipped: int = 0
    median_seconds: float | None = None
    eta_seconds: float | None = None


class FakeSession:
    def __init__(self, order: list[str]) -> None:
        self.order, self.index, self.calls = order, 0, []

    @property
    def current(self) -> str | None:
        return self.order[self.index] if self.index < len(self.order) else None

    @property
    def number(self) -> int:
        return self.index + 1 if self.current else 0

    @property
    def current_label(self) -> int | None:
        return None

    def label(self, value: int) -> None:
        self.calls.append(("label", value))
        self.index += 1

    def skip(self) -> None:
        self.calls.append(("skip",))

    def undo(self) -> bool:
        self.calls.append(("undo",))
        return False

    def progress(self) -> FakeProgress:
        return FakeProgress()


def drive(session: FakeSession, keys: list[object], size: tuple[int, int] = SIZE):
    queue = list(keys)
    written: list[str] = []

    def read_key() -> str:
        item = queue.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item  # type: ignore[return-value]

    result = tui.run(session, TEXTS, RUBRIC, read_key=read_key, write=written.append,
                     size=lambda: size)
    return result, written


def frames(written: list[str]) -> list[str]:
    return [w for w in written if w.startswith(tui.CLEAR)]


def test_parse_key() -> None:
    expected = {b"0": "0", b"1": "1", b"2": "2", b"s": "s", b"u": "u", b"q": "q",
                b"r": "r", b"p": "p", b"j": "j", b"k": "k", b"g": "g", b"G": "G",
                b"?": "?", b" ": "space", b"\x1b[A": "up", b"\x1b[B": "down",
                b"\x1b[5~": "pgup", b"\x1b[6~": "pgdn", b"\x1b[H": "home",
                b"\x1b[F": "end", b"\x1b[1~": "home", b"\x1b[4~": "end",
                b"\x03": "ctrl-c", b"\x1b": "esc", b"x": "", b"\x1b[Z": ""}
    for data, name in expected.items():
        assert tui.parse_key(data) == name


def body_of(frame: str) -> list[str]:
    return frame.split("\n")[2:-2]


def test_run_labels_and_navigation() -> None:
    session = FakeSession(["pair-A", "pair-B", "pair-A"])
    keys = ["z", "s", "u", "j", "G", "g", "r", "p", "1", "0", "2"]
    result, written = drive(session, keys)
    assert result == "done"
    assert session.calls == [("skip",), ("undo",), ("label", 1), ("label", 0), ("label", 2)]
    shown = frames(written)  # shown[i] is the frame on screen before key i
    assert body_of(shown[4]) != body_of(shown[3])  # j scrolled
    assert body_of(shown[5]) != body_of(shown[4])  # G moved to the end
    assert body_of(shown[6]) == body_of(shown[0])  # g is back at the top
    assert body_of(shown[7]) == body_of(shown[0])  # r jumps to the resume
    assert "=== POSTING" in shown[8]  # p jumps to the posting
    assert "nothing to undo" in shown[3] and "skipped" in shown[2]
    assert "saved 1" in shown[9]


def test_label_keys_ignored_in_rubric() -> None:
    session = FakeSession(["pair-A", "pair-B"])
    result, written = drive(session, ["?", "0", "1", "2", "s", "u", "?", "1", "q"])
    assert session.calls == [("label", 1)]
    assert result == "quit"
    assert RUBRIC in frames(written)[1]
    assert RUBRIC not in frames(written)[-1]


def test_run_results() -> None:
    assert drive(FakeSession(["pair-A"]), ["q"])[0] == "quit"
    assert drive(FakeSession(["pair-A"]), ["ctrl-c"])[0] == "quit"
    assert drive(FakeSession(["pair-A"]), [KeyboardInterrupt()])[0] == "quit"
    assert drive(FakeSession(["pair-A"]), ["2"])[0] == "done"
    session = FakeSession(["pair-A", "pair-B"])
    _, written = drive(session, ["j", "j", "1", "q"])
    assert body_of(frames(written)[3]) == body_of(frames(written)[0])  # scroll reset


def test_restores_terminal_on_error() -> None:
    session = FakeSession(["pair-A"])
    written: list[str] = []

    def boom() -> str:
        raise RuntimeError("fail")

    with pytest.raises(RuntimeError):
        tui.run(session, TEXTS, RUBRIC, read_key=boom, write=written.append, size=lambda: SIZE)
    assert written[0] == tui.ENTER and written[-1] == tui.LEAVE
    _, ok = drive(FakeSession(["pair-A"]), ["q"])
    assert ok[0] == tui.ENTER and ok[-1] == tui.LEAVE


def test_small_terminal() -> None:
    session = FakeSession(["pair-A"])
    result, written = drive(session, ["1", "j", "q"], size=(30, 5))
    assert result == "quit" and session.calls == []
    assert all("enlarge" in w for w in frames(written))
    assert not any("line 0" in w for w in written)


def test_frames_show_no_ids() -> None:
    session = FakeSession(["pair-A", "pair-B"])
    _, written = drive(session, ["j", "?", "?", "1", "q"])
    assert frames(written)
    assert not any("pair-" in w or "p-" in w for w in frames(written))
