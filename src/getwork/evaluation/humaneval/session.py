"""Labeling state machine: a cursor over the order, a skip queue and the progress numbers."""

from __future__ import annotations

import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from getwork.evaluation.humaneval import store as label_store

LABELS = (0, 1, 2)
MEDIAN_WINDOW = 50


@dataclass(frozen=True)
class Progress:
    labeled: int
    total: int
    skipped: int  # skipped pairs of this session's order that still have no label
    median_seconds: float | None  # median of the last 50 recorded label times
    eta_seconds: float | None  # median_seconds * (total - labeled)


class Session:
    def __init__(
        self, order: Sequence[str], store: label_store.LabelStore,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:  # fmt: skip
        self._order = list(order)
        self._store = store
        self._clock = clock
        self._cursor = self._first_open_index()
        self._shown_at = clock()

    def _first_open_index(self) -> int:
        for index, pair_id in enumerate(self._order):
            if pair_id not in self._store.labels and pair_id not in self._store.skipped:
                return index
        return len(self._order)

    def _queue(self) -> list[str]:
        in_order = set(self._order)
        return [p for p in self._store.skipped if p in in_order]

    @property
    def current(self) -> str | None:
        if self._cursor < len(self._order):
            return self._order[self._cursor]
        queue = self._queue()
        return queue[0] if queue else None

    @property
    def number(self) -> int:
        current = self.current
        return 0 if current is None else self._order.index(current) + 1

    @property
    def current_label(self) -> int | None:
        current = self.current
        return None if current is None else self._store.labels.get(current)

    def _advance(self) -> None:
        if self._cursor < len(self._order):
            self._cursor += 1
            queued = set(self._store.skipped)
            while self._cursor < len(self._order) and self._order[self._cursor] in queued:
                self._cursor += 1
        self._shown_at = self._clock()

    def _require_current(self) -> str:
        current = self.current
        if current is None:
            raise ValueError("every pair is labeled")
        return current

    def label(self, value: int) -> None:
        if value not in LABELS or isinstance(value, bool):
            raise ValueError(f"label {value!r} is not one of {list(LABELS)}")
        current = self._require_current()
        seconds = max(0, round(self._clock() - self._shown_at))
        self._store.append(current, value, seconds)
        self._advance()

    def skip(self) -> None:
        current = self._require_current()
        queue = [p for p in self._store.skipped if p != current]
        self._store.set_skipped([*queue, current])
        self._advance()

    def undo(self) -> bool:
        effective = min(self._cursor, len(self._order))
        for index in range(effective - 1, -1, -1):
            if self._order[index] in self._store.labels:
                self._cursor = index
                self._shown_at = self._clock()
                return True
        return False

    def progress(self) -> Progress:
        in_order = set(self._order)
        labeled = sum(1 for p in self._order if p in self._store.labels)
        recorded = [
            self._store.seconds[p]
            for p in self._store.history
            if p in in_order and p in self._store.seconds
        ][-MEDIAN_WINDOW:]
        median = float(statistics.median(recorded)) if recorded else None
        total = len(self._order)
        eta = None if median is None else median * (total - labeled)
        return Progress(
            labeled=labeled, total=total, skipped=len(self._queue()),
            median_seconds=median, eta_seconds=eta,
        )  # fmt: skip
