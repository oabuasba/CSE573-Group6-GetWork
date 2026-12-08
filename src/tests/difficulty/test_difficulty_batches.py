import hashlib
import json

import pytest

from getwork.difficulty import batches
from getwork.difficulty.batches import Batch
from getwork.taxonomy.model import Cluster, make_taxonomy

pytestmark = pytest.mark.usefixtures("offline")

WEB = ("React", "JavaScript", "CSS", "TypeScript", "Jest")


def taxonomy(noise: tuple[str, ...] = ("Bash", "Agile")):
    clusters = [
        Cluster(id=2, name="Cloud Infrastructure", skills=("Kubernetes", "Docker")),
        Cluster(id=0, name="Web Development", skills=WEB),
        Cluster(id=1, name="Data Analysis", skills=("SQL",)),
    ]
    return make_taxonomy(clusters, noise, alias_table_version="sha256:bbbbbbbbbbbb", meta={})


def reply(pairs: list[tuple[str, str]]) -> str:
    return json.dumps({"ratings": [{"skill": s, "difficulty": d} for s, d in pairs]})


BATCH = Batch(batch_id="c0", cluster_id=0, cluster="Web Development", skills=("React", "CSS", "Docker"))


def test_make_batches_one_per_cluster() -> None:
    result = batches.make_batches(taxonomy(noise=()))
    assert [b.batch_id for b in result] == ["c0", "c1", "c2"]
    assert result[0] == Batch(batch_id="c0", cluster_id=0, cluster="Web Development", skills=WEB)
    assert result[2].skills == ("Kubernetes", "Docker")


def test_make_batches_splits_and_noise() -> None:
    tax = taxonomy()
    result = batches.make_batches(tax, max_skills=2)
    assert [b.batch_id for b in result] == ["c0-p1", "c0-p2", "c0-p3", "c1", "c2", "noise"]
    assert [b.skills for b in result[:3]] == [("React", "JavaScript"), ("CSS", "TypeScript"), ("Jest",)]
    assert all(b.cluster_id == 0 and b.cluster == "Web Development" for b in result[:3])
    assert result[-1] == Batch(batch_id="noise", cluster_id=None, cluster="Other", skills=("Bash", "Agile"))
    every_skill = [s for b in result for s in b.skills]
    taxonomy_skills = [s for c in tax.clusters for s in c.skills] + list(tax.noise)
    assert sorted(every_skill) == sorted(taxonomy_skills)
    assert len(every_skill) == len(set(every_skill))
    assert [b.batch_id for b in batches.make_batches(tax, max_skills=1)][-2:] == ["noise-p1", "noise-p2"]
    with pytest.raises(ValueError):
        batches.make_batches(tax, max_skills=0)


def test_prompt_defines_rubric() -> None:
    text = batches.load_prompt()
    lines = text.split("\n")
    assert len(lines) == 19
    assert "- medium: about 1 to 6 months. Typical for a programming language, framework, platform or method with a broad feature set that builds on common foundations. For calibration: SQL, Python." in lines
    assert '{"ratings": [{"skill": "<skill as listed>", "difficulty": "easy"}, ...]}' in lines
    assert "- Rate every listed skill exactly once, spelled exactly as listed. Do not add skills." in lines
    assert text.startswith("You rate how long it takes to learn IT skills.\n")
    assert text.endswith('where "difficulty" is one of "easy", "medium" or "hard".\n')
    for phrase in ("working proficiency", "less than about 1 month", "about 1 to 6 months",
                   "more than about 6 months", "exactly once"):
        assert phrase in text
    assert batches.prompt_sha256() == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert batches.PROMPT_VERSION == "difficulty_v1"


def test_user_message_lists_every_skill() -> None:
    assert batches.build_user_message(BATCH) == (
        "GROUP: Web Development\nSKILLS (3):\n- React\n- CSS\n- Docker"
    )
    noise = Batch(batch_id="noise", cluster_id=None, cluster="Other", skills=("Bash",))
    assert batches.build_user_message(noise) == (
        "GROUP: none (these skills fit no group)\nSKILLS (1):\n- Bash"
    )


def test_parse_accepts_exact_set() -> None:
    text = reply([("react ", " Hard"), ("Docker", "medium"), ("css", "EASY")])
    expected = {"React": "hard", "CSS": "easy", "Docker": "medium"}
    assert batches.parse_ratings(text, BATCH) == expected
    assert list(batches.parse_ratings(text, BATCH)) == ["React", "CSS", "Docker"]
    assert batches.parse_ratings(f"```json\n{text}\n```", BATCH) == expected
    assert batches.parse_ratings(f"<think>hmm</think>\n{text}", BATCH) == expected


def rejection(text: str, batch: Batch = BATCH) -> str:
    with pytest.raises(ValueError) as caught:
        batches.parse_ratings(text, batch)
    return str(caught.value)


def test_parse_rejects_missing_and_extra() -> None:
    assert rejection(reply([("React", "easy"), ("CSS", "easy")])) == (
        "missing ratings for 1 skills: Docker"
    )
    extra = reply([("React", "easy"), ("CSS", "easy"), ("Docker", "hard"), ("Vue", "easy")])
    assert rejection(extra) == "not in the list, rate only the listed skills: Vue"
    renamed = reply([("React", "easy"), ("CSS", "easy"), ("Docker Engine", "hard")])
    assert rejection(renamed) == (
        "missing ratings for 1 skills: Docker; not in the list, rate only the listed skills: Docker Engine"
    )
    big = Batch(batch_id="c9", cluster_id=9, cluster="Big", skills=tuple(f"S{i}" for i in range(13)))
    assert rejection(reply([("S0", "easy")]), big) == (
        "missing ratings for 12 skills: S1, S2, S3, S4, S5, S6, S7, S8, S9, S10 and 2 more"
    )


def test_parse_rejects_duplicate_and_bad_level() -> None:
    repeated = reply([("React", "easy"), ("CSS", "easy"), ("css ", "medium"), ("Docker", "hard")])
    assert rejection(repeated) == "rate each skill once; repeated: css "
    bad_level = reply([("React", "trivial"), ("CSS", "easy"), ("Docker", "hard")])
    assert rejection(bad_level) == "'React' has difficulty 'trivial'; use easy, medium or hard"


def test_parse_rejects_bad_shape() -> None:
    item_message = 'each rating must be an object with string "skill" and "difficulty"'
    assert rejection(json.dumps({"ratings": ["React"]})) == item_message
    assert rejection(json.dumps({"ratings": [{"skill": "React", "difficulty": 2}]})) == item_message
    assert rejection(json.dumps({"ratings": {"React": "easy"}})) == '"ratings" must be a list'
    assert rejection(json.dumps({"other": []})) == '"ratings" must be a list'
    assert rejection("not json at all") == "not valid JSON"
    assert rejection("[]") == "expected a JSON object"
