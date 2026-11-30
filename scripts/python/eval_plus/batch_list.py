"""List the batches Voyager holds for your key (one read-only request): id, status, created time,
request counts. Use it to see what Voyager still has, for example after `status` reports batches as
missing, and to compare with the ids saved under eval/plus/batches/.

  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/batch_list.py --env-file .env
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import _common as c
import voyager_batch


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env-file", default=None)
    ap.add_argument("--limit", type=int, default=100)
    args = ap.parse_args(argv)
    c.require_user_run("batch_list.py")
    saved = {}
    for path in Path("eval/plus/batches").glob("*/state.json"):
        st = c.read_json(path)
        for part in st.get("parts", []) if isinstance(st, dict) else []:
            if part.get("batch_id"):
                saved[part["batch_id"]] = f"{st.get('name')} {part.get('label', part.get('model'))}"
        if isinstance(st, dict) and st.get("batch_id"):
            saved[st["batch_id"]] = "smoke test"
    api = voyager_batch.client_from_env(args.env_file)
    seen = set()
    print(f"{'batch id':40} {'status':12} {'created':17} counts / saved as")
    for b in api.batches.list(limit=args.limit):
        seen.add(b.id)
        created = time.strftime("%Y-%m-%d %H:%M", time.localtime(b.created_at)) if getattr(b, "created_at", None) else "?"
        counts = getattr(b, "request_counts", None)
        n = f"{counts.completed}/{counts.total} done, {counts.failed} failed" if counts else ""
        print(f"{b.id:40} {b.status:12} {created:17} {n}  {saved.get(b.id, '(not in eval/plus)')}")
    gone = [f"{i} ({saved[i]})" for i in saved if i not in seen]
    print(f"\n{len(seen)} batches on Voyager for this key; saved ids Voyager does not list: {len(gone)}")
    for g in gone:
        print("  " + g)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
