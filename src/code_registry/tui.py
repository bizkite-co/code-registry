"""Miller-column browser for the local tool catalog."""

from __future__ import annotations

from typing import ClassVar

from rich.style import Style
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal
from textual.widgets import Footer, Header, ListItem, ListView, Static
from verkit.keys import VIM_BINDINGS
from verkit.theme import DEFAULT as theme

from code_registry.core import apply_selected, categories, project_by_id, project_facts, projects_in
from code_registry.index import Catalog


def _header_bg() -> str:
    """Map the verkit Rich header style (for example "on grey23") to a CSS color."""
    color = Style.parse(theme.header_style).bgcolor
    return color.get_truecolor().hex if color else "#3a3a3a"


class MillerApp(App[None]):
    """Three columns: category, project, facts about that project."""

    TITLE = "code-registry"
    CSS = """
    #columns { height: 1fr; }
    ListView { width: 1fr; height: 1fr; }
    #facts { width: 2fr; }
    ListView:focus > ListItem.-highlight {
        background: HEADER_BG;
        text-style: bold;
    }
    """.replace("HEADER_BG", _header_bg())
    BINDINGS: ClassVar[list[BindingType]] = [
        *VIM_BINDINGS,
        Binding("a", "agents", "AGENTS.md"),
        Binding("A", "agents_all", "AGENTS.md all"),
    ]

    def __init__(self, catalog: Catalog) -> None:
        super().__init__()
        self.catalog = catalog
        self._filling = False
        self.categories = categories(catalog)

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="columns"):
            yield ListView(id="categories")
            yield ListView(id="projects")
            yield ListView(id="facts")
        yield Footer()

    def on_mount(self) -> None:
        self.sub_title = "AGENTS.md for the repo  ·  llms.txt stays the machine catalog"
        self._fill("categories", [(name, name) for name in self.categories])
        self._show_projects()

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        if self._filling or event.list_view.id is None:
            return
        if event.list_view.id == "categories":
            self._show_projects()
        elif event.list_view.id == "projects":
            self._show_facts()

    def action_cursor_left(self) -> None:
        self._move_column(-1)

    def action_cursor_right(self) -> None:
        self._move_column(1)

    def action_cursor_down(self) -> None:
        view = self._focused_list()
        if view is not None:
            view.action_cursor_down()

    def action_cursor_up(self) -> None:
        view = self._focused_list()
        if view is not None:
            view.action_cursor_up()

    def action_scroll_home(self) -> None:
        view = self._focused_list()
        if view is not None:
            view.index = 0

    def action_scroll_end(self) -> None:
        view = self._focused_list()
        if view is not None and view.children:
            view.index = len(view.children) - 1

    def action_page_down(self) -> None:
        self._page(1)

    def action_page_up(self) -> None:
        self._page(-1)

    def _focused_list(self) -> ListView | None:
        focused = self.focused
        return focused if isinstance(focused, ListView) else None

    def _page(self, direction: int) -> None:
        view = self._focused_list()
        if view is None or view.index is None or not view.children:
            return
        step = max(1, len(view.children) // 2)
        last = len(view.children) - 1
        view.index = min(max(view.index + direction * step, 0), last)

    def action_agents(self) -> None:
        project = self._selected_project()
        if project is None:
            self.sub_title = "Select a project"
            return
        batch = apply_selected([project])
        self.sub_title = f"{batch.results[0].project}: {batch.results[0].action}"
        self._show_facts()

    def action_agents_all(self) -> None:
        batch = apply_selected(self._visible_projects())
        self.sub_title = batch.summary or "nothing to do"
        self._show_facts()

    def _move_column(self, step: int) -> None:
        order = ["categories", "projects", "facts"]
        focused = self.focused
        current = (
            focused.id
            if isinstance(focused, ListView) and focused.id in order
            else "categories"
        )
        index = order.index(current)
        self.query_one(f"#{order[(index + step) % len(order)]}", ListView).focus()

    def _fill(self, view_id: str, rows: list[tuple[str, str]]) -> None:
        view = self.query_one(f"#{view_id}", ListView)
        self._filling = True
        view.clear()
        for key, label in rows:
            item = ListItem(Static(label))
            item.row_key = key  # type: ignore[attr-defined]
            view.append(item)
        self._filling = False
        if rows:
            view.index = 0

    def _selected_key(self, view_id: str) -> str:
        view = self.query_one(f"#{view_id}", ListView)
        if view.index is None or not view.children:
            return ""
        item = view.children[view.index]
        return getattr(item, "row_key", "")

    def _visible_projects(self) -> list[dict]:
        return projects_in(self.catalog, self._selected_key("categories") or "All")

    def _selected_project(self) -> dict | None:
        return project_by_id(self.catalog, self._selected_key("projects"))

    def _show_projects(self) -> None:
        rows = [
            (project.get("id") or "", project.get("id") or "")
            for project in self._visible_projects()
        ]
        self._fill("projects", rows)
        self._show_facts()

    def _show_facts(self) -> None:
        project = self._selected_project()
        if project is None:
            self._fill("facts", [])
            return
        rows = project_facts(project)
        self._fill("facts", [(key, f"{key}: {value}") for key, value in rows])
