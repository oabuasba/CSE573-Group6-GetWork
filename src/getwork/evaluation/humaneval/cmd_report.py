"""human-eval report: the final report, and a blind pilot check of the authors alone."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from pathlib import Path
from statistics import median

from getwork import fileio
from getwork.evaluation import human
from getwork.evaluation import layout as eval_layout
from getwork.evaluation.args import EXIT_OK
from getwork.evaluation.humaneval import analysis, judgesrc, layout, report_md, store

COMMANDS = ("report",)
DEFAULT_JUDGES = ",".join(source.name for source in judgesrc.DEFAULT_SOURCES)
SECONDS_PER_HOUR = 3600


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("report", help="agreement and ranking metrics of the human evaluation")
    parser.add_argument("--out-dir", type=Path, default=layout.DEFAULT_OUT_DIR)
    parser.add_argument("--key-file", type=Path, default=layout.DEFAULT_KEY_FILE)
    parser.add_argument("--judge-run-dir", type=Path, default=None)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--judges", default=DEFAULT_JUDGES)
    parser.add_argument("--half", choices=layout.HALVES, default="all")
    parser.add_argument("--draws", type=int, default=layout.DEFAULT_DRAWS)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--pilot", action="store_true")


def _pace(out_dir: Path, author: str) -> dict[str, object]:
    latest: dict[str, dict] = {}
    for row in store.read_rows(eval_layout.human_path(out_dir, author)):
        latest[row["pair_id"]] = row
    timed = [row["seconds"] for row in latest.values() if "seconds" in row]
    return {"n_timed": len(timed), "median_seconds": median(timed) if timed else None}


def _authors(out_dir: Path) -> tuple[dict[str, dict[str, int]], dict[str, dict[str, object]]]:
    names = human.list_authors(out_dir)
    if len(names) != 2:
        raise ValueError(f"exactly two authors are needed, found {names}")
    labels = {a: human.read_human_labels(out_dir, a) for a in names}
    return labels, {a: _pace(out_dir, a) for a in names}


def _run_pilot(args: argparse.Namespace) -> int:
    if args.half != "all" or args.allow_partial:
        raise ValueError("--pilot cannot be combined with --half or --allow-partial")
    manifest = layout.read_json_object(args.out_dir / layout.SET_FILE)
    order = [row["pair_id"] for row in layout.read_blind(args.out_dir)]
    labels, pace = _authors(args.out_dir)
    pilot = manifest["pilot"]
    result = analysis.pilot_summary(order, labels, pace, pilot["pairs"], pilot["queries"])
    result["total_pairs"] = manifest["n"]
    path = args.out_dir / layout.PILOT_REPORT_FILE
    text = report_md.render_pilot_report(result)
    fileio.atomic_write(path, lambda tmp: tmp.write_text(text, encoding="utf-8"))
    _print_pilot(result, path)
    return EXIT_OK


def _print_pilot(result: Mapping, path: Path) -> None:
    block = result["author_vs_author"]
    print(f"pilot pairs: {result['n_pairs']} ({result['queries']} queries)")
    for author, pace in result["pace"].items():
        seconds = pace["median_seconds"]
        hours = "n/a" if seconds is None else f"{seconds * result['total_pairs'] / SECONDS_PER_HOUR:.1f}"
        print(f"{author}: median {seconds} s per pair, projected {hours} hours for {result['total_pairs']} pairs")
    print(f"author agreement: {block['pct_agree']}, kappa: {block['kappa']}")
    print(f"wrote {path}")


def _check_labeled(order: list[str], labels: Mapping[str, Mapping[str, int]]) -> None:
    for author, author_labels in labels.items():
        missing = sum(p not in author_labels for p in order)
        if missing:
            raise ValueError(
                f"{author} has not labeled {missing} of {len(order)} pairs; finish first, because "
                "a report run in the middle of labeling shows agreement numbers and breaks "
                "blindness for the rest (--allow-partial overrides)"
            )


def _read_key(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"answer key not found: {path} (created by human-eval select)")
    return layout.read_json_object(path)


def _check_judge_coverage(
    judges: Mapping[str, Mapping[str, int]], order: list[str]
) -> None:
    models = {s.name: s.model for s in judgesrc.DEFAULT_SOURCES}
    lacking = [(n, sum(p not in m for p in order)) for n, m in judges.items()]
    lacking = [(n, k) for n, k in lacking if k]
    if lacking:
        details = "; ".join(
            f"judge {n} ({models[n]}) has no ok label for {k} of {len(order)} human pairs; run "
            f"scripts/bash/human_eval/judge_human_pairs.sh submit {n} (user-run, see the README) "
            "and collect, or leave it out with --judges"
            for n, k in lacking
        )
        raise ValueError(details)


def _run_final(args: argparse.Namespace) -> int:
    out_dir = args.out_dir
    labels, pace = _authors(out_dir)
    order = [row["pair_id"] for row in layout.read_blind(out_dir)]
    if not args.allow_partial:
        _check_labeled(order, labels)
    key = _read_key(args.key_file)
    run_dir = args.judge_run_dir or args.key_file.parent / layout.JUDGE_RUN_DIR
    names = [n.strip() for n in args.judges.split(",") if n.strip()]
    judges = judgesrc.read_sources(names, key["rubric_hash"], args.root, run_dir)
    _check_judge_coverage(judges, order)
    result = analysis.analyze(
        analysis.AnalysisInput(order=order, authors=labels, judges=judges, key=key, pace=pace),
        half=args.half, draws=args.draws, seed=args.seed,
    )  # fmt: skip
    json_path, md_path = out_dir / layout.AGREEMENT_FILE, out_dir / layout.REPORT_FILE
    text = report_md.render_report(result)
    fileio.write_json_atomic(json_path, result)
    fileio.atomic_write(md_path, lambda tmp: tmp.write_text(text, encoding="utf-8"))
    print(f"decision: {result['decision']}")
    print(f"wrote {json_path}")
    print(f"wrote {md_path}")
    return EXIT_OK


def run(args: argparse.Namespace) -> int:
    return _run_pilot(args) if args.pilot else _run_final(args)
