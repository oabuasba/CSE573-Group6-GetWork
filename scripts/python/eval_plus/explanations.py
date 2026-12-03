"""Explanation faithfulness: generate agent explanations, rate them 1-5, count hallucinations.

User-run: the generate stage calls the chat agent's model (your VOYAGER_MODEL, normally
qwen38-27b) and the rate stage calls the rater models (default: the two judge models, which
must differ from the agent model). The summary stage is offline.

Pairs come from Full's test rankings in --base and are split by their judge label: "good"
matches (label 2) and "weak" matches (label 0 or 1). An honest explanation should still be
faithful for weak matches and should name their gaps.

  generate  one agent answer per pair to --question; rows in OUT_DIR/explanations.jsonl with the
            agent's facts and its automatic ungrounded_skills check
  rate      each rater gives faithfulness 1-5, the unsupported claims and mentions_gaps
            (prompt: prompts/explanation_rater_v1.md); rows in OUT_DIR/ratings/<model>.jsonl
  summary   mean faithfulness per rater and per match quality, the automatic hallucination rate
            (share of explanations naming a skill in neither document), the rater hallucination
            rate (share with at least one unsupported claim), mentions_gaps on weak matches, and
            rater agreement; OUT_DIR/summary.json

  uv run python scripts/python/eval_plus/explanations.py --stage all --dry-run
  USER_RUN_VOYAGER=1 uv run python scripts/python/eval_plus/explanations.py --stage all --n-good 20 --n-weak 20
"""

from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

import _common as c
from getwork.evaluation import defaults, pairs, stats
from getwork.llm.validated import parse_json_object

RATER_PROMPT = Path(__file__).parent / "prompts" / "explanation_rater_v1.md"
DEFAULT_QUESTION = "Why was this suggested to me? Explain the main reasons in a few sentences."
RATING_SCHEMA = {
    "type": "object",
    "properties": {
        "faithfulness": {"type": "integer", "enum": [1, 2, 3, 4, 5]},
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "mentions_gaps": {"type": "boolean"},
        "rationale": {"type": "string"},
    },
    "required": ["faithfulness", "unsupported_claims", "mentions_gaps", "rationale"],
    "additionalProperties": False,
}


def parse_rating(text: str) -> dict:
    data = parse_json_object(text)
    if set(data) != set(RATING_SCHEMA["properties"]):
        raise ValueError('the object must have exactly the keys "faithfulness", "unsupported_claims", '
                         '"mentions_gaps", "rationale"')
    if type(data["faithfulness"]) is not int or data["faithfulness"] not in range(1, 6):
        raise ValueError('"faithfulness" must be an integer from 1 to 5')
    if not isinstance(data["unsupported_claims"], list) or not all(isinstance(x, str) for x in data["unsupported_claims"]):
        raise ValueError('"unsupported_claims" must be a list of strings')
    if type(data["mentions_gaps"]) is not bool:
        raise ValueError('"mentions_gaps" must be true or false')
    if not isinstance(data["rationale"], str) or not data["rationale"].strip():
        raise ValueError('"rationale" must be a non-empty string')
    return {**data, "rationale": data["rationale"].strip()[:500]}


def sample_pairs(run: c.EvalRun, labels: dict[str, int], n_good: int, n_weak: int, seed: int) -> list[dict]:
    good, weak = [], []
    for direction in c.DIRECTIONS:
        cols = ("system", "direction", "query_id", "rank", "doc_id", "score")
        for system, d, q, rank, doc, score in zip(*(run.rankings.column(x).to_pylist() for x in cols)):
            if system != "Full" or d != direction or q not in run.queries[direction] or rank > 10:
                continue
            pid = pairs.make_pair_id(run.seed, *pairs.pair_key(direction, q, doc))
            if pid not in labels:
                continue
            item = {"key": f"{direction}|{q}|{doc}", "pair_id": pid, "direction": direction, "query_id": q,
                    "match_id": doc, "rank": rank, "score": score, "label": labels[pid],
                    "quality": "good" if labels[pid] == 2 else "weak"}
            (good if item["quality"] == "good" else weak).append(item)
    rng = random.Random(seed)
    picked = rng.sample(good, min(n_good, len(good))) + rng.sample(weak, min(n_weak, len(weak)))
    return sorted(picked, key=lambda it: it["key"])


def build_agent(artifacts_dir: Path, env_file: str, agent_model: str | None, llm_client=None):
    from getwork.agent import graph, state, turn, vocab
    from getwork.llm import factory
    from getwork.webapp.artifacts import ArtifactEngine

    engine = ArtifactEngine.load(artifacts_dir)
    bundle = factory.make_client(backend=None, model=agent_model, env_file=Path(env_file), environ=os.environ,
                                 client=llm_client)
    cfg = state.AgentConfig(model=bundle.model, backend=bundle.backend)
    root = Path(engine.health().artifacts_dir or artifacts_dir)
    runner = turn.AgentRunner(client=bundle.client, cfg=cfg, vocab=vocab.load_vocabulary(root),
                              secrets=bundle.secrets)
    return engine, runner, graph.build_graph(runner)


def explain_one(engine, runner, compiled, item: dict, question: str) -> dict:
    from getwork.agent import facts as fact_builders
    from getwork.agent import graph as agent_graph
    from getwork.agent.models import QUERY_DOC, ChatMatchRef
    from getwork.agent.tools import TurnContext
    from getwork.webapp.explain import build_evidence

    query = engine.get_document(item["query_id"])
    focus = engine.get_document(item["match_id"])
    evidence = build_evidence(item["direction"], query, focus)
    book = fact_builders.FactBook()
    fact_builders.evidence_facts(book, item["direction"], query, focus, evidence)
    ctx = TurnContext(engine=engine, direction=item["direction"], system="Full", query=query,
                      focus_id=item["match_id"],
                      refs={item["match_id"]: ChatMatchRef(id=item["match_id"], rank=item["rank"], score=item["score"])},
                      docs={QUERY_DOC: query, item["match_id"]: focus}, book=book)
    result = agent_graph.run_agent(compiled, runner, ctx=ctx, question=question, history=[])
    if result.status != "ok":
        raise RuntimeError(f"agent failed: {result.failure_reason}")
    return {**{k: item[k] for k in ("pair_id", "direction", "query_id", "match_id", "rank", "label", "quality")},
            "question": question, "evidence": evidence.model_dump(), "record": result.as_record()}


def doc_block(view: dict, role: str) -> str:
    skills = "; ".join(f"{s['skill']} ({s['cluster']})" for s in view["skills"]) or "none"
    return f"{role}: title {view.get('title')!r}, level {view.get('level')}\n{role} skills: {skills}"


def rater_user_text(row: dict, views: dict[str, dict]) -> str:
    resume_id, posting_id = ((row["query_id"], row["match_id"]) if row["direction"] == "resume_to_posting"
                             else (row["match_id"], row["query_id"]))
    docs = doc_block(views[resume_id], "RESUME") + "\n\n" + doc_block(views[posting_id], "POSTING")
    facts = "\n".join(f"- {f['text']}" for f in row["record"]["facts"]) or "- none"
    return f"DOCUMENTS:\n{docs}\n\nEVIDENCE:\n{facts}\n\nEXPLANATION:\n{row['record']['reply']}"


def summarize(expl: list[dict], ratings: dict[str, list[dict]]) -> dict:
    ok = [r for r in expl if r.get("status") == "ok"]
    out: dict = {"explanations": len(ok),
                 "auto_hallucination_rate": (sum(bool(r["record"]["ungrounded_skills"]) for r in ok) / len(ok)) if ok else None,
                 "auto_by_quality": {}, "raters": {}}
    for q in ("good", "weak"):
        sel = [r for r in ok if r["quality"] == q]
        out["auto_by_quality"][q] = (sum(bool(r["record"]["ungrounded_skills"]) for r in sel) / len(sel)) if sel else None
    quality = {r["key"]: r["quality"] for r in ok}
    scores = {}
    for model, rows in ratings.items():
        good = [r for r in rows if r.get("status") == "ok"]
        scores[model] = {r["key"]: r["faithfulness"] for r in good}
        by_q = {}
        for q in ("good", "weak"):
            sel = [r for r in good if quality.get(r["key"]) == q]
            by_q[q] = {"n": len(sel),
                       "mean_faithfulness": (sum(r["faithfulness"] for r in sel) / len(sel)) if sel else None,
                       "hallucination_rate": (sum(bool(r["unsupported_claims"]) for r in sel) / len(sel)) if sel else None,
                       "mentions_gaps_rate": (sum(r["mentions_gaps"] for r in sel) / len(sel)) if sel else None}
        out["raters"][model] = {
            "n": len(good),
            "mean_faithfulness": (sum(r["faithfulness"] for r in good) / len(good)) if good else None,
            "distribution": {str(k): sum(r["faithfulness"] == k for r in good) for k in range(1, 6)},
            "hallucination_rate": (sum(bool(r["unsupported_claims"]) for r in good) / len(good)) if good else None,
            "by_quality": by_q}
    models = list(scores)
    if len(models) >= 2:
        a, b = scores[models[0]], scores[models[1]]
        shared = sorted(a.keys() & b.keys())
        xa, xb = [a[k] for k in shared], [b[k] for k in shared]
        out["rater_agreement"] = {
            "models": models[:2], "n": len(shared),
            "exact": (sum(x == y for x, y in zip(xa, xb)) / len(shared)) if shared else None,
            "within_one": (sum(abs(x - y) <= 1 for x, y in zip(xa, xb)) / len(shared)) if shared else None,
            "kappa_quadratic": stats.cohen_kappa(xa, xb, weights="quadratic", categories=(1, 2, 3, 4, 5)) if shared else None}
    return out


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    best: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            if row.get("status") == "ok" or row["key"] not in best:
                best[row["key"]] = row
    return list(best.values())


def main(argv: list[str] | None = None, *, llm_client=None, rater_factory=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=("generate", "rate", "summary", "all"), default="all")
    ap.add_argument("--base", type=Path, default=Path("eval/preliminary_results"))
    ap.add_argument("--artifacts-dir", type=Path, default=Path("data/pipeline_run_v7"))
    ap.add_argument("--out-dir", type=Path, default=Path("eval/plus/probes/explanations"))
    ap.add_argument("--n-good", type=int, default=20)
    ap.add_argument("--n-weak", type=int, default=20)
    ap.add_argument("--question", default=DEFAULT_QUESTION)
    ap.add_argument("--agent-model", default=None, help="default: VOYAGER_MODEL from your settings")
    ap.add_argument("--raters", default=",".join(defaults.DEFAULT_JUDGE_MODELS))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--env-file", default=".env")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    raters = [m.strip() for m in args.raters.split(",") if m.strip()]
    run = c.EvalRun.load(args.base)
    items = sample_pairs(run, c.labels_table(args.base), args.n_good, args.n_weak, args.seed)
    stages = ("generate", "rate", "summary") if args.stage == "all" else (args.stage,)
    n_good = sum(it["quality"] == "good" for it in items)
    print(f"plan: {len(items)} pairs ({n_good} good, {len(items) - n_good} weak); generate = {len(items)} agent "
          f"turns (each 1 to 4 model calls); rate = {len(items)} x {len(raters)} rater calls")
    if args.dry_run:
        return 0
    expl_path = args.out_dir / "explanations.jsonl"
    if "generate" in stages:
        if llm_client is None:
            c.require_user_run("explanations.py generate")
        engine, runner, compiled = build_agent(args.artifacts_dir, args.env_file, args.agent_model, llm_client)
        c.run_resumable(items, lambda it: explain_one(engine, runner, compiled, it, args.question),
                        out_path=expl_path, workers=args.workers, label="generate")
    expl = read_jsonl(expl_path)
    ratings: dict[str, list[dict]] = {}
    if "rate" in stages:
        if rater_factory is None:
            c.require_user_run("explanations.py rate")
        ok = [r for r in expl if r.get("status") == "ok"]
        agent_models = {r["record"]["model"].casefold() for r in ok}
        clash = [m for m in raters if m.casefold() in agent_models]
        if clash:
            c.fail(f"rater {clash} is the model that wrote the explanations; pick other raters")
        views = {}
        for r in ok:
            for doc_id in (r["query_id"], r["match_id"]):
                views.setdefault(doc_id, None)
        from getwork.webapp.artifacts import ArtifactEngine

        engine = ArtifactEngine.load(args.artifacts_dir)
        views = {d: engine.get_document(d).model_dump() for d in views}
        prompt = RATER_PROMPT.read_text(encoding="utf-8")
        for model in raters:
            client = rater_factory(model) if rater_factory else c.make_llm(model, args.env_file)[0]
            asker = c.JsonAsker(client, model, schema=RATING_SCHEMA, parse=parse_rating,
                                reasoning_effort=defaults.resolve_reasoning(model))
            c.run_resumable([{"key": r["key"], "row": r} for r in ok],
                            lambda it, a=asker: dict(a.ask(prompt, rater_user_text(it["row"], views)), model=a.model),
                            out_path=args.out_dir / "ratings" / f"{model}.jsonl", workers=args.workers,
                            label=f"rate:{model}")
    for model in raters:
        ratings[model] = read_jsonl(args.out_dir / "ratings" / f"{model}.jsonl")
    if "summary" in stages or args.stage == "all":
        summary = summarize(expl, {m: r for m, r in ratings.items() if r})
        c.write_json(args.out_dir / "summary.json", summary)
        print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
