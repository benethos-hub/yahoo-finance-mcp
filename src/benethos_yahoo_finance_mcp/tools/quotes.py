"""Finding an instrument and its price: search, quotes, history."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

from .. import yahoo
from ._base import Symbol, register_tool

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer

_PERIOD_DESC = (
    "Look-back window: "
    + ", ".join(yahoo.PERIODS)
    + ", or any count of d, wk, mo or y of at most "
    + f"{yahoo.PERIOD_YEARS_MAX} years, such as 7mo. Ignored when 'start' is given."
)
_INTERVAL_DESC = (
    "Bar size. One of: "
    + ", ".join(yahoo.INTERVALS)
    + ". Intraday intervals only cover recent dates."
)


def search(
    query: Annotated[
        str,
        Field(
            description="Company name, ticker symbol, or ISIN to look up. A "
            "German WKN finds nothing.",
            max_length=yahoo.QUERY_MAX,
        ),
    ],
    limit: Annotated[
        int,
        Field(
            description="Maximum number of matches to return.",
            ge=1,
            le=yahoo.SEARCH_MAX,
        ),
    ] = 8,
) -> list[dict[str, Any]]:
    """Search Yahoo Finance by company name, ticker symbol, or ISIN.

    Use this to turn a company name into a Yahoo `symbol` that the other
    tools accept. They take an ISIN directly. Returns up to `limit` matches
    (1-25), each with its symbol, name, exchange, instrument type, sector and
    industry.
    """
    return yahoo.search(query, limit=limit)


def get_quote(symbol: Symbol) -> dict[str, Any]:
    """Get the current price and key intraday figures for a Yahoo symbol.

    One symbol: currency, exchange, last price, previous close, open, day
    high/low, volume, market cap, 50- and 200-day averages and the 52-week
    range and change. To
    compare several symbols use `get_quotes`, for past prices `get_history`,
    for valuation and the business profile `get_company_info`. No timestamp
    comes with the price, and Yahoo may show it with the exchange's delay.
    The 52-week change is a fraction, the last price against the close a
    year earlier. A mutual fund has no open, day high/low or volume. A price
    in GBp, ZAc or ILA is in hundredths of GBP, ZAR or ILS, one in KWF in
    thousandths of KWD, and the market cap beside it is in the main unit.
    """
    return yahoo.get_quote(symbol)


def get_quotes(
    symbols: Annotated[
        list[Annotated[str, Field(max_length=yahoo.SYMBOL_MAX)]],
        Field(
            description="Yahoo tickers or ISINs, e.g. ['AAPL', 'MSFT', "
            f"'SAP.DE']. Not company names. Up to {yahoo.QUOTES_MAX}, extras are "
            "dropped."
        ),
    ],
) -> dict[str, Any]:
    """Get compact current quotes for several Yahoo symbols in one call.

    Use this to compare or fetch prices for multiple tickers at once. Each symbol
    is looked up individually and returns currency, last price, previous close,
    open, day high/low, and market cap. Symbols that return no data are listed
    under `not_found` rather than failing the whole call, and `truncated`
    is set when more than 50 were passed. The call fails only when no quote
    came back at all and a symbol failed, or when Yahoo is rate-limiting or
    down. A mutual fund has no open or day high/low.
    """
    return yahoo.get_quotes(symbols)


def get_history(
    symbol: Symbol,
    period: Annotated[str, Field(description=_PERIOD_DESC)] = "1mo",
    interval: Annotated[str, Field(description=_INTERVAL_DESC)] = "1d",
    start: Annotated[
        str | None,
        Field(description="Start date 'YYYY-MM-DD'. Overrides 'period' when set."),
    ] = None,
    end: Annotated[
        str | None,
        Field(
            description="End date 'YYYY-MM-DD', exclusive: for one day pass the "
            "day after. Used only together with 'start'."
        ),
    ] = None,
) -> dict[str, Any]:
    """Get historical OHLCV (open/high/low/close/volume) data for a symbol.

    Use it for past prices and for returns or drawdowns over a period, and
    `get_quote` for the price right now. Query a look-back `period` or an
    explicit `start`/`end` range. Each row has `date`, `Open`, `High`, `Low`,
    `Close`, `Volume`, and the `Dividends` and `Stock Splits` of that bar.
    Prices are adjusted for splits and dividends, so an old close is lower
    than what was quoted then and a change between two closes includes the
    dividends. During trading hours the last row is the running session, not
    a close. Results are capped at the most recent 250 rows, with `truncated`
    set when cut.
    """
    return yahoo.get_history(
        symbol, period=period, interval=interval, start=start, end=end
    )


def register(server: MCPServer) -> None:
    """Add this module's tools to ``server``, in listing order."""
    for tool, title in (
        (search, "Search instruments"),
        (get_quote, "Quote"),
        (get_quotes, "Quotes for several symbols"),
        (get_history, "Price history"),
    ):
        register_tool(server, tool, title)
