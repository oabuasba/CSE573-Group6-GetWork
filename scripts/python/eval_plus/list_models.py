"""List the chat models your Voyager key can use, to pick a third judge (user-run, one request).

It prints each model id and marks the ones the evaluation may not use as a judge: the pipeline
model (qwen38-27b) and the two current judges. A third judge must come from a third model family
(not google or meta), so prefer, for example, a mistral, deepseek, openai-oss or other family
model. Check its context window and strict-schema support with `evaluate judge --preflight`.

  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/list_models.py
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import _common as c
from getwork.evaluation import defaults


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env-file", default=".env")
    args = ap.parse_args(argv)
    c.require_user_run("list_models.py")
    from getwork.llm import factory

    bundle = factory.make_client(backend="voyager", model=defaults.DEFAULT_JUDGE_MODELS[0],
                                 env_file=Path(args.env_file), environ=os.environ)
    sdk = getattr(bundle.client, "_sdk", None)
    if sdk is None:
        c.fail("this client cannot list models")
    taken = {m.casefold(): why for m, why in [
        *((m, "pipeline model") for m in defaults.DEFAULT_ALSO_USED_MODELS),
        *((m, "current judge") for m in defaults.DEFAULT_JUDGE_MODELS)]}
    entries = []
    for entry in sdk.models.list():
        d = entry.model_dump() if hasattr(entry, "model_dump") else dict(entry)
        entries.append(d)
    entries.sort(key=lambda d: (str(d.get("model_type")), str(d.get("family")), d["id"]))
    ids = [d["id"] for d in entries]
    print(f"{'model id':34} {'type':10} {'family':14} {'context':>8} {'schema':6} {'reasoning':9} status / note")
    for d in entries:
        note = taken.get(d["id"].casefold(), "")
        if d["id"].casefold().startswith(("qwen", "gemma", "llama", "embeddinggemma")) and not note:
            note = "same family as the pipeline or a current judge"
        if d["id"] == "auto":
            note = "picks a model per request: not reproducible"
        status = d.get("status") or ""
        if d.get("retire_at"):
            status += f" retires {d['retire_at']}"
        print(f"{d['id']:34} {str(d.get('model_type', '')):10} {str(d.get('family', '')):14} "
              f"{str(d.get('context_window', '')):>8} {str(d.get('supports_response_schema', '')):6} "
              f"{str(d.get('reasoning', '')):9} {status} {('<- ' + note) if note else ''}")
    print(f"\n{len(ids)} models. Pick one from a third family, then run:\n"
          f"  uv run evaluate judge --preflight --judge-models MODEL,{defaults.DEFAULT_JUDGE_MODELS[1]} "
          f"--judge-families FAMILY,meta --artifacts-dir data/pipeline_run_v7 --out-dir eval/preliminary_results")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
