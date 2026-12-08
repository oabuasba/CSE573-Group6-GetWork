"""The skill-difficulty command: plan (offline), rate (user-run model calls) and export."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from getwork import paths
from getwork.difficulty import export, runner
from getwork.difficulty.batches import MAX_BATCH_SKILLS
from getwork.difficulty.rate import DEFAULT_MAX_TOKENS, RateConfig
from getwork.llm import factory as llm_factory
from getwork.llm.client import FatalLLMError, LLMClient, redact_secrets
from getwork.llm.settings import ConfigError
from getwork.taxonomy import cli_common
from getwork.taxonomy.model import Taxonomy, load_taxonomy

EXIT_OK, EXIT_FAILED_BATCHES, EXIT_USAGE, EXIT_FATAL = 0, 1, 2, 3
USER_RUN_VAR: str = "USER_RUN_VOYAGER"
TAXONOMY_FILE: str = "taxonomy.json"
REASONING_CHOICES: list[str] = ["none", "low", "medium", "high", "omit"]
GATE_MESSAGE: str = ("skill-difficulty rate makes real model calls and is user-run only; "
                     "set USER_RUN_VOYAGER=1 yourself (run skill-difficulty plan first)")
SECRET_ENV_VAR = "VOYAGER_API_KEY"
LOCAL_BACKEND = "local"
# Same defaults as taxonomy name: "none" on Voyager, omitted on a local server.
VOYAGER_REASONING_EFFORT = "none"


def _add_plan_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("plan", help="print the batches and call counts; sends nothing")
    parser.add_argument("--max-batch", type=cli_common.positive_int, default=MAX_BATCH_SKILLS)
    parser.add_argument("--model", default=None, help="only echoed in the plan")


def _add_rate_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("rate", help=f"rate every taxonomy skill (needs {USER_RUN_VAR}=1)")
    parser.add_argument("--max-batch", type=cli_common.positive_int, default=MAX_BATCH_SKILLS)
    parser.add_argument("--max-tokens", type=cli_common.positive_int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--reasoning-effort", choices=REASONING_CHOICES, default=None)
    parser.add_argument("--force", action="store_true")
    llm_factory.add_llm_args(parser)


def _add_export_parser(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("export", help="write the ratings CSV and the spot-check sample")
    parser.add_argument("--per-cluster", type=cli_common.positive_int,
                        default=export.DEFAULT_PER_CLUSTER)
    parser.add_argument("--seed", type=int, default=export.DEFAULT_SEED)
    parser.add_argument("--force", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="skill-difficulty",
                                     description="Rate taxonomy skills by difficulty.")
    sub = parser.add_subparsers(dest="command", required=True)
    _add_plan_parser(sub)
    _add_rate_parser(sub)
    _add_export_parser(sub)
    for p in sub.choices.values():
        p.add_argument("--artifacts-dir", type=Path, default=paths.DEFAULT_ARTIFACTS_DIR,
                       help="the run folder itself, for example artifacts_trial/v6")
    return parser


def _load_tree_taxonomy(root: Path) -> Taxonomy:
    path = paths.taxonomy_dir(root) / TAXONOMY_FILE
    if not path.exists():
        raise FileNotFoundError(
            f"taxonomy file not found: {path} (pass the run folder itself, "
            "for example artifacts_trial/v6)"
        )
    return load_taxonomy(path)


def _run_plan(args: argparse.Namespace) -> int:
    root = args.artifacts_dir
    plan = runner.make_plan(_load_tree_taxonomy(root), root=root, max_batch=args.max_batch,
                            model=args.model)
    print(json.dumps(plan, ensure_ascii=False))
    print(
        f"plan: {plan['calls']} model calls (one per batch), at most {plan['max_calls']} with "
        f"validation retries, {plan['n_skills']} skills; no call was made",
        file=sys.stderr,
    )
    return EXIT_OK


def _reasoning_effort(args: argparse.Namespace, backend: str) -> str | None:
    if args.reasoning_effort is not None:
        return None if args.reasoning_effort == "omit" else args.reasoning_effort
    return None if backend == LOCAL_BACKEND else VOYAGER_REASONING_EFFORT


def _rate_config(args: argparse.Namespace, bundle: llm_factory.ClientBundle,
                 extra_body: dict | None) -> RateConfig:
    return RateConfig(
        model=bundle.model,
        backend=bundle.backend,
        max_tokens=args.max_tokens,
        reasoning_effort=_reasoning_effort(args, bundle.backend),
        extra_body=extra_body,
    )


@dataclass(frozen=True)
class _RunContext:
    """What rate needs from main's keyword arguments."""

    llm_client: LLMClient | None
    environ: Mapping[str, str]
    sleep: Callable[[float], None]
    now: Callable[[], datetime]


def _run_rate(args: argparse.Namespace, run: _RunContext) -> int:
    if run.environ.get(USER_RUN_VAR) != "1":
        print(f"error: {GATE_MESSAGE}", file=sys.stderr)
        return EXIT_USAGE
    extra_body = llm_factory.parse_extra_body(args.extra_body)
    bundle = llm_factory.make_client(
        backend=args.backend,
        model=args.model,
        env_file=Path(args.env_file),
        environ=run.environ,
        client=run.llm_client,
    )
    cfg = _rate_config(args, bundle, extra_body)
    root = args.artifacts_dir
    tax = _load_tree_taxonomy(root)
    secrets = [*bundle.secrets, run.environ.get(SECRET_ENV_VAR, "")]
    try:
        code, summary = runner.rate_tree(
            root=root, tax=tax, client=bundle.client, cfg=cfg, secrets=secrets,
            max_batch=args.max_batch, force=args.force, now=run.now(), sleep=run.sleep,
        )
    except FatalLLMError as exc:
        print(f"error: {redact_secrets(str(exc), secrets)}", file=sys.stderr)
        return EXIT_FATAL
    print(json.dumps(summary, ensure_ascii=False))
    return EXIT_FAILED_BATCHES if code else EXIT_OK


def _run_export(args: argparse.Namespace) -> int:
    result = export.export_files(args.artifacts_dir, per_cluster=args.per_cluster,
                                 seed=args.seed, force=args.force)
    print(json.dumps(result, ensure_ascii=False))
    return EXIT_OK


def _error(message: str, environ: Mapping[str, str]) -> int:
    text = redact_secrets(message, [environ.get(SECRET_ENV_VAR, "")])
    print(f"error: {text}", file=sys.stderr)
    return EXIT_USAGE


def _parse(argv: list[str] | None) -> argparse.Namespace | int:
    try:
        return build_parser().parse_args(argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else EXIT_USAGE


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def main(argv: list[str] | None = None, *, llm_client: LLMClient | None = None,
         environ: Mapping[str, str] | None = None, sleep: Callable[[float], None] = time.sleep,
         now: Callable[[], datetime] | None = None) -> int:
    """Exit codes: 0 ok; 1 rate finished with failed batches (file written); 2 usage, gate,
    config or input error; 3 fatal LLM error."""
    args = _parse(argv)
    if isinstance(args, int):
        return args
    environ = os.environ if environ is None else environ
    run = _RunContext(llm_client=llm_client, environ=environ, sleep=sleep, now=now or _utc_now)
    try:
        if args.command == "plan":
            return _run_plan(args)
        if args.command == "rate":
            return _run_rate(args, run)
        return _run_export(args)
    except KeyError as exc:
        return _error(f"an input file is missing the key {exc}", environ)
    except (ConfigError, OSError, ValueError) as exc:
        return _error(str(exc), environ)


if __name__ == "__main__":
    raise SystemExit(main())
