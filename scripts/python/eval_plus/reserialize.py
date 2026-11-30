"""Rewrite the Full text of an artifact tree in another format (offline; embed it afterwards).

In v7 Full is B2's skill list with cluster headers inserted ("Database Administration: SQL, ...;
Other: ..."). Full scoring below B2 can mean the taxonomy adds nothing, or only that this way of
writing it hurts the embedding. These formats keep B2's text and add the taxonomy differently,
so each one tests one idea. B2 is left untouched (build from a tree with --b2-order record).

  headers      v7 Full (the control)
  no_other     v7 Full without the "Other:" label (unclustered skills listed bare at the end)
  summary      B2 text, then one line "Skill areas: A (5), B (3)" (clusters by skill count)
  areas_first  "Skill areas: A, B" before the skill list (record order)
  expand       B2 text, then "Related skills:" with the 3 most frequent corpus skills of each of
               the document's top 3 clusters that it does not list (taxonomy-based smoothing,
               aimed at the React/Vue.js partial-credit case)

The tree is edited in place (documents jsonl, parquet and summaries of both sources; the
serialization_version becomes "ser_v1+<format>"). Use it on a fresh copy only; build_serialization.sh
makes that copy, runs this, then embeds.

  uv run python scripts/python/eval_plus/reserialize.py --tree artifacts_trial/v7_ser_summary --format summary
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

import _common as c
from getwork.docembed import serialize
from getwork.taxonomy.model import OTHER, load_taxonomy

FORMATS = ("headers", "no_other", "summary", "areas_first", "expand")
EXPAND_CLUSTERS = 3
EXPAND_SKILLS = 3


def areas(doc: dict) -> list[tuple[str, int]]:
    counts = Counter(sc["cluster"] for sc in doc["skill_clusters"] if sc["cluster"] != OTHER)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def record_skills(doc: dict) -> str:
    return ", ".join(" ".join(sc["skill"].split()) for sc in doc["skill_clusters"] if sc["skill"].strip()) or "none"


def header(doc: dict) -> str:
    return f"Title: {serialize.clean_field(doc['title'])}\nLevel: {serialize.clean_field(doc['level'])}\n"


def render(fmt: str, doc: dict, order: list[str], popular: dict[str, list[str]]) -> str:
    if fmt == "headers":
        return serialize.serialize_full(doc["title"], doc["level"], doc["skill_clusters"], order)
    if fmt == "no_other":
        groups = serialize.group_skills(doc["skill_clusters"], order)
        parts = [", ".join(s) if name == OTHER else f"{name}: {', '.join(s)}" for name, s in groups]
        return header(doc) + "Skills: " + ("; ".join(parts) or "none")
    a = areas(doc)
    if fmt == "summary":
        line = ", ".join(f"{name} ({n})" for name, n in a) or "none"
        return header(doc) + "Skills: " + record_skills(doc) + "\nSkill areas: " + line
    if fmt == "areas_first":
        return header(doc) + "Skill areas: " + (", ".join(n for n, _ in a) or "none") + "\nSkills: " + record_skills(doc)
    if fmt == "expand":
        have = {s.casefold() for s in doc["skills"]}
        related = []
        for name, _ in a[:EXPAND_CLUSTERS]:
            related += [s for s in popular.get(name, []) if s.casefold() not in have][:EXPAND_SKILLS]
        text = header(doc) + "Skills: " + record_skills(doc)
        return text + ("\nRelated skills: " + ", ".join(related) if related else "")
    c.fail(f"unknown format {fmt!r}; choose from {FORMATS}")
    raise AssertionError


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--format", choices=FORMATS, required=True)
    args = ap.parse_args(argv)
    if str(args.tree.resolve()).startswith(str(Path("data").resolve())):
        c.fail("refusing to edit a tree under data/; reserialize a copy (build_serialization.sh does)")
    tax = load_taxonomy(args.tree / "taxonomy" / "taxonomy.json")
    order = tax.cluster_names()
    df = dict(zip(*(pq.read_table(args.tree / "skills" / "skill_counts.parquet", columns=["skill", "df_total"])
                    .column(x).to_pylist() for x in ("skill", "df_total"))))
    popular = {cl.name: sorted(cl.skills, key=lambda s: -df.get(s, 0)) for cl in tax.clusters}
    version = f"{serialize.SERIALIZATION_VERSION}+{args.format}"
    for source in ("resumes", "postings"):
        folder = args.tree / "documents" / source
        docs = list(c.read_documents(args.tree, source).values())
        for doc in docs:
            doc["text_full"] = render(args.format, doc, order, popular)
            doc["serialization_version"] = version
        with open(folder / f"{source}_documents.jsonl", "w", encoding="utf-8") as f:
            for doc in docs:
                f.write(json.dumps(doc, ensure_ascii=False) + "\n")
        pq.write_table(pa.Table.from_pylist(docs), folder / f"{source}_documents.parquet")
        summary_path = folder / f"{source}_documents_summary.json"
        summary = c.read_json(summary_path)
        summary["serialization_version"] = version
        c.write_json(summary_path, summary)
        print(f"{source}: {len(docs)} documents rewritten as {args.format}; example:\n{docs[0]['text_full']}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
