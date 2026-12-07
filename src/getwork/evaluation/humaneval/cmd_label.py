"""human-eval label: the interactive labeler (needs only the blind folder and the texts)."""

from __future__ import annotations

import argparse
import shutil
import sys
import termios
import tty
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from getwork.evaluation import judges, loading
from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import layout, render, session, store, tui

COMMANDS = ("label",)


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an integer: {value!r}") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be positive: {value}")
    return number


def add_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("label", help="label the blind pairs in the terminal")
    parser.add_argument("--author", required=True, help="your slug: a-z, 0-9, _ or -, at most 20")
    parser.add_argument("--out-dir", type=Path, default=layout.DEFAULT_OUT_DIR)
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--status", action="store_true", help="print the progress and exit")
    slice_group = parser.add_mutually_exclusive_group()
    slice_group.add_argument("--pilot", action="store_true", help="only the pilot slice")
    slice_group.add_argument("--limit", type=_positive_int, help="only the first N pairs")


def _slice_length(args: argparse.Namespace, manifest: dict, total: int) -> int:
    if args.pilot:
        return min(int(manifest["pilot"]["pairs"]), total)
    return min(args.limit, total) if args.limit else total


def _status_line(author: str, order: Sequence[str], full_order: Sequence[str], out_dir: Path) -> str:
    with store.LabelStore(out_dir, author, full_order, readonly=True) as label_store:
        progress = session.Session(order, label_store).progress()
    return (
        f"author {author}: labeled {progress.labeled} of {progress.total}, "
        f"skipped {progress.skipped}, median {render.format_duration(progress.median_seconds)} "
        f"per pair, ETA {render.format_duration(progress.eta_seconds)}"
    )


def _load_texts(args: argparse.Namespace, order: Sequence[str], max_chars: int,
                rows: Sequence[dict[str, str]]) -> dict[str, tuple[str, str]]:  # fmt: skip
    by_id = {row["pair_id"]: row for row in rows}
    wanted = [by_id[pair_id] for pair_id in order]
    resumes = loading.read_texts(args.processed_dir, "resumes", [r["resume_id"] for r in wanted])
    postings = loading.read_texts(args.processed_dir, "postings", [r["posting_id"] for r in wanted])
    return {
        r["pair_id"]: (
            render.cut_text(resumes[r["resume_id"]], max_chars),
            render.cut_text(postings[r["posting_id"]], max_chars),
        )
        for r in wanted
    }  # fmt: skip


@contextmanager
def _raw_terminal() -> Iterator[Callable[[], str]]:
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    tty.setcbreak(fd)
    try:
        yield lambda: tui.read_key(fd)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def _write_stdout(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


def _terminal_size() -> tuple[int, int]:
    size = shutil.get_terminal_size()
    return size.columns, size.lines


def _interact(label_session: session.Session, texts: dict[str, tuple[str, str]], rubric_text: str,
              *, read_key: Callable[[], str] | None, write: Callable[[str], None] | None,
              size: Callable[[], tuple[int, int]] | None) -> None:  # fmt: skip
    def drive(keys: Callable[[], str]) -> None:
        tui.run(label_session, texts, rubric_text, read_key=keys,
                write=write or _write_stdout, size=size or _terminal_size)  # fmt: skip

    if read_key is not None:
        drive(read_key)
        return
    with _raw_terminal() as keys:
        drive(keys)


def run(
    args: argparse.Namespace, *, read_key: Callable[[], str] | None = None,
    write: Callable[[str], None] | None = None,
    size: Callable[[], tuple[int, int]] | None = None,
    isatty: Callable[[], bool] | None = None,
) -> int:  # fmt: skip
    label_file = eval_layout.human_path(args.out_dir, args.author)
    rows = layout.read_blind(args.out_dir)
    manifest = layout.read_json_object(args.out_dir / layout.SET_FILE)
    rubric = judges.load_rubric(args.out_dir / layout.RUBRIC_FILE)
    if rubric.hash != manifest["rubric_hash"]:
        raise ValueError(f"{args.out_dir / layout.RUBRIC_FILE} does not match {layout.SET_FILE}")
    full_order = [row["pair_id"] for row in rows]
    order = full_order[: _slice_length(args, manifest, len(full_order))]
    if args.status:
        print(_status_line(args.author, order, full_order, args.out_dir))
        return 0
    interactive = isatty() if isatty else sys.stdin.isatty() and sys.stdout.isatty()
    if not interactive:
        raise ValueError("label needs an interactive terminal; use --status to see progress")
    texts = _load_texts(args, order, int(manifest["max_chars"]), rows)
    with store.LabelStore(args.out_dir, args.author, full_order) as label_store:
        label_session = session.Session(order, label_store)
        _interact(label_session, texts, rubric.text, read_key=read_key, write=write, size=size)
        progress = label_session.progress()
    print(f"labeled {progress.labeled} of {progress.total} for author {args.author} in {label_file}; "
          "commit and push that file when you stop.")  # fmt: skip
    if progress.labeled == progress.total and len(order) < len(full_order):
        print(f"pilot slice complete ({len(order)} pairs); run the same command without --pilot to continue.")
    return 0
