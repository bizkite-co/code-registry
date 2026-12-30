"""Load registry.json into tool records and overlap groups."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from code_registry.paths import (
    NOISE,
    RELATED_JOBS,
    USAGE_SKIP,
    display_path,
    registry_path,
    to_scan_path,
)


@dataclass(frozen=True)
class Tool:
    name: str
    kind: str
    path: str
    purpose: str
    host: str
    project: str = ""

    @property
    def key(self) -> str:
        return self.name.lower()


@dataclass
class Catalog:
    tools: list[Tool]
    projects: list[dict] = field(default_factory=list)

    def by_key(self) -> dict[str, list[Tool]]:
        grouped: dict[str, list[Tool]] = {}
        for tool in self.tools:
            grouped.setdefault(tool.key, []).append(tool)
        return grouped

    def overlaps(self) -> list[tuple[str, list[Tool]]]:
        """Names defined in more than one place."""
        found = []
        for _key, tools in self.by_key().items():
            places = {(tool.kind, tool.path) for tool in tools}
            if len(places) > 1:
                found.append((tools[0].name, tools))
        found.sort(key=lambda item: item[0].lower())
        return found

    def reusable(self) -> list[Tool]:
        """Commands another repo can call, one record per name.

        Profile functions are included when they duplicate a command, share a
        job with one, or already use a hyphenated name. One-off PowerShell
        helpers stay in the catalog for `cr search` and out of the usage doc.
        """
        related = {name.lower() for _title, names in RELATED_JOBS for name in names}
        overlap_keys = {name.lower() for name, _tools in self.overlaps()}
        seen: set[str] = set()
        chosen: list[Tool] = []
        for tool in self.tools:
            if tool.key in NOISE or tool.key in USAGE_SKIP or tool.name.endswith(".json"):
                continue
            if tool.kind in {"bash-function", "powershell-function"}:
                hyphenated = "-" in tool.name or "_" in tool.name
                if tool.key not in overlap_keys and tool.key not in related and not hyphenated:
                    continue
            elif len(tool.name) < 2:
                continue
            if tool.key in seen:
                continue
            seen.add(tool.key)
            chosen.append(tool)
        chosen.sort(key=lambda tool: (-len(tool.name), tool.name.lower()))
        return chosen

    def shareable(self) -> list[Tool]:
        """Names the usage scan looks for. Longest first so `op-hello` wins over `op`."""
        return self.reusable()

    def project_roots(self) -> list[tuple[str, str]]:
        """Project id and WSL path, longest path first for attribution."""
        roots: list[tuple[str, str]] = []
        for project in self.projects:
            roots.append((project["id"], to_scan_path(project["path"])))
            for extra in project.get("also_checked_out") or []:
                roots.append((project["id"], to_scan_path(extra["path"])))
        roots.sort(key=lambda item: len(item[1]), reverse=True)
        return roots


def _stem(filename: str) -> str:
    for suffix in (".ps1", ".py", ".cmd", ".sh", ".bash"):
        if filename.endswith(suffix):
            return filename[: -len(suffix)]
    return filename


def load_catalog(path=None) -> Catalog:
    raw = json.loads((path or registry_path()).read_text())
    tools: list[Tool] = []
    for item in raw.get("bash_bin") or []:
        tools.append(
            Tool(
                name=item["name"],
                kind="bash-bin",
                path=item["path"],
                purpose=item.get("purpose") or "",
                host="wsl",
            )
        )
    for item in raw.get("powershell_bin") or []:
        tools.append(
            Tool(
                name=_stem(item["name"]),
                kind="powershell-bin",
                path=item["path"],
                purpose=item.get("purpose") or "",
                host="windows",
            )
        )
    for item in raw.get("bash_functions") or []:
        tools.append(
            Tool(
                name=item["name"],
                kind="bash-function",
                path=str(item.get("file") or "functions.sh"),
                purpose=item.get("purpose") or "",
                host="wsl",
            )
        )
    for item in raw.get("powershell_functions") or []:
        tools.append(
            Tool(
                name=item["name"],
                kind="powershell-function",
                path=item.get("file") or "",
                purpose=item.get("hint") or "",
                host="windows",
            )
        )
    projects = list(raw.get("projects") or [])
    for project in projects:
        for entry in project.get("entries") or []:
            tools.append(
                Tool(
                    name=entry,
                    kind="repo-command",
                    path=project["path"],
                    purpose=project.get("description") or "",
                    host=project.get("host") or "",
                    project=project["id"],
                )
            )
    return Catalog(tools=tools, projects=projects)


def tool_label(tool: Tool) -> str:
    place = display_path(tool.path)
    if tool.project:
        return f"{tool.kind} {tool.name} ({tool.project}) @ {place}"
    return f"{tool.kind} {tool.name} @ {place}"
