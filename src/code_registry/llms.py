"""Render LLMs.txt and the full companion from the catalog and usage scan."""

from __future__ import annotations

from collections import defaultdict

from code_registry.index import Catalog, tool_label
from code_registry.paths import RELATED_JOBS, display_path
from code_registry.usages import Usage

INTRO = (
    "Local catalog of reusable code tools on this machine. "
    "Repo trees and shell configs are separate roots, so a helper that lives only "
    "on Windows is still visible when the search runs from Linux."
)


def render_search_doc(roots: list[tuple[str, str]]) -> str:
    lines = [
        "# Search all locations",
        "",
        "`cr search` reads the roots in the instance config and scans them in one pass.",
        "",
    ]
    if roots:
        for label, path in roots:
            lines.append(f"- `{label}`: `{display_path(path)}`")
    else:
        lines.append("No roots are configured yet. Run `cr init`.")
    lines.extend(
        [
            "",
            (
                "The instance config, catalog, and these pages live in the app data "
                "folder (`cr path`), not in the git checkout."
            ),
            "",
            "```bash",
            "cr search op-hello",
            "cr search hcopy --defs",
            "cr search verkit --uses",
            "```",
            "",
            (
                "Catalog matches come from `registry.json` (command name, purpose, project). "
                "Disk matches come from one `rg` over the configured roots. A line is a "
                "definition when it declares a shell function, a Python function, or a "
                "script entry. Every other token hit is a usage."
            ),
            "",
            (
                "`cr search` still accepts short noisy names such as `gs` and `op`. The usage "
                "snapshot linked from `LLMs.txt` leaves those names out, because a bulk scan "
                "of them is not a list of callers."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def render_documents(
    catalog: Catalog,
    usages: list[Usage],
    roots: list[tuple[str, str]] | None = None,
) -> dict[str, str]:
    return {
        "search.md": render_search_doc(roots or []),
        "overlaps.md": _overlaps(catalog),
        "shared-commands.md": _commands(catalog),
        "usages-by-repo.md": _by_repo(usages),
        "usages-by-tool.md": _by_tool(catalog, usages),
    }


def render_llms_txt() -> str:
    return "\n".join(
        [
            "# Code registry",
            "",
            f"> {INTRO}",
            "",
            "Search every location before adding another copy of a helper:",
            "",
            "```bash",
            "cr search <name>",
            "make search q=<name>",
            "```",
            "",
            (
                "Regenerate this file and `LLMs-full.txt` with `cr llms` after the catalog "
                "or the call sites change."
            ),
            "",
            "## Search",
            "",
            (
                "- [Search all locations](docs/llms/search.md): One command across WSL repos, "
                "Windows repos, bash config, and PowerShell config."
            ),
            "",
            "## Overlaps",
            "",
            (
                "- [Same name, more than one place](docs/llms/overlaps.md): Commands and "
                "functions that already exist in more than one tree, plus jobs that are "
                "split across different names."
            ),
            "",
            "## Commands",
            "",
            (
                "- [Reusable commands](docs/llms/shared-commands.md): Bash bin, PowerShell bin, "
                "profile functions, and installable repo commands worth calling from another "
                "project."
            ),
            "",
            "## Usages",
            "",
            (
                "- [Usages by repository](docs/llms/usages-by-repo.md): Shared tools each "
                "authored repo and shell config actually references."
            ),
            (
                "- [Usages by tool](docs/llms/usages-by-tool.md): Call sites for each reusable "
                "name, outside the file that defines it."
            ),
            "",
        ]
    )


def render_full(docs: dict[str, str]) -> str:
    order = [
        "search.md",
        "overlaps.md",
        "shared-commands.md",
        "usages-by-repo.md",
        "usages-by-tool.md",
    ]
    parts = [
        "# Code registry",
        "",
        f"> {INTRO}",
        "",
        "This is the full text behind `LLMs.txt`. The short file links here section by section.",
        "",
    ]
    for name in order:
        body = docs[name].strip()
        # The section files repeat an H1. Demote it so the full file has one title.
        if body.startswith("# "):
            body = "#" + body
        parts.append(body)
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


def _readable(purpose: str) -> str:
    text = " ".join((purpose or "").split())
    if sum(character.isalnum() for character in text) < 3:
        return ""
    if len(text) > 220:
        return text[:217] + "..."
    return text


def _overlaps(catalog: Catalog) -> str:
    lines = [
        "# Same name, more than one place",
        "",
        (
            "These names are already defined in more than one location. "
            "Prefer the existing command over a new copy."
        ),
        "",
    ]
    overlaps = catalog.overlaps()
    if not overlaps:
        lines.append("No duplicated names in the current catalog.")
    for name, tools in overlaps:
        lines.append(f"## {name}")
        lines.append("")
        for tool in tools:
            purpose = _readable(tool.purpose)
            purpose = f": {purpose}" if purpose else ""
            lines.append(f"- {tool_label(tool)}{purpose}")
        lines.append("")
    known = {tool.name for tool in catalog.tools}
    known_lower = {tool.key for tool in catalog.tools}
    lines.append("## Related jobs under different names")
    lines.append("")
    lines.append(
        "Grouped from the catalog by what the command does. "
        "A name is listed only when it is present."
    )
    lines.append("")
    for title, names in RELATED_JOBS:
        present = [name for name in names if name in known or name.lower() in known_lower]
        # Keep the original spelling from the catalog when the case differs.
        spelled = []
        for name in present:
            match = next((tool.name for tool in catalog.tools if tool.key == name.lower()), name)
            if match not in spelled:
                spelled.append(match)
        if len(spelled) < 2:
            continue
        lines.append(f"- **{title}**: " + ", ".join(f"`{name}`" for name in spelled))
    lines.append("")
    return "\n".join(lines)


def _commands(catalog: Catalog) -> str:
    lines = [
        "# Reusable commands",
        "",
        (
            "Installable repo commands and shell helpers that another project can call. "
            "Profile functions that only rename `ls` or `git` are in the machine-readable "
            "catalog, and the noisy ones are omitted here."
        ),
        "",
    ]
    groups: dict[str, list] = defaultdict(list)
    for tool in catalog.reusable():
        groups[tool.kind].append(tool)
    # reusable() keeps one record per name. Show that record's kind only.
    order = [
        "repo-command",
        "bash-bin",
        "powershell-bin",
        "bash-function",
        "powershell-function",
    ]
    titles = {
        "repo-command": "Installable commands from repos",
        "bash-bin": "Bash bin",
        "powershell-bin": "PowerShell bin",
        "bash-function": "Bash profile functions",
        "powershell-function": "PowerShell profile functions",
    }
    for kind in order:
        items = groups.get(kind) or []
        if not items:
            continue
        lines.append(f"## {titles[kind]}")
        lines.append("")
        seen: set[str] = set()
        for tool in sorted(items, key=lambda item: item.name.lower()):
            if tool.name in seen and kind != "repo-command":
                continue
            seen.add(tool.name)
            purpose = _readable(tool.purpose)
            where = display_path(tool.path)
            project = f" ({tool.project})" if tool.project else ""
            detail = f": {purpose}" if purpose else ""
            lines.append(f"- `{tool.name}`{project} `{where}`{detail}")
        lines.append("")
    return "\n".join(lines)


def _by_repo(usages: list[Usage]) -> str:
    lines = [
        "# Usages by repository",
        "",
        (
            "Call sites of reusable tools. The file that defines the tool is omitted, and a "
            "second checkout of the same line is omitted. Each repository shows at most 8 "
            "lines per tool."
        ),
        "",
    ]
    grouped: dict[str, list[Usage]] = defaultdict(list)
    for usage in usages:
        grouped[usage.project].append(usage)
    if not grouped:
        lines.append("No external call sites found.")
        lines.append("")
        return "\n".join(lines)
    for project in sorted(grouped, key=str.lower):
        lines.append(f"## {project}")
        lines.append("")
        by_tool: dict[str, list[Usage]] = defaultdict(list)
        for usage in grouped[project]:
            by_tool[usage.tool].append(usage)
        for tool in sorted(by_tool, key=str.lower):
            lines.append(f"- `{tool}`")
            for usage in by_tool[tool]:
                lines.append(f"  - `{usage.path}:{usage.line}` {usage.text}")
        lines.append("")
    return "\n".join(lines)


def _by_tool(catalog: Catalog, usages: list[Usage]) -> str:
    lines = [
        "# Usages by tool",
        "",
        (
            "Where each shareable name is referenced outside its own definition. Names that "
            "match ordinary shell words are omitted from this scan. Use `cr search <name>` "
            "for those."
        ),
        "",
    ]
    grouped: dict[str, list[Usage]] = defaultdict(list)
    for usage in usages:
        grouped[usage.tool].append(usage)
    scanned = [tool.name for tool in catalog.shareable()]
    for name in sorted(grouped, key=str.lower):
        lines.append(f"## {name}")
        lines.append("")
        for usage in grouped[name]:
            lines.append(f"- `{usage.project}` `{usage.path}:{usage.line}` {usage.text}")
        lines.append("")
    quiet = [name for name in scanned if name not in grouped]
    lines.append("## No external callers in this scan")
    lines.append("")
    if quiet:
        lines.append(", ".join(f"`{name}`" for name in sorted(quiet, key=str.lower)))
    else:
        lines.append("Every scanned name has at least one external reference.")
    lines.append("")
    return "\n".join(lines)
