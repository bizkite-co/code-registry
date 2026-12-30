"""Operations shared by the CLI and the TUI.

Callers print or display the values returned here. They do not decide what
to scan, write, or count.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field

from code_registry.agents import AgentResult, apply_agents, checkout, present_docs
from code_registry.index import Catalog, load_catalog
from code_registry.llms import render_documents, render_full, render_llms_txt
from code_registry.paths import (
    config_path,
    data_dir,
    discover_roots,
    display_path,
    load_roots,
    registry_path,
    save_roots,
    source_checkout,
    usages_path,
)
from code_registry.search import format_hits, index_hits, live_hits
from code_registry.usages import Usage, scan_usages


@dataclass(frozen=True)
class SearchReport:
    text: str
    found: bool


@dataclass(frozen=True)
class InitReport:
    created: bool
    config: str
    roots: list[tuple[str, str]]
    catalog_missing: bool
    registry: str


@dataclass(frozen=True)
class UsagesReport:
    path: str
    count: int


@dataclass(frozen=True)
class LlmsReport:
    folder: str
    pages: int
    call_sites: int


@dataclass
class AgentBatch:
    results: list[AgentResult] = field(default_factory=list)
    error: str = ""

    @property
    def summary(self) -> str:
        counts: dict[str, int] = {}
        for result in self.results:
            counts[result.action] = counts.get(result.action, 0) + 1
        return ", ".join(f"{name} {count}" for name, count in sorted(counts.items()))


def prepare() -> None:
    """Create the data folder and move a legacy checkout dump into it once."""
    checkout = source_checkout()
    folder = data_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if checkout is None:
        return
    for name in ("registry.json", "usages.json", "LLMs.txt", "LLMs-full.txt"):
        source = checkout / name
        dest = folder / name
        if source.is_file() and not dest.exists():
            shutil.move(str(source), dest)
    legacy_docs = checkout / "docs" / "llms"
    dest_docs = folder / "docs" / "llms"
    if legacy_docs.is_dir() and not dest_docs.exists():
        dest_docs.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(legacy_docs), dest_docs)
    leftover = checkout / "docs"
    if leftover.is_dir() and not any(leftover.iterdir()):
        leftover.rmdir()


def instance_dir() -> str:
    prepare()
    return str(data_dir())


def init_config(force: bool) -> InitReport:
    prepare()
    registry = str(registry_path())
    missing = not registry_path().is_file()
    if config_path().is_file() and not force:
        return InitReport(False, str(config_path()), load_roots(), missing, registry)
    roots = discover_roots()
    save_roots(roots)
    return InitReport(True, str(config_path()), roots, missing, registry)


def configured_roots() -> list[tuple[str, str]]:
    prepare()
    return load_roots()


def search_catalog(query: str, limit: int, defs_only: bool, uses_only: bool) -> SearchReport:
    prepare()
    show_defs = defs_only or not uses_only
    show_uses = uses_only or not defs_only
    catalog = load_catalog()
    indexed = index_hits(catalog, query) if show_defs else []
    live = live_hits(query, max(limit * 4, limit))
    if not show_defs:
        live = [hit for hit in live if hit.kind == "usage"]
    if not show_uses:
        live = [hit for hit in live if hit.kind == "definition"]
    text = format_hits(indexed, live, query, show_defs, show_uses, limit)
    return SearchReport(text, bool(indexed) or bool(live))


def write_usages() -> UsagesReport:
    prepare()
    usages = scan_usages(load_catalog())
    payload = [
        {
            "tool": usage.tool,
            "project": usage.project,
            "path": usage.path,
            "line": usage.line,
            "text": usage.text,
        }
        for usage in usages
    ]
    usages_path().parent.mkdir(parents=True, exist_ok=True)
    usages_path().write_text(json.dumps(payload, indent=2) + "\n")
    return UsagesReport(str(usages_path()), len(usages))


def _saved_usages() -> list[Usage]:
    raw = json.loads(usages_path().read_text())
    return [Usage(**item) for item in raw]


def write_llms(skip_scan: bool) -> LlmsReport:
    prepare()
    catalog = load_catalog()
    roots = load_roots()
    if skip_scan and usages_path().is_file():
        usages = _saved_usages()
    else:
        usages = scan_usages(catalog)
        write_usages_from(usages)
    docs = render_documents(catalog, usages, roots)
    folder = data_dir()
    docs_dir = folder / "docs" / "llms"
    docs_dir.mkdir(parents=True, exist_ok=True)
    for name, body in docs.items():
        (docs_dir / name).write_text(body)
    (folder / "LLMs.txt").write_text(render_llms_txt())
    (folder / "LLMs-full.txt").write_text(render_full(docs))
    return LlmsReport(str(folder), len(docs), len(usages))


def write_usages_from(usages: list[Usage]) -> None:
    payload = [
        {
            "tool": usage.tool,
            "project": usage.project,
            "path": usage.path,
            "line": usage.line,
            "text": usage.text,
        }
        for usage in usages
    ]
    usages_path().write_text(json.dumps(payload, indent=2) + "\n")


def open_catalog() -> Catalog:
    prepare()
    return load_catalog()


def categories(catalog: Catalog) -> list[str]:
    names = sorted({project.get("category") or "Other" for project in catalog.projects})
    return ["All", *names]


def projects_in(catalog: Catalog, category: str) -> list[dict]:
    projects = list(catalog.projects)
    if category and category != "All":
        projects = [
            project
            for project in projects
            if (project.get("category") or "Other") == category
        ]
    projects.sort(key=lambda project: (project.get("id") or "").lower())
    return projects


def project_by_id(catalog: Catalog, project_id: str) -> dict | None:
    for project in catalog.projects:
        if project.get("id") == project_id:
            return project
    return None


def project_facts(project: dict) -> list[tuple[str, str]]:
    root = checkout(project)
    docs = ", ".join(present_docs(root)) if root else "checkout missing"
    if root and not docs:
        docs = "no AGENTS.md"
    entries = ", ".join(project.get("entries") or []) or "none"
    description = (project.get("description") or "").strip() or "No description"
    return [
        ("description", description[:180]),
        ("path", display_path(project.get("path") or "")),
        ("commands", entries),
        ("docs", docs),
        ("remote", project.get("remote") or "no remote"),
    ]


def _with_this_checkout(projects: list[dict]) -> list[dict]:
    checkout = source_checkout()
    if checkout is None or any(project.get("id") == "code-registry" for project in projects):
        return projects
    return [
        *projects,
        {
            "id": "code-registry",
            "name": "code-registry",
            "description": (
                "Search local tools from the CLI. cr prints command help. cr tui opens the browser."
            ),
            "path": str(checkout),
            "entries": ["cr", "code-registry"],
            "remote": "",
            "category": "Agent and developer tools",
        },
    ]


def run_agents(project_id: str = "", *, dry_run: bool = False) -> AgentBatch:
    prepare()
    projects = _with_this_checkout(list(load_catalog().projects))
    if project_id:
        projects = [project for project in projects if project.get("id") == project_id]
        if not projects:
            return AgentBatch(error=f"No catalog project named {project_id}")
    return AgentBatch([apply_agents(project, dry_run=dry_run) for project in projects])


def apply_selected(projects: list[dict]) -> AgentBatch:
    return AgentBatch([apply_agents(project) for project in projects])
