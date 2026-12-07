"""Offline cost counts for the final tree: what the build and the embedding will send.

  uv run python scripts/python/final_run/plan_tree.py structured [--json]
  uv run python scripts/python/final_run/plan_tree.py embed --tree artifacts_trial/v8 [--json]

Read-only; the embed counts use the same chunking and cache keys as `doc-embed embed`.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path

import pyarrow.parquet as pq

from getwork.docembed import documents
from getwork.embed import cache
from getwork.embed.client import EmbeddingInfo

EMBED_INFO = ("qwen3-embedding-8b", "voyager", 4096)  # the identity batch_tasks.py and the pipeline use
CHUNK = 256
SUB = 32
SOURCES = ("resumes", "postings")
EMBED_SYSTEMS = (("Full", "text_full"), ("B2", "text_b2"))
COUNT_KEYS = ("n_texts", "n_chunks", "chunks_cached", "texts_to_embed", "batch_requests")


def _ceil_div(n: int, size: int) -> int:
    return -(-n // size)


def _count_rows(structured_dir: Path, source: str) -> int:
    path = structured_dir / source / f"{source}_structured.parquet"
    if not path.is_file():
        raise FileNotFoundError(f"structured file not found: {path}")
    return pq.ParquetFile(path).metadata.num_rows


def plan_structured(structured_dir: Path, *, top_n: int = 1000, clusters: int = 10,
                    fit_rounds: int = 1, overlap_rounds: int = 2, chunk: int = CHUNK) -> dict:
    n_resumes, n_postings = (_count_rows(structured_dir, source) for source in SOURCES)
    systems = len(EMBED_SYSTEMS)
    per_source = {"resumes": systems * _ceil_div(n_resumes, chunk),
                  "postings": systems * _ceil_div(n_postings, chunk)}
    return {
        "n_resumes": n_resumes,
        "n_postings": n_postings,
        "n_texts": systems * (n_resumes + n_postings),
        "chunks": {**per_source, "total": sum(per_source.values())},
        "taxonomy_embed_texts": top_n,
        "naming_calls_max": clusters + (fit_rounds + overlap_rounds) * (1 + clusters),
    }


def _system_counts(texts: list[str], cache_dir: Path, info: dict, chunk: int) -> dict:
    counts = dict.fromkeys(COUNT_KEYS, 0)
    counts["n_texts"] = len(texts)
    for i in range(0, len(texts), chunk):
        part = texts[i:i + chunk]
        counts["n_chunks"] += 1
        if cache._chunk_path(cache_dir, i // chunk, info, part).is_file():
            counts["chunks_cached"] += 1
            continue
        counts["texts_to_embed"] += len(part)
        counts["batch_requests"] += _ceil_div(len(part), SUB)
    return counts


def plan_embed(tree: Path, *, chunk: int = CHUNK) -> dict:
    info = EmbeddingInfo(*EMBED_INFO).as_dict()
    systems: dict[str, dict] = {}
    for source in SOURCES:
        docs = documents.read_documents(root=tree, source=source)
        cache_dir = tree / "documents" / source / "_embed_cache"
        for system, field in EMBED_SYSTEMS:
            texts = [doc[field] for doc in docs.values()]
            systems[f"{source}/{system}"] = _system_counts(texts, cache_dir, info, chunk)
    total = {key: sum(entry[key] for entry in systems.values()) for key in COUNT_KEYS}
    return {"systems": systems, "total": total}


def _flatten(data: Mapping, prefix: str = "") -> list[str]:
    lines = []
    for key, value in data.items():
        name = f"{prefix}{key}"
        if isinstance(value, Mapping):
            lines.extend(_flatten(value, f"{name}."))
        else:
            lines.append(f"{name}: {value}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    structured = sub.add_parser("structured")
    structured.add_argument("--structured-dir", type=Path, default=Path("data/structured"))
    structured.add_argument("--top-n", type=int, default=1000)
    structured.add_argument("--clusters", type=int, default=10)
    structured.add_argument("--fit-rounds", type=int, default=1)
    structured.add_argument("--overlap-rounds", type=int, default=2)
    embed = sub.add_parser("embed")
    embed.add_argument("--tree", type=Path, required=True)
    for p in (structured, embed):
        p.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "structured":
            plan = plan_structured(
                args.structured_dir, top_n=args.top_n, clusters=args.clusters,
                fit_rounds=args.fit_rounds, overlap_rounds=args.overlap_rounds)
        else:
            plan = plan_embed(args.tree)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(plan, indent=2) if args.json else "\n".join(_flatten(plan)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
