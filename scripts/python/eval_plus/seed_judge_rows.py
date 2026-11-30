"""Copy already-paid judge rows from earlier run folders into a new one (offline).

Pair ids are sha256(seed:resume:posting), so a pair judged in one run folder is the same pair in
any other folder with the same seed. Seeding a new --out-dir with the old rows makes
`evaluate judge` skip those pairs, so a variant only pays for the pairs it newly retrieves.

Only ok rows are copied, and only for the model a judge slot will use in the destination, so a
judge-a row written by gemma never stands in for another model placed in the judge-a slot.

  uv run python scripts/python/eval_plus/seed_judge_rows.py --dest eval/plus/runs/b2record \\
      --src eval/preliminary_results --src eval/other/v7_heldout
  # third-judge folder: keep only the llama rows in judge-b
  uv run python scripts/python/eval_plus/seed_judge_rows.py --dest DIR --src eval/preliminary_results \\
      --slot judge-b=llama4-maverick-17b
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import _common as c
from getwork.evaluation import defaults


def parse_slots(raw: list[str] | None) -> dict[str, str]:
    if not raw:
        return dict(zip(defaults.DEFAULT_JUDGE_IDS, defaults.DEFAULT_JUDGE_MODELS))
    slots = {}
    for item in raw:
        slot, _, model = item.partition("=")
        if slot not in defaults.DEFAULT_JUDGE_IDS or not model:
            c.fail(f"--slot needs judge-a=MODEL or judge-b=MODEL, got {item!r}")
        slots[slot] = model
    return slots


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", type=Path, required=True)
    ap.add_argument("--src", type=Path, action="append", required=True)
    ap.add_argument("--slot", action="append", help="judge-a=MODEL / judge-b=MODEL (default both defaults)")
    args = ap.parse_args(argv)
    slots = parse_slots(args.slot)
    rows = c.read_rows(p for src in args.src for p in c.judge_files(src))
    summary = {}
    for slot, model in slots.items():
        dest = args.dest / "judges" / f"{slot}.jsonl"
        have = {(r["pair_id"], r["rubric_hash"]) for r in c.read_rows([dest]) if r.get("status") == "ok"}
        new, seen = [], set(have)
        for row in rows:
            key = (row["pair_id"], row["rubric_hash"])
            if row.get("model") != model or row.get("status") != "ok" or key in seen:
                continue
            seen.add(key)
            new.append({**row, "judge": slot})
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "a", encoding="utf-8") as f:
            for row in new:
                f.write(json.dumps(row, sort_keys=True) + "\n")
        summary[slot] = {"model": model, "copied": len(new), "already_there": len(have)}
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
