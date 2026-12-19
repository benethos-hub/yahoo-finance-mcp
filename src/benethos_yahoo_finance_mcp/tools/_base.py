"""What every tool shares: the symbol parameter, the hints, the log line.

A tool is registered with :func:`register_tool`, which sets the annotations
every tool carries and wraps it so each call writes its one line to the log.
"""

from __future__ import annotations

import inspect
import time
from collections.abc import Callable
from functools import wraps
from typing import TYPE_CHECKING, Annotated, Any

from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field
from pydantic_core import to_json

from .. import logbook, yahoo
from ..errors import RateLimitError

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer

# Every tool here only reads, and every one of them asks Yahoo, so they all
# carry the same two hints. A client may use them to call a read-only tool
# without asking the user first. destructiveHint and idempotentHint are left
# out on purpose: the spec defines them only for tools that are not read-only,
# and this server has none, so they would be bytes in every tool listing that
# no client is meant to read.
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)

# Repeated once per symbol-taking tool, so every character here is paid 17 times
# in the client's context.
#
# This used to carry a long warning that an ISIN is not a symbol. A plain ISIN
# works now — measured 2026-08-16, all 18 symbol-taking tools return correct
# data for one — so the warning guarded against a failure mode that no longer
# exists. Only the company-name case still needs `search`.
#
# The resolution is not Yahoo's. Its data endpoints answer an ISIN with 404 or
# no rows, checked 2026-09-30. yfinance's Ticker constructor recognises the
# ISIN pattern, looks it up through Yahoo's search and uses the ticker found.
#
# The length is bounded in the schema as well, so a caller cannot hand the
# server an arbitrarily long string to carry around. The shape itself is
# checked in yahoo.tickers, which answers anything else with "not found".
Symbol = Annotated[
    str,
    Field(
        description=(
            "A Yahoo ticker or an ISIN, e.g. 'AAPL', 'SAP.DE' or "
            "'US0378331005'. For a company name, use 'search' first."
        ),
        max_length=yahoo.SYMBOL_MAX,
    ),
]


def register_tool(server: MCPServer, tool: Callable[..., Any], title: str) -> None:
    """Add ``tool`` to ``server`` with its title, the shared hints and its log line.

    The title is what a client shows a person in place of the name. It is
    for display only, the model reads the name and the description.
    """
    # The SDK takes the docstring as it stands, and before Python 3.13 that
    # keeps the indentation of every line after the first.
    server.add_tool(
        _logged(tool),
        title=title,
        description=inspect.cleandoc(tool.__doc__ or ""),
        annotations=READ_ONLY,
    )


def _logged(tool: Callable[..., Any]) -> Callable[..., Any]:
    """The tool, writing its one log line per call and packing its result.

    ``wraps`` carries the name, the docstring and the signature over, so the
    schema a client sees is the tool's own. The SDK passes arguments by name,
    which is what the line reads its subject from.
    """
    name = tool.__name__

    @wraps(tool)
    def logged(**arguments: Any) -> Any:
        started = time.perf_counter()
        with logbook.calls.watching_cache():
            try:
                # What yfinance remembered from an earlier call would be
                # answered again, without asking, for the rest of the process.
                yahoo.forget_requests()
                result = tool(**arguments)
            except RateLimitError:
                logbook.upstream.rate_limited(name, arguments)
                raise
            except Exception as exc:
                logbook.calls.ended(name, arguments, exc, time.perf_counter() - started)
                raise
            logbook.calls.read(name, arguments, result, time.perf_counter() - started)
        return _packed(result)

    return logged


def _packed(result: Any) -> CallToolResult:
    """The result as the client receives it: compact text, structured copy.

    The text is what Claude Desktop hands the model, so its form is decided
    here and not by the SDK. Handed a plain value, the SDK writes an object
    as the same compact JSON since 2.4.0, where it indented by two spaces
    before, two fifths more bytes on a 250-row history. A list it sends as
    one text block per item, so ``search`` would arrive in pieces. The text
    is written here as one block, without indentation and with non-ASCII
    characters as they are, and the SDK only validates the structured copy
    against the tool's output schema before sending both.

    A tool returning a list (``search``) is published with the schema
    ``{"result": [...]}``, since the SDK wraps anything but an object, and the
    structured copy has to match that schema.
    """
    structured = {"result": result} if isinstance(result, list) else result
    text = to_json(result, fallback=str).decode()
    return CallToolResult(
        content=[TextContent(type="text", text=text)], structured_content=structured
    )
