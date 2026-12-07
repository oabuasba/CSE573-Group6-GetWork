"""Pure screen rendering for the terminal labeler (no terminal, no files)."""

from __future__ import annotations

import re
import textwrap
import unicodedata
from dataclasses import dataclass

from getwork.evaluation.judges import CUT_MARKER

MIN_WIDTH = 40
MIN_HEIGHT = 8
CHROME_LINES = 4  # header, rule, message, legend
TEXT_MARGIN = 2  # a full-width line makes some terminals wrap once more
BULLET_INDENT = "  "
BULLET_GLYPHS = "•●▪◦·■►➢❖✓\uf0b7"
# Title-case words that start a section in the flattened Indeed resumes and the postings.
FREE_HEADINGS = (
    "Professional Summary", "Summary", "Work Experience", "Professional Experience",
    "Experience", "Education", "Technical Skills", "Skills", "Certifications/Licenses",
    "Certifications", "Projects", "Links", "Additional Information", "Awards", "Publications",
    "Responsibilities", "Requirements", "Preferred Qualifications", "Minimum Qualifications",
    "Qualifications", "Benefits", "Job Description", "About Us", "About the Role",
    "About the Company", "About You",
)
# Common words that count as a heading only when a colon follows them.
COLON_HEADINGS = (
    "Environment", "Description", "Duties", "Required Skills", "Preferred Skills",
    "Key Responsibilities", "Roles and Responsibilities",
)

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


def _alternation(names: tuple[str, ...]) -> str:
    return "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))


# A heading starts the text, follows whitespace or a sentence end, and is followed by a
# colon, or (free headings only) by a capitalized word, a link or the end of the text.
# Each leading whitespace run is matched only from its start ((?<!\s)), which keeps long
# runs of spaces linear instead of quadratic.
HEADING_PATTERN = re.compile(
    r"(?<!\s)\s*(?<![^\s.!?;:)])"
    rf"(?:(?P<free>{_alternation(FREE_HEADINGS)})(?:(?P<free_colon>:)\s*|\s+(?=[A-Z]|http)|\s*$)"
    rf"|(?P<colon_only>{_alternation(COLON_HEADINGS)}):\s*)"
)
BULLET_PATTERN = re.compile(rf"(?<!\s)\s*(?P<glyph>[{BULLET_GLYPHS}])\s*")
# "-" is a bullet only after a sentence end or at a line start (that newline is replaced,
# not doubled); "*" after any whitespace.
DASH_BULLET_PATTERN = re.compile(
    r"(?:(?<=[.!?:;])\s*|(?:\A|\n)[ \t]*)(?P<glyph>-)[ \t]+(?=\S)"
    r"|(?<!\s)(?:\s+|\A)(?P<star>\*)[ \t]+(?=\S)"
)
# Postings lost their list breaks: "application.Collaborate with" was two items.
GLUED_SENTENCE_PATTERN = re.compile(r"(?<=[a-z)]\.)(?=[A-Z][a-z])")
# Names like Asp.Net and Node.Js, and URLs or emails, are not glued sentences.
TECH_SUFFIX_PATTERN = re.compile(r"(?:Net|Js)\b")
ADDRESS_MARKERS = ("/", "@", "www")
TOKEN_WINDOW = 200
EXTRA_BLANK_LINES = re.compile(r"\n[ \t]*\n(?:[ \t]*\n)+")
CUT_SUFFIX = "\n" + CUT_MARKER


def _heading_break(match: re.Match[str]) -> str:
    if match["colon_only"]:
        return f"\n\n{match['colon_only']}:\n"
    return f"\n\n{match['free']}{match['free_colon'] or ''}\n"


def _token_around(text: str, position: int) -> str:
    left = text[max(0, position - TOKEN_WINDOW):position].rsplit(maxsplit=1)
    right = text[position:position + TOKEN_WINDOW].split(maxsplit=1)
    return (left[-1] if left else "") + (right[0] if right else "")


def _glued_break(match: re.Match[str]) -> str:
    text, position = match.string, match.start()
    if TECH_SUFFIX_PATTERN.match(text, position):
        return ""
    token = _token_around(text, position)
    return "" if any(marker in token for marker in ADDRESS_MARKERS) else "\n"


def _reflow_body(text: str) -> str:
    text = GLUED_SENTENCE_PATTERN.sub(_glued_break, text)
    text = HEADING_PATTERN.sub(_heading_break, text)
    text = BULLET_PATTERN.sub(lambda m: f"\n{BULLET_INDENT}{m['glyph']} ", text)
    text = DASH_BULLET_PATTERN.sub(
        lambda m: f"\n{BULLET_INDENT}{m['glyph'] or m['star']} ", text
    )
    return EXTRA_BLANK_LINES.sub("\n\n", text).strip()


def reflow(text: str) -> str:
    """Rebuild line breaks in a flattened text; only whitespace changes, never content.

    The cut marker of cut_text stays on its own last line."""
    if text.endswith(CUT_SUFFIX):
        return _reflow_body(text[: -len(CUT_SUFFIX)]) + CUT_SUFFIX
    return _reflow_body(text)


def _indents(line: str, width: int) -> tuple[str, str]:
    """Indent of the first and the following wrapped lines; at most half the width."""
    body = line.lstrip(" ")
    indent = line[: len(line) - len(body)][: width // 2]
    is_bullet = body.startswith((*BULLET_GLYPHS, "- ", "* "))
    continuation = indent + "  " if is_bullet else indent
    return indent, continuation[: width // 2]


def wrap_lines(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for line in sanitize(text).split("\n"):
        indent, continuation = _indents(line, width)
        wrapped = textwrap.wrap(
            line.strip(),
            width=width,
            initial_indent=indent,
            subsequent_indent=continuation,
            break_long_words=True,
            break_on_hyphens=False,
        )
        lines.extend(wrapped or [""])
    return lines


def text_lines(text: str, width: int) -> list[str]:
    return wrap_lines(reflow(sanitize(text)), width - TEXT_MARGIN)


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
        text_width = width - TEXT_MARGIN
        body = [*wrap_lines(HUMAN_NOTE, text_width), "", "=== RUBRIC (? closes) ===",
                *wrap_lines(frame.rubric_text, text_width)]
        return body, {"resume": 0, "posting": 0}
    body = [f"=== RESUME ({len(frame.resume_text)} characters) ===",
            *text_lines(frame.resume_text, width), ""]
    anchor = len(body)
    body.append(f"=== POSTING ({len(frame.posting_text)} characters) ===")
    body.extend(text_lines(frame.posting_text, width))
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
