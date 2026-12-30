"""Roots that hold authored tools, and path conversion for WSL."""

from __future__ import annotations

import json
import os
from pathlib import Path

# Ripgrep globs. Vendor trees and build output hide the names we care about.
RG_GLOBS = [
    "!.git/**",
    "!**/node_modules/**",
    "!**/cdk.out/**",
    "!**/dist/**",
    "!**/build/**",
    "!**/__pycache__/**",
    "!**/.venv/**",
    "!**/venv/**",
    "!**/mtb_shared/**",
    "!**/layers/**",
    "!**/target/**",
    "!**/.next/**",
    "!**/*.pyc",
    "!**/*.whl",
    "!**/*.pdf",
    "!**/*.png",
    "!**/*.jpg",
    "!**/*.jpeg",
    "!**/*.webp",
    "!**/*.lock",
    "!**/*.min.js",
    "!**/*.map",
    "!**/*.css",
    "!**/wp-admin/**",
    "!**/wp-content/**",
    "!**/wp-includes/**",
    "!**/chats/**",
    "!**/index_files/**",
]

# Names that match ordinary language or shell builtins. They stay searchable
# with `cr search`, and they are left out of the bulk usage document.
NOISE = {
    "ab",
    "bash",
    "bat",
    "cat",
    "cd",
    "chatgpt",
    "chmod",
    "ci",
    "code",
    "cp",
    "ct",
    "curl",
    "cz",
    "dict",
    "drives",
    "echo",
    "false",
    "fd",
    "fonts",
    "gc",
    "git",
    "global",
    "gs",
    "hist",
    "lg",
    "ls",
    "lt",
    "make",
    "mv",
    "npm",
    "npx",
    "op",
    "openstack",
    "pass",
    "powershell",
    "pwsh",
    "python",
    "rm",
    "ssh",
    "sudo",
    "test",
    "true",
    "ug",
    "uv",
    "vim",
    "wget",
    "y",
}

# Real commands whose spelling is also ordinary prose or a member-access name.
# `cr search` still finds them. The usage snapshot does not.
USAGE_SKIP = {
    "blender",
    "distro",
    "emulator",
    "handex",
    "hello",
    "map",
    "rec",
    "style",
    "utc",
}

# Same job, different command names. Rendered only when the name is in the index.
RELATED_JOBS = [
    ("Time conversion", ["get-local", "utc"]),
    (
        "WSL disk size",
        [
            "wsl-cleanup",
            "Clean-WindowsDisk",
            "Shrink-WslUsage",
            "Get-WslUsage",
            "Export-WslDistro",
            "Restore-WslDistro",
            "migrate-wsl",
        ],
    ),
    (
        "Documents to Markdown",
        ["pdf-to-markdown", "tomarkdown", "formdump", "tabledump", "htmd"],
    ),
    (
        "Page capture",
        ["urllog"],
    ),
    ("Git log graph", ["ggl", "git-log-graph", "glog", "shortlog"]),
    (
        "WSL and Windows interop",
        ["fix-wsl-interop", "wsl-interop-check", "wsl-interop-check.sh"],
    ),
    (
        "NVIDIA driver",
        ["Get-InstalledNvidiaDriver", "Get-LatestNvidiaDriver", "Update-NvidiaDriver"],
    ),
    (
        "Video normalize and YouTube upload",
        [
            "Publish-Video",
            "Upload-YouTube",
            "Normalize-Video",
            "Check-YouTube-Access",
            "youtube-step-function",
        ],
    ),
    (
        "1Password reads",
        ["op-hello", "oph", "op-read-paused", "aws-creds", "oint"],
    ),
    (
        "Git move forward",
        ["move-git-forward", "Move-GitForward"],
    ),
    (
        "OpenCode",
        ["oc", "oc-from-win"],
    ),
    (
        "Color swatch",
        ["show_colors"],
    ),
    (
        "Tool list",
        ["my-tools"],
    ),
]


APP_NAME = "code-registry"

# Windows profile folders that are never a person's home.
_SKIP_WINDOWS_USERS = {
    "all users",
    "default",
    "default user",
    "defaultaccount",
    "defaultapppool",
    "public",
    "wdagutilityaccount",
}


def data_dir() -> Path:
    """Per-machine instance data. Not the git checkout.

    Override with CODE_REGISTRY_HOME. Otherwise this is
    %LOCALAPPDATA%\\code-registry on Windows and
    $XDG_DATA_HOME/code-registry (or ~/.local/share/code-registry) elsewhere.
    """
    override = os.environ.get("CODE_REGISTRY_HOME")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / APP_NAME
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


def registry_path() -> Path:
    return data_dir() / "registry.json"


def usages_path() -> Path:
    return data_dir() / "usages.json"


def config_path() -> Path:
    return data_dir() / "config.json"


def source_checkout() -> Path | None:
    """The git checkout when this file is running from src/, not from site-packages."""
    candidate = Path(__file__).resolve().parents[2]
    project = candidate / "pyproject.toml"
    if not project.is_file():
        return None
    text = project.read_text(errors="replace")
    if 'name = "code-registry"' in text:
        return candidate
    return None


def to_scan_path(path: str, *, windows_mount: bool | None = None) -> str:
    """Turn a catalog path into a path this process can read.

    On WSL, C:/... becomes /mnt/c/... when that mount exists. On native
    Windows the drive path is left alone. ~/ is the current home.
    """
    text = path.replace("\\", "/")
    if text.startswith("~/"):
        return str(Path.home() / text[2:])
    if os.name == "nt":
        return text
    if len(text) >= 3 and text[1:3] == ":/":
        drive = text[0].lower()
        mounted = windows_mount
        if mounted is None:
            mounted = Path(f"/mnt/{drive}").is_dir()
        if mounted:
            return f"/mnt/{drive}/{text[3:]}"
    return text


def display_path(path: str) -> str:
    """Shorten a path. Linux home becomes ~/. A WSL mount becomes a drive path."""
    text = path.replace("\\", "/")
    home = str(Path.home())
    if text == home or text.startswith(home + "/"):
        suffix = text[len(home) :]
        return "~" + suffix if suffix else "~"
    if os.name != "nt" and len(text) > 6 and text.startswith("/mnt/") and text[6] == "/":
        drive = text[5]
        if drive.isalpha():
            return f"{drive.upper()}:/{text[7:]}"
    return text


def discover_windows_profile(users_dir: Path | None = None) -> Path | None:
    """Find the Windows user profile that holds repos or PowerShell config.

    `users_dir` defaults to /mnt/c/Users on WSL and is unused on native Windows,
    where the process home is already the profile.
    """
    if os.name == "nt":
        return Path.home()
    folder = users_dir if users_dir is not None else Path("/mnt/c/Users")
    if not folder.is_dir():
        return None
    ranked: list[tuple[int, str, Path]] = []
    for child in folder.iterdir():
        if not child.is_dir() or child.name.lower() in _SKIP_WINDOWS_USERS:
            continue
        if child.name.lower().startswith("default"):
            continue
        score = 0
        if (child / "repos").is_dir():
            score += 2
        if (child / ".config" / "powershell").is_dir():
            score += 2
        if score:
            ranked.append((score, child.name.lower(), child))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return ranked[0][2]


def discover_roots(
    home: Path | None = None,
    windows_profile: Path | None = None,
) -> list[tuple[str, str]]:
    """Default search roots for this machine. Missing directories are omitted."""
    home = home or Path.home()
    if windows_profile is None and os.name != "nt":
        windows_profile = discover_windows_profile()
    candidates: list[tuple[str, Path]] = [
        ("linux-repos", home / "repos"),
        ("bash-config", home / ".config" / "bash"),
    ]
    if windows_profile is not None:
        candidates.extend(
            [
                ("windows-repos", windows_profile / "repos"),
                ("powershell-config", windows_profile / ".config" / "powershell"),
            ]
        )
    roots: list[tuple[str, str]] = []
    for label, path in candidates:
        if path.is_dir():
            roots.append((label, to_scan_path(str(path))))
    return roots


def load_roots() -> list[tuple[str, str]]:
    """Roots from config.json, or discovered roots saved on first use."""
    path = config_path()
    if path.is_file():
        raw = json.loads(path.read_text())
        return [(item["label"], to_scan_path(item["path"])) for item in raw.get("roots") or []]
    roots = discover_roots()
    save_roots(roots)
    return roots


def save_roots(roots: list[tuple[str, str]]) -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    payload = {
        "roots": [{"label": label, "path": path} for label, path in roots],
    }
    config_path().write_text(json.dumps(payload, indent=2) + "\n")


def search_roots() -> list[tuple[str, str]]:
    return load_roots()


def existing_roots() -> list[tuple[str, str]]:
    return [(label, path) for label, path in search_roots() if os.path.isdir(path)]


def config_roots(suffix: str) -> list[tuple[str, str]]:
    return [(label, path) for label, path in existing_roots() if label.endswith(suffix)]
