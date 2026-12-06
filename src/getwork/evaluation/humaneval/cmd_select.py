"""human-eval select: choose whole queries, write the blind folder, the answer key and the judge job."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from getwork import fileio, paths
from getwork.evaluation import layout as eval_layout
from getwork.evaluation import judges, loading, pairs
from getwork.evaluation.humaneval import judgesrc, layout, selection

COMMANDS = ("select",)
JUDGE_SLOT = "judge-a"
MINUTES_PER_PAIR = (1, 2, 3)
FINAL_RUN_HINT = "run final-run first (final_run.sh check)"
JUDGE_SCRIPT = "scripts/bash/human_eval/judge_human_pairs.sh"


@dataclass(frozen=True)
class Plan:
    """Everything select decides before it writes a file."""

    chosen: list[selection.QueryPool]
    order: list[str]
    ends: list[int]
    pilot_pairs: int
    by_id: dict[str, selection.PoolPair]
    final_labels: dict[str, int]
    n_cut_pairs: int
    new_calls: dict[str, int]


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("select", help="choose the pairs to label and write the blind folder")
    add = parser.add_argument
    add("--out-dir", type=Path, default=layout.DEFAULT_OUT_DIR)
    add("--key-file", type=Path, default=layout.DEFAULT_KEY_FILE)
    add("--final-dir", type=Path, default=layout.DEFAULT_FINAL_DIR)
    add("--base-dir", type=Path, default=None, help="default: --final-dir")
    add("--topk", type=Path, default=None, help="default: FINAL_DIR/topk.json")
    add("--system-map", default=None, help='e.g. "B2=NAME,Full=NAME" (default: identity)')
    add("--processed-dir", type=Path, default=Path("data/processed"))
    add("--root", type=Path, default=Path("."))
    add("--n", type=int, default=layout.DEFAULT_N)
    add("--seed", type=int, default=layout.DEFAULT_SEED)
    add("--pilot-queries", type=int, default=layout.DEFAULT_PILOT_QUERIES)
    add("--max-chars", type=int, default=layout.DEFAULT_MAX_CHARS)
    add("--force", action="store_true", help="overwrite an existing blind file")
    add("--dry-run", action="store_true", help="print the summary and write nothing")


def _require_file(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; {FINAL_RUN_HINT}")
    return path


def _reject_duplicate_keys(pairs_: list[tuple[str, object]]) -> dict:
    keys = [key for key, _ in pairs_]
    duplicate = next((key for key in keys if keys.count(key) > 1), None)
    if duplicate is not None:
        raise ValueError(f"query or system {duplicate!r} appears twice with different lists")
    return dict(pairs_)


def _check_topk_file(topk_path: Path, system_map: Mapping[str, str]) -> None:
    text = _require_file(topk_path).read_text(encoding="utf-8")
    try:
        topk = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except ValueError as e:
        raise ValueError(f"{topk_path}: {e}; {FINAL_RUN_HINT}") from e
    for direction, systems in topk.items() if isinstance(topk, dict) else []:
        missing = [name for name in system_map.values() if name not in systems]
        if missing:
            raise ValueError(
                f"{topk_path}: {direction} has no system {missing[0]!r}; found {sorted(systems)}"
            )


def _read_pools(topk_path: Path, system_map: Mapping[str, str]) -> list[selection.QueryPool]:
    _check_topk_file(topk_path, system_map)
    try:
        return selection.read_query_pools(topk_path, system_map)
    except ValueError as e:
        raise ValueError(f"{e}; {FINAL_RUN_HINT}") from e


def _check_destination(args: argparse.Namespace) -> None:
    eval_layout.check_out_dir(args.out_dir, [Path("data"), args.processed_dir])
    out, key = args.out_dir.resolve(), args.key_file.resolve()
    if out == key or out in key.parents:
        raise ValueError(f"--key-file {args.key_file} must not be inside --out-dir {args.out_dir}")
    if layout.blind_path(args.out_dir).exists() and not args.force:
        raise ValueError(f"{layout.blind_path(args.out_dir)} exists; use --force to replace it")
    if any((args.out_dir / "human").glob("*.jsonl")):
        raise ValueError(f"labels exist in {args.out_dir / 'human'}; use a new --out-dir")


def _count_cut_pairs(chosen: Sequence[selection.PoolPair], args: argparse.Namespace) -> int:
    texts = {
        source: loading.read_texts(args.processed_dir, source, sorted({getattr(p, key) for p in chosen}))
        for source, key in (("resumes", "resume_id"), ("postings", "posting_id"))
    }  # fmt: skip
    return sum(
        len(texts["resumes"][p.resume_id]) > args.max_chars
        or len(texts["postings"][p.posting_id]) > args.max_chars
        for p in chosen
    )


def _final_labels(pooled: Sequence[str], rubric_hash: str, root: Path) -> dict[str, int]:
    maps = judgesrc.read_sources(["gemma", "granite"], rubric_hash, root)
    final = judgesrc.combine(judgesrc.FINAL_RULE, maps, pooled)
    missing = [p for p in pooled if p not in final]
    if missing:
        raise ValueError(
            f"{len(missing)} pooled pairs lack a gemma or granite label (first: {missing[:5]}); "
            "run the final judge labels first"
        )
    return final


def _new_calls(order: Sequence[str], rubric_hash: str, root: Path) -> dict[str, int]:
    names = [source.name for source in judgesrc.DEFAULT_SOURCES]
    maps = judgesrc.read_sources(names, rubric_hash, root)
    return {name: sum(p not in maps[name] for p in order) for name in names}


def _plan(args: argparse.Namespace, rubric: judges.Rubric) -> Plan:
    base_dir = args.base_dir or args.final_dir
    frozen = layout.read_json_object(_require_file(base_dir / "rubric_frozen.json"))
    if frozen.get("rubric_hash") != rubric.hash:
        raise ValueError(
            f"{base_dir / 'rubric_frozen.json'} holds {frozen.get('rubric_hash')}, "
            f"but the shipped rubric hashes to {rubric.hash}"
        )
    run = layout.read_json_object(_require_file(base_dir / "run.json"))
    postings = layout.read_json_object(_require_file(base_dir / "pool_postings.json"))["ids"]
    topk_path = args.topk or args.final_dir / "topk.json"
    pools = _read_pools(topk_path, layout.parse_system_map(args.system_map))
    resumes = pq.read_table(paths.processed_parquet(args.processed_dir, "resumes"), columns=["id"])
    resolved = selection.resolve_pairs(
        selection.pair_origins(pools), int(run["seed"]), resumes.column("id").to_pylist(), postings
    )
    final = _final_labels([p.pair_id for p in resolved], rubric.hash, args.root)
    chosen = selection.choose_queries(pools, args.n, args.seed)
    order, ends = selection.order_pairs(chosen, args.seed)
    if not 1 <= args.pilot_queries <= len(chosen):
        raise ValueError(f"--pilot-queries must be between 1 and {len(chosen)}")
    by_id = {p.pair_id: p for p in resolved}
    return Plan(
        chosen=chosen, order=order, ends=ends, pilot_pairs=ends[args.pilot_queries - 1],
        by_id=by_id, final_labels=final,
        n_cut_pairs=_count_cut_pairs([by_id[p] for p in order], args),
        new_calls=_new_calls(order, rubric.hash, args.root),
    )  # fmt: skip


def _summary_lines(args: argparse.Namespace, plan: Plan) -> list[str]:
    per_direction = {d: sum(q.direction == d for q in plan.chosen) for d in pairs.DIRECTIONS}
    hours = ", ".join(f"{len(plan.order) * m / 60:.1f} h at {m} min" for m in MINUTES_PER_PAIR)
    return [
        "queries per direction: " + ", ".join(f"{d} {n}" for d, n in sorted(per_direction.items())),
        f"pairs: {len(plan.order)}",
        f"pilot: {args.pilot_queries} queries, {plan.pilot_pairs} pairs",
        f"cut pairs (text over {args.max_chars} characters): {plan.n_cut_pairs}",
        f"hours per author: {hours}",
        "new judge calls per judge: "
        + ", ".join(f"{name} {count}" for name, count in plan.new_calls.items()),
    ]


def _key_content(args: argparse.Namespace, plan: Plan, rubric: judges.Rubric) -> dict:
    base_dir = args.base_dir or args.final_dir
    run = layout.read_json_object(base_dir / "run.json")
    queries = [
        {"direction": q.direction, "query_id": q.query_id, "end": end, "pool": q.pool, "top": q.top}
        for q, end in zip(plan.chosen, plan.ends)
    ]  # fmt: skip
    return {
        "schema": layout.SCHEMA, "seed": args.seed, "pair_seed": int(run["seed"]), "n": len(plan.order),
        "max_chars": args.max_chars, "n_cut_pairs": plan.n_cut_pairs, "final": judgesrc.FINAL_RULE,
        "rubric_hash": rubric.hash, "systems": layout.parse_system_map(args.system_map),
        "final_dir": str(args.final_dir), "tree": run.get("tree"), "queries": queries,
        "pairs": [
            {"pair_id": p, "position": i, "final_label": plan.final_labels[p]}
            for i, p in enumerate(plan.order)
        ],
    }  # fmt: skip


def _judge_pairs_table(plan: Plan) -> pa.Table:
    rows = [
        {
            "pair_id": pair_id, "resume_id": plan.by_id[pair_id].resume_id,
            "posting_id": plan.by_id[pair_id].posting_id,
            "directions": sorted({q.direction for q in plan.chosen if pair_id in q.pool}),
        }
        for pair_id in sorted(plan.order)
    ]  # fmt: skip
    return pa.Table.from_pylist(rows, schema=pairs.PAIRS_SCHEMA)


def _write_judge_runs(args: argparse.Namespace, plan: Plan, rubric: judges.Rubric) -> None:
    key_dir = args.key_file.parent
    table = _judge_pairs_table(plan)
    models = []
    for source in judgesrc.DEFAULT_SOURCES:
        folder = f"{layout.JUDGE_RUN_DIR}/{source.name}"
        fileio.write_parquet_atomic(key_dir / folder / "pairs_test.parquet", table)
        models.append({"name": source.name, "model": source.model, "family": source.family, "dir": folder})
    job = {
        "schema": layout.SCHEMA, "rubric_version": rubric.version, "rubric_hash": rubric.hash,
        "max_chars": args.max_chars, "n_pairs": len(plan.order), "slot": JUDGE_SLOT, "models": models,
    }  # fmt: skip
    fileio.write_json_atomic(key_dir / layout.JUDGE_JOB_FILE, job)


def _write_all(args: argparse.Namespace, plan: Plan, rubric: judges.Rubric) -> None:
    rows = [
        {"pair_id": p, "resume_id": plan.by_id[p].resume_id, "posting_id": plan.by_id[p].posting_id}
        for p in plan.order
    ]  # fmt: skip
    fileio.write_jsonl_atomic(layout.blind_path(args.out_dir), rows)
    fileio.atomic_write(
        args.out_dir / layout.RUBRIC_FILE, lambda tmp: tmp.write_text(rubric.text, encoding="utf-8")
    )
    manifest = {
        "schema": layout.SCHEMA, "n": len(plan.order), "seed": args.seed, "order": "query-blocks",
        "rubric_version": rubric.version, "rubric_hash": rubric.hash, "max_chars": args.max_chars,
        "pilot": {"queries": args.pilot_queries, "pairs": plan.pilot_pairs},
    }  # fmt: skip
    fileio.write_json_atomic(args.out_dir / layout.SET_FILE, manifest)
    fileio.write_json_atomic(args.key_file, _key_content(args, plan, rubric))
    _write_judge_runs(args, plan, rubric)


def _next_steps(args: argparse.Namespace) -> list[str]:
    return [
        "next steps:",
        f"  pilot: human-eval label --author NAME --pilot --out-dir {args.out_dir}",
        f"  judge calls (user-run): USER_RUN_JUDGE=1 ENV_FILE=.env bash {JUDGE_SCRIPT} submit",
    ]


def run(args: argparse.Namespace) -> int:
    _check_destination(args)
    rubric = judges.load_rubric()
    plan = _plan(args, rubric)
    print("\n".join(_summary_lines(args, plan)))
    if args.dry_run:
        return 0
    _write_all(args, plan, rubric)
    print("\n".join(_next_steps(args)))
    return 0
