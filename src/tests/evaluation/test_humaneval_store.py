from __future__ import annotations

import json
from pathlib import Path

import pytest

from getwork.evaluation import human, layout as eval_layout
from getwork.evaluation.humaneval import layout, store

pytestmark = pytest.mark.usefixtures("offline")

ORDER = ["p-1", "p-2", "p-3", "p-4"]


def _lines(out: Path, author: str = "ann") -> list[str]:
    path = eval_layout.human_path(out, author)
    return path.read_text().splitlines() if path.exists() else []


def test_append_and_reopen(tmp_path: Path) -> None:
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        s.append("p-1", 2)
        s.append("p-2", 0)
        s.append("p-3", 1)
        for bad in (("p-9", 1), ("p-1", 3), ("p-1", True)):
            with pytest.raises(ValueError):
                s.append(*bad)
    rows = [json.loads(line) for line in _lines(tmp_path)]
    assert len(rows) == 3
    assert rows[0] == {"pair_id": "p-1", "author": "ann", "label": 2}
    assert all(set(r) == {"pair_id", "author", "label"} for r in rows)
    with store.LabelStore(tmp_path, "ann", ORDER) as again:
        assert again.labels == {"p-1": 2, "p-2": 0, "p-3": 1}


def test_later_row_replaces_and_history(tmp_path: Path) -> None:
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        s.append("p-1", 0)
        s.append("p-2", 1)
        s.append("p-1", 2)
        assert s.labels == {"p-1": 2, "p-2": 1}
        assert s.history == ["p-2", "p-1"]
    with store.LabelStore(tmp_path, "ann", ORDER) as again:
        assert again.labels == {"p-1": 2, "p-2": 1}
        assert again.history == ["p-2", "p-1"]
    assert len(_lines(tmp_path)) == 3


def test_legacy_time_rows_load(tmp_path: Path) -> None:
    path = eval_layout.human_path(tmp_path, "ann")
    path.parent.mkdir(parents=True, exist_ok=True)
    legacy = [
        {"pair_id": "p-1", "author": "ann", "label": 2, "labeled_at": "2026-01-02T03:04:05Z", "seconds": 41},
        {"pair_id": "p-2", "author": "ann", "label": 0, "labeled_at": "2026-01-02T03:05:00Z", "seconds": 900},
        {"pair_id": "p-1", "author": "ann", "label": 1, "labeled_at": "2026-01-02T03:06:00Z"},
    ]  # fmt: skip
    path.write_text("".join(json.dumps(row) + "\n" for row in legacy))
    blind = [{"pair_id": p, "resume_id": "r", "posting_id": "j"} for p in ORDER]
    (tmp_path / layout.BLIND_FILE).write_text("".join(json.dumps(row) + "\n" for row in blind))
    with store.LabelStore(tmp_path, "ann", ORDER, readonly=True) as ro:
        legacy_state = (ro.labels, ro.history, ro.skipped)
    stripped = [{k: v for k, v in row.items() if k not in ("labeled_at", "seconds")} for row in legacy]
    plain = tmp_path / "plain"
    eval_layout.human_path(plain, "ann").parent.mkdir(parents=True)
    eval_layout.human_path(plain, "ann").write_text("".join(json.dumps(row) + "\n" for row in stripped))
    with store.LabelStore(plain, "ann", ORDER, readonly=True) as ro:
        assert (ro.labels, ro.history, ro.skipped) == legacy_state
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        assert s.labels == {"p-1": 1, "p-2": 0} and s.history == ["p-2", "p-1"]
        s.append("p-3", 2)
    rows = [json.loads(line) for line in _lines(tmp_path)]
    assert rows[:3] == legacy
    assert rows[3] == {"pair_id": "p-3", "author": "ann", "label": 2}
    assert human.read_human_labels(tmp_path, "ann") == {"p-1": 1, "p-2": 0, "p-3": 2}


def test_skipped_sidecar(tmp_path: Path) -> None:
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        s.append("p-1", 1)
        s.set_skipped(["p-1", "p-3", "p-2"])
        assert s.skipped == ["p-3", "p-2"]
        with pytest.raises(ValueError):
            s.set_skipped(["nope"])
    layout.skipped_path(tmp_path, "ann").write_text(
        json.dumps({"skipped": ["p-3", "p-1", "zzz", "p-2"]})
    )
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        assert s.skipped == ["p-3", "p-2"]
        s.append("p-3", 0)
        assert s.skipped == ["p-2"]
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        assert s.skipped == ["p-2"]


def test_torn_tail_is_dropped(tmp_path: Path) -> None:
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        s.append("p-1", 1)
    path = eval_layout.human_path(tmp_path, "ann")
    path.write_text(path.read_text() + '{"pair_id": "p-2", "auth')
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        assert s.labels == {"p-1": 1}
        assert len(_lines(tmp_path)) == 1 and path.read_text().endswith("\n")
        s.append("p-2", 2)
    assert [json.loads(x)["pair_id"] for x in _lines(tmp_path)] == ["p-1", "p-2"]


def test_invalid_rows_raise(tmp_path: Path) -> None:
    good = {"pair_id": "p-1", "author": "ann", "label": 1}
    variants = {
        "bad json": "{nope",
        "other author": json.dumps({**good, "author": "bob"}),
        "label 5": json.dumps({**good, "label": 5}),
        "unknown pair": json.dumps({**good, "pair_id": "p-9"}),
    }
    path = eval_layout.human_path(tmp_path, "ann")
    for text in variants.values():
        path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(good) + "\n" + text + "\n" + json.dumps(good) + "\n"
        path.write_text(content)
        with pytest.raises(ValueError, match=r"ann\.jsonl line 2"):
            store.LabelStore(tmp_path, "ann", ORDER)
        assert path.read_text() == content
    # the failed opens must not leave the lock held
    path.write_text(json.dumps(good) + "\n")
    store.LabelStore(tmp_path, "ann", ORDER).close()


def test_lock_and_readonly(tmp_path: Path) -> None:
    out = tmp_path / "missing"
    with store.LabelStore(out, "ann", ORDER, readonly=True) as ro:
        assert ro.labels == {} and not out.exists()
        with pytest.raises(ValueError):
            ro.append("p-1", 1)
        with pytest.raises(ValueError):
            ro.set_skipped([])
    first = store.LabelStore(tmp_path, "ann", ORDER)
    with pytest.raises(store.LockError):
        store.LabelStore(tmp_path, "ann", ORDER)
    store.LabelStore(tmp_path, "bob", ORDER).close()
    first.append("p-1", 1)
    path = eval_layout.human_path(tmp_path, "ann")
    path.write_text(path.read_text() + '{"torn')
    before = path.read_text()
    with store.LabelStore(tmp_path, "ann", ORDER, readonly=True) as ro:
        assert ro.labels == {"p-1": 1}
    assert path.read_text() == before
    first.close()
    first.close()
    store.LabelStore(tmp_path, "ann", ORDER).close()


def test_read_by_existing_reader(tmp_path: Path) -> None:
    (tmp_path / layout.BLIND_FILE).write_text(
        "".join(
            json.dumps({"pair_id": p, "resume_id": "r", "posting_id": "j"}) + "\n" for p in ORDER
        )
    )
    with store.LabelStore(tmp_path, "ann", ORDER) as s:
        s.append("p-1", 0)
        s.append("p-2", 1)
        s.append("p-1", 2)
        assert human.read_human_labels(tmp_path, "ann") == s.labels == {"p-1": 2, "p-2": 1}
    rows = store.read_rows(eval_layout.human_path(tmp_path, "ann"))
    assert [(r["pair_id"], r["label"]) for r in rows] == [("p-1", 0), ("p-2", 1), ("p-1", 2)]
    assert store.read_rows(tmp_path / "none.jsonl") == []
