"""The layers of the package, read from the source rather than from memory.

Each top-level module or package is a unit, and the table below says which
units it may import. CONCEPT §3 shows the same table to a reader, and a test
keeps the two in agreement. A unit missing from the table fails the suite, so
a new module is placed deliberately rather than by whatever it happened to
need.

Packages speak to each other only through their ``__init__.py``: a name taken
from another package must be in that package's ``__all__``, and no import
reaches into another package's submodules. The yahoo modules can then be
regrouped without touching a single tool. Inside a package a module imports
only the modules the package shares, so one subject never imports another.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import re
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

import benethos_yahoo_finance_mcp
from benethos_yahoo_finance_mcp import tools, yahoo

PACKAGE = Path(benethos_yahoo_finance_mcp.__file__).resolve().parent
ROOT = "__init__"

# unit -> the units it imports, exactly. Order is bottom to top. A new edge
# goes in here and in CONCEPT §3 in the same change, an edge no longer used
# comes out, so the table describes the code rather than a ceiling over it.
LAYERS: dict[str, set[str]] = {
    ROOT: set(),  # the version, nothing else
    "errors": set(),
    "settings": set(),
    "logbook": set(),
    "formatting": set(),
    "cache": {ROOT, "settings", "logbook"},
    "yahoo": {"errors", "logbook", "cache", "formatting"},
    # Never formatting: a tool returns what yahoo built.
    "tools": {"errors", "logbook", "yahoo"},
    # Recipes in plain text, they import nothing of the package.
    "prompts": set(),
    "server": {ROOT, "errors", "tools", "prompts", "logbook"},
    # The server comes in as the SDK's type, never as this package's module.
    "transport": {ROOT, "settings", "logbook"},
    "cli": {ROOT, "settings", "logbook", "cache", "yahoo", "server", "transport"},
    "__main__": {"cli"},
}


def _unit(parts: tuple[str, ...]) -> str:
    return parts[0].removesuffix(".py") if parts else ROOT


def _sources() -> list[Path]:
    return sorted(PACKAGE.rglob("*.py"))


def _module_parts(path: Path) -> tuple[str, ...]:
    """``('tools', 'options')`` for tools/options.py, ``('tools',)`` for its init."""
    parts = path.relative_to(PACKAGE).with_suffix("").parts
    return parts[:-1] if parts[-1] == "__init__" else parts


def _imports(path: Path) -> Iterator[tuple[tuple[str, ...], list[str], int]]:
    """Every in-package import as ``(module path, names, line)``.

    The module path is relative to the package root: ``from ..yahoo import
    tickers`` in tools/options.py gives ``(('yahoo',), ['tickers'], line)``.
    """
    here = _module_parts(path)
    package = here if path.name == "__init__.py" else here[:-1]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = package[: len(package) - (node.level - 1)]
            target = base + tuple(node.module.split(".") if node.module else ())
            yield target, [a.name for a in node.names], node.lineno
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
            "benethos_yahoo_finance_mcp"
        ):
            target = tuple(node.module.split(".")[1:])  # type: ignore[union-attr]
            yield target, [a.name for a in node.names], node.lineno
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("benethos_yahoo_finance_mcp."):
                    yield tuple(alias.name.split(".")[1:]), [], node.lineno


def _edges() -> Iterator[tuple[Path, str, str, int]]:
    """``(file, its unit, imported unit, line)`` for every cross-unit import."""
    for path in _sources():
        unit = _unit(path.relative_to(PACKAGE).parts)
        for target, names, line in _imports(path):
            if target:
                used = {_unit(target)}
            else:  # from the package root: each name is a unit, or the root
                used = {n if n in LAYERS else ROOT for n in names}
            for other in used - {unit}:
                yield path, unit, other, line


def _concept_table() -> dict[str, set[str]]:
    """The layer table of CONCEPT §3, as ``LAYERS`` spells it."""
    concept = PACKAGE.parent.parent / "docs" / "concept" / "architecture.md"
    text = concept.read_text(encoding="utf-8")
    block = text.split("<!-- layers:start -->")[1].split("<!-- layers:end -->")[0]
    table: dict[str, set[str]] = {}
    for row in block.splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if len(cells) != 2 or not cells[0].startswith("`"):
            continue
        unit = cells[0].strip("`").removesuffix(".py")
        names = {n.removesuffix(".py") for n in re.findall(r"`([^`]+)`", cells[1])}
        table[unit] = names
    return table


def test_the_concept_table_matches_this_one():
    """CONCEPT §3 shows the layers to a reader. It must say what is enforced."""
    assert _concept_table() == LAYERS


def test_every_unit_has_a_line_in_the_table():
    units = {_unit(p.relative_to(PACKAGE).parts) for p in _sources()}
    assert units - set(LAYERS) == set(), "add the new module to LAYERS"


def test_the_table_names_no_unit_that_is_gone():
    units = {_unit(p.relative_to(PACKAGE).parts) for p in _sources()}
    assert set(LAYERS) - units == set()


@pytest.mark.parametrize("path", _sources(), ids=lambda p: "/".join(p.parts[-2:]))
def test_imports_follow_the_layers(path):
    wrong = [
        f"{path.name}:{line} imports {other}"
        for file, unit, other, line in _edges()
        if file == path and other not in LAYERS[unit]
    ]
    assert not wrong, wrong


def test_every_edge_in_the_table_is_used():
    """The table describes the imports, so an edge nobody uses comes out."""
    used: dict[str, set[str]] = {unit: set() for unit in LAYERS}
    for _, unit, other, _ in _edges():
        used[unit].add(other)
    assert used == LAYERS


@pytest.mark.parametrize("path", _sources(), ids=lambda p: "/".join(p.parts[-2:]))
def test_packages_are_entered_through_their_init(path):
    unit = _unit(path.relative_to(PACKAGE).parts)
    for target, names, line in _imports(path):
        if not target or _unit(target) == unit:
            continue
        where = f"{path.name}:{line}"
        assert len(target) == 1, f"{where} reaches into {'.'.join(target)}"
        other = target[0]
        if not (PACKAGE / other).is_dir():
            continue  # a plain module has no __init__ to go through
        exported = set(importlib.import_module(f"{PACKAGE.name}.{other}").__all__)
        assert set(names) <= exported, f"{where} takes {set(names) - exported}"


def test_no_unit_reaches_into_yahoo_through_an_attribute():
    """``yahoo.tickers.X`` is invisible to the import check above but just as
    tied to the submodule's name."""
    reaching = [
        path.relative_to(PACKAGE).as_posix()
        for path in _sources()
        if _unit(path.relative_to(PACKAGE).parts) != "yahoo"
        and "yahoo.tickers." in path.read_text(encoding="utf-8")
    ]
    assert not reaching


def test_no_test_above_the_yahoo_package_reaches_into_tickers():
    """Above ``tests/yahoo/`` a test goes through what the package exports."""
    reaching = [
        path.name
        for path in Path(__file__).parent.glob("*.py")
        if path.name not in ("conftest.py", Path(__file__).name)
        and re.search(r'tickers\._|tickers, "_', path.read_text(encoding="utf-8"))
    ]
    assert not reaching


def test_no_test_imports_another_test_module():
    """A test module is no library: what several tests share goes into a
    helper module, ``repo_helpers.py`` or ``content_helpers.py`` say."""
    importing = []
    for path in Path(__file__).parent.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            if any(n.split(".")[-1].startswith("test_") for n in names):
                importing.append(path.name)
    assert importing == []


def test_only_the_command_line_entry_imports_cli():
    importers = {unit for _, unit, other, _ in _edges() if other == "cli"}
    assert importers <= {"__main__"}


def test_only_settings_reads_the_environment():
    """And logbook/formats, for NO_COLOR, a terminal convention."""
    readers = {
        path.relative_to(PACKAGE).as_posix()
        for path in _sources()
        if re.search(r"\b(os\.environ|getenv)\b", path.read_text(encoding="utf-8"))
    }
    assert readers == {"settings.py", "logbook/formats.py"}


# Each library this package builds on, and the units that import it. A second
# home for a library is a decision, not an accident, so it needs a line here.
LIBRARY_HOMES = {
    "yfinance": {"yahoo"},
    "pandas": {"formatting"},
    "sqlite3": {"cache"},
    "uvicorn": {"transport"},
    "starlette": {"transport"},
    "pydantic": {"server", "tools", "prompts"},
    "pydantic_core": {"tools"},
    # cli and prompts name the SDK's server type for the checker only.
    "mcp": {"errors", "server", "tools", "prompts", "transport", "cli"},
}


def _absolute_imports(path: Path) -> Iterator[str]:
    """The top-level name of every absolute import in ``path``."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            yield (node.module or "").split(".")[0]


@pytest.mark.parametrize("library", sorted(LIBRARY_HOMES))
def test_a_library_is_imported_only_in_its_home(library):
    homes = {
        _unit(path.relative_to(PACKAGE).parts)
        for path in _sources()
        if library in _absolute_imports(path)
    }
    assert homes == LIBRARY_HOMES[library]


def test_every_library_imported_has_a_home():
    """The check above sees only the libraries it names, so a new one fails here."""
    outside = {
        name
        for path in _sources()
        for name in _absolute_imports(path)
        if name not in sys.stdlib_module_names and name != PACKAGE.name
    }
    assert outside <= set(LIBRARY_HOMES)


# package -> the modules of it that its other modules import, exactly, each
# importing only those named before it. A subject never imports another
# subject, so one changes without the next one noticing. The ``__init__`` is
# left out: it imports whatever it exports.
SHARED: dict[str, tuple[str, ...]] = {
    "logbook": ("_describe", "access", "formats"),
    "prompts": ("_base",),
    "tools": ("_base",),
    "transport": (),
    "yahoo": ("tickers",),
}


def _packages() -> list[str]:
    return sorted(p.parent.name for p in PACKAGE.glob("*/__init__.py"))


def _modules(package: str) -> set[str]:
    return {p.stem for p in (PACKAGE / package).glob("*.py")} - {"__init__"}


def _inside() -> Iterator[tuple[str, str, str, int]]:
    """``(package, module, module of the same package it imports, line)``."""
    for path in _sources():
        here = _module_parts(path)
        if path.name == "__init__.py" or len(here) != 2:
            continue
        package, module = here
        for target, names, line in _imports(path):
            if not target or target[0] != package:
                continue
            taken = {target[1]} if len(target) > 1 else set(names)
            for other in taken & _modules(package):
                yield package, module, other, line


def test_every_package_has_a_line_for_its_shared_modules():
    assert set(SHARED) == set(_packages())


def test_inside_a_package_only_its_shared_modules_are_imported():
    wrong = []
    for package, module, other, line in _inside():
        shared = SHARED[package]
        before = shared[: shared.index(module)] if module in shared else shared
        if other not in before:
            wrong.append(f"{package}/{module}.py:{line} imports {other}")
    assert not wrong, wrong


def test_every_shared_module_named_is_imported():
    """The table describes the imports, so a module nobody shares comes out."""
    used: dict[str, set[str]] = {package: set() for package in SHARED}
    for package, _, other, _ in _inside():
        used[package].add(other)
    assert used == {package: set(shared) for package, shared in SHARED.items()}


# A library a unit names for the type checker only: every import of it there
# stands under ``if TYPE_CHECKING:``, so the unit runs without it. LIBRARY_HOMES
# counts these units too, this table says which of them they are.
TYPING_ONLY = {
    "mcp": {"cli", "prompts"},
    "starlette": {"transport"},
}


def _typing_only(library: str) -> set[str]:
    """The units whose every import of ``library`` is for the checker only."""
    guarded: dict[str, list[bool]] = {}
    for path in _sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        checker = {
            id(inner)
            for node in ast.walk(tree)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
            for inner in ast.walk(node)
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                found = [(node.module or "").split(".")[0]]
            else:
                continue
            if library in found:
                unit = _unit(path.relative_to(PACKAGE).parts)
                guarded.setdefault(unit, []).append(id(node) in checker)
    return {unit for unit, flags in guarded.items() if all(flags)}


@pytest.mark.parametrize("library", sorted(LIBRARY_HOMES))
def test_a_library_for_the_checker_only_is_named_as_such(library):
    assert _typing_only(library) == TYPING_ONLY.get(library, set())


def test_a_submodule_is_reached_only_where_its_package_exports_it():
    """``transport.http.serve`` passes the import check above, which reads
    import statements, and is tied to the submodule's name all the same. A
    package that means its modules to be used that way, as logbook does with
    ``logbook.calls``, names them in ``__all__``."""
    exported = {
        package: set(importlib.import_module(f"{PACKAGE.name}.{package}").__all__)
        for package in _packages()
    }
    reaching = []
    for path in _sources():
        unit = _unit(path.relative_to(PACKAGE).parts)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (
                isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            ):
                continue
            package, module = node.value.id, node.attr
            if package == unit or package not in exported:
                continue
            if module in _modules(package) - exported[package]:
                where = path.relative_to(PACKAGE).as_posix()
                reaching.append(f"{where}:{node.lineno} reaches {package}.{module}")
    assert not reaching, reaching


def _subjects(folder: str) -> set[str]:
    return {
        p.stem for p in (PACKAGE / folder).glob("*.py") if not p.stem.startswith("_")
    }


def test_every_subject_of_tools_has_its_twin_in_yahoo():
    """A tool hands its arguments to the yahoo function of the same name, in
    the module of the same name. status.py asks Yahoo nothing, and tickers.py
    serves every subject, so neither has a twin."""
    assert _subjects("tools") - {"status"} == _subjects("yahoo") - {"tickers"}


def test_every_tool_function_has_its_twin_in_the_module_of_its_name():
    """The file names above match even when a tool in tools/quotes.py hands
    on to a function of yahoo/company.py. Each tool function is held to the
    yahoo module of its own module's name, through @cache.cached as well."""
    assert {m.__name__.rsplit(".", 1)[-1] for m in tools._MODULES} == _subjects(
        "tools"
    ) - {"status"}
    astray = []
    for module in tools._MODULES:
        subject = module.__name__.rsplit(".", 1)[-1]
        for name, fn in vars(module).items():
            if (
                not inspect.isfunction(fn)
                or fn.__module__ != module.__name__
                or name.startswith("_")
                or name == "register"
            ):
                continue
            twin = getattr(yahoo, name)
            if twin.__module__.rsplit(".", 1)[-1] != subject:
                astray.append((subject, name, twin.__module__))
    assert astray == []


def test_nothing_reads_the_deprecated_quick_quote():
    """yfinance 1.9.0 deprecates the quick quote of a ticker and warns on every
    use. get_quote and get_quotes read ``Ticker.info``, and a fake that still
    offered the old one would keep a test green for the wrong reason. The
    name is put together so this file does not hold it."""
    word = "fast" + "_info"
    found = [
        str(path)
        for root in (PACKAGE, Path(__file__).parent)
        for path in root.rglob("*.py")
        if word in path.read_text(encoding="utf-8")
    ]
    assert found == []


def test_every_yahoo_module_has_its_test_file():
    """The yahoo package is where yfinance is mocked and every branch is
    tested, one file per module, tickers.py included."""
    tests = Path(__file__).parent / "yahoo"
    tested = {p.stem.removeprefix("test_") for p in tests.glob("test_*.py")}
    assert _subjects("yahoo") - tested == set()
