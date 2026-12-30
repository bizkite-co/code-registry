# code-registry

> Search local tools and write AGENTS.md plus a machine-level LLMs.txt catalog.

## Commands

- `cr` prints help for every command. It does not launch the interface.
- `cr tui` opens the Miller-column browser.
- `cr search <name>` searches the configured roots. Use this from an agent.
- Setup: `mise run install`
- Test: `mise run test` (`uv run pytest`)
- Lint: `mise run lint` (`uv run ruff check .`)
- Release: `mise run release <patch|minor|major>` (`uv run verkit release ...`; do not hand-edit `version` in `pyproject.toml`)

## Rules

- Business logic stays in `code_registry.core`. The CLI prints and the TUI displays.
- TUI keys come from `verkit.keys.VIM_BINDINGS`. Styling uses `verkit.theme`. No borders and no buttons.
- `verkit` is a normal dependency in `pyproject.toml`. The local checkout override lives only in `mise.toml`.
- `verkit release` is the only version bump. The package reads `__version__` from installed metadata.

<!-- verkit:agent-guide -->
## verkit conventions

This project depends on `verkit`. Before touching TUI, theme, style, or
dev-setup code, run `verkit conventions` (or read `verkit/agent_guide.md` in
the installed package). Key rules: vim-style navigation via
`verkit.keys.VIM_BINDINGS`, shared theme via `verkit.theme`, no borders (color
and formatting instead), no buttons (keyboard-driven `BINDINGS` + `Footer`
instead), and local verkit dev override through `mise` only (never in
`pyproject.toml`).


<!-- code-registry:start -->
## Shared tools

Maintained by code-registry. Edit the rest of this file freely. The next refresh replaces only this section.

Search local tools and write AGENTS.md plus a machine-level LLMs.txt catalog.

Installable commands: `cr`, `code-registry`.

Commands detected in this checkout:

- `make help` — Show targets
- `make test` — Run tests
- `make llms` — Rescan usages and write LLMs.txt and LLMs-full.txt
- `make usages` — Rescan which repos call shared tools
- `make search` — Search every root. Usage: make search q=op-hello
- `code-registry` — `code_registry.cli:main`
- `cr` — `code_registry.cli:main`
- `uv run pytest`

<!-- code-registry:end -->
