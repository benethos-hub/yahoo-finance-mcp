"""Where the log goes: one handler, on stderr, installed by the command line.

stdout carries the MCP JSON-RPC stream under stdio, so nothing here ever
writes to it. Nothing is installed at import either. :func:`configure` is
called once from ``cli.main``, and a program that imports the package and
builds a server itself keeps whatever logging it set up.

A line another library writes is reduced to printable characters on its way
out, since it may quote what a caller sent, and its traceback keeps its frames
but not the text of the exception.
"""

from __future__ import annotations

import logging
import sys
import traceback

from . import access, formats
from ._describe import PACKAGE, one_line
from .access import ACCESS_LOGGER

# The chosen level applies to this package (PACKAGE) and to uvicorn's request
# log. Everything else inherits the root logger's WARNING, so a library nobody
# listed, asyncio's DEBUG line about its event loop say, stays out of the log
# at every level.

# Libraries pinned at WARNING by name on top of that, because what they say
# below it is noise or must not be in the log at all, and a pin holds even
# where something else lowers the root logger. The SDK's ``mcp`` logger quotes
# the text of every failed call at INFO, and that text is written for the
# model. ``sse_starlette`` logs every chunk it streams at DEBUG, which is every
# tool result in full, Yahoo's data and all. A failure the SDK did not expect
# still comes through, as an ERROR with its traceback.
QUIET = (
    "mcp",
    "sse_starlette",
    "curl_cffi",
    "urllib3",
    "peewee",
    "httpx2",
    "httpcore2",
)

# Held at CRITICAL, which in practice means silent. yfinance logs an unknown
# symbol as up to four ERROR lines, one of them Yahoo's whole answer body,
# while the tool has already said "not found" in a line of its own, or listed
# the symbol under not_found in a clean answer. That is Yahoo's data in the log,
# which no line here may carry. What yfinance raises still reaches the log,
# through the tool's own line and, for the unexpected kind, with a traceback.
SILENT = ("yfinance",)


class _Handler(logging.StreamHandler):
    """The stderr handler, a class of its own so it is found again."""


class _ForeignLines(logging.Filter):
    """Reduces a line another library wrote to printable characters.

    Such a line may quote what a caller sent, the SDK's SSE transport names a
    rejected ``session_id`` from the query string say, and a line break in it
    would forge a second line. This package's lines and uvicorn's request log
    are shaped already and pass untouched. A traceback keeps its frames and
    the class of each exception, but not its text: the SDK logs a malformed
    message on its SSE transport with ``logger.exception``, and pydantic's
    error text quotes the body the caller sent. A line whose arguments do
    not fit its placeholders goes out as written, since logging lets a
    filter's error through to the library that logged.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        name = record.name
        if name in (PACKAGE, ACCESS_LOGGER) or name.startswith(f"{PACKAGE}."):
            return True
        try:
            text = record.getMessage()
        except Exception:  # noqa: BLE001 - a foreign record whose args do not fit its msg must not fail the library's logging call
            text = str(record.msg)
        record.msg = one_line(text)
        record.args = ()
        if record.exc_info and record.exc_info[1] is not None:
            record.msg += "\n" + _frames_only(record.exc_info[1])
            record.exc_info = None
            record.exc_text = None
        return True


def _frames_only(exc: BaseException) -> str:
    """The traceback of ``exc`` and of what caused it, without their texts.

    Each exception of the chain is named by its class after its frames, the
    oldest first as Python prints them. A frame shows a line of the
    library's source, never a value.
    """
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and all(current is not seen for seen in chain):
        chain.append(current)
        context = None if current.__suppress_context__ else current.__context__
        current = current.__cause__ or context
    lines: list[str] = []
    for item in reversed(chain):
        lines.append("Traceback (most recent call last):\n")
        lines.extend(traceback.format_list(traceback.extract_tb(item.__traceback__)))
        kind = type(item)
        module = "" if kind.__module__ == "builtins" else f"{kind.__module__}."
        lines.append(f"{module}{kind.__qualname__}\n")
    return "".join(lines).rstrip("\n")


def configure(level: str) -> None:
    """Send this server's lines at ``level`` and above to stderr.

    The line is plain, or in colour when stderr is a terminal, see
    :mod:`.formats`.

    ``level`` applies to this package and to uvicorn's request log. The root
    logger stays at WARNING, so every other library says only what went
    wrong. A second call only changes the level. When the root logger
    already has handlers of someone else's, as under a test runner, they are
    kept and none is added, the way ``logging.basicConfig`` behaves.
    """
    root = logging.getLogger()
    ours = [h for h in root.handlers if isinstance(h, _Handler)]
    if not root.handlers:
        handler = _Handler(sys.stderr)
        handler.setFormatter(formats.for_stderr())
        root.addHandler(handler)
        ours = [handler]
    for handler in ours:
        handler.setLevel(level)
        if not any(isinstance(f, _ForeignLines) for f in handler.filters):
            handler.addFilter(_ForeignLines())
    root.setLevel(logging.WARNING)
    logging.getLogger(PACKAGE).setLevel(level)
    for name in QUIET:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in SILENT:
        logging.getLogger(name).setLevel(logging.CRITICAL)
    access.configure(level)
