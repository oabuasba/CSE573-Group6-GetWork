"""Exit 1 unless two run folders sampled the same test queries (offline).

A variant run is only comparable to the baseline when both used the same seed and the same
corpus, so `evaluate sample` drew the same test resumes and postings.

  uv run python scripts/python/eval_plus/same_queries.py eval/preliminary_results eval/plus/runs/b2record
"""

from __future__ import annotations

import sys
from pathlib import Path

import _common as c


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        c.fail("usage: same_queries.py BASE_DIR OTHER_DIR")
    a, b = (c.read_json(Path(x) / "sets.json") for x in argv)
    if a["seed"] != b["seed"] or a["stages"]["test"] != b["stages"]["test"]:
        print(f"error: {argv[1]} sampled other test queries than {argv[0]}; the runs are not "
              f"comparable (same seed and corpus needed)", file=sys.stderr)
        return 1
    print(f"same test queries: {argv[0]} and {argv[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
