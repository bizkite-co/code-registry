"""Write or extend AGENTS.md in a checkout.

AGENTS.md is the file coding agents load from a repository. llms.txt is a
website index, so this tool keeps that name for the machine catalog and does
not add a second llms.txt to every repo.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from code_registry.paths import to_scan_path

START = "<!-- code-registry:start -->"
END = "<!-- code-registry:end -->"
DOC_NAMES = ("AGENTS.md", "CLAUDE.md", "AGENT.md", "llms.txt", "LLMs.txt")


@dataclass(frozen=True)
class AgentResult:
    project: str
    path: str
    action: str
    detail: str


def checkout(project: dict) -> Path | None:
    raw = project.get("path") or ""
    if not raw:
        return None
    path = Path(to_scan_path(raw))
    if path.is_dir():
        return path
    return None


def present_docs(root: Path) -> list[str]:
    return [name for name in DOC_NAMES if (root / name).is_file()]


def discover_commands(root: Path) -> list[str]:
    """Commands that are written down in the project files. Nothing invented."""
    found: list[str] = []
    makefile = root / "Makefile"
    if makefile.is_file():
        for line in makefile.read_text(errors="replace").splitlines():
            match = re.match(r"^([A-Za-z0-9_-]+):.*?##\s*(.+)$", line)
            if match:
                found.append(f"`make {match.group(1)}` — {match.group(2).strip()}")
    project = root / "pyproject.toml"
    if project.is_file():
        text = project.read_text(errors="replace")
        scripts = re.search(r"(?ms)^\[project\.scripts\](.*?)(?:\n\[|\Z)", text)
        if scripts:
            for line in scripts.group(1).splitlines():
                match = re.match(r'\s*([A-Za-z0-9_.-]+)\s*=\s*"([^"]+)"', line)
                if match:
                    found.append(f"`{match.group(1)}` — `{match.group(2)}`")
        if (root / "tests").is_dir() or "pytest" in text:
            found.append("`uv run pytest`")
    package = root / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(package.read_text(errors="replace")).get("scripts") or {}
        except json.JSONDecodeError:
            scripts = {}
        for name in ("dev", "start", "test", "lint", "build"):
            if name in scripts:
                found.append(f"`npm run {name}` — `{scripts[name]}`")
    deduped: list[str] = []
    for line in found:
        if line not in deduped:
            deduped.append(line)
    return deduped[:12]


def _section(project: dict, commands: list[str], docs: list[str]) -> str:
    lines = [
        START,
        "## Shared tools",
        "",
        (
            "Maintained by code-registry. Edit the rest of this file freely. "
            "The next refresh replaces only this section."
        ),
        "",
    ]
    description = (project.get("description") or "").strip()
    if description:
        lines.append(description)
        lines.append("")
    entries = project.get("entries") or []
    if entries:
        lines.append("Installable commands: " + ", ".join(f"`{name}`" for name in entries) + ".")
        lines.append("")
    fresh = [line for line in commands if line not in "\n".join(lines)]
    if fresh:
        lines.append("Commands detected in this checkout:")
        lines.append("")
        for line in fresh:
            lines.append(f"- {line}")
        lines.append("")
    others = [name for name in docs if name != "AGENTS.md"]
    if others:
        lines.append("Also read: " + ", ".join(f"`{name}`" for name in others) + ".")
        lines.append("")
    lines.append(END)
    return "\n".join(lines)


def render_new(project: dict, commands: list[str], docs: list[str]) -> str:
    title = project.get("name") or project.get("id") or "Project"
    description = (project.get("description") or "").strip() or (
        "No description is recorded in the catalog."
    )
    lines = [
        f"# {title}",
        "",
        f"> {description}",
        "",
    ]
    remote = project.get("remote") or ""
    if remote:
        lines.append(f"Origin: `{remote}`.")
        lines.append("")
    if not commands:
        lines.append(
            "No test, lint, or script command was found in the Makefile, "
            "pyproject.toml, or package.json."
        )
        lines.append("")
    lines.append(_section(project, commands, docs))
    lines.append("")
    return "\n".join(lines)


def apply_agents(project: dict, *, dry_run: bool = False) -> AgentResult:
    project_id = project.get("id") or project.get("name") or "?"
    root = checkout(project)
    if root is None:
        return AgentResult(project_id, project.get("path") or "", "missing", "checkout not found")
    agents = root / "AGENTS.md"
    docs = present_docs(root)
    commands = discover_commands(root)
    if not agents.is_file():
        body = render_new(project, commands, docs)
        if not dry_run:
            agents.write_text(body)
        return AgentResult(project_id, str(agents), "created", "wrote AGENTS.md")
    current = agents.read_text(errors="replace")
    section = _section(project, commands, docs)
    if START in current and END in current:
        updated = re.sub(
            rf"{re.escape(START)}.*?{re.escape(END)}",
            section,
            current,
            count=1,
            flags=re.DOTALL,
        )
        action = "updated" if updated != current else "unchanged"
    else:
        # Leave an existing guide alone when it already names the commands.
        novel = [line for line in commands if line.split("—")[0].strip("` ") not in current]
        entries = [name for name in (project.get("entries") or []) if name not in current]
        covered = all(name in current for name in docs if name != "AGENTS.md")
        if not novel and not entries and covered:
            return AgentResult(
                project_id,
                str(agents),
                "unchanged",
                "existing AGENTS.md already covers the detected commands",
            )
        updated = current.rstrip() + "\n\n" + section + "\n"
        action = "extended"
    if action != "unchanged" and not dry_run:
        agents.write_text(updated)
    return AgentResult(project_id, str(agents), action, action)
