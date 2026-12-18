"""The documents: where they stand, how a long one is split, and their links.

The rule is in CLAUDE.md under Conventions. A document directly in docs/
is named in capitals. A long one is an overview, and its parts stand in the
folder of the same name in lowercase, each starting with the name of its
document and a line back to the overview, which lists every part. The
concept keeps its section numbers, so "CONCEPT §4" names one place.

A link renders whether it leads anywhere or not, so a renamed heading or a
moved file goes unnoticed. Checked here, without the network:

- A link to a heading lands on one, in the same file or another one of the
  repository.
- A link into the repository, relative or as an address on GitHub, names a
  file or folder that is there.
- The README PyPI shows has no relative link, since PyPI renders it without
  the repository around it.

The cache's defaults are written out twice, in the README and in CONCEPT
§8a, and nothing in the code reads them back. Their TTL tables and the most
entries the cache keeps are held to settings.py here. So are the bounds the
tool table of CONCEPT §7 names, to the schemas the server sends, and the
number of tools and prompts the prose states, to what the server lists, and
the number of deliberate broad excepts CLAUDE.md states, to the code.
"""

from __future__ import annotations

import asyncio
import functools
import re
import tomllib
from pathlib import Path

import pytest

from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.server import build_server
from benethos_yahoo_finance_mcp.settings import CACHE_MAX_ENTRIES, DEFAULT_TTLS
from test_repo_content import tracked

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# Only the ``](target)`` tail of a link: a badge is a link around an image,
# and its outer target is the one that counts.
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_SRC = re.compile(r"""<img\b[^>]*?\bsrc=["']([^"']+)["']""")
_FENCE = re.compile(r"^```.*?^```", re.M | re.S)
_HEADING = re.compile(r"^(#{1,6}) (.+)$", re.M)
_REPOSITORY = re.compile(
    r"^https://(?:github\.com/benethos-hub/yahoo-finance-mcp/(?:blob|tree)/main/"
    r"|raw\.githubusercontent\.com/benethos-hub/yahoo-finance-mcp/main/)"
    r"([^#?]*)(?:#(.*))?$"
)
_SECTION = re.compile(r"^## (\d+a?)\. ", re.M)
_ROW = re.compile(r"^\| \[[^\]]+\]\(concept/([^)]+)\) \| ([^|]+) \|", re.M)


def _documents() -> list[Path]:
    """Every Markdown file a person reads here. The changelog is history and
    names files and headings as they were on their day."""
    return [
        ROOT / "README.md",
        ROOT / "CLAUDE.md",
        ROOT / "SECURITY.md",
        ROOT / "containers" / "README.md",
        *sorted(DOCS.rglob("*.md")),
    ]


def _text(markdown: str) -> str:
    return _FENCE.sub("", markdown)


def _targets(markdown: str) -> list[str]:
    text = _text(markdown)
    return _LINK.findall(text) + _SRC.findall(text)


def anchor(heading: str) -> str:
    """GitHub's anchor of a heading: the text without HTML and code marks,
    in lower case, punctuation dropped, spaces as hyphens."""
    text = re.sub(r"<[^>]+>", "", heading).replace("`", "").strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    """The anchors of a file's headings. A repeated one gets -1, -2 and so
    on, as on GitHub."""
    found: set[str] = set()
    for _, heading in _HEADING.findall(_text(path.read_text("utf-8"))):
        base = unique = anchor(heading)
        suffix = 0
        while unique in found:
            suffix += 1
            unique = f"{base}-{suffix}"
        found.add(unique)
    return found


def _broken(document: Path, target: str) -> str | None:
    """Why ``target`` in ``document`` leads nowhere, or None."""
    if target.startswith("#"):
        return None if target[1:] in _anchors(document) else "no such heading"
    found = _REPOSITORY.match(target)
    if found:
        path, fragment = ROOT / found[1], found[2]
    elif target.startswith(("http://", "https://", "mailto:")):
        return None
    elif document == ROOT / "README.md":
        return "relative, which PyPI cannot follow"
    else:
        file, _, fragment = target.partition("#")
        path = (document.parent / file).resolve()
    if not path.exists():
        return "no such file"
    if fragment and path.suffix == ".md" and fragment not in _anchors(path):
        return "no such heading there"
    return None


@pytest.mark.parametrize(
    "document", _documents(), ids=lambda p: p.relative_to(ROOT).as_posix()
)
def test_every_link_leads_somewhere(document: Path) -> None:
    broken = [
        f"{target}: {why}"
        for target in _targets(document.read_text("utf-8"))
        if (why := _broken(document, target))
    ]
    assert not broken, "\n  ".join(["links that lead nowhere:", *broken])


def test_a_document_in_docs_is_named_in_capitals() -> None:
    files = sorted(p.name for p in DOCS.glob("*.md"))
    assert {"CONCEPT.md", "RELEASING.md"} <= set(files)
    assert [f for f in files if not f.removesuffix(".md").isupper()] == []


def test_a_folder_in_docs_holds_the_parts_of_its_document() -> None:
    for folder in (p for p in DOCS.iterdir() if p.is_dir()):
        assert folder.name == folder.name.lower()
        assert (DOCS / f"{folder.name.upper()}.md").exists(), folder.name
        for part in folder.iterdir():
            assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*\.md", part.name), part


def _parts() -> list[Path]:
    return sorted((DOCS / "concept").glob("*.md"))


@pytest.mark.parametrize("part", _parts(), ids=lambda p: p.name)
def test_a_part_names_its_document_and_leads_back(part: Path) -> None:
    lines = part.read_text("utf-8").splitlines()
    assert lines[0].startswith("# Concept: ")
    assert lines[2].startswith("Part of the [concept](../CONCEPT.md)")


def test_the_overview_lists_every_part_with_its_sections() -> None:
    rows = dict(_ROW.findall((DOCS / "CONCEPT.md").read_text("utf-8")))
    assert sorted(rows) == [p.name for p in _parts()]
    for name, numbers in rows.items():
        held = _SECTION.findall((DOCS / "concept" / name).read_text("utf-8"))
        assert [n.strip() for n in numbers.split(",")] == held, name


def test_every_section_number_stands_once() -> None:
    numbers = [
        n
        for path in [DOCS / "CONCEPT.md", *_parts()]
        for n in _SECTION.findall(path.read_text("utf-8"))
    ]
    assert len(numbers) == len(set(numbers))
    assert {"1", "3", "4", "7a", "8a", "12"} <= set(numbers)


def test_the_documents_are_found() -> None:
    names = {p.relative_to(ROOT).as_posix() for p in _documents()}
    assert {
        "docs/CONCEPT.md",
        "docs/RELEASING.md",
        "docs/TOOL-SIZES.md",
        "docs/concept/architecture.md",
    } <= names


def test_the_anchor_follows_githubs_rules() -> None:
    assert anchor("3. Architecture") == "3-architecture"
    assert anchor("7a. Prompts") == "7a-prompts"
    assert anchor("8a. Result cache (`cache.py`)") == "8a-result-cache-cachepy"
    assert anchor("4. Transport & runtime") == "4-transport--runtime"


def test_the_check_sees_what_is_broken(tmp_path: Path) -> None:
    document = tmp_path / "NOTES.md"
    document.write_text(
        "# T\n\n## Here\n\n[a](#here) [b](#gone) [c](missing.md)\n"
        "[![x](https://img.example/x.svg)](LICENSE)\n```\n[d](nothing)\n```\n",
        "utf-8",
    )
    targets = _targets(document.read_text("utf-8"))
    assert targets == [
        "#here",
        "#gone",
        "missing.md",
        "https://img.example/x.svg",
        "LICENSE",
    ]
    assert [_broken(document, t) for t in targets] == [
        None,
        "no such heading",
        "no such file",
        None,
        "no such file",
    ]
    base = "https://github.com/benethos-hub/yahoo-finance-mcp/blob/main/"
    assert _broken(document, base + "SPECS.md#3-architecture") == "no such file"
    assert _broken(document, base + "docs/CONCEPT.md#nothing") == (
        "no such heading there"
    )
    assert _broken(document, base + "docs/concept/prompts.md#7a-prompts") is None
    assert _broken(ROOT / "README.md", "docs/CONCEPT.md") == (
        "relative, which PyPI cannot follow"
    )


_TTL_ROW = re.compile(r"^ *\| `([a-z_]+)` \| `([a-z_]+)` \| (\d+) (s|min|h) \|$", re.M)
_UNIT = {"s": 1, "min": 60, "h": 3600}
_CACHED = re.compile(r'@cache\.cached\(\s*"([a-z_]+)".*\n(?:@.*\n)*def ([a-z_]+)\(')
_CACHE_DOCS = [ROOT / "README.md", DOCS / "concept" / "output-and-cache.md"]


def _cached_functions() -> dict[str, str]:
    """Each cache category and the yahoo function it is decorated on."""
    yahoo = ROOT / "src" / "benethos_yahoo_finance_mcp" / "yahoo"
    return {
        category: function
        for path in yahoo.glob("*.py")
        for category, function in _CACHED.findall(path.read_text("utf-8"))
    }


@pytest.mark.parametrize("document", _CACHE_DOCS, ids=lambda p: p.name)
def test_the_ttl_table_is_the_one_in_settings(document: Path) -> None:
    rows = _TTL_ROW.findall(document.read_text("utf-8"))
    assert {name: int(n) * _UNIT[unit] for name, _, n, unit in rows} == DEFAULT_TTLS
    assert len(rows) == len(DEFAULT_TTLS)
    assert {name: tool for name, tool, _, _ in rows} == _cached_functions()


def test_the_concept_names_every_folder_mypy_reads() -> None:
    """The testing section says what the type check covers, and scripts/
    joined the list in pyproject.toml without it."""
    with (ROOT / "pyproject.toml").open("rb") as handle:
        folders = tomllib.load(handle)["tool"]["mypy"]["files"]
    text = (DOCS / "concept" / "testing.md").read_text("utf-8")
    assert [f for f in folders if f"`{f}/`" not in text] == []


# Where a document states the most entries the cache keeps.
_MOST_ENTRIES = [
    ("README.md", r"`YF_MCP_CACHE_MAX_ENTRIES` \| `([\d ]+)` \|"),
    ("README.md", r"at most ([\d ]+) entries"),
    ("output-and-cache.md", r"`YF_MCP_CACHE_MAX_ENTRIES`, default ([\d ]+),"),
]


@pytest.mark.parametrize(("name", "pattern"), _MOST_ENTRIES)
def test_the_most_entries_is_the_one_in_settings(name: str, pattern: str) -> None:
    [document] = [p for p in _CACHE_DOCS if p.name == name]
    [stated] = re.findall(pattern, document.read_text("utf-8"))
    assert int(stated.replace(" ", "")) == CACHE_MAX_ENTRIES


# A row of the tool table in CONCEPT §7, and a bound in its inputs cell,
# such as `limit` 1-25 (=8).
_TOOL_ROW = re.compile(r"^\| `(\w+)` \| (.*?) \|", re.MULTILINE)
_BOUND = re.compile(r"`(\w+)` (\d+)-(\d+) \(=(\d+)\)")


def _tool_rows() -> dict[str, str]:
    text = (DOCS / "concept" / "tools.md").read_text(encoding="utf-8")
    return dict(_TOOL_ROW.findall(text))


def test_the_bounds_in_the_tool_table_are_the_schemas():
    """Each range in the table is a parameter the schema bounds, with its
    minimum, maximum and default, and no bounded parameter is left out."""
    rows = _tool_rows()
    written = {
        (tool, param): (int(low), int(high), int(default))
        for tool, cell in rows.items()
        for param, low, high, default in _BOUND.findall(cell)
    }
    bounded = {
        (tool.name, param): (spec["minimum"], spec["maximum"], spec["default"])
        for tool in asyncio.run(build_server().list_tools())
        for param, spec in tool.input_schema["properties"].items()
        if "minimum" in spec and "maximum" in spec
    }
    assert written == bounded


@pytest.mark.parametrize("tool", ["get_sector", "get_industry", "get_market"])
def test_the_tool_table_names_the_longest_key(tool):
    assert f"at most {yahoo.KEY_MAX} characters" in _tool_rows()[tool]


_WORDS = {
    word: n
    for n, word in enumerate(
        "one two three four five six seven eight nine ten eleven twelve".split(), 1
    )
}
_NUMBER = r"(\d+|" + "|".join(_WORDS) + ")"


@functools.cache
def _server_counts() -> dict[str, int]:
    server = build_server()
    prompts = asyncio.run(server.list_prompts())

    def text(prompt) -> str:
        arguments = {a.name: "x" for a in prompt.arguments}
        [message] = asyncio.run(server.get_prompt(prompt.name, arguments)).messages
        return message.content.text

    rules = "give no buy, sell or hold recommendation."
    return {
        "tools": len(asyncio.run(server.list_tools())),
        "prompts": len(prompts),
        "data recipes": sum(text(p).endswith(rules) for p in prompts),
    }


# A count the prose states, the place it stands and how often. A count of
# the past, such as the tools a change once fixed, is no claim about today
# and stays out.
_COUNTS = [
    ("README.md", r"{} read-only tools", "tools", 1),
    ("README.md", r"{}(?: built-in)? prompts", "prompts", 2),
    ("README.md", r"{} recipes come with", "prompts", 1),
    ("docs/CONCEPT.md", r"the {} prompts", "prompts", 1),
    ("docs/concept/prompts.md", r"{} prompts in `prompts/`", "prompts", 1),
    ("docs/concept/prompts.md", r"{} data recipes", "data recipes", 1),
    ("docs/concept/architecture.md", r"{} read-only tools", "tools", 1),
    ("docs/concept/architecture.md", r"{} prompts", "prompts", 1),
    ("docs/concept/tool-coverage.md", r"{} tools registered", "tools", 1),
]


@pytest.mark.parametrize(
    ("path", "pattern", "what", "places"),
    _COUNTS,
    ids=[f"{path}:{pattern.format('n')}" for path, pattern, _, _ in _COUNTS],
)
def test_the_prose_counts_what_the_server_has(path, pattern, what, places):
    text = (ROOT / path).read_text(encoding="utf-8")
    regex = pattern.format(_NUMBER).replace(" ", r"\s+")
    found = re.findall(regex, text, flags=re.IGNORECASE)
    assert len(found) == places, (path, pattern, found)
    for number in found:
        count = int(number) if number.isdigit() else _WORDS[number.lower()]
        assert count == _server_counts()[what], (path, number, what)


def test_claude_md_counts_every_deliberate_broad_except():
    """Every Python file git tracks, scripts and workflows' helpers included.
    The marker is written in two parts so this test does not count itself."""
    marker = "noqa: " + "BLE001"
    places = sum(
        path.read_text(encoding="utf-8").count(marker)
        for path in tracked()
        if path.suffix == ".py"
    )
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    [number] = re.findall(
        rf"there\s+are\s+{_NUMBER}\s+such\s+places", text, flags=re.IGNORECASE
    )
    stated = int(number) if number.isdigit() else _WORDS[number.lower()]
    assert stated == places
