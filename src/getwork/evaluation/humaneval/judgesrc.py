"""Where each judge model's labels live, and the rules that combine two judges."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from getwork.evaluation import defaults, judge_run

OK_STATUS = "ok"
LABELS: tuple[int, ...] = (0, 1, 2)
# the two model names are owned by evaluation.defaults (a guard test forbids repeating them)
GEMMA_MODEL, LLAMA_MODEL = defaults.DEFAULT_JUDGE_MODELS


@dataclass(frozen=True)
class JudgeSource:
    name: str
    model: str
    family: str
    files: tuple[Path, ...]  # merged in order, the first file wins a duplicate pair
    extra: tuple[Path, ...] = ()  # optional files (may be missing), read before files


DEFAULT_SOURCES: tuple[JudgeSource, ...] = (
    JudgeSource("gemma", GEMMA_MODEL, "google", (
        Path("eval/preliminary_results/judges/judge-a.jsonl"),
        Path("eval/plus/labels/judges/judge-a.jsonl"),
    )),
    JudgeSource("llama", LLAMA_MODEL, "meta", (
        Path("eval/preliminary_results/judges/judge-b.jsonl"),
        Path("eval/plus/labels/judges/judge-b.jsonl"),
    )),
    JudgeSource("granite", "granite41-30b", "ibm", (
        Path("eval/plus/judges/granite41-30b/judges/judge-a.jsonl"),
        Path("eval/plus/labels/judges/judge-c.jsonl"),
    )),
    JudgeSource("kimi", "kimi-k3-1-pro", "moonshot", (
        Path("eval/plus/judges/kimi-k3-1-pro/judges/judge-a.jsonl"),
    )),
    JudgeSource("mimo", "mimo-v2-6-pro", "xiaomi", (
        Path("eval/plus/judges/mimo-v2-6-pro/judges/judge-a.jsonl"),
    )),
)  # fmt: skip
PAIR_RULES: dict[str, tuple[str, str]] = {
    "gemma+granite": ("gemma", "granite"),
    "gemma+kimi": ("gemma", "kimi"),
    "gemma+llama": ("gemma", "llama"),
}
FINAL_RULE = "gemma+granite"
REQUIRED_JUDGES: tuple[str, ...] = ("gemma", "granite")


def human_sources(judge_run_dir: Path) -> tuple[JudgeSource, ...]:
    return tuple(
        replace(source, extra=(judge_run_dir / source.name / "judges" / "judge-a.jsonl",))
        for source in DEFAULT_SOURCES
    )


def _checked_label(path: Path, pair_id: str, row: Mapping) -> int:
    label = row["effective_label"]
    if isinstance(label, bool) or not isinstance(label, int) or label not in LABELS:
        raise ValueError(
            f"{path}: row for {pair_id} has effective_label {label!r}, expected 0, 1 or 2"
        )
    return label


def _read_file(path: Path, source: JudgeSource, rubric_hash: str) -> dict[str, int]:
    labels: dict[str, int] = {}
    for pair_id, row in judge_run.read_judge_rows(path, rubric_hash).items():
        if row["status"] != OK_STATUS:
            continue
        if row["model"] != source.model:
            raise ValueError(
                f"{path}: row for {pair_id} is from model {row['model']!r}, "
                f"expected {source.model!r}"
            )
        labels[pair_id] = _checked_label(path, pair_id, row)
    return labels


def read_source(source: JudgeSource, rubric_hash: str, root: Path = Path(".")) -> dict[str, int]:
    """pair_id -> effective_label of the ok rows with this rubric hash; earlier files win."""
    labels: dict[str, int] = {}
    paths = [(root / p, False) for p in source.extra] + [(root / p, True) for p in source.files]
    for path, is_required in paths:
        if not path.exists():
            if is_required:
                raise FileNotFoundError(f"judge label file not found: {path}")
            continue
        for pair_id, label in _read_file(path, source, rubric_hash).items():
            labels.setdefault(pair_id, label)
    return labels


def read_sources(
    names: Sequence[str],
    rubric_hash: str,
    root: Path = Path("."),
    judge_run_dir: Path | None = None,
) -> dict[str, dict[str, int]]:
    sources = DEFAULT_SOURCES if judge_run_dir is None else human_sources(judge_run_dir)
    by_name = {source.name: source for source in sources}
    unknown = [name for name in names if name not in by_name]
    if unknown:
        raise ValueError(f"unknown judge {unknown[0]!r}; choose from {list(by_name)}")
    missing = [name for name in REQUIRED_JUDGES if name not in names]
    if missing:
        raise ValueError(
            f"the final judges {list(REQUIRED_JUDGES)} are required; missing {missing}"
        )
    return {name: read_source(by_name[name], rubric_hash, root) for name in names}


def combine(
    rule: str, maps: Mapping[str, Mapping[str, int]], pair_ids: Iterable[str]
) -> dict[str, int]:
    """Minimum of the two judges' labels (CC-7) for pairs both labeled."""
    if rule not in PAIR_RULES:
        raise ValueError(f"unknown rule {rule!r}; choose from {list(PAIR_RULES)}")
    first, second = PAIR_RULES[rule]
    for name in (first, second):
        if name not in maps:
            raise ValueError(f"rule {rule!r} needs judge {name!r}, which is not in the label maps")
    return {
        pair_id: min(maps[first][pair_id], maps[second][pair_id])
        for pair_id in pair_ids
        if pair_id in maps[first] and pair_id in maps[second]
    }
