"""Word-boundary matching and definition-line detection."""

from __future__ import annotations

import re


def is_own_file(path: str, name: str) -> bool:
    """True when `path` is the script or module that implements `name`."""
    base = path.rstrip("/").rsplit("/", 1)[-1]
    return base == name or base.startswith(name + ".")


def is_ident(char: str) -> bool:
    return char.isalnum() or char == "_"


def names_in_line(line: str, names_longest_first: list[str]) -> list[str]:
    """Return catalog names that appear as whole tokens.

    Longer names win over a shorter name inside them, so `op-hello` is not
    also reported as a hit for a shorter token that shares those characters.
    Hyphen is a boundary, which is what command names need.
    """
    found: list[str] = []
    occupied = [False] * len(line)
    for name in names_longest_first:
        start = 0
        while True:
            index = line.find(name, start)
            if index < 0:
                break
            end = index + len(name)
            before_ok = index == 0 or not is_ident(line[index - 1])
            after_ok = end == len(line) or not is_ident(line[end])
            if before_ok and after_ok and not any(occupied[index:end]):
                if not _commandish(line, index, end):
                    start = index + 1
                    continue
                found.append(name)
                for cursor in range(index, end):
                    occupied[cursor] = True
                break
            start = index + 1
    return found


def _commandish(line: str, start: int, end: int) -> bool:
    """Drop member access such as `timezone.utc` and `items.map(`.

    A leading dot still counts when the name is a path segment (`.gwt/`) or a
    quoted directory name.
    """
    before = line[start - 1] if start else ""
    after = line[end] if end < len(line) else ""
    if before == "." and after not in "/\\`'\" ":
        return False
    return True


def is_definition(line: str, name: str) -> bool:
    """True when the line defines `name` rather than calling it."""
    text = line.strip()
    escaped = re.escape(name)
    patterns = (
        rf"(?:function\s+)?{escaped}\s*\(",
        rf"function\s+(?:global:)?{escaped}\b",
        rf"(?:async\s+)?def\s+{escaped}\s*\(",
        rf"(?:export\s+)?(?:async\s+)?function\s+{escaped}\s*\(",
        rf"(?:const|let|var)\s+{escaped}\s*=\s*(?:async\s*)?\(",
        rf"{escaped}\s*=\s*[\"'].*:.*[\"']",
    )
    return any(re.match(pattern, text, flags=re.IGNORECASE) for pattern in patterns)
