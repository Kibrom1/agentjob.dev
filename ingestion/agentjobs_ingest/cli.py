"""Command line entry point.

    python -m agentjobs_ingest run [--config sources.yaml] [--dry-run] [--source provider:board]
    python -m agentjobs_ingest validate-config [--config sources.yaml]
    python -m agentjobs_ingest eval collect|score|fetch|compare|import   (see eval/README.md)
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from agentjobs_ingest import classify, evalset
from agentjobs_ingest.config import ConfigError, load_settings, load_sources
from agentjobs_ingest.evalset import EvalError
from agentjobs_ingest.evalstore import EvalStore, fetch_postings
from agentjobs_ingest.http import build_client
from agentjobs_ingest.pipeline import exit_code, run
from agentjobs_ingest.sources import SOURCES
from agentjobs_ingest.supabase import IngestionDatabase

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_DIR / "sources.yaml"
DEFAULT_LABELS = PROJECT_DIR / "eval" / "labels.tsv"
DEFAULT_POSTINGS = PROJECT_DIR / "eval" / "bodies.json"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentjobs-ingest", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    commands = parser.add_subparsers(dest="command", required=True)

    run_cmd = commands.add_parser("run", help="fetch boards and upsert relevant jobs")
    run_cmd.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    run_cmd.add_argument("--dry-run", action="store_true", help="fetch and classify without writing to the database")
    run_cmd.add_argument("--source", action="append", default=[], metavar="PROVIDER:BOARD", help="limit to these sources")
    run_cmd.add_argument("--strict", action="store_true", help="treat unknown boards (404) as failures")
    run_cmd.add_argument("--force-close", action="store_true", help="bypass the mass-close cap (use after confirming a large drop is real)")
    run_cmd.add_argument("--output", type=Path, help="also write the JSON summary to this file")

    validate_cmd = commands.add_parser("validate-config", help="check the sources file and exit")
    validate_cmd.add_argument("--config", type=Path, default=DEFAULT_CONFIG)

    _add_eval_commands(commands.add_parser("eval", help="score the relevance filter and teach it from rejections"))
    return parser


def _add_eval_commands(parser: argparse.ArgumentParser) -> None:
    files = argparse.ArgumentParser(add_help=False)
    files.add_argument("--postings", type=Path, default=DEFAULT_POSTINGS, help="local posting text file (never commit it)")
    labels = argparse.ArgumentParser(add_help=False)
    labels.add_argument("--labels", type=Path, default=DEFAULT_LABELS)

    commands = parser.add_subparsers(dest="eval_command", required=True)
    commands.add_parser("collect", parents=[files, labels], help='label "not relevant" rejections 0, store their text, then score')
    commands.add_parser("score", parents=[files, labels], help="precision, recall and every wrong result")
    commands.add_parser("fetch", parents=[files], help="download the posting text with EVAL_DATABASE_URL")
    commands.add_parser("import", parents=[files], help="one-time upload of the local posting text; overwrites nothing")
    compare_cmd = commands.add_parser("compare", parents=[files, labels], help="fail when a change makes the filter worse than its base")
    compare_cmd.add_argument("--classifier", type=Path, default=Path(classify.__file__), help="the changed classify.py")
    compare_cmd.add_argument("--base-classifier", type=Path, required=True, help="the base branch's classify.py")
    compare_cmd.add_argument("--base-labels", type=Path, help="the base branch's labels.tsv; leave out when it has none")


def _eval_collect(args: argparse.Namespace) -> int:
    labels = evalset.read_labels(args.labels)
    store = EvalStore(load_settings())
    try:
        plan = evalset.plan_collection(labels, store.rejections(), store.collected_jobs())
        labelled = [*plan.added, *plan.settled]
        if labelled:
            # Text first, label second: an interrupted run leaves text without a
            # label, which the next run completes, never a label without text.
            store.save_rejections(labelled)
            labels = evalset.apply_collection(labels, plan)
            evalset.write_labels(args.labels, labels)
        postings = store.postings()
    finally:
        store.close()

    # Merged, not replaced: before `eval import` the local file is the only copy.
    local = evalset.read_postings(args.postings) if args.postings.exists() else {}
    if {**local, **postings} != local:
        evalset.write_postings(args.postings, {**local, **postings})

    for heading, titles in (
        ("Added as 0", [(item.title, item.posting_id) for item in plan.added]),
        ("Changed from ? to 0", [(item.title, item.posting_id) for item in plan.settled]),
        ("Conflict: rejected as not relevant but labelled 1; label left alone", [(item.title, item.posting_id) for item in plan.conflicts]),
        ("Not added: department never recorded, so the text cannot be rebuilt", [(item.title, item.posting_id) for item in plan.without_department]),
        ("Rejection no longer stands; remove the label if it is wrong", [(row.title, row.id) for row in plan.withdrawn]),
    ):
        if titles:
            print(f"{heading} ({len(titles)}):")
            print("\n".join(f"  {title}  [{posting_id}]" for title, posting_id in titles))
            print()
    if not labelled:
        print("No new rejections to add.\n")

    print(evalset.format_score(evalset.score(classify.assess_relevance, labels, postings)))
    return 0


def _eval_score(args: argparse.Namespace) -> int:
    labels, postings = evalset.read_labels(args.labels), evalset.read_postings(args.postings)
    print(evalset.format_score(evalset.score(classify.assess_relevance, labels, postings)))
    return 0


def _eval_fetch(args: argparse.Namespace) -> int:
    database_url = os.environ.get("EVAL_DATABASE_URL", "").strip()
    if not database_url:
        raise ConfigError(
            "EVAL_DATABASE_URL is not set, so the posting text cannot be read. "
            "Pull requests from forks never receive it; the owner has to run this check from a branch in the repository."
        )
    postings = fetch_postings(database_url)
    evalset.write_postings(args.postings, postings)
    print(f"{len(postings)} postings downloaded")
    return 0


def _eval_import(args: argparse.Namespace) -> int:
    postings = evalset.read_postings(args.postings)
    store = EvalStore(load_settings())
    try:
        added = store.add_missing(postings)
    finally:
        store.close()
    print(f"{added} postings added, {len(postings) - added} already stored")
    return 0


def _eval_compare(args: argparse.Namespace) -> int:
    result = evalset.compare(
        evalset.load_classifier(args.base_classifier),
        evalset.load_classifier(args.classifier),
        evalset.read_labels(args.base_labels) if args.base_labels else [],
        evalset.read_labels(args.labels),
        evalset.read_postings(args.postings),
    )
    print(evalset.format_comparison(result))
    return 1 if result.drops else 0


EVAL_COMMANDS = {
    "collect": _eval_collect,
    "score": _eval_score,
    "fetch": _eval_fetch,
    "import": _eval_import,
    "compare": _eval_compare,
}


def _run_eval(args: argparse.Namespace) -> int:
    """0 = success, 1 = a worse filter or an eval set that cannot be scored, 2 = missing settings."""
    try:
        return EVAL_COMMANDS[args.eval_command](args)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    except EvalError as exc:
        print(f"eval error: {exc}", file=sys.stderr)
        return 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    if args.command == "eval":
        return _run_eval(args)

    try:
        sources = load_sources(args.config)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2

    if args.command == "validate-config":
        print(f"{len(sources)} sources OK")
        return 0

    if args.source:
        wanted = set(args.source)
        unknown = wanted - {source.source_name for source in sources}
        if unknown:
            print(f"unknown source(s): {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        sources = [source for source in sources if source.source_name in wanted]

    database: IngestionDatabase | None = None
    if not args.dry_run:
        try:
            database = IngestionDatabase(load_settings())
        except ConfigError as exc:
            print(f"config error: {exc}", file=sys.stderr)
            return 2

    try:
        with build_client() as client:
            reports = run(sources, SOURCES, client, database, force_close=args.force_close)
    finally:
        if database is not None:
            database.close()

    summary = {
        "dry_run": args.dry_run,
        "sources": [report.to_dict() for report in reports],
        "totals": {
            "fetched": sum(report.fetched for report in reports),
            "relevant": sum(report.relevant for report in reports),
            "failed_sources": sum(report.status in {"fetch_failed", "db_failed", "close_skipped"} for report in reports),
        },
    }
    text = json.dumps(summary, indent=2, default=str)
    print(text)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    return exit_code(reports, strict=args.strict)
