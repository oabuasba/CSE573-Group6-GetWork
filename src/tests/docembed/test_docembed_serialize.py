import importlib.util
import random
import sys
from pathlib import Path

import pytest

from getwork.docembed import serialize

pytestmark = pytest.mark.usefixtures("offline")

ORDER = ["Front-end", "Cloud"]


def _items(*pairs: tuple[str, str]) -> list[dict[str, str]]:
    return [{"skill": s, "cluster": c, "via": "lookup"} for s, c in pairs]


MIXED = _items(("AWS", "Cloud"), ("Excel", "Other"), ("Vue", "Front-end"), ("CSS", "Front-end"))


def test_full_exact_text_and_ordering() -> None:
    text = serialize.serialize_full("Backend Engineer", "Associate", MIXED, ORDER)
    assert text == (
        "Title: Backend Engineer\nLevel: Associate\n"
        "Skills: Front-end: Vue, CSS; Cloud: AWS; Other: Excel"
    )
    only_cloud = _items(("AWS", "Cloud"))
    assert serialize.serialize_full("T", "Associate", only_cloud, ORDER).endswith(
        "Skills: Cloud: AWS"
    )
    assert serialize.group_skills(MIXED, ORDER) == [
        ("Front-end", ["Vue", "CSS"]), ("Cloud", ["AWS"]), ("Other", ["Excel"]),
    ]


def test_full_empty_and_missing_fields() -> None:
    assert serialize.serialize_full(None, "Not specified", [], ORDER) == (
        "Title: Not specified\nLevel: Not specified\nSkills: none"
    )
    assert serialize.serialize_full("  \n ", "", [], ORDER).startswith(
        "Title: Not specified\nLevel: Not specified\n"
    )
    blank = _items(("  ", "Cloud"), ("", "Nope"))
    assert serialize.serialize_full("T", "L", blank, ORDER).endswith("Skills: none")
    assert serialize.serialize_b2("T", "L", blank, ORDER).endswith("Skills: none")
    assert serialize.serialize_b2(None, "L", [], ORDER) == (
        "Title: Not specified\nLevel: L\nSkills: none"
    )
    assert serialize.clean_field(None) == "Not specified"
    assert serialize.SERIALIZATION_VERSION == "ser_v1"


def test_full_whitespace_and_unknown_cluster() -> None:
    items = _items(("Vue\n  JS", "Front-end"), ("  AWS   S3 ", "Cloud"))
    text = serialize.serialize_full("Back \n  end\tDev", "Mid-Senior level", items, ORDER)
    assert text == (
        "Title: Back end Dev\nLevel: Mid-Senior level\nSkills: Front-end: Vue JS; Cloud: AWS S3"
    )
    with pytest.raises(ValueError, match="Mystery"):
        serialize.serialize_full("T", "L", _items(("x", "Mystery")), ORDER)
    long_name = "C" * 100
    with pytest.raises(ValueError) as err:
        serialize.serialize_full("T", "L", _items(("x", long_name)), ORDER)
    assert "C" * 60 in str(err.value)
    assert "C" * 61 not in str(err.value)


def test_b2_is_full_without_labels() -> None:
    full = serialize.serialize_full("Backend Engineer", "Associate", MIXED, ORDER)
    b2 = serialize.serialize_b2("Backend Engineer", "Associate", MIXED, ORDER)
    assert b2 == "Title: Backend Engineer\nLevel: Associate\nSkills: Vue, CSS, AWS, Excel"
    stripped = full
    for name in [*ORDER, "Other"]:
        stripped = stripped.replace(f"{name}: ", "")
    assert stripped.replace("; ", ", ") == b2
    assert b2.splitlines()[:2] == full.splitlines()[:2]
    assert ";" not in b2


def test_b2_record_order_and_bad_order() -> None:
    b2 = serialize.serialize_b2("T", "L", MIXED, ORDER, order="record")
    assert b2 == "Title: T\nLevel: L\nSkills: AWS, Excel, Vue, CSS"
    with pytest.raises(ValueError, match="sorted"):
        serialize.serialize_b2("T", "L", MIXED, ORDER, order="sorted")
    with pytest.raises(ValueError, match="Mystery"):
        serialize.serialize_b2("T", "L", _items(("x", "Mystery")), ORDER, order="record")


SUMMARY_PAIRS = _items(
    ("Vue", "Front-end"), ("CSS", "Front-end"), ("AWS", "Cloud"), ("Excel", "Other"), ("Go", "Cloud")
)


def test_summary_literals() -> None:
    assert serialize.serialize_full_summary("Backend  Engineer", "Associate", SUMMARY_PAIRS, ORDER) == (
        "Title: Backend Engineer\nLevel: Associate\nSkills: Vue, CSS, AWS, Excel, Go\n"
        "Skill areas: Cloud (2), Front-end (2)"
    )
    assert serialize.serialize_full_summary("X", "Entry level", [], ORDER) == (
        "Title: X\nLevel: Entry level\nSkills: none\nSkill areas: none"
    )
    only_other = serialize.serialize_full_summary("X", "L", _items(("Excel", "Other")), ORDER)
    assert only_other.endswith("Skills: Excel\nSkill areas: none")
    assert serialize.serialize_full_summary(None, "L", [], ORDER).startswith("Title: Not specified\n")
    blank = serialize.serialize_full_summary("X", "L", _items(("  ", "Cloud"), ("Go", "Cloud")), ORDER)
    assert blank.endswith("Skills: Go\nSkill areas: Cloud (1)")


def test_summary_unknown_cluster() -> None:
    with pytest.raises(ValueError, match="Mystery"):
        serialize.serialize_full_summary("T", "L", _items(("x", "Mystery")), ORDER)


def _load_reserialize():
    script_dir = Path(__file__).resolve().parents[3] / "scripts" / "python" / "eval_plus"
    sys.path.insert(0, str(script_dir))
    try:
        spec = importlib.util.spec_from_file_location("reserialize_under_test", script_dir / "reserialize.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(script_dir))
    return module


def test_summary_matches_reserialize_script() -> None:
    reserialize = _load_reserialize()
    rng = random.Random(7)
    clusters = [*ORDER, "Data", "Other"]
    docs = [
        {"title": "Backend Engineer", "level": "Associate", "skill_clusters": SUMMARY_PAIRS},
        {"title": "X", "level": "Entry level", "skill_clusters": []},
        {"title": None, "level": "Associate", "skill_clusters": _items(("Excel", "Other"))},
    ]
    for n in range(320):
        pairs = [(f"s{rng.randrange(25)}  x", rng.choice(clusters)) for _ in range(rng.randint(0, 40))]
        docs.append({"title": f"T{n}  y", "level": "Associate", "skill_clusters": _items(*pairs)})
    order = [*ORDER, "Data"]
    for doc in docs:
        doc = {**doc, "skills": [i["skill"] for i in doc["skill_clusters"]]}
        text = serialize.serialize_full_summary(doc["title"], doc["level"], doc["skill_clusters"], order)
        assert text == reserialize.render("summary", doc, order, {})
        b2 = serialize.serialize_b2(doc["title"], doc["level"], doc["skill_clusters"], order, order="record")
        assert text.splitlines()[2] == b2.splitlines()[2]


def test_version_helpers() -> None:
    assert serialize.FULL_FORMATS == ("headers", "summary")
    assert serialize.SERIALIZATION_VERSION == "ser_v1"
    assert serialize.serialization_version() == "ser_v1"
    assert serialize.serialization_version("summary") == "ser_v1+summary"
    with pytest.raises(ValueError):
        serialize.serialization_version("expand")
    for full_format in serialize.FULL_FORMATS:
        version = serialize.serialization_version(full_format)
        assert serialize.full_format_of(version) == full_format
    assert serialize.full_format_of(None) == "headers"
    for bad in ("ser_v1+expand", "ser_v2", "x", "ser_v1+headers"):
        with pytest.raises(ValueError, match="known formats"):
            serialize.full_format_of(bad)


def test_serialize_full_as() -> None:
    args = ("Backend Engineer", "Associate", MIXED, ORDER)
    assert serialize.serialize_full_as("headers", *args) == serialize.serialize_full(*args)
    assert serialize.serialize_full_as("summary", *args) == serialize.serialize_full_summary(*args)
    with pytest.raises(ValueError, match="expand"):
        serialize.serialize_full_as("expand", *args)
