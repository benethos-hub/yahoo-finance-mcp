"""The MCP server: its identity and the instructions it sends a client.

:func:`build_server` makes a server with every tool from :mod:`.tools` and
every prompt from :mod:`.prompts` registered. Nothing runs at import beyond
definitions, the command line in :mod:`.cli` decides when a server is built and
which transport it is handed to.
"""

from __future__ import annotations

from typing import Any

from mcp import MCPError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError as SDKToolError
from mcp.types import INVALID_PARAMS
from pydantic import ValidationError

from . import __version__, errors, logbook
from .prompts import register_prompts
from .tools import register_tools

# Sent once during the initialize handshake, not per tool, so this is the
# natural place for rules that hold across the whole server.
#
# Do not rely on it. Verified against Claude Desktop 2026-08-16: the shortened
# tool descriptions arrive, these instructions do not. Whether a client surfaces
# them is entirely its own decision, and at least one major client does not.
# Anything that must reach the model therefore also has to be stated at the tool
# or parameter itself, however briefly. This block is kept because it costs
# nothing per request and other clients may well use it.
_INSTRUCTIONS = """\
Read-only access to Yahoo Finance market data. Three things decide whether a \
call succeeds, and two more decide whether its answer is read correctly.

Symbols. Every tool taking a `symbol` accepts a Yahoo ticker such as `AAPL`, \
`SAP.DE` or `BTC-USD`, or a plain ISIN such as `US0378331005`, which is \
looked up through Yahoo's search and replaced by its ticker before the call. \
Pass either through unchanged — a symbol should never be \
assembled or transformed. A company name is not a symbol: resolve it with \
`search` and pass back what that returns. German WKNs resolve nowhere, not even \
through `search`, so ask for a ticker, an ISIN or the company name instead. \
Four tools are the exceptions: `get_sector`, `get_industry` and `get_market` \
take a key, not a ticker, and `screen` takes filters and finds the symbols \
itself.

Missing data is normal. Analyst, holder, earnings, insider, filing, \
calendar, statement and share-count data exist for equities only, and for an \
ETF, fund or crypto those \
tools answer with an error that says so, which does not mean the symbol is \
wrong. `get_fund_data` is the reverse and fails for anything that is not a \
fund. An empty field usually means the instrument has no such data, not that \
the call went wrong.

Rate limits. Yahoo throttles aggressively and unpredictably. A rate-limit error \
is temporary and says nothing about the arguments — wait and retry rather than \
changing the call.

Currencies are never converted. Every price is in the instrument's own \
currency (`currency`). A market cap beside a price in a subunit (GBp, ZAc, \
ILA, KWF) is in the main unit, and statement figures are in \
`financialCurrency` of `get_company_info`. Comparing `AAPL` with `SAP.DE`, or \
summing them, means mixing USD and EUR, and nothing in the data will flag that.

Results are capped, mostly in silence. Only `get_history`, `get_quotes` and \
`get_options` report a `truncated` flag, and `screen` reports the `total` \
number of matches. Every other tool quietly returns at \
most its top or most recent rows, so a short list is not evidence that the list \
is short. Where a tool takes a `limit`, raise it rather than concluding there is \
no more.

Data is delayed and may be incomplete. This is not investment advice.
"""


class _Server(MCPServer):
    """The SDK's server, which refuses an argument the tool does not have,
    notes every refused call in the log, and refuses a bad prompt request
    with a message that carries none of the request's input.

    Validation runs before the tool, so its own line never sees such a call.
    """

    async def call_tool(
        self, name: str, arguments: dict[str, Any], *args: Any, **kwargs: Any
    ) -> Any:
        # The SDK drops an argument the tool does not have without a word, so
        # get_history with "limit" answered the default period as if asked
        # for it. The names come from tools/list, not from the SDK's
        # internals. An unknown tool stays the SDK's to answer.
        known = {
            t.name: t.input_schema.get("properties", {})
            for t in await self.list_tools()
        }
        properties = known.get(name)
        if properties is not None:
            unknown = sorted(set(arguments or {}) - set(properties))
            if unknown:
                # The key is the caller's text, so the line names none.
                logbook.calls.arguments_refused(name, ["unknown argument"])
                allowed = ", ".join(sorted(properties)) or "none"
                raise errors.ToolError(
                    f"{name} has no argument {unknown[0][:40]!r}. "
                    f"Its arguments: {allowed}."
                )
        try:
            return await super().call_tool(name, arguments, *args, **kwargs)
        except SDKToolError as exc:
            if isinstance(exc.__cause__, ValidationError):
                fields = sorted(
                    {
                        ".".join(str(p) for p in err["loc"])
                        for err in exc.__cause__.errors()
                    }
                )
                logbook.calls.arguments_refused(name, fields)
            raise

    async def get_prompt(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """A prompt, or a refusal that carries none of the request's input.

        The SDK turns every failure to render into a ``ValueError`` with the
        failure's text, which its dispatcher logs with a traceback: an unknown
        name as the client sent it, line breaks and escape codes included, and
        pydantic's error for a misnamed or undeclared argument with the values
        of the arguments, share counts of ``dividend_calendar`` among them. An
        ``MCPError`` goes to the client as it is and to no log (CONCEPT §4).
        """
        try:
            return await super().get_prompt(name, arguments, *args, **kwargs)
        except ValueError:
            raise MCPError(
                INVALID_PARAMS,
                "Unknown prompt or invalid arguments. prompts/list names every "
                "prompt and its arguments.",
            ) from None


def build_server(transport: str = "stdio") -> MCPServer:
    """A server with every tool and prompt, ready to be handed to ``transport``.

    ``name`` is the programmatic identifier reported in the MCP initialize
    handshake and is kept identical to the PyPI distribution name, so the
    server a client lists is traceable to the package it came from. ``title``
    is what a client shows to a person, ``website_url`` where it can read
    more. The transport is only reported, by ``server_status``, whose uptime
    starts here.
    """
    server = _Server(
        name="benethos-yahoo-finance-mcp",
        title="Unofficial Yahoo Finance MCP Server",
        version=__version__,
        instructions=_INSTRUCTIONS,
        website_url="https://github.com/benethos-hub/yahoo-finance-mcp",
        # Left at its default the constructor calls logging.basicConfig with
        # a handler of its own, Rich's where rich is installed. The log is
        # logbook.output's alone.
        log_level=None,
        # The tools and prompts never change while the server runs, so there
        # is nothing to subscribe to. Served, a client's open
        # subscriptions/listen stream kept the HTTP server from ever stopping.
        subscriptions=False,
    )
    register_tools(server, transport)
    register_prompts(server)
    return server


def __getattr__(name: str) -> Any:
    """``server.mcp``: a server built on first use, for inspecting the tools.

    Kept for the one-liners that list what a client would see, see CLAUDE.md.
    Serving goes through :func:`build_server` from the command line.
    """
    if name == "mcp":
        server = build_server()
        globals()["mcp"] = server
        return server
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
