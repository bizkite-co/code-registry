"""Search tool definitions and call sites across every configured root."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

from code_registry.index import Catalog, Tool
from code_registry.match import is_definition, is_own_file
from code_registry.paths import RG_GLOBS, display_path, existing_roots


@dataclass(frozen=True)
class Hit:
    kind: str
    root: str
    path: str
    line: int
    text: str
    tool: Tool | None = None


def index_hits(catalog: Catalog, query: str) -> list[Hit]:
    needle = query.lower()
    hits: list[Hit] = []
    for tool in catalog.tools:
        haystack = f"{tool.name}\n{tool.purpose}\n{tool.project}".lower()
        if needle in haystack:
            hits.append(
                Hit(
                    kind="index",
                    root=tool.host or tool.kind,
                    path=tool.path,
                    line=0,
                    text=tool.purpose,
                    tool=tool,
                )
            )
    return hits


def live_hits(query: str, limit: int) -> list[Hit]:
    roots = existing_roots()
    if not roots or not query.strip():
        return []
    command = [
        "rg",
        "-n",
        "--no-heading",
        "-F",
        "-w",
        "--max-columns",
        "240",
        "--max-count",
        "20",
        "--max-filesize",
        "512K",
        query,
    ]
    for glob in RG_GLOBS:
        command.extend(["--glob", glob])
    command.extend(path for _, path in roots)
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode not in (0, 1):
        raise RuntimeError(completed.stderr.strip() or "rg failed")
    label_by_path = sorted(roots, key=lambda item: len(item[1]), reverse=True)
    hits: list[Hit] = []
    for raw in completed.stdout.splitlines():
        parsed = _parse_rg_line(raw)
        if parsed is None:
            continue
        path, number, text = parsed
        root = _root_label(path, label_by_path)
        own_file = is_own_file(path, query)
        if own_file and not is_definition(text, query):
            continue
        kind = "definition" if own_file or is_definition(text, query) else "usage"
        hits.append(Hit(kind=kind, root=root, path=path, line=number, text=text.strip()))
        if len(hits) >= limit:
            break
    return hits


def _parse_rg_line(raw: str) -> tuple[str, int, str] | None:
    """Parse `path:line:text` from rg --no-heading. Paths here have no colon."""
    path, separator, rest = raw.partition(":")
    if not separator:
        return None
    number, separator, text = rest.partition(":")
    if not separator or not number.isdigit():
        return None
    return path, int(number), text


def _root_label(path: str, roots: list[tuple[str, str]]) -> str:
    for label, root in roots:
        if path == root or path.startswith(root.rstrip("/") + "/"):
            return label
    return "other"


def format_hits(
    index: list[Hit],
    live: list[Hit],
    query: str,
    show_defs: bool,
    show_uses: bool,
    limit: int = 80,
) -> str:
    lines: list[str] = []
    if show_defs:
        lines.append(f"Catalog matches for {query!r}: {len(index)}")
        for hit in index[:limit]:
            tool = hit.tool
            assert tool is not None
            project = f" [{tool.project}]" if tool.project else ""
            purpose = f" — {tool.purpose}" if tool.purpose else ""
            lines.append(f"  {tool.kind}{project} {tool.name}")
            lines.append(f"    {display_path(tool.path)}{purpose}")
        definitions = [hit for hit in live if hit.kind == "definition"]
        lines.append("")
        lines.append(f"Definitions on disk: {len(definitions)}")
        for hit in definitions[:limit]:
            lines.append(f"  {hit.root} {display_path(hit.path)}:{hit.line}")
            lines.append(f"    {hit.text}")
    if show_uses:
        usages = [hit for hit in live if hit.kind == "usage"]
        if show_defs:
            lines.append("")
        lines.append(f"Usages on disk: {len(usages)}")
        for hit in usages[:limit]:
            lines.append(f"  {hit.root} {display_path(hit.path)}:{hit.line}")
            lines.append(f"    {hit.text}")
    if not lines:
        lines.append(f"No matches for {query!r}.")
    return "\n".join(lines)
