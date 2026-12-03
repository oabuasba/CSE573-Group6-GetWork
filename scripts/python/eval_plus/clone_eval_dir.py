"""Make a new run folder that re-judges the SAME test pairs as an existing one (offline).

Copies the sample, the pooled test rankings and pairs and run.json (without its recorded
judges, so other judge models may be used), but no judge rows, labels or metrics. Used by the
third-judge, rubric-sensitivity and repeat-run scripts. The source folder is only read.

  uv run python scripts/python/eval_plus/clone_eval_dir.py --src eval/preliminary_results \\
      --dest eval/plus/judges/qwen3-235b
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import _common as c

FILES = ("sets.json", "pool_postings.json", "pool_rankings_test.parquet", "pairs_test.parquet",
         "pairs_blind_test.jsonl", "rubric_frozen.json")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--drop-rubric", action="store_true", help="do not copy rubric_frozen.json")
    args = ap.parse_args(argv)
    if args.dest.exists() and any(args.dest.iterdir()):
        c.fail(f"{args.dest} exists and is not empty; pick a new folder")
    if args.src.resolve() == args.dest.resolve():
        c.fail("--src and --dest are the same folder")
    args.dest.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        if name == "rubric_frozen.json" and args.drop_rubric:
            continue
        src = args.src / name
        if not src.exists():
            c.fail(f"{src} not found; the source must have a pooled test stage")
        shutil.copy2(src, args.dest / name)
    manifest = c.read_json(args.src / "run.json")
    manifest.pop("judges", None)
    manifest["cloned_from"] = str(args.src)
    c.write_json(args.dest / "run.json", manifest)
    print(f"cloned {args.src} -> {args.dest} (test pairs only, no judge rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
