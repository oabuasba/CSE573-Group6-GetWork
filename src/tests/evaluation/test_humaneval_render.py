from __future__ import annotations

import dataclasses
import unicodedata

import pytest

from getwork.evaluation.humaneval import render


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
