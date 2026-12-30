"""Argument parsing and printing. Operations live in code_registry.core."""

from __future__ import annotations

import argparse
import sys

from code_registry.core import (
    InitReport,
    LlmsReport,
    SearchReport,
    UsagesReport,
    configured_roots,
    init_config,
    instance_dir,
    run_agents,
    search_catalog,
    write_llms,
    write_usages,
)


def build_parser() -> tuple[argparse.ArgumentParser, dict[str, argparse.ArgumentParser]]:
    parser = argparse.ArgumentParser(
        prog="cr",
        description="Search reusable tools across the configured repo and shell roots.",
    )
    sub = parser.add_subparsers(dest="command", metavar="command")
    commands: dict[str, argparse.ArgumentParser] = {}

    search = sub.add_parser("search", help="Search definitions and usages in every root")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=80)
    search.add_argument("--defs", action="store_true", help="Catalog matches and definitions only")
    search.add_argument("--uses", action="store_true", help="Call sites only")
    commands["search"] = search

    commands["path"] = sub.add_parser("path", help="Print the app data directory")
    init = sub.add_parser("init", help="Discover roots and write config.json")
    init.add_argument(
        "--force",
        action="store_true",
        help="Replace config.json with a fresh discovery",
    )
    commands["init"] = init

    commands["roots"] = sub.add_parser("roots", help="Print the configured search roots")
    commands["tui"] = sub.add_parser("tui", help="Open the Miller-column browser")

    agents = sub.add_parser("agents", help="Write or extend AGENTS.md in catalog checkouts")
    agents.add_argument("--dry-run", action="store_true", help="Report actions without writing")
    agents.add_argument("--project", default="", help="Only this catalog id")
    commands["agents"] = agents

    commands["usages"] = sub.add_parser("usages", help="Rescan call sites and write usages.json")
    generate = sub.add_parser("llms", help="Write LLMs.txt, LLMs-full.txt, and docs/llms")
    generate.add_argument(
        "--skip-scan",
        action="store_true",
        help="Reuse usages.json instead of scanning",
    )
    commands["llms"] = generate
    return parser, commands


def full_help(parser: argparse.ArgumentParser, commands: dict[str, argparse.ArgumentParser]) -> str:
    parts = [parser.format_help().rstrip()]
    for name in commands:
        parts.append(commands[name].format_help().rstrip())
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser, commands = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        print(full_help(parser, commands), end="")
        return 0
    if args.command == "path":
        print(instance_dir())
        return 0
    if args.command == "init":
        return _print_init(init_config(args.force))
    if args.command == "roots":
        for label, path in configured_roots():
            print(f"{label}\t{path}")
        return 0
    if args.command == "search":
        return _print_search(search_catalog(args.query, args.limit, args.defs, args.uses))
    if args.command == "tui":
        from code_registry.core import open_catalog
        from code_registry.tui import MillerApp

        MillerApp(open_catalog()).run()
        return 0
    if args.command == "agents":
        batch = run_agents(args.project, dry_run=args.dry_run)
        if batch.error:
            print(batch.error)
            return 1
        prefix = "dry-run: " if args.dry_run else ""
        for result in batch.results:
            if result.action != "unchanged":
                print(f"{result.action:10} {result.project}  {result.path}")
        print(f"{prefix}{batch.summary}")
        return 0
    if args.command == "usages":
        return _print_usages(write_usages())
    if args.command == "llms":
        return _print_llms(write_llms(args.skip_scan))
    return 2


def _print_init(report: InitReport) -> int:
    if report.created:
        print(f"Wrote {report.config}")
    else:
        print(f"Config already exists at {report.config}")
    for label, path in report.roots:
        print(f"{label}\t{path}")
    if report.catalog_missing:
        print(f"No catalog yet at {report.registry}")
    return 0


def _print_search(report: SearchReport) -> int:
    print(report.text)
    return 0 if report.found else 1


def _print_usages(report: UsagesReport) -> int:
    print(f"Wrote {report.count} call sites to {report.path}")
    return 0


def _print_llms(report: LlmsReport) -> int:
    print(f"Wrote {report.folder}/LLMs.txt")
    print(f"Wrote {report.folder}/LLMs-full.txt")
    print(f"{report.pages} linked pages, {report.call_sites} call sites")
    return 0


if __name__ == "__main__":
    sys.exit(main())
