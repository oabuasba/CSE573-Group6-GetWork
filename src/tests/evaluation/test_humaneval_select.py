from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from humaneval_helpers import RUBRIC_HASH, Inputs, make_inputs

from getwork.evaluation import judges, pairs
from getwork.evaluation.humaneval import cmd_select, judgesrc, layout

pytestmark = pytest.mark.usefixtures("offline")

N = 60
FORBIDDEN = ("label", "gemma", "granite", "kimi", "llama", "mimo", "final", "query_id", "B2", "Full", "B1+")


@pytest.fixture(scope="module")
def data(tmp_path_factory: pytest.TempPathFactory) -> Inputs:
    return make_inputs(tmp_path_factory.mktemp("select"), n_resumes=20, n_postings=20)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    cmd_select.add_parser(parser.add_subparsers(dest="command"))
    return parser


def _args(data: Inputs, out: Path, *extra: str, final: bool = True) -> argparse.Namespace:
    base = ["select", "--out-dir", str(out), "--key-file", str(out.parent / f"{out.name}_key/human_key.json"),
            "--root", str(data.root), "--processed-dir", str(data.processed_dir), "--n", str(N)]  # fmt: skip
    if final:
        base += ["--final-dir", str(data.final_dir)]
    return _parser().parse_args([*base, *extra])


def _select(data: Inputs, out: Path, *extra: str, final: bool = True) -> argparse.Namespace:
    args = _args(data, out, *extra, final=final)
    assert cmd_select.run(args) == 0
    return args


def _key(args: argparse.Namespace) -> dict:
    return json.loads(args.key_file.read_text())


def test_select_writes_files(data: Inputs, tmp_path: Path) -> None:
    args = _select(data, tmp_path / "out")
    out = args.out_dir
    rows = [json.loads(line) for line in layout.blind_path(out).read_text().splitlines()]
    assert len(rows) == N and all(set(r) == {"pair_id", "resume_id", "posting_id"} for r in rows)
    key = _key(args)
    manifest = json.loads((out / layout.SET_FILE).read_text())
    assert manifest["n"] == N and manifest["pilot"]["pairs"] == key["queries"][1]["end"]
    assert (out / layout.RUBRIC_FILE).read_text() == judges.load_rubric().text
    assert not args.key_file.is_relative_to(out)

    assert [p["position"] for p in key["pairs"]] == list(range(N))
    assert [p["pair_id"] for p in key["pairs"]] == [r["pair_id"] for r in rows]
    union = {p for q in key["queries"] for p in q["pool"]}
    assert union == {r["pair_id"] for r in rows}
    position = {p["pair_id"]: p["position"] for p in key["pairs"]}
    for query in key["queries"]:
        assert all(position[p] < query["end"] for p in query["pool"])
        assert set(query["top"]) == {"B1+", "B2", "Full"}
    assert key["systems"] == {"B1+": "B1+", "B2": "B2", "Full": "Full"}
    assert key["final_dir"] == str(data.final_dir) and key["tree"] == "artifacts_trial/v8"
    for entry in key["pairs"]:
        pair = entry["pair_id"]
        assert entry["final_label"] == min(data.labels["gemma"][pair], data.labels["granite"][pair])


def test_blind_folder_has_no_answers(data: Inputs, tmp_path: Path) -> None:
    args = _select(data, tmp_path / "out")
    for name in (layout.BLIND_FILE, layout.SET_FILE):
        text = (args.out_dir / name).read_text()
        for word in FORBIDDEN:
            assert word not in text, (name, word)


def test_select_deterministic(data: Inputs, tmp_path: Path) -> None:
    first = _select(data, tmp_path / "a")
    second = _select(data, tmp_path / "b")
    other = _select(data, tmp_path / "c", "--seed", "1")
    for name in (layout.BLIND_FILE,):
        assert (first.out_dir / name).read_bytes() == (second.out_dir / name).read_bytes()
    assert first.key_file.read_bytes() == second.key_file.read_bytes()
    pairs_files = [a.key_file.parent / "judge_run/kimi/pairs_test.parquet" for a in (first, second)]
    assert pairs_files[0].read_bytes() == pairs_files[1].read_bytes()
    assert layout.blind_path(first.out_dir).read_bytes() != layout.blind_path(other.out_dir).read_bytes()


def test_long_text_pair_is_kept_and_counted(data: Inputs, tmp_path: Path) -> None:
    assert data.cut_pair is not None
    for seed in range(20):
        args = _select(data, tmp_path / f"s{seed}", "--seed", str(seed))
        order = [p["pair_id"] for p in _key(args)["pairs"]]
        if data.cut_pair in order:
            break
    else:
        pytest.fail("no seed chose the cut pair")
    cut = {p for p, r, _ in data.pairs if r == "r-00001" and p in set(order)}
    assert data.cut_pair in cut and _key(args)["n_cut_pairs"] == len(cut)


def test_select_refusals(data: Inputs, tmp_path: Path) -> None:
    def refuse(out: str, *extra: str, error: type[Exception] = ValueError, root: Inputs = data) -> None:
        with pytest.raises(error):
            cmd_select.run(_args(root, tmp_path / out, *extra))
        assert not (tmp_path / out).exists() and not (tmp_path / f"{out}_key").exists()

    refuse("n_unreachable", "--n", "5")
    refuse("pilot", "--pilot-queries", "99")
    refuse("pilot0", "--pilot-queries", "0")

    done = _select(data, tmp_path / "done")
    with pytest.raises(ValueError, match="exists"):
        cmd_select.run(_args(data, done.out_dir))
    assert cmd_select.run(_args(data, done.out_dir, "--force")) == 0
    (done.out_dir / "human").mkdir()
    (done.out_dir / "human" / "ann.jsonl").write_text("{}\n")
    with pytest.raises(ValueError, match="new --out-dir"):
        cmd_select.run(_args(data, done.out_dir, "--force"))

    inside = _args(data, tmp_path / "inside")
    inside.key_file = inside.out_dir / "human_key.json"
    with pytest.raises(ValueError, match="inside"):
        cmd_select.run(inside)
    assert not inside.out_dir.exists()
    with pytest.raises(ValueError, match="protected"):
        cmd_select.run(_args(data, data.processed_dir / "out"))

    frozen = data.final_dir / "rubric_frozen.json"
    original = frozen.read_text()
    frozen.write_text(json.dumps({"rubric_hash": "sha256:000000000000"}))
    try:
        refuse("hash")
    finally:
        frozen.write_text(original)


def test_select_refuses_pair_without_final_label(tmp_path: Path) -> None:
    data = make_inputs(tmp_path, n_resumes=20, n_postings=20)
    gemma = data.root / judgesrc.DEFAULT_SOURCES[0].files[0]
    lines = gemma.read_text().splitlines()
    gemma.write_text("\n".join(lines[1:]) + "\n")
    with pytest.raises(ValueError, match=r"1 pooled pairs lack"):
        cmd_select.run(_args(data, tmp_path / "out"))
    assert not (tmp_path / "out").exists()


def test_judge_run_folders_and_job(data: Inputs, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    args = _select(data, tmp_path / "out")
    key_dir = args.key_file.parent
    chosen = {p["pair_id"] for p in _key(args)["pairs"]}
    job = json.loads((key_dir / layout.JUDGE_JOB_FILE).read_text())
    assert [m["name"] for m in job["models"]] == [s.name for s in judgesrc.DEFAULT_SOURCES]
    assert job["models"][3] == {"name": "kimi", "model": "kimi-k3-1-pro", "family": "moonshot", "dir": "judge_run/kimi"}
    assert (job["rubric_hash"], job["max_chars"], job["n_pairs"], job["slot"]) == (RUBRIC_HASH, 20000, N, "judge-a")
    queries = _key(args)["queries"]
    for source in judgesrc.DEFAULT_SOURCES:
        table = pq.read_table(key_dir / "judge_run" / source.name / "pairs_test.parquet")
        assert table.schema.equals(pairs.PAIRS_SCHEMA)
        assert {r["pair_id"] for r in table.to_pylist()} == chosen
    for row in table.to_pylist():
        expected = sorted({q["direction"] for q in queries if row["pair_id"] in q["pool"]})
        assert row["directions"] == expected
    lines = capsys.readouterr().out.splitlines()
    assert "human-eval label --author NAME --pilot" in lines[-2]
    assert "USER_RUN_JUDGE=1 ENV_FILE=.env bash scripts/bash/human_eval/judge_human_pairs.sh submit" in lines[-1]


def test_select_dry_run(data: Inputs, tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    args = _args(data, tmp_path / "out", "--dry-run")
    assert cmd_select.run(args) == 0
    text = capsys.readouterr().out
    assert not (tmp_path / "out").exists() and not args.key_file.parent.exists()
    assert f"pairs: {N}" in text and "pilot: 2 queries" in text
    assert " h at " not in text and "hours" not in text and " min" not in text
    real = _select(data, tmp_path / "real")
    chosen = {p["pair_id"] for p in _key(real)["pairs"]}
    expected = {name: len(chosen & data.new_pairs) for name in ("llama", "kimi", "mimo")}
    line = next(x for x in text.splitlines() if x.startswith("new judge calls"))
    assert line == "new judge calls per judge: gemma 0, llama {llama}, granite 0, kimi {kimi}, mimo {mimo}".format(**expected)


def test_final_dir_input_errors(tmp_path: Path) -> None:
    data = make_inputs(tmp_path, n_resumes=20, n_postings=20)
    sandbox = tmp_path / "sandbox"

    def attempt(mutate, error: type[Exception], *extra: str, match: str) -> None:
        shutil.rmtree(sandbox, ignore_errors=True)
        shutil.copytree(data.final_dir, sandbox)
        mutate(sandbox)
        args = _args(data, tmp_path / "out", *extra, final=False)
        args.final_dir = sandbox
        with pytest.raises(error, match=match):
            cmd_select.run(args)
        assert not (tmp_path / "out").exists()

    def edit_topk(change) -> object:
        def mutate(folder: Path) -> None:
            topk = json.loads((folder / "topk.json").read_text())
            change(topk)
            (folder / "topk.json").write_text(json.dumps(topk))
        return mutate

    for name in ("topk.json", "run.json", "pool_postings.json", "rubric_frozen.json"):
        attempt(lambda folder, name=name: (folder / name).unlink(), FileNotFoundError, match=f"{name}.*final_run.sh check")
    attempt(lambda folder: shutil.rmtree(folder), FileNotFoundError, match="final-run")
    attempt(edit_topk(lambda t: t["resume_to_posting"].pop("Full")), ValueError, match=r"'Full'.*found \['B1\+', 'B2'\]")
    attempt(edit_topk(lambda t: next(iter(t["resume_to_posting"]["B2"].values())).pop()), ValueError, match="10 distinct")
    attempt(lambda folder: None, ValueError, "--system-map", "Top=X", match="unknown system")

    def duplicate_query(folder: Path) -> None:
        text = (folder / "topk.json").read_text()
        (folder / "topk.json").write_text(text.replace('"B2": {', '"B2": {"r-00001": [], ', 1))

    attempt(duplicate_query, ValueError, match="twice")

    # --base-dir holds the run files; without it they come from --final-dir
    base = tmp_path / "base"
    shutil.copytree(data.final_dir, base)
    args = _args(data, tmp_path / "ok", "--base-dir", str(base))
    assert cmd_select.run(args) == 0
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(FileNotFoundError, match="rubric_frozen.json"):
        cmd_select.run(_args(data, tmp_path / "bad", "--base-dir", str(empty)))
    assert not (tmp_path / "bad").exists()


def test_legacy_system_map_matches_final_layout(tmp_path: Path) -> None:
    data = make_inputs(tmp_path, n_resumes=20, n_postings=20, legacy=True)
    assert data.legacy_args is not None
    legacy = _args(data, tmp_path / "legacy", *data.legacy_args, final=False)
    assert cmd_select.run(legacy) == 0
    final = _select(data, tmp_path / "final")
    assert layout.blind_path(legacy.out_dir).read_bytes() == layout.blind_path(final.out_dir).read_bytes()
    assert _key(legacy)["systems"] == {"B1+": "B1+", "B2": "B2 record", "Full": "Chosen"}
    assert _key(final)["systems"] == layout.DEFAULT_SYSTEM_MAP
