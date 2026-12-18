"""The size of every tool definition in the docs, held to what the server sends.

scripts/sync_tool_sizes.py writes the table in docs/TOOL-SIZES.md and the
total in the README. These tests fail while either differs from what it
would write. That also catches a new version of ``mcp`` or ``pydantic`` that
writes the schemas differently, which is the comparison of the schemas a bump
asked for by hand before.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

from benethos_yahoo_finance_mcp.server import mcp
from repo_helpers import load_script

REPO = Path(__file__).resolve().parent.parent


SYNC = load_script(REPO / "scripts" / "sync_tool_sizes.py", "sync_tool_sizes")
DOC = SYNC.SIZES_DOC.read_text(encoding="utf-8")
README = SYNC.README.read_text(encoding="utf-8")


def _rows(text: str) -> list[str]:
    block = text.split(SYNC.START, 1)[1].split(SYNC.END, 1)[0]
    return re.findall(r"^\| `([a-z_]+)` \|", block, flags=re.MULTILINE)


def test_the_table_is_what_the_server_sends():
    assert SYNC.synced_doc(DOC, mcp) == DOC, f"run: {SYNC.COMMAND}"


def test_the_readme_states_the_total_of_the_table():
    assert SYNC.synced_readme(README, mcp) == README, f"run: {SYNC.COMMAND}"


def test_every_registered_tool_has_one_row():
    names = [t.name for t in asyncio.run(mcp.list_tools())]
    assert _rows(DOC) == names


def test_every_registered_tool_has_a_measured_answer():
    """The answer sizes are a measurement, so only the rows are held."""
    answers = DOC.split("## What an answer costs", 1)[1]
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    measured = set(re.findall(r"^\| `([a-z_]+)` \|", answers, flags=re.MULTILINE))
    assert measured == names, (
        "add a call to SIZE_CALLS in tests/smoke.py and a row to the answer "
        "table here, measured by the last section of uv run python tests/smoke.py"
    )


def test_the_tokens_are_the_estimate_and_said_to_be_one():
    assert SYNC.estimate(27_195) == 6_799
    assert "The tokens are an estimate, the characters divided by four" in DOC
    assert "Tokens, estimated" in DOC


def test_syncing_touches_nothing_but_the_table_and_the_total(tmp_path):
    """A stale copy comes back whole, and a second run finds nothing to do."""
    head, rest = DOC.split(SYNC.START, 1)
    _, tail = rest.split(SYNC.END, 1)
    doc = tmp_path / "TOOL-SIZES.md"
    stale_row = "\n| `gone` | 1 | 2 | 3 |\n"
    doc.write_text(head + SYNC.START + stale_row + SYNC.END + tail, encoding="utf-8")
    readme = tmp_path / "README.md"
    stale = SYNC.TOTAL.sub(
        "The 3 tool definitions come to 9 characters, about 2 tokens", README
    )
    readme.write_text(stale, encoding="utf-8")
    first = SYNC.write(doc, readme, mcp)
    assert first is True
    assert doc.read_text(encoding="utf-8") == DOC
    assert readme.read_text(encoding="utf-8") == README
    second = SYNC.write(doc, readme, mcp)
    assert second is False
    assert b"\r\n" not in doc.read_bytes()


def test_a_readme_that_no_longer_fits_leaves_the_table_alone(tmp_path):
    doc = tmp_path / "TOOL-SIZES.md"
    stale = DOC.replace(SYNC.END, "\n| `gone` | 1 | 2 | 3 |\n" + SYNC.END)
    doc.write_text(stale, encoding="utf-8", newline="\n")
    readme = tmp_path / "README.md"
    readme.write_text("no total here", encoding="utf-8")
    before = doc.read_bytes()
    with pytest.raises(ValueError, match="0 sentences"):
        SYNC.write(doc, readme, mcp)
    assert doc.read_bytes() == before


@pytest.mark.parametrize("copies", [0, 2])
def test_the_readme_holds_the_total_once(copies):
    sentence = "The 3 tool definitions come to 9 characters, about 2 tokens. "
    with pytest.raises(ValueError, match=f"{copies} sentences"):
        SYNC.synced_readme(sentence * copies, mcp)


@pytest.mark.parametrize("marker", [SYNC.START, SYNC.END])
def test_a_missing_marker_is_named(marker):
    with pytest.raises(ValueError, match="0 of") as caught:
        SYNC.synced_doc(DOC.replace(marker, ""), mcp)
    assert marker in str(caught.value)
