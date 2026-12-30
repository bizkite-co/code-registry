import pytest

from code_registry.agents import apply_agents
from code_registry.index import Catalog, Tool
from code_registry.llms import render_documents, render_full, render_llms_txt
from code_registry.match import is_definition, names_in_line
from code_registry.paths import (
    data_dir,
    discover_roots,
    discover_windows_profile,
    display_path,
    to_scan_path,
)
from code_registry.search import Hit, _parse_rg_line, format_hits
from code_registry.usages import Usage


def test_windows_path_becomes_mnt_when_the_drive_is_mounted():
    mounted = to_scan_path("C:/Users/someone/repos", windows_mount=True)
    assert mounted == "/mnt/c/Users/someone/repos"
    native = to_scan_path("C:/Users/someone/repos", windows_mount=False)
    assert native == "C:/Users/someone/repos"
    assert to_scan_path("/home/someone/repos") == "/home/someone/repos"


def test_display_path_rewrites_wsl_mounts_without_a_fixed_user():
    shown = display_path("/mnt/c/Users/someone/.config/powershell")
    assert shown == "C:/Users/someone/.config/powershell"
    home = display_path("/home/someone/repos")
    assert home.endswith("repos") or home == "/home/someone/repos"


def test_data_dir_follows_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("CODE_REGISTRY_HOME", str(tmp_path))
    assert data_dir() == tmp_path


def test_windows_profile_prefers_the_account_that_holds_tools(tmp_path):
    users = tmp_path / "Users"
    for name in ("Public", "Default", "other"):
        (users / name).mkdir(parents=True)
    home = users / "someone"
    (home / "repos").mkdir(parents=True)
    (home / ".config" / "powershell").mkdir(parents=True)
    assert discover_windows_profile(users) == home
    roots = discover_roots(home=tmp_path / "linux", windows_profile=home)
    labels = [label for label, _path in roots]
    assert labels == ["windows-repos", "powershell-config"]


def test_longer_command_name_wins():
    names = ["op-hello", "hello", "op"]
    assert names_in_line("run op-hello now", names) == ["op-hello"]
    assert names_in_line("op hello", ["op-hello", "op", "hello"]) == ["op", "hello"]


def test_member_access_is_not_a_command():
    names = ["utc", "map", "verkit", "op-hello"]
    assert names_in_line("return dt.astimezone(timezone.utc)", names) == []
    assert names_in_line("scripts.map(function(url) {", names) == []
    assert names_in_line("uv run verkit init", names) == ["verkit"]
    assert ".gwt/" and names_in_line("skip the .gwt/ directory", ["gwt"]) == ["gwt"]


def test_definition_lines():
    assert is_definition("hcopy() {", "hcopy")
    assert is_definition("function Move-GitForward () {", "Move-GitForward")
    assert is_definition("def main():", "main")
    assert not is_definition("hcopy last block", "hcopy")


def test_rg_line_parser():
    parsed = _parse_rg_line("/home/someone/repos/fleet-registry/src/cli.py:12:fr()")
    assert parsed == ("/home/someone/repos/fleet-registry/src/cli.py", 12, "fr()")


def test_llms_txt_shape():
    text = render_llms_txt()
    assert text.startswith("# Code registry\n")
    assert "\n> Local catalog" in text
    assert "## Search\n" in text
    assert "- [Search all locations](docs/llms/search.md):" in text
    assert "## Usages\n" in text
    # File lists start at H2. No H2 before the first section link.
    assert text.index("## Search") < text.index("docs/llms/search.md")


def test_full_file_inlines_sections():
    catalog = Catalog(
        tools=[
            Tool(
                "hcopy",
                "bash-bin",
                "/home/someone/.config/bash/bin/hcopy",
                "Copy Herdr output",
                "wsl",
            ),
            Tool("hcopy", "powershell-function", "02-functions.ps1", "copy pane", "windows"),
            Tool(
                "oph",
                "repo-command",
                "/home/someone/repos/op-hello",
                "Read secrets",
                "wsl",
                "op-hello",
            ),
        ],
        projects=[],
    )
    usages = [
        Usage("oph", "fleet-registry", "src/app.py", 4, "oph read op://vault/item"),
    ]
    docs = render_documents(catalog, usages)
    full = render_full(docs)
    assert full.startswith("# Code registry\n")
    assert "## Search all locations" in full
    assert "## hcopy" in full
    assert "fleet-registry" in full
    assert "src/app.py:4" in full
    assert full.count("\n# Code registry") == 0 or full.startswith("# Code registry")


def test_search_format_splits_definitions_and_usages():
    tool = Tool("hcopy", "bash-bin", "/bin/hcopy", "Copy output", "wsl")
    text = format_hits(
        [Hit("index", "wsl", tool.path, 0, tool.purpose, tool)],
        [
            Hit("definition", "bash-config", "/home/a/.config/bash/functions.sh", 3, "hcopy() {"),
            Hit("usage", "wsl-repos", "/home/a/repos/herdr/app.py", 9, "hcopy 2"),
        ],
        "hcopy",
        True,
        True,
        limit=10,
    )
    assert "Catalog matches" in text
    assert "Definitions on disk: 1" in text
    assert "Usages on disk: 1" in text
    assert "herdr/app.py:9" in text


def test_agents_creates_a_missing_file_and_extends_once(tmp_path):
    project = {
        "id": "demo",
        "name": "demo",
        "description": "A small demo.",
        "path": str(tmp_path),
        "entries": ["demo"],
        "remote": "",
    }
    (tmp_path / "Makefile").write_text("test: ## Run tests\n\tpytest\n")
    created = apply_agents(project)
    assert created.action == "created"
    text = (tmp_path / "AGENTS.md").read_text()
    assert "make test" in text
    assert "code-registry:start" in text
    again = apply_agents(project)
    assert again.action == "unchanged"

    guide = tmp_path / "other"
    guide.mkdir()
    existing = guide / "AGENTS.md"
    existing.write_text("# Guide\n\nRun the suite with care.\n")
    other = {**project, "id": "other", "path": str(guide), "entries": ["demo"]}
    extended = apply_agents(other)
    assert extended.action == "extended"
    body = existing.read_text()
    assert body.startswith("# Guide")
    assert "code-registry:start" in body
    assert apply_agents(other).action == "unchanged"


def test_bare_cr_prints_every_command_without_preparing_data(capsys, monkeypatch):
    def explode(*_args, **_kwargs):
        raise AssertionError("help must not prepare the data dir")

    monkeypatch.setattr("code_registry.core.prepare", explode)
    from code_registry.cli import main

    assert main([]) == 0
    text = capsys.readouterr().out
    for name in ("search", "path", "init", "roots", "tui", "agents", "usages", "llms"):
        assert f"\n{name}\n" in text or f" {name} " in text or text.startswith(f"usage: cr {name}")
    for flag in ("--limit", "--defs", "--uses", "--force", "--dry-run", "--project", "--skip-scan"):
        assert flag in text
    assert "Miller-column" in text


def test_unknown_command_is_an_error():
    from code_registry.cli import main

    with pytest.raises(SystemExit) as caught:
        main(["nope"])
    assert caught.value.code != 0


def test_tui_command_opens_the_browser(monkeypatch):
    opened: dict[str, object] = {}

    class FakeApp:
        def __init__(self, catalog: object) -> None:
            opened["catalog"] = catalog

        def run(self) -> None:
            opened["ran"] = True

    monkeypatch.setattr("code_registry.core.open_catalog", lambda: "catalog")
    import code_registry.tui as tui

    monkeypatch.setattr(tui, "MillerApp", FakeApp)
    from code_registry.cli import main

    assert main(["tui"]) == 0
    assert opened == {"catalog": "catalog", "ran": True}


def test_miller_columns_mount():
    import asyncio

    from code_registry.tui import MillerApp

    catalog = Catalog(
        tools=[],
        projects=[
            {
                "id": "alpha",
                "name": "alpha",
                "category": "Tools",
                "description": "First",
                "path": "/tmp/alpha",
                "entries": ["alpha"],
                "remote": "",
            }
        ],
    )

    async def run():
        app = MillerApp(catalog)
        async with app.run_test() as pilot:
            await pilot.pause()
            categories = app.query_one("#categories")
            assert categories.children
            assert any(getattr(child, "row_key", "") == "Tools" for child in categories.children)
            assert "border" not in app.CSS
            keys = [item[0] if isinstance(item, tuple) else item.key for item in app.BINDINGS]
            assert {"j", "k", "h", "l", "g", "G", "q", "a", "A"} <= set(keys)

    asyncio.run(run())
