"""One CSV row per human-eval pair: the key's final label and each judge model's label.

Usage: uv run python scripts/python/human_eval/judge_table.py [--out FILE] [--rationale]
           [--key KEY] [--blind BLIND] [--judge-run-dir DIR] [--extra NAME=PATH ...] [--root DIR]

Rows follow the blind file order. Judge labels are read exactly as `human-eval report` does
(judgesrc.human_sources and read_source under the key's rubric hash), plus each --extra file,
appended as the lowest-priority file of that judge (default: kimi's eval/plus labels).
A judge cell is empty when that judge has no ok label for the pair. Human labels are never read.
Read only; writes the CSV to --out, or to stdout when --out is omitted (nothing under eval/).
"""

from __future__ import annotations

import argparse
import bisect
import csv
import sys
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import TextIO

from getwork.evaluation import judge_run
from getwork.evaluation.humaneval import judgesrc, layout

DEFAULT_KEY = Path("eval/human_eval_key/human_key.json")
DEFAULT_BLIND = Path("eval/human_eval") / layout.BLIND_FILE
DEFAULT_EXTRA = ("kimi=eval/plus/labels/judges/judge-k.jsonl",)
JUDGE_COLUMNS = ("gemma", "granite", "kimi", "llama", "mimo")
BASE_COLUMNS = ("position", "pair_id", "direction", "final_label")


def parse_extra(entries: Sequence[str]) -> dict[str, tuple[Path, ...]]:
    extra: dict[str, tuple[Path, ...]] = {}
    for entry in entries:
        name, sep, path = entry.partition("=")
        if not sep or not name.strip() or not path.strip():
            raise ValueError(f"--extra {entry!r}: expected NAME=PATH")
        extra[name.strip()] = (*extra.get(name.strip(), ()), Path(path.strip()))
    return extra


def build_sources(
    judge_run_dir: Path, extra: Mapping[str, tuple[Path, ...]]
) -> dict[str, judgesrc.JudgeSource]:
    sources = {s.name: s for s in judgesrc.human_sources(judge_run_dir)}
    unknown = [name for name in extra if name not in sources]
    if unknown:
        raise ValueError(f"--extra names unknown judge {unknown[0]!r}; choose from {list(sources)}")
    missing = [name for name in JUDGE_COLUMNS if name not in sources]
    if missing:
        raise ValueError(f"judgesrc has no source for {missing}")
    return {
        name: replace(sources[name], files=(*sources[name].files, *extra.get(name, ())))
        for name in JUDGE_COLUMNS
    }


def read_rationales(source: judgesrc.JudgeSource, rubric_hash: str, root: Path) -> dict[str, str]:
    """pair_id -> rationale of the row read_source takes the label from (same file order)."""
    rationales: dict[str, str] = {}
    for path in [root / p for p in (*source.extra, *source.files)]:
        for pair_id, row in judge_run.read_judge_rows(path, rubric_hash).items():
            if row["status"] == judgesrc.OK_STATUS:
                rationales.setdefault(pair_id, row.get("rationale") or "")
    return rationales


def pair_directions(key: Mapping) -> dict[str, str]:
    """pair_id -> direction of its query; a query owns the positions before its `end`."""
    queries = key["queries"]
    ends = [q["end"] for q in queries]
    directions: dict[str, str] = {}
    for pair in key["pairs"]:
        index = bisect.bisect_right(ends, pair["position"])
        if index >= len(queries):
            where = f"key: pair {pair['pair_id']} position {pair['position']}"
            raise ValueError(f"{where} is past the last query")
        directions[pair["pair_id"]] = queries[index]["direction"]
    return directions


def read_blind_order(blind: Path) -> list[str]:
    if blind.name != layout.BLIND_FILE:
        raise ValueError(f"--blind must name a {layout.BLIND_FILE} file, got {blind}")
    return [row["pair_id"] for row in layout.read_blind(blind.parent)]


def build_rows(
    order: Sequence[str],
    key: Mapping,
    labels: Mapping[str, Mapping[str, int]],
    rationales: Mapping[str, Mapping[str, str]] | None,
) -> list[dict[str, object]]:
    by_pair = {p["pair_id"]: p for p in key["pairs"]}
    unknown = [p for p in order if p not in by_pair]
    if unknown:
        raise ValueError(f"{len(unknown)} blind pairs are not in the key, first {unknown[0]}")
    directions = pair_directions(key)
    rows = []
    for pair_id in order:
        row: dict[str, object] = {
            "position": by_pair[pair_id]["position"], "pair_id": pair_id,
            "direction": directions[pair_id], "final_label": by_pair[pair_id]["final_label"],
        }  # fmt: skip
        row.update({name: labels[name].get(pair_id, "") for name in JUDGE_COLUMNS})
        if rationales is not None:
            row.update({f"{n}_rationale": rationales[n].get(pair_id, "") for n in JUDGE_COLUMNS})
        rows.append(row)
    return rows


def write_csv(rows: Sequence[Mapping[str, object]], out: TextIO, *, with_rationale: bool) -> None:
    columns = [*BASE_COLUMNS, *JUDGE_COLUMNS]
    if with_rationale:
        columns += [f"{name}_rationale" for name in JUDGE_COLUMNS]
    writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def summary(order: Sequence[str], labels: Mapping[str, Mapping[str, int]]) -> str:
    coverage = ", ".join(
        f"{name} {sum(p in labels[name] for p in order)}" for name in JUDGE_COLUMNS
    )
    return f"judge_table: {len(order)} pairs; labeled per judge: {coverage}"


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--key", type=Path, default=DEFAULT_KEY)
    parser.add_argument("--blind", type=Path, default=DEFAULT_BLIND)
    parser.add_argument("--judge-run-dir", type=Path, default=None,
                        help="default: <key dir>/judge_run")  # fmt: skip
    parser.add_argument("--extra", action="append", default=None, metavar="NAME=PATH",
                        help=f"extra judge label file, repeatable (default: {DEFAULT_EXTRA[0]})")
    parser.add_argument("--root", type=Path, default=Path("."),
                        help="repo root the judge file paths are relative to")  # fmt: skip
    parser.add_argument("--out", type=Path, default=None, help="CSV path (default: stdout)")
    parser.add_argument("--rationale", action="store_true", help="add a rationale column per judge")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    key = layout.read_json_object(args.key)
    order = read_blind_order(args.blind)
    run_dir = args.judge_run_dir or args.key.parent / layout.JUDGE_RUN_DIR
    sources = build_sources(run_dir, parse_extra(args.extra or DEFAULT_EXTRA))
    rubric_hash = key["rubric_hash"]
    labels = {n: judgesrc.read_source(s, rubric_hash, args.root) for n, s in sources.items()}
    rationales = (
        {n: read_rationales(s, rubric_hash, args.root) for n, s in sources.items()}
        if args.rationale else None
    )  # fmt: skip
    rows = build_rows(order, key, labels, rationales)
    if args.out is None:
        write_csv(rows, sys.stdout, with_rationale=args.rationale)
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            write_csv(rows, f, with_rationale=args.rationale)
    print(summary(order, labels), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
