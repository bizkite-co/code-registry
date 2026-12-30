# Code registry

Search reusable local tools across every repo tree and shell config on one machine, and write `LLMs.txt` plus `LLMs-full.txt` for that machine.

The git checkout is the program. The catalog, the usage scan, and the generated `LLMs` files are instance data. They live in an app data folder so the checkout stays portable:

- Linux and WSL: `$XDG_DATA_HOME/code-registry`, or `~/.local/share/code-registry`
- Windows: `%LOCALAPPDATA%\code-registry`
- Override: `CODE_REGISTRY_HOME`

```bash
uv run cr
uv run cr tui
uv run cr search op-hello
```

`cr` prints every command and its arguments, and does not open the browser. `cr tui` is the three-column browser: category, project, then the facts for that project. Keys follow the [verkit](https://github.com/bizkite-co/verkit) conventions: `h` and `l` move between columns, `j` and `k` move inside a column, `g` and `G` jump to the top and bottom, and `ctrl+d` / `ctrl+u` move by half a page. `a` writes or extends `AGENTS.md` in the selected checkout. `A` does that for every project in the selected category. The columns are borderless; the focused row uses the shared grey header band.

`cr agents` does the same pass from the shell. Coding agents read `AGENTS.md` from a repo. `llms.txt` stays the index of this machine, in the app data folder, because that format is a map of pages rather than instructions for editing a checkout. Existing `AGENTS.md` files are left as they are when they already name the detected commands. Otherwise a marked section is appended and later refreshes replace only that section.

`cr init` discovers roots and writes `config.json`. It looks for `~/repos`, `~/.config/bash`, and a Windows profile under `/mnt/c/Users` that contains `repos` or `.config/powershell`. Edit `config.json` when the layout is different. `cr init --force` replaces that file with a fresh discovery.

`cr search` reads `registry.json` in the data folder and runs `rg` over the configured roots. `cr llms` rewrites `LLMs.txt`, `LLMs-full.txt`, and `docs/llms/` in that same folder.

The first run from a checkout that still has `registry.json` or `LLMs.txt` next to this README moves those files into the data folder.

## Develop and release

In this checkout, [mise](https://mise.jdx.dev) installs dependencies and, when `~/repos/verkit` exists, uses that checkout instead of the PyPI release. Other machines install `verkit` from PyPI.

```bash
mise trust && mise run install
mise run test
mise run lint
```

`mise run release patch` (or `minor` / `major`) bumps `pyproject.toml` with verkit, tags `vX.Y.Z`, and pushes. That tag runs GitHub Actions, which publishes the package to PyPI with trusted publishing. Do not hand-edit the version. The PyPI project needs a trusted publisher for this repository before the first release.
