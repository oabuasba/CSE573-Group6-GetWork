"""Pure screen rendering for the terminal labeler (no terminal, no files)."""

from __future__ import annotations

import textwrap
import unicodedata
from dataclasses import dataclass

from getwork.evaluation.judges import CUT_MARKER

MIN_WIDTH = 40
MIN_HEIGHT = 8
CHROME_LINES = 4  # header, rule, message, legend

HUMAN_NOTE = (
    "You act as the judge: read the two texts and give one number, 0, 1 or 2, "
    "using the rubric below. Where the rubric tells the judge to set "
    "seniority_mismatch, your label is at most 1 (you apply the cap yourself). "
    "Ignore the JSON reply format the rubric describes. "
    "Use only the two texts shown, nothing else."
)
KEY_LEGEND = "0/1/2 label  s skip  u undo  ? rubric  r resume  p posting  j/k scroll  q quit"


@dataclass(frozen=True)
class Frame:
    number: int
    total: int
    resume_text: str
    posting_text: str
    label: int | None
    labeled: int
    skipped: int
    median_seconds: float | None
    eta_seconds: float | None
    show_rubric: bool
    rubric_text: str
    message: str


def cut_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n" + CUT_MARKER


def sanitize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return "".join(
        ch for ch in text if ch == "\n" or unicodedata.category(ch) not in ("Cc", "Cf")
    )


def wrap_lines(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for line in sanitize(text).split("\n"):
        wrapped = textwrap.wrap(
            line,
            width=width,
            break_long_words=True,
            break_on_hyphens=False,
            replace_whitespace=False,
            drop_whitespace=False,
        )
        lines.extend(wrapped or [""])
    return lines


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    if seconds < 120:
        return f"{round(seconds)} s"
    minutes = round(seconds / 60)
    if seconds < 7200:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60} min"


def build_body(frame: Frame, width: int) -> tuple[list[str], dict[str, int]]:
    if frame.show_rubric:
        body = [*wrap_lines(HUMAN_NOTE, width), "", "=== RUBRIC (? closes) ===",
                *wrap_lines(frame.rubric_text, width)]
        return body, {"resume": 0, "posting": 0}
    body = [f"=== RESUME ({len(frame.resume_text)} characters) ===",
            *wrap_lines(frame.resume_text, width), ""]
    anchor = len(body)
    body.append(f"=== POSTING ({len(frame.posting_text)} characters) ===")
    body.extend(wrap_lines(frame.posting_text, width))
    return body, {"resume": 0, "posting": anchor}


def render(frame: Frame, width: int, height: int, scroll: int) -> list[str]:
    if width < MIN_WIDTH or height < MIN_HEIGHT:
        raise ValueError(f"terminal too small: {width}x{height}, need {MIN_WIDTH}x{MIN_HEIGHT}")
    body, _ = build_body(frame, width)
    window = height - CHROME_LINES
    start = min(max(scroll, 0), max(0, len(body) - window))
    visible = body[start:start + window]
    visible += [""] * (window - len(visible))
    header = (
        f"Pair {frame.number}/{frame.total}  labeled {frame.labeled}  "
        f"skipped {frame.skipped}  median {format_duration(frame.median_seconds)}  "
        f"ETA {format_duration(frame.eta_seconds)}"
    )
    prefix = f"your label: {frame.label}   " if frame.label is not None else ""
    lines = [header, "-" * width, *visible, prefix + frame.message, KEY_LEGEND]
    return [sanitize(line).replace("\n", " ")[:width] for line in lines]
