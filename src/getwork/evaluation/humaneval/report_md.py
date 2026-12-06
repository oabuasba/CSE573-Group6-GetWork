"""Markdown for the human-evaluation report, from the analysis dict."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from getwork.evaluation import agreement
from getwork.retrieval.inputs import DIRECTIONS

NA = "n/a"
SHOWN_METRICS = ("nDCG@10", "P@10", "MRR")
SYSTEM_NOTE = "B1+, B2 = B2 record, Full = Full summary (the final systems of one regenerated tree)"
RULE_LABELS = {"gemma+granite": "gemma + granite", "gemma+kimi": "gemma + kimi",
               "gemma+llama": "gemma + llama"}  # fmt: skip
SECONDS_PER_HOUR = 3600


def _num(value: float | None) -> str:
    return NA if value is None else f"{value:.3f}"


def _pct(value: float | None) -> str:
    return NA if value is None else f"{100 * value:.1f}%"


def _interval(value: Sequence[float] | None) -> str:
    return "" if value is None else f" [{value[0]:.3f}, {value[1]:.3f}]"


def _kappa_cell(block: Mapping[str, object]) -> str:
    return f"{_num(block['kappa'])}{_interval(block['kappa_ci'])}"  # type: ignore[arg-type]


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return [*lines, *("| " + " | ".join(row) + " |" for row in rows), ""]


def _yes_no(value: bool | None) -> str:
    return NA if value is None else ("yes" if value else "no")


def _decision_lines(result: Mapping, rule: str, title: str) -> list[str]:
    block = result["fallback"][rule]
    return [
        f"**{title}**", "",
        f"- author-author kappa: {_num(block['author_kappa'])}",
        f"- human-judge kappa: {_num(block['human_judge_kappa'])}",
        f"- final-label kappa: {_num(block['final_label_kappa'])}",
        f"- final-label kappa meets {agreement.THRESHOLD}: {_yes_no(block['final_label_meets_target'])}",
        f"- rule decision: {block['decision']}", "",
    ]  # fmt: skip


def _decision(result: Mapping) -> list[str]:
    lines = ["## Decision", "", f"decision: {result['decision']}", ""]
    lines += _decision_lines(result, result["final_rule"], "Final judge pair (gemma + granite)")
    if "gemma+kimi" in result["fallback"]:
        lines += _decision_lines(result, "gemma+kimi", "What if kimi had been the pair (gemma + kimi)")
    return lines


def _setup(result: Mapping) -> list[str]:
    authors = result["authors"]
    complete = result["n_complete_queries"]
    pace = result["pace"]
    seconds = ", ".join(f"{a} {_num(pace[a]['median_seconds'])}" for a in authors)
    mapping = ", ".join(f"{k} = {v}" for k, v in result["systems"].items())
    return [
        "## Setup", "",
        f"- half: {result['half']}",
        f"- exported pairs: {result['n_exported']}",
        "- labeled per author: " + ", ".join(f"{a} {result['n_labeled'][a]}" for a in authors),
        f"- common pairs: {result['n_common']}",
        f"- queries: {result['n_queries']}; complete queries: "
        + ", ".join(f"{d} {complete[d]}" for d in DIRECTIONS),
        f"- final systems: {SYSTEM_NOTE}",
        f"- mapping used (CC-6 id = name in topk.json): {mapping}",
        f"- median seconds per pair: {seconds}", "",
    ]  # fmt: skip


def _authors_section(result: Mapping) -> list[str]:
    block = result["author_vs_author"]
    first, second = result["authors"]
    lines = ["## Authors against each other", ""]
    lines += _table(
        ["pair", "n", "agreement", "kappa", "quadratic kappa"],
        [[f"{first} vs {second}", str(block["n"]), _pct(block["pct_agree"]),
          _kappa_cell(block), _num(block["kappa_quadratic"])]],
    )  # fmt: skip
    rows = [f"- {first} = {i}: " + ", ".join(map(str, row)) for i, row in enumerate(block["confusion"])]
    return [*lines, f"Confusion matrix (rows {first}, columns {second}):", "", *rows, ""]


def _judge_row(name: str, entry: Mapping, authors: Sequence[str]) -> list[str]:
    vs = entry["vs"]
    cells = [f"{_pct(vs[a]['pct_agree'])}, {_kappa_cell(vs[a])}" for a in authors]
    return [name, str(vs[authors[0]]["n"]), *cells, _num(entry["mean_kappa"])]


def _judges_section(result: Mapping) -> list[str]:
    authors = result["authors"]
    rows = [_judge_row(n, e, authors) for n, e in result["judges"].items()]
    rows += [_judge_row(RULE_LABELS.get(n, n), e, authors) for n, e in result["rules"].items()]
    header = ["judge or rule", "n", *(f"{a}: agreement, kappa" for a in authors), "mean kappa"]
    return ["## Judges against authors", "", *_table(header, rows)]


def _group_lines(name: str, direction: str, data: Mapping) -> list[str]:
    rows = [
        [s, *(f"{data['systems'][s][m]['mean']:.3f}{_interval(data['systems'][s][m]['ci'])}"
              for m in SHOWN_METRICS)]
        for s in data["systems"]
    ]  # fmt: skip
    lines = [f"**{name}, {direction}** ({data['n_queries']} queries)", ""]
    lines += _table(["system", *SHOWN_METRICS], rows)
    gaps = [
        f"- {gap}: {v['nDCG@10']['diff']:.3f}{_interval(v['nDCG@10']['ci'])}, p = {v['nDCG@10']['p']:.3f}"
        for gap, v in data["gaps"].items()
    ]  # fmt: skip
    return [*lines, "nDCG@10 gaps:", "", *gaps, ""]


def _tau_lines(rule: str, tau: Mapping | None) -> list[str]:
    if tau is None:
        return []
    lines = [f"Kendall's tau-b of the system order under {rule} (takes only 1, 1/3, -1/3, -1; read it with the gaps):", ""]
    for direction, values in tau["nDCG@10"].items():
        lines.append(f"- {direction}: " + ", ".join(f"{k} {_num(v)}" for k, v in values.items()))
    return [*lines, ""]


def _metrics_section(result: Mapping) -> list[str]:
    lines = ["## Ranking metrics", ""]
    metrics = result["metrics"]
    if metrics is None:
        counts = ", ".join(f"{d} {n}" for d, n in result["n_complete_queries"].items())
        return [*lines, f"Not computed: each direction needs at least 2 complete queries; found {counts}.", ""]
    for key, group in metrics["groups"].items():
        for direction, data in group["directions"].items():
            lines += _group_lines(key.removesuffix("@human"), direction, data)
    for rule, tau in metrics["tau"].items():
        lines += _tau_lines(rule, tau)
    return lines


def _fallback_section(result: Mapping) -> list[str]:
    rows = [
        [RULE_LABELS.get(rule, rule), str(b["n"]), _num(b["author_kappa"]),
         _num(b["human_judge_kappa"]), b["decision"], _num(b["final_label_kappa"]),
         _yes_no(b["final_label_meets_target"])]
        for rule, b in result["fallback"].items()
    ]  # fmt: skip
    header = ["rule", "n", "author kappa", "human-judge kappa", "decision",
              "final-label kappa", f"meets {agreement.THRESHOLD}"]  # fmt: skip
    return ["## Fallback rule (D-13)", "", *_table(header, rows)]


def _notes(result: Mapping) -> list[str]:
    notes = [
        "a few queries: intervals over about ten queries per direction are wide and descriptive.",
        "pool of the three systems: nDCG pools the three final systems, so it differs from "
        "the five-system leaderboard.",
    ]
    if not result["powered"]:
        notes.append(f"underpowered: only {result['n_common']} common pairs.")
    if any(n < result["n_exported"] for n in result["n_labeled"].values()):
        notes.append("partly labeled: an author has labeled fewer pairs than were exported.")
    if sum(result["n_complete_queries"].values()) < result["n_queries"]:
        notes.append("incomplete queries: only complete queries enter the ranking metrics.")
    return ["## Notes", "", *(f"- {n}" for n in notes), ""]


def render_report(result: Mapping[str, object]) -> str:
    sections = (_decision, _setup, _authors_section, _judges_section,
                _metrics_section, _fallback_section, _notes)  # fmt: skip
    lines = ["# Human evaluation report", ""]
    for section in sections:
        lines += section(result)
    return "\n".join(lines)


def render_pilot_report(result: Mapping[str, object]) -> str:
    authors = result["authors"]  # type: ignore[index]
    block = result["author_vs_author"]  # type: ignore[index]
    pace = result["pace"]  # type: ignore[index]
    total = result["total_pairs"]  # type: ignore[index]
    lines = [
        "# Human evaluation pilot", "", "## Pilot", "",
        f"- pairs in the slice: {result['n_pairs']}, queries: {result['queries']}",  # type: ignore[index]
    ]  # fmt: skip
    for author in authors:
        median = pace[author]["median_seconds"]
        hours = None if median is None else median * total / SECONDS_PER_HOUR
        lines.append(
            f"- {author}: median {_num(median)} s per pair over {pace[author]['n_timed']} timed pairs; "
            f"projected {NA if hours is None else f'{hours:.1f}'} hours for {total} pairs"
        )
    first, second = authors
    lines += [
        f"- {first} vs {second}: agreement {_pct(block['pct_agree'])}, kappa {_num(block['kappa'])}, n {block['n']}",
        "", "Confusion matrix (rows " + first + ", columns " + second + "):", "",
        *(f"- {first} = {i}: " + ", ".join(map(str, row)) for i, row in enumerate(block["confusion"])),
        "", "## Notes", "",
        "- No judge data is shown on purpose, so that the remaining labeling stays blind.",
        "- Kappa of a slice this small has a wide interval; read it as a rough check only.", "",
    ]  # fmt: skip
    return "\n".join(lines)
