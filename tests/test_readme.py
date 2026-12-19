"""What the README holds: its contents list, its tool table, its ports.

Its links, that each one leads somewhere and none is relative, since PyPI
renders the README without the repository around it, are checked with
every other document's in test_docs.py. The reader of links and headings
both use is in repo_helpers.py, and its self-tests stand here.
"""

from __future__ import annotations

import re
from pathlib import Path

from repo_helpers import FENCE, anchor, targets

README = Path(__file__).resolve().parent.parent / "README.md"


def test_link_check_would_catch_a_relative_target() -> None:
    """The guard is worth having only if it actually fires."""
    sample = "See [LICENSE](LICENSE) and [docs](https://example.com).\n"
    assert targets(sample) == ["LICENSE", "https://example.com"]


def test_link_check_sees_through_a_badge() -> None:
    """A badge nests an image inside a link, and the outer target is the one
    that has to be checked."""
    sample = "[![License](https://img.shields.io/badge/x)](LICENSE)\n"
    assert targets(sample) == ["https://img.shields.io/badge/x", "LICENSE"]


def test_link_check_sees_an_html_image() -> None:
    """An ``<img>`` tag is no Markdown link, and its source breaks the same way."""
    sample = '# <img src="assets/icon.svg" alt="" width="40"> Title\n'
    assert targets(sample) == ["assets/icon.svg"]


def test_link_check_ignores_code_blocks() -> None:
    """A path inside a fenced block is an example, not a link."""
    sample = "Text [ok](https://example.com)\n\n```\ncp [a](b) elsewhere\n```\n"
    assert targets(sample) == ["https://example.com"]


# The contents list follows one rule: a line per section, its subsections
# indented under it, in the order of the text. A new heading without its line
# is easy to miss, the list still looks complete.
_SECTION = re.compile(r"^(##|###) (.+)$", re.MULTILINE)
_ENTRY = re.compile(r"^( *)- \[[^\]]+\]\(#([^)]+)\)$", re.MULTILINE)


def _sections(markdown: str) -> list[tuple[int, str]]:
    """Every section and subsection as (depth, anchor), in order."""
    return [
        (len(hashes) - 2, anchor(text))
        for hashes, text in _SECTION.findall(FENCE.sub("", markdown))
    ]


def _contents(markdown: str) -> list[tuple[int, str]]:
    """The contents list as (depth, anchor), two spaces of indent a level."""
    block = markdown.split("**Contents**", 1)[1].split("\n## ", 1)[0]
    return [(len(indent) // 2, anchor) for indent, anchor in _ENTRY.findall(block)]


def test_contents_lists_every_section_in_order() -> None:
    text = README.read_text(encoding="utf-8")
    sections, contents = _sections(text), _contents(text)
    assert sections, "the README has no sections, so this checked nothing"
    assert contents == sections, (
        "the contents list does not match the headings. Every ## gets a line, "
        "every ### an indented line under its section, in the order of the "
        f"text.\nmissing: {[s for s in sections if s not in contents]}"
        f"\nextra: {[c for c in contents if c not in sections]}"
    )


def test_contents_check_would_catch_a_missing_subsection() -> None:
    sample = (
        "**Contents**\n\n- [A](#a)\n\n## A\n\n### B\n\n```\n## not a heading\n```\n"
    )
    assert _sections(sample) == [(0, "a"), (1, "b")]
    assert _contents(sample) == [(0, "a")]


# Adding a tool and forgetting its README row is the realistic version of this
# mistake: the tool works, every test passes, and the only symptom is that
# nobody reading the documentation knows it exists. The reverse, a row for a
# tool that was renamed or removed, sends people after something that is not
# there.
def test_readme_documents_exactly_the_registered_tools() -> None:
    import asyncio

    from benethos_yahoo_finance_mcp.server import mcp

    registered = {tool.name for tool in asyncio.run(mcp.list_tools())}
    documented = set(
        re.findall(
            r"`(get_[a-z_]+|search|screen|server_status)`",
            README.read_text(encoding="utf-8"),
        )
    )

    undocumented = sorted(registered - documented)
    assert not undocumented, (
        f"registered but absent from the README: {undocumented}. A tool nobody "
        "can read about is a tool nobody uses."
    )

    phantom = sorted(documented - registered)
    assert not phantom, (
        f"described in the README but not registered: {phantom}. Readers will "
        "go looking for something that is not there."
    )


def test_every_published_port_in_a_docker_run_is_on_the_loopback_address() -> None:
    """The image binds every interface, so ``-p 8000:8000`` reaches the LAN."""
    readme = README.read_text(encoding="utf-8")
    published = re.findall(r"^docker run\b.*?\s-p\s+(\S+)", readme, re.MULTILINE)
    assert published, "no docker run with a published port found"
    for port in published:
        assert port.startswith("127.0.0.1:"), port
