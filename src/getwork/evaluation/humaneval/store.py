"""Durable per-author label file with a skip sidecar and a single-writer lock."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path
from types import TracebackType

from getwork import fileio
from getwork.evaluation import layout as eval_layout
from getwork.evaluation.humaneval import layout

LABELS = (0, 1, 2)
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


class LockError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _flock_nonblocking(fd: int) -> None:
    try:
        import fcntl
    except ImportError as e:
        raise RuntimeError("the labeler needs Linux, macOS or WSL") from e
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _is_label(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value in LABELS


def _complete_lines(path: Path) -> list[tuple[int, str]]:
    if not path.exists():
        return []
    lines = path.read_bytes().decode("utf-8").split("\n")[:-1]
    return [(n, line) for n, line in enumerate(lines, start=1) if line.strip()]


def read_rows(path: Path) -> list[dict]:
    """Valid JSON lines in file order; a final line without a newline is ignored."""
    return [json.loads(text) for _, text in _complete_lines(path)]


class LabelStore:
    def __init__(
        self, out_dir: Path, author: str, order: Sequence[str], *, readonly: bool = False
    ) -> None:  # fmt: skip
        self._path = eval_layout.human_path(out_dir, author)
        self._skip_path = layout.skipped_path(out_dir, author)
        self._author = author
        self._order = set(order)
        self._readonly = readonly
        self._lock_fd: int | None = None
        self.labels: dict[str, int] = {}
        self.history: list[str] = []
        self.skipped: list[str] = []
        self.seconds: dict[str, int] = {}
        if not readonly:
            self._acquire_lock(layout.lock_path(out_dir, author))
        try:
            self._load()
        except BaseException:
            self.close()
            raise

    def _acquire_lock(self, lock_file: Path) -> None:
        lock_file.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(lock_file, os.O_WRONLY | os.O_CREAT, 0o644)
        try:
            _flock_nonblocking(fd)
        except OSError as e:
            os.close(fd)
            raise LockError(f"another labeling session is open for author {self._author}") from e
        except BaseException:
            os.close(fd)
            raise
        self._lock_fd = fd

    def _repair_torn_tail(self) -> None:
        data = self._path.read_bytes() if self._path.exists() else b""
        if not data or data.endswith(b"\n"):
            return
        kept = data[: data.rfind(b"\n") + 1]
        fileio.atomic_write(self._path, lambda tmp: tmp.write_bytes(kept))

    def _load(self) -> None:
        if not self._readonly:
            self._repair_torn_tail()
        for number, text in _complete_lines(self._path):
            self._apply_row(self._parse_row(number, text))
        self._load_skipped()

    def _parse_row(self, number: int, text: str) -> dict:
        where = f"{self._path} line {number}"
        try:
            row = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"{where}: invalid JSON ({e.msg})") from e
        if not isinstance(row, dict) or row.get("author") != self._author:
            raise ValueError(f"{where}: row is not by author {self._author!r}")
        if not _is_label(row.get("label")):
            raise ValueError(f"{where}: label {row.get('label')!r} is not one of {list(LABELS)}")
        if row.get("pair_id") not in self._order:
            raise ValueError(f"{where}: pair_id {row.get('pair_id')!r} is not in the order")
        return row

    def _apply_row(self, row: dict) -> None:
        pair_id = row["pair_id"]
        self.labels[pair_id] = row["label"]
        if pair_id in self.history:
            self.history.remove(pair_id)
        self.history.append(pair_id)
        if "seconds" in row:
            self.seconds[pair_id] = row["seconds"]
        else:
            self.seconds.pop(pair_id, None)

    def _load_skipped(self) -> None:
        if not self._skip_path.exists():
            return
        content = fileio.read_json(self._skip_path)
        queue = content.get("skipped", []) if isinstance(content, dict) else []
        self.skipped = [p for p in queue if p in self._order and p not in self.labels]

    def append(
        self, pair_id: str, label: int, seconds: int | None = None, *,
        now: Callable[[], datetime] | None = None,
    ) -> None:  # fmt: skip
        self._require_writable()
        if pair_id not in self._order:
            raise ValueError(f"unknown pair_id {pair_id!r}")
        if not _is_label(label):
            raise ValueError(f"label {label!r} is not one of {list(LABELS)}")
        stamp = (now or _utc_now)().strftime(TIME_FORMAT)
        row = {"pair_id": pair_id, "author": self._author, "label": label, "labeled_at": stamp}
        if seconds is not None:
            row["seconds"] = max(0, min(int(seconds), layout.MAX_SECONDS))
        self._write_line(row)
        self._apply_row(row)
        if pair_id in self.skipped:
            self.skipped.remove(pair_id)
            self._save_skipped()

    def _write_line(self, row: dict) -> None:
        line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self._path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line)
            os.fsync(fd)
        finally:
            os.close(fd)

    def set_skipped(self, skipped: Sequence[str]) -> None:
        self._require_writable()
        unknown = [p for p in skipped if p not in self._order]
        if unknown:
            raise ValueError(f"unknown pair_id in the skip queue: {unknown[0]!r}")
        self.skipped = [p for p in skipped if p not in self.labels]
        self._save_skipped()

    def _save_skipped(self) -> None:
        fileio.write_json_atomic(self._skip_path, {"skipped": self.skipped})

    def _require_writable(self) -> None:
        if self._readonly:
            raise ValueError("the label store is read-only")
        if self._lock_fd is None:
            raise ValueError("the label store is closed")

    def close(self) -> None:
        if self._lock_fd is None:
            return
        os.close(self._lock_fd)
        self._lock_fd = None

    def __enter__(self) -> "LabelStore":
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:  # fmt: skip
        self.close()
