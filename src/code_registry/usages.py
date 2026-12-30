"""Find call sites of reusable tools inside authored repos and shell configs."""

from __future__ import annotations

import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from code_registry.index import Catalog
from code_registry.match import is_definition, is_own_file, names_in_line
from code_registry.paths import RG_GLOBS, config_roots, data_dir, source_checkout


@dataclass(frozen=True)
class Usage:
    tool: str
    project: str
    path: str
    line: int
    text: str

    @property
    def relative(self) -> str:
        return self.path


MAX_PER_TOOL = 25
MAX_PER_PROJECT_TOOL = 8


def scan_usages(catalog: Catalog) -> list[Usage]:
    tools = catalog.shareable()
    names = [tool.name for tool in tools]
    if not names:
        return []
    scan_paths = _scan_paths(catalog)
    if not scan_paths:
        return []
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as handle:
        handle.write("\n".join(names))
        handle.write("\n")
        names_file = handle.name
    command = [
        "rg",
        "-n",
        "--no-heading",
        "-F",
        "-f",
        names_file,
        "--max-columns",
        "240",
        "--max-count",
        "30",
        "--max-filesize",
        "512K",
    ]
    for glob in RG_GLOBS:
        command.extend(["--glob", glob])
    command.extend(scan_paths)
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
    roots = catalog.project_roots()
    extra_roots = config_roots("-config")
    ordered_roots = sorted(roots + extra_roots, key=lambda item: len(item[1]), reverse=True)
    skip_roots = _skip_roots()
    per_tool: dict[str, int] = defaultdict(int)
    per_pair: dict[tuple[str, str], int] = defaultdict(int)
    seen: set[tuple[str, str, str, str]] = set()
    usages: list[Usage] = []
    for raw in completed.stdout.splitlines():
        parsed = _parse(raw)
        if parsed is None:
            continue
        path, number, text = parsed
        if _skipped(path, skip_roots):
            continue
        matched = names_in_line(text, names)
        if not matched:
            continue
        matched = [name for name in matched if not is_own_file(path, name)]
        if not matched:
            continue
        project = _project_for(path, ordered_roots)
        relative = _relative(path, project, ordered_roots)
        for name in matched:
            if is_definition(text, name):
                continue
            if per_tool[name] >= MAX_PER_TOOL:
                continue
            if per_pair[(project, name)] >= MAX_PER_PROJECT_TOOL:
                continue
            key = (name, project, relative, text.strip())
            if key in seen:
                continue
            seen.add(key)
            per_tool[name] += 1
            per_pair[(project, name)] += 1
            usages.append(
                Usage(
                    tool=name,
                    project=project,
                    path=relative,
                    line=number,
                    text=text.strip(),
                )
            )
    usages.sort(key=lambda item: (item.project.lower(), item.tool.lower(), item.path, item.line))
    return usages


def _scan_paths(catalog: Catalog) -> list[str]:
    paths: list[str] = []
    seen: set[str] = set()
    for _, path in catalog.project_roots():
        if path in seen:
            continue
        seen.add(path)
        paths.append(path)
    for _, path in config_roots("-config"):
        if path not in seen:
            paths.append(path)
    return paths


def _skip_roots() -> list[str]:
    roots = [str(data_dir()), str(Path(__file__).resolve().parent)]
    checkout = source_checkout()
    if checkout is not None:
        roots.append(str(checkout))
    return roots


def _skipped(path: str, roots: list[str]) -> bool:
    for root in roots:
        if path == root or path.startswith(root.rstrip("/") + "/"):
            return True
    return False


def _parse(raw: str) -> tuple[str, int, str] | None:
    path, separator, rest = raw.partition(":")
    if not separator:
        return None
    number, separator, text = rest.partition(":")
    if not separator or not number.isdigit():
        return None
    return path, int(number), text


def _project_for(path: str, roots: list[tuple[str, str]]) -> str:
    for project, root in roots:
        if path == root or path.startswith(root.rstrip("/") + "/"):
            return project
    return "other"


def _relative(path: str, project: str, roots: list[tuple[str, str]]) -> str:
    for candidate, root in roots:
        if candidate != project:
            continue
        prefix = root.rstrip("/") + "/"
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path
