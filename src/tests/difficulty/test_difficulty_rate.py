import json

import pytest

from getwork.difficulty import batches, rate
from getwork.difficulty.batches import Batch
from getwork.difficulty.store import BatchOutcome, Rating
from getwork.llm.client import FatalLLMError, LLMRequest
from getwork.llm.fake import FakeLLMClient

pytestmark = pytest.mark.usefixtures("offline")

LEVELS = {"React": "medium", "CSS": "easy", "Kubernetes": "hard", "Docker": "medium"}
WEB = Batch(batch_id="c0", cluster_id=0, cluster="Web Development", skills=("React", "CSS"))
CLOUD = Batch(batch_id="c1", cluster_id=1, cluster="Cloud Infrastructure", skills=("Kubernetes", "Docker"))
CFG = rate.RateConfig(model="test-model", max_tokens=4096, reasoning_effort="none")


def listed_skills(request: LLMRequest) -> list[str]:
    original = request.user.split("\n\nYour previous reply was rejected")[0]
    return [line[2:] for line in original.split("\n") if line.startswith("- ")]


def answer(skills: list[str]) -> str:
    return json.dumps({"ratings": [{"skill": s, "difficulty": LEVELS[s]} for s in skills]})


def run(client: FakeLLMClient, lines: list[str], batch_list=(WEB, CLOUD)) -> rate.RateResult:
    return rate.rate_batches(client, CFG, list(batch_list), sleep=lambda s: None, log=lines.append)


def test_one_call_per_batch_at_temperature_zero() -> None:
    client = FakeLLMClient(handler=lambda request: answer(listed_skills(request)))
    lines: list[str] = []
    result = run(client, lines)

    assert len(client.calls) == 2
    for request, batch in zip(client.calls, (WEB, CLOUD)):
        assert request.system == batches.load_prompt()
        assert request.user == batches.build_user_message(batch)
        assert request.temperature == 0
        assert request.response_schema is None
        assert request.model == "test-model"
        assert request.max_tokens == 4096
        assert request.reasoning_effort == "none"

    assert result.ratings == [
        Rating(skill="React", cluster_id=0, cluster="Web Development", difficulty="medium", batch_id="c0"),
        Rating(skill="CSS", cluster_id=0, cluster="Web Development", difficulty="easy", batch_id="c0"),
        Rating(skill="Kubernetes", cluster_id=1, cluster="Cloud Infrastructure", difficulty="hard", batch_id="c1"),
        Rating(skill="Docker", cluster_id=1, cluster="Cloud Infrastructure", difficulty="medium", batch_id="c1"),
    ]
    assert result.outcomes[0] == BatchOutcome(
        batch_id="c0", cluster_id=0, cluster="Web Development", n_skills=2,
        status="ok", calls=1, reason="", last_error="",
    )
    assert [o.status for o in result.outcomes] == ["ok", "ok"]
    assert [o.calls for o in result.outcomes] == [1, 1]
    assert result.stats.calls == 2
    assert lines == [
        'rated 1/2: batch c0 "Web Development" 2 skills (easy 1, medium 1, hard 0; calls 1)',
        'rated 2/2: batch c1 "Cloud Infrastructure" 2 skills (easy 0, medium 1, hard 1; calls 1)',
    ]


def test_retry_with_feedback_then_success() -> None:
    def handler(request: LLMRequest) -> str:
        skills = listed_skills(request)
        if len(client.calls) == 1:
            return answer(skills[:-1])
        assert "Your previous reply was rejected" in request.user
        assert "missing ratings for 1 skills: CSS" in request.user
        return answer(skills)

    client = FakeLLMClient(handler=handler)
    lines: list[str] = []
    result = run(client, lines, batch_list=(WEB,))

    assert len(client.calls) == 2
    assert result.outcomes[0].calls == 2
    assert result.outcomes[0].status == "ok"
    assert [r.difficulty for r in result.ratings] == ["medium", "easy"]
    rejected = [line for line in lines if line.startswith("rejected batch")]
    assert rejected == ["rejected batch c0 attempt 1: missing ratings for 1 skills: CSS"]
    assert lines[-1].endswith("calls 2)")


def test_failed_batch_after_three_rejections() -> None:
    def handler(request: LLMRequest) -> str:
        skills = listed_skills(request)
        return answer(skills[:-1]) if "React" in skills else answer(skills)

    client = FakeLLMClient(handler=handler)
    lines: list[str] = []
    result = run(client, lines)

    failed, rated = result.outcomes
    assert failed.status == "failed"
    assert failed.reason == "replies rejected"
    assert failed.calls == 3
    assert failed.last_error == "missing ratings for 1 skills: CSS"
    assert [r.difficulty for r in result.ratings[:2]] == [None, None]
    assert rated.status == "ok"
    assert [r.difficulty for r in result.ratings[2:]] == ["hard", "medium"]
    assert len(client.calls) == 4
    assert "failed 1/2: batch c0 (replies rejected, calls 3)" in lines
    assert sum(line.startswith("rejected batch c0") for line in lines) == 3
    assert lines[-1].startswith("rated 2/2: batch c1")


def test_fatal_error_propagates() -> None:
    client = FakeLLMClient(script=[FatalLLMError("unauthorized", status=401)])
    with pytest.raises(FatalLLMError):
        run(client, [])
    assert len(client.calls) == 1
