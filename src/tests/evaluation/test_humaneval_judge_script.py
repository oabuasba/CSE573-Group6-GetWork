from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

from getwork.evaluation.humaneval import judgesrc

pytestmark = pytest.mark.usefixtures("offline")

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/bash/human_eval/judge_human_pairs.sh"
NAMES = [source.name for source in judgesrc.DEFAULT_SOURCES]
SEED_SRCS = ("eval/preliminary_results", "eval/plus/labels", "eval/plus/judges/granite41-30b",
             "eval/plus/judges/kimi-k3-1-pro", "eval/plus/judges/mimo-v2-6-pro")  # fmt: skip


def _bash(*args: str, **env: str) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items() if k not in ("USER_RUN_JUDGE", "DRY_RUN", "ENV_FILE")}
    return subprocess.run(["bash", str(SCRIPT), *args], env={**clean, **env}, capture_output=True,
                          text=True, check=False)  # fmt: skip


def _steps(result: subprocess.CompletedProcess) -> list[str]:
    return [line[4:] for line in result.stdout.splitlines() if line.startswith("==> ")]


def _expected(folder: Path, name: str, *, flag: str = "", env: str = "") -> list[str]:
    source = next(s for s in judgesrc.DEFAULT_SOURCES if s.name == name)
    seed = (f"uv run python scripts/python/eval_plus/seed_judge_rows.py --dest {folder}/{name} "
            f"--slot judge-a={source.model} " + " ".join(f"--src {s}" for s in SEED_SRCS))  # fmt: skip
    submit = (f"uv run python scripts/python/eval_plus/batch_tasks.py submit-pairs --dir {folder}/{name} "
              f"--slot judge-a={source.model}:{source.family}{flag}{env}")  # fmt: skip
    return [seed, submit]


def test_refuses_without_user_run_judge() -> None:
    for action in ("submit", "status", "collect"):
        result = _bash(action)
        assert result.returncode == 2 and "USER_RUN_JUDGE=1" in result.stderr
        assert "==>" not in result.stdout and result.stdout == ""
    for args in (("bogus",), (), ("plan", "gpt"), ("submit", "nope")):
        result = _bash(*args, USER_RUN_JUDGE="1")
        assert result.returncode == 2 and "usage:" in result.stderr
        assert "==>" not in result.stdout


def test_script_text_rules() -> None:
    text = SCRIPT.read_text()
    assert ".env" not in text and "--force" not in text and "--rubric-file" not in text
    sources = [line for line in text.splitlines() if re.match(r"\s*(source|\.)\s", line)]
    assert sources and all("eval_plus/lib.sh" in line for line in sources)


def test_model_table_matches_default_sources() -> None:
    rows = re.findall(r'^\s+"([a-z]+) ([a-z0-9.-]+) ([a-z]+)"$', SCRIPT.read_text(), flags=re.M)
    expected = [(s.name, s.model, s.family) for s in judgesrc.DEFAULT_SOURCES]
    assert rows == expected


def test_dry_run_submit_steps(tmp_path: Path) -> None:
    folder = tmp_path / "judge_run"
    result = _bash("submit", DRY_RUN="1", USER_RUN_JUDGE="1", JUDGE_RUN_DIR=str(folder))
    assert result.returncode == 0, result.stderr
    assert _steps(result) == [step for name in NAMES for step in _expected(folder, name)]
    assert not folder.exists()
    with_env = _bash("submit", "mimo", DRY_RUN="1", USER_RUN_JUDGE="1", JUDGE_RUN_DIR=str(folder),
                     ENV_FILE="my.secrets")  # fmt: skip
    assert _steps(with_env) == _expected(folder, "mimo", env=" --env-file my.secrets")
    assert "--rubric-file" not in result.stdout


def test_plan_collect_and_single_model(tmp_path: Path) -> None:
    folder = tmp_path / "judge_run"
    plan = _bash("plan", "kimi", "llama", DRY_RUN="1", JUDGE_RUN_DIR=str(folder))
    assert plan.returncode == 0, plan.stderr
    assert _steps(plan) == [s for n in ("kimi", "llama") for s in _expected(folder, n, flag=" --dry-run")]

    collect = _bash("collect", DRY_RUN="1", JUDGE_RUN_DIR=str(folder))
    assert _steps(collect) == ["uv run python scripts/python/eval_plus/batch_tasks.py collect --wait"]
    assert "human-eval report" in collect.stdout
    status = _bash("status", DRY_RUN="1", USER_RUN_JUDGE="1")
    assert _steps(status) == ["uv run python scripts/python/eval_plus/batch_tasks.py status"]
