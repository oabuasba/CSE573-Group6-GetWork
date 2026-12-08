"""One rating run over a tree: the offline plan, a never-overwritten log, and the ratings file."""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import TextIO

from getwork import paths
from getwork.difficulty import batches, rate, store
from getwork.difficulty.batches import PROMPT_VERSION
from getwork.difficulty.rate import RateConfig
from getwork.llm.client import FatalLLMError, LLMClient, redact_secrets
from getwork.taxonomy.model import Taxonomy

LOG_PREFIX: str = "rate_"
LOG_TIME_FORMAT = "%Y%m%dT%H%M%SZ"


def open_log(directory: Path, now: datetime) -> tuple[Path, TextIO]:
    """mkdir -p directory; open rate_<UTC>.log in exclusive-create mode, else the next free
    _2, _3, ... suffix, so an existing log is never truncated."""
    directory.mkdir(parents=True, exist_ok=True)
    stem = f"{LOG_PREFIX}{now.strftime(LOG_TIME_FORMAT)}"
    suffix = 1
    while True:
        name = f"{stem}.log" if suffix == 1 else f"{stem}_{suffix}.log"
        path = directory / name
        try:
            return path, open(path, "x", encoding="utf-8")
        except FileExistsError:
            suffix += 1


def _output_path(root: Path) -> Path:
    return paths.difficulty_dir(root) / store.RATINGS_FILE


def make_plan(tax: Taxonomy, *, root: Path, max_batch: int, model: str | None,
              max_attempts: int = 3) -> dict:
    planned = batches.make_batches(tax, max_skills=max_batch)
    output = _output_path(root)
    return {
        "artifacts_dir": str(root),
        "taxonomy_version": tax.version,
        "n_skills": sum(len(c.skills) for c in tax.clusters) + len(tax.noise),
        "n_clusters": len(tax.clusters),
        "n_noise": len(tax.noise),
        "max_batch": max_batch,
        "calls": len(planned),
        "max_calls": len(planned) * max_attempts,
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "batches": [
            {"batch_id": b.batch_id, "cluster": b.cluster, "n_skills": len(b.skills)}
            for b in planned
        ],
        "output": str(output),
        "output_exists": output.exists(),
    }


def _make_log(handle: TextIO, secrets: Sequence[str]) -> Callable[[str], None]:
    def log(line: str) -> None:
        text = redact_secrets(line, secrets)
        print(text, file=sys.stderr)
        handle.write(text + "\n")
        handle.flush()

    return log


def _ratings_file(tax: Taxonomy, cfg: RateConfig, result: rate.RateResult) -> store.RatingsFile:
    return store.make_ratings_file(
        taxonomy_version=tax.version,
        alias_table_version=tax.alias_table_version,
        prompt_version=PROMPT_VERSION,
        prompt_sha256=batches.prompt_sha256(),
        model=cfg.model,
        backend=cfg.backend,
        temperature=rate.TEMPERATURE,
        reasoning_effort=cfg.reasoning_effort,
        batches=result.outcomes,
        ratings=result.ratings,
    )


def _summary(*, output: Path, data: store.RatingsFile, result: rate.RateResult,
             log_path: Path) -> dict:
    counts = store.level_counts(data.ratings)
    return {
        "ratings_file": str(output),
        "version": data.version,
        "n_skills": len(data.ratings),
        "n_rated": len(data.ratings) - counts[store.UNRATED],
        "n_failed_batches": sum(o.status == "failed" for o in data.batches),
        "counts": counts,
        "calls": result.stats.calls,
        "retries": result.stats.retries,
        "log_file": str(log_path),
    }


def rate_tree(*, root: Path, tax: Taxonomy, client: LLMClient, cfg: RateConfig,
              secrets: Sequence[str], max_batch: int, force: bool, now: datetime,
              sleep: Callable[[float], None] = time.sleep) -> tuple[int, dict]:
    """Rate every taxonomy skill and write the ratings file. ValueError, before any file is
    created, when the output exists and not force. FatalLLMError propagates after a "fatal:" log
    line and leaves no ratings file. Returns (1 if any batch failed else 0, summary)."""
    output = _output_path(root)
    if output.exists() and not force:
        raise ValueError(f"{output} already exists; delete it or pass --force to replace it")
    log_path, handle = open_log(paths.difficulty_dir(root), now)
    print(f"log: {log_path}", file=sys.stderr)
    log = _make_log(handle, secrets)
    try:
        plan = make_plan(tax, root=root, max_batch=max_batch, model=cfg.model,
                         max_attempts=cfg.max_validation_attempts)
        log(f"plan: {json.dumps(plan, ensure_ascii=False)}")
        log(f"model: {cfg.model} backend: {cfg.backend} prompt: {PROMPT_VERSION} temperature: 0")
        try:
            planned = batches.make_batches(tax, max_skills=max_batch)
            result = rate.rate_batches(client, cfg, planned, sleep=sleep, log=log)
        except FatalLLMError as exc:
            log(f"fatal: {exc}")
            raise
        data = _ratings_file(tax, cfg, result)
        store.write_ratings(output, data)
        summary = _summary(output=output, data=data, result=result, log_path=log_path)
        log(f"wrote {output} version {data.version}: {summary['n_rated']}/{summary['n_skills']} "
            f"rated, {summary['n_failed_batches']} failed batches")
    finally:
        handle.close()
    return (1 if summary["n_failed_batches"] else 0), summary
