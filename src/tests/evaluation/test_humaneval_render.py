from __future__ import annotations

import dataclasses
import unicodedata

import pytest

from getwork.evaluation.humaneval import render
from getwork.evaluation.judges import CUT_MARKER


def make_frame(**overrides: object) -> render.Frame:
    fields: dict[str, object] = {
        "number": 3, "total": 400,
        "resume_text": "\n".join(f"resume line {i}" for i in range(120)),
        "posting_text": "\n".join(f"posting line {i}" for i in range(120)),
        "label": None, "labeled": 7, "skipped": 2,
        "median_seconds": 45, "eta_seconds": 18600,
        "show_rubric": False, "rubric_text": "Rubric line one\nRubric line two",
        "message": "",
    }
    fields.update(overrides)
    return render.Frame(**fields)  # type: ignore[arg-type]


def test_sanitize() -> None:
    assert render.sanitize("a\x1b[31mred\x1b[0m\r\nb\tc‮") == "a[31mred[0m\nb    c"
    assert render.sanitize("café 中\n") == "café 中\n"
    assert render.sanitize("a\rb") == "a\nb"


def test_wrap_lines() -> None:
    lines = render.wrap_lines("word " * 40 + "\n\n" + "x" * 300, 50)
    assert all(len(line) <= 50 for line in lines)
    assert "" in lines
    assert len([line for line in lines if set(line) == {"x"}]) == 6


def test_cut_text() -> None:
    cut = render.cut_text("x" * 20001, 20000)
    assert cut == "x" * 20000 + "\n[text cut]"
    assert render.cut_text("x" * 20000, 20000) == "x" * 20000


def test_render_shape() -> None:
    frame = make_frame(resume_text="a\x1b[31mred\x1b[0m\n" * 50, message="hi\x1b[2J")
    lines = render.render(frame, 60, 20, 5)
    assert len(lines) == 20
    assert all(len(line) <= 60 for line in lines)
    assert all(unicodedata.category(ch) != "Cc" for line in lines for ch in line)
    with pytest.raises(ValueError):
        render.render(frame, 39, 20, 0)
    with pytest.raises(ValueError):
        render.render(frame, 60, 7, 0)


def test_frame_fields_are_blind() -> None:
    names = {field.name for field in dataclasses.fields(render.Frame)}
    assert names == {
        "number", "total", "resume_text", "posting_text", "label", "labeled",
        "skipped", "median_seconds", "eta_seconds", "show_rubric", "rubric_text",
        "message",
    }


def test_header_footer_anchors() -> None:
    frame = make_frame(message="saved 1")
    lines = render.render(frame, 80, 24, 0)
    assert lines[0] == "Pair 3/400  labeled 7  skipped 2  median 45 s  ETA 5 h 10 min"
    assert lines[-1] == render.KEY_LEGEND
    assert lines[-2] == "saved 1"
    labeled = render.render(make_frame(message="saved 1", label=1), 80, 24, 0)
    assert labeled[-2] == "your label: 1   saved 1"
    body, anchors = render.build_body(frame, 80)
    assert anchors["resume"] == 0
    assert body[anchors["posting"]].startswith("=== POSTING (")
    assert body[0].startswith("=== RESUME (")
    end = render.render(frame, 80, 24, 10_000)
    assert end[-3] == body[-1]


def test_rubric_overlay() -> None:
    lines = render.render(make_frame(show_rubric=True), 80, 24, 0)
    text = "\n".join(lines)
    assert "0, 1 or 2" in text and "at most 1" in text and "JSON" in text
    assert "Rubric line two" in text
    assert "resume line" not in text


def test_format_duration() -> None:
    assert render.format_duration(None) == "-"
    assert render.format_duration(45) == "45 s"
    assert render.format_duration(720) == "12 min"
    assert render.format_duration(18600) == "5 h 10 min"


FLAT_RESUME = (
    "Python Developer Python Developer - Athene USA Des Moines, IA • Good knowledge in OKTA "
    "and SSO. • Involved in manual testing of the web pages. Work Experience Python Developer "
    "Athene USA April 2018 to Present Responsibilities: • Design and build REST services. "
    "●Wrote unit tests. Environment: Python 3.x, Django, AWS. Education Master's Degree in "
    "Computer Science Skills Python, C, SQL. - Led code reviews. Experience with Flask is a plus."
)
FLAT_POSTING = (
    "Job Description:GOYT is seeking a PHP developer.\nResponsibilities:Develop PHP code for "
    "our application.Collaborate with the team.\nBenefits:Equity-based compensation package."
)


def squeeze(text: str) -> str:
    return "".join(text.split())


CUT_AFTER_BULLET = render.cut_text("Intro. • " * 3, len("Intro. • Intro. •"))
CUT_AFTER_HEADING = render.cut_text("Did things. Responsibilities: Ran it.", len("Did things. Responsibilities:"))


@pytest.mark.parametrize("text", [FLAT_RESUME, FLAT_POSTING, "x" * 300 + " • y" * 50,
                                  CUT_AFTER_BULLET, CUT_AFTER_HEADING])
def test_layout_changes_only_whitespace(text: str) -> None:
    assert squeeze(render.reflow(text)) == squeeze(text)
    for width in (40, 61, 100):
        assert squeeze("".join(render.text_lines(text, width))) == squeeze(text)
    frame = make_frame(resume_text=text, posting_text=text)
    body, anchors = render.build_body(frame, 80)
    assert squeeze("".join(body[1:anchors["posting"]])) == squeeze(text)
    assert squeeze("".join(body[anchors["posting"] + 1:])) == squeeze(text)


def test_bullets_start_lines() -> None:
    lines = render.text_lines(FLAT_RESUME, 200)
    for start in ("• Good knowledge", "• Involved in", "• Design and build", "● Wrote unit",
                  "- Led code reviews"):
        assert any(line.startswith(render.BULLET_INDENT + start) for line in lines)
    assert all(line.lstrip()[:1] in "•●" for line in lines if "•" in line or "●" in line)
    assert any(line.startswith("Python Developer Python Developer - Athene") for line in lines)


def test_bullet_continuation_is_indented() -> None:
    lines = render.text_lines("Intro text. • " + "word " * 40, 42)
    bullet = lines.index(next(line for line in lines if "•" in line))
    assert lines[bullet].startswith(render.BULLET_INDENT + "•")
    assert lines[bullet + 1].startswith(render.BULLET_INDENT + "  word")


@pytest.mark.parametrize(
    ("heading", "after"),
    [("Work Experience", "Python Developer"), ("Responsibilities:", "• Design"),
     ("Environment:", "Python 3.x"), ("Education", "Master's Degree"), ("Skills", "Python, C")],
)
def test_heading_gets_own_line(heading: str, after: str) -> None:
    lines = [line.strip() for line in render.text_lines(FLAT_RESUME, 200)]
    index = lines.index(heading)
    assert lines[index - 1] == ""
    assert lines[index + 1].startswith(after)


def test_posting_sections_and_glued_items() -> None:
    lines = render.text_lines(FLAT_POSTING, 200)
    assert lines[0] == "Job Description:"
    assert lines[lines.index("Responsibilities:") - 1] == ""
    assert "Develop PHP code for our application." in lines
    assert "Collaborate with the team." in lines
    assert lines[lines.index("Benefits:") + 1] == "Equity-based compensation package."


def test_heading_words_inside_sentences_stay() -> None:
    lines = render.text_lines(FLAT_RESUME, 200)
    assert "Experience" not in [line.strip() for line in lines]
    assert any("Experience with Flask is a plus." in line for line in lines)


@pytest.mark.parametrize("width", [40, 57, 80, 133])
def test_no_line_exceeds_width(width: int) -> None:
    text = FLAT_RESUME * 5 + " " + "y" * 300
    assert all(len(line) <= width - render.TEXT_MARGIN for line in render.text_lines(text, width))
    body, _ = render.build_body(make_frame(resume_text=text, posting_text=text), width)
    assert all(len(line) <= width for line in body)
    assert all(len(line) <= width for line in render.render(
        make_frame(resume_text=text), width, 30, 3))


@pytest.mark.parametrize("text", [CUT_AFTER_BULLET, CUT_AFTER_HEADING])
def test_cut_marker_on_own_line(text: str) -> None:
    lines = render.text_lines(text, 80)
    assert lines[-1] == CUT_MARKER
    assert lines[-2].strip() in ("•", "Responsibilities:")


@pytest.mark.parametrize("token", [
    "Asp.Net", "VB.Net", "vb.Net", "Node.Js", "john.Smith@mail.Com",
    "https://www.example.com/docs/Page.Html", "www.Example.Com",
])
def test_names_urls_and_emails_are_not_split(token: str) -> None:
    lines = render.text_lines(f"Worked with {token} daily.", 80)
    assert lines == [f"Worked with {token} daily."]


def test_newline_dash_list_has_no_blank_lines() -> None:
    lines = render.text_lines("Responsibilities:\n- a\n- b\n- c", 80)
    assert lines == ["Responsibilities:", "  - a", "  - b", "  - c"]


def test_long_whitespace_run_renders() -> None:
    text = "Summary" + " " * 8000 + "Skills Python • Java" + "\n" * 8000 + "- end"
    lines = render.text_lines(text, 80)
    assert squeeze("".join(lines)) == squeeze(text)
    assert len(render.render(make_frame(resume_text=text), 80, 24, 0)) == 24


def test_indents_of_empty_line() -> None:
    assert render.wrap_lines("   \n", 40) == ["", ""]
