"""Keyboard loop of the terminal labeler; the terminal itself is injected."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Protocol

from getwork.evaluation.humaneval import render

if TYPE_CHECKING:
    from getwork.evaluation.humaneval.session import Progress

ENTER = "\x1b[?1049h\x1b[?25l"
LEAVE = "\x1b[?25h\x1b[?1049l"
CLEAR = "\x1b[H\x1b[2J"
ENLARGE_MESSAGE = "Terminal too small: please enlarge it to at least 40 x 8 (q quits)."
LABEL_KEYS = ("0", "1", "2")
SCROLL_KEYS = ("j", "k", "up", "down", "space", "pgdn", "pgup", "g", "G", "home", "end", "r", "p")

SINGLE_KEYS = {
    b"0": "0", b"1": "1", b"2": "2", b"s": "s", b"u": "u", b"q": "q", b"r": "r",
    b"p": "p", b"j": "j", b"k": "k", b"g": "g", b"G": "G", b"?": "?",
    b" ": "space", b"\x03": "ctrl-c", b"\x1b": "esc",
}
ESCAPE_KEYS = {
    b"\x1b[A": "up", b"\x1b[B": "down", b"\x1b[5~": "pgup", b"\x1b[6~": "pgdn",
    b"\x1b[H": "home", b"\x1b[F": "end", b"\x1b[1~": "home", b"\x1b[4~": "end",
}


class SessionLike(Protocol):
    @property
    def current(self) -> str | None: ...
    @property
    def number(self) -> int: ...
    @property
    def current_label(self) -> int | None: ...
    def label(self, value: int) -> None: ...
    def skip(self) -> None: ...
    def undo(self) -> bool: ...
    def progress(self) -> Progress: ...


def parse_key(data: bytes) -> str:
    return ESCAPE_KEYS.get(data) or SINGLE_KEYS.get(data, "")


def read_key(fd: int) -> str:
    data = os.read(fd, 8)
    return parse_key(data) if data else "ctrl-c"


def _frame(session: SessionLike, texts: Mapping[str, tuple[str, str]], rubric_text: str,
           *, show_rubric: bool, message: str) -> render.Frame:
    progress = session.progress()
    resume_text, posting_text = texts[session.current or ""]
    return render.Frame(
        number=session.number, total=progress.total, resume_text=resume_text,
        posting_text=posting_text, label=session.current_label, labeled=progress.labeled,
        skipped=progress.skipped, median_seconds=progress.median_seconds,
        eta_seconds=progress.eta_seconds, show_rubric=show_rubric,
        rubric_text=rubric_text, message=message,
    )


def _scroll_target(key: str, *, scroll: int, page: int, top: int, bottom: int,
                   anchors: Mapping[str, int]) -> int:
    targets = {
        "j": scroll + 1, "down": scroll + 1, "k": scroll - 1, "up": scroll - 1,
        "space": scroll + page, "pgdn": scroll + page, "pgup": scroll - page,
        "g": top, "home": top, "G": bottom, "end": bottom,
        "r": anchors["resume"], "p": anchors["posting"],
    }
    return min(max(targets[key], top), bottom)


def _apply_session_key(session: SessionLike, key: str) -> str:
    if key in LABEL_KEYS:
        session.label(int(key))
        return f"saved {key}"
    if key == "s":
        session.skip()
        return "skipped"
    return "back one pair" if session.undo() else "nothing to undo"


def run(session: SessionLike, texts: Mapping[str, tuple[str, str]], rubric_text: str, *,
        read_key: Callable[[], str], write: Callable[[str], None],
        size: Callable[[], tuple[int, int]]) -> str:
    write(ENTER)
    try:
        return _loop(session, texts, rubric_text, read_key=read_key, write=write, size=size)
    finally:
        write(LEAVE)


def _loop(session: SessionLike, texts: Mapping[str, tuple[str, str]], rubric_text: str, *,
          read_key: Callable[[], str], write: Callable[[str], None],
          size: Callable[[], tuple[int, int]]) -> str:
    scroll, show_rubric, message = 0, False, ""
    shown_pair: str | None = None
    while session.current is not None:
        if session.current != shown_pair:
            shown_pair, scroll, show_rubric = session.current, 0, False
        width, height = size()
        too_small = width < render.MIN_WIDTH or height < render.MIN_HEIGHT
        frame = _frame(session, texts, rubric_text, show_rubric=show_rubric, message=message)
        if too_small:
            write(CLEAR + ENLARGE_MESSAGE)
        else:
            write(CLEAR + "\n".join(render.render(frame, width, height, scroll)))
        try:
            key = read_key()
        except KeyboardInterrupt:
            return "quit"
        if key in ("q", "ctrl-c"):
            return "quit"
        if too_small:
            continue
        if key == "?":
            show_rubric = not show_rubric
            scroll = 0
        elif key in LABEL_KEYS or key in ("s", "u"):
            if not show_rubric:
                message = _apply_session_key(session, key)
        elif key in SCROLL_KEYS:
            body, anchors = render.build_body(frame, width)
            page = height - render.CHROME_LINES
            scroll = _scroll_target(
                key, scroll=scroll, page=page, top=0,
                bottom=max(0, len(body) - page), anchors=anchors,
            )
    return "done"
