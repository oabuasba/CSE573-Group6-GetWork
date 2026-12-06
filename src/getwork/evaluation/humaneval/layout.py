"""File names, defaults and readers of the human-evaluation folders."""

from __future__ import annotations

import json
from pathlib import Path

from getwork.evaluation import layout as eval_layout

DEFAULT_OUT_DIR: Path = Path("eval/human_eval")
DEFAULT_KEY_FILE: Path = Path("eval/human_eval_key/human_key.json")
DEFAULT_FINAL_DIR: Path = Path("eval/final")
BLIND_FILE = "pairs_blind_human.jsonl"
SET_FILE = "human_set.json"
RUBRIC_FILE = "rubric.md"
AGREEMENT_FILE = "human_agreement.json"
REPORT_FILE = "human_report.md"
PILOT_REPORT_FILE = "human_pilot_report.md"
JUDGE_RUN_DIR = "judge_run"
JUDGE_JOB_FILE = "judge_job.json"
SCHEMA = 1
DEFAULT_N = 400
DEFAULT_SEED = 0
DEFAULT_PILOT_QUERIES = 2
DEFAULT_MAX_CHARS = 20000
DEFAULT_DRAWS = 2000
METRIC_RESAMPLES = 10000
MIN_POWERED = 150
MIN_QUERIES_PER_DIRECTION = 2
MAX_SECONDS = 900
HALVES: tuple[str, ...] = ("all", "first", "second")
SYSTEM_KEYS: tuple[str, ...] = ("B1+", "B2", "Full")
DEFAULT_SYSTEM_MAP: dict[str, str] = {name: name for name in SYSTEM_KEYS}
BLIND_KEYS = frozenset({"pair_id", "resume_id", "posting_id"})


def blind_path(out_dir: Path) -> Path:
    return out_dir / BLIND_FILE


def skipped_path(out_dir: Path, author: str) -> Path:
    return eval_layout.human_path(out_dir, author).with_suffix(".skipped.json")


def lock_path(out_dir: Path, author: str) -> Path:
    return eval_layout.human_path(out_dir, author).with_suffix(".lock")


def _parse_blind_line(path: Path, number: int, line: str) -> dict[str, str]:
    where = f"{path} line {number}"
    try:
        row = json.loads(line)
    except json.JSONDecodeError as e:
        raise ValueError(f"{where}: invalid JSON ({e.msg})") from e
    if not isinstance(row, dict) or set(row) != BLIND_KEYS:
        raise ValueError(f"{where}: keys must be exactly {sorted(BLIND_KEYS)}")
    if not all(isinstance(value, str) for value in row.values()):
        raise ValueError(f"{where}: every value must be a string")
    return row


def read_blind(out_dir: Path) -> list[dict[str, str]]:
    path = blind_path(out_dir)
    if not path.exists():
        raise FileNotFoundError(f"human blind file not found: {path} (run human-eval select)")
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            row = _parse_blind_line(path, number, line)
            if row["pair_id"] in seen:
                raise ValueError(f"{path} line {number}: duplicate pair_id {row['pair_id']!r}")
            seen.add(row["pair_id"])
            rows.append(row)
    if not rows:
        raise ValueError(f"{path}: the blind file is empty")
    return rows


def read_json_object(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"file not found: {path}")
    with open(path, encoding="utf-8") as f:
        content = json.load(f)
    if not isinstance(content, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return content


def _parse_map_entry(entry: str) -> tuple[str, str]:
    key, separator, value = entry.partition("=")
    key, value = key.strip(), value.strip()
    if not separator:
        raise ValueError(f"bad --system-map entry {entry!r}: expected KEY=VALUE")
    if key not in SYSTEM_KEYS:
        raise ValueError(f"unknown system {key!r} in --system-map; choose from {list(SYSTEM_KEYS)}")
    if not value:
        raise ValueError(f"empty name for {key!r} in --system-map")
    return key, value


def parse_system_map(text: str | None) -> dict[str, str]:
    """'B2=B2 record,Full=Chosen' -> the identity map with those names replaced."""
    mapping = dict(DEFAULT_SYSTEM_MAP)
    if not text:
        return mapping
    seen: set[str] = set()
    for entry in text.split(","):
        key, value = _parse_map_entry(entry)
        if key in seen:
            raise ValueError(f"system {key!r} appears twice in --system-map")
        seen.add(key)
        mapping[key] = value
    return mapping
