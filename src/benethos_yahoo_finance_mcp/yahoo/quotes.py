"""Finding an instrument and its price: search, quotes, history."""

from __future__ import annotations

import re
from typing import Any

import yfinance as yf
from yfinance.exceptions import YFRateLimitError

from .. import cache
from ..errors import RateLimitError, SymbolNotFoundError, ToolError
from ..formatting import MAX_ROWS, dataframe_to_records, to_jsonable
from . import tickers

# Fields surfaced from Ticker.fast_info for get_quote.
_QUOTE_FAST_FIELDS = (
    "currency",
    "exchange",
    "quoteType",
    "lastPrice",
    "previousClose",
    "open",
    "dayHigh",
    "dayLow",
    "lastVolume",
    "marketCap",
    "fiftyDayAverage",
    "twoHundredDayAverage",
    "yearHigh",
    "yearLow",
    "yearChange",
)

# The most matches a search returns.
SEARCH_MAX = 25

# The longest query a search takes, far past a company name or an ISIN. It goes
# to Yahoo in the URL and is hashed into the cache key.
QUERY_MAX = 200


@cache.cached("search")
def search(query: str, *, limit: int = 8) -> list[dict[str, Any]]:
    """Search Yahoo Finance by free text, ticker, or ISIN.

    Returns the matching instruments with their Yahoo ``symbol`` plus name,
    exchange, and type. The same endpoint resolves ISINs and tickers, so this
    doubles as symbol lookup.
    """
    query = (query or "").strip()
    if not query:
        raise ToolError("A non-empty search query is required.")

    limit = max(1, min(int(limit), SEARCH_MAX))
    with tickers.upstream(f"Search failed for {query!r}"):
        result = yf.Search(query, max_results=limit, news_count=0, lists_count=0)
        quotes = result.quotes or []

    matches: list[dict[str, Any]] = []
    for q in quotes[:limit]:
        matches.append(
            {
                "symbol": q.get("symbol"),
                "name": q.get("longname") or q.get("shortname"),
                "exchange": q.get("exchDisp") or q.get("exchange"),
                "type": q.get("typeDisp") or q.get("quoteType"),
                "sector": q.get("sector"),
                "industry": q.get("industry"),
            }
        )
    return matches


@cache.cached("quote")
def get_quote(symbol: str) -> dict[str, Any]:
    """Return the current quote and key intraday figures for ``symbol``."""
    ticker = tickers.get_ticker(symbol)
    with tickers.upstream(f"Failed to load quote for {symbol!r}"):
        fast = ticker.fast_info

    quote = _quote_row(symbol, fast, _QUOTE_FAST_FIELDS)
    if quote is None:
        raise SymbolNotFoundError(symbol)
    return quote


def _quote_row(
    symbol: str, fast: Any, fields: tuple[str, ...]
) -> dict[str, Any] | None:
    """The quote of ``symbol`` from its ``fast_info``, ``None`` without a price.

    Shared by get_quote and get_quotes. Reaching ``fast_info`` stays with each
    of them, since one fails the call there and the other counts a miss.
    """
    row = {
        "symbol": tickers.normalize(symbol),
        **_fast_fields(fast, fields, f"Failed to load quote for {symbol!r}"),
    }
    return row if row["lastPrice"] is not None else None


def _fast_fields(fast: Any, fields: tuple[str, ...], message: str) -> dict[str, Any]:
    """Read ``fields`` from a ``fast_info``, JSON-safe, ``None`` where missing.

    Some fields raise instead of returning nothing when Yahoo lacks them, and
    one missing field must not cost the rest. A rate limit is the exception,
    since every further field would hit it too.

    So is Yahoo out of reach. Every field then came back ``None`` and the
    quote read as an unknown symbol. Measured with an unreachable proxy: an
    unknown symbol raises ``KeyError`` for some fields, an unreachable Yahoo
    a ``ConnectionError``, which is an ``OSError``. A Yahoo that is down
    answers with a page instead of data, and some fields raise the
    ``JSONDecodeError`` of reading it. When no field came and one of them
    failed either way, the error says so, under ``message``.
    """
    out: dict[str, Any] = {}
    network: Exception | None = None
    for field in fields:
        try:
            value = fast.get(field)
        except YFRateLimitError as exc:
            raise tickers.wrap_upstream(exc, message) from exc
        except tickers.OUTAGE_ERRORS as exc:
            network, value = exc, None
        except Exception:  # noqa: BLE001 - some fields raise when unavailable
            value = None
        out[field] = to_jsonable(value)
    if network is not None and all(value is None for value in out.values()):
        raise tickers.wrap_upstream(network, message) from network
    tickers.answered(True)
    return out


# Compact field subset for multi-symbol quotes (smaller per-symbol payload than
# get_quote, so many symbols stay within the client's token budget).
_QUOTES_FAST_FIELDS = (
    "currency",
    "lastPrice",
    "previousClose",
    "open",
    "dayHigh",
    "dayLow",
    "marketCap",
)

# Hard cap on the number of symbols a single get_quotes call may return.
QUOTES_MAX = 50


# A call where every symbol missed is still a non-empty dict, so the default
# test would store it, and a momentary upstream hiccup would then answer every
# repeat of the call with "none found" for the whole TTL.
@cache.cached("quotes", worth_keeping=lambda result: result["count"] > 0)
def get_quotes(symbols: list[str], *, limit: int = QUOTES_MAX) -> dict[str, Any]:
    """Return compact current quotes for several symbols at once.

    Each symbol is looked up individually; symbols that return no data are
    reported under ``not_found`` instead of failing the whole call.
    """
    if not symbols:
        raise ToolError("At least one symbol is required.")

    limit = max(1, min(int(limit), QUOTES_MAX))
    # Normalize, drop blanks, de-duplicate (preserving order), and cap.
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in symbols:
        sym = tickers.normalize(raw)
        if sym and sym not in seen:
            seen.add(sym)
            cleaned.append(sym)
    if not cleaned:
        raise ToolError("At least one non-empty symbol is required.")
    truncated = len(cleaned) > limit
    cleaned = cleaned[:limit]

    quotes: list[dict[str, Any]] = []
    not_found: list[str] = []
    for sym in cleaned:
        try:
            ticker = tickers.get_ticker(sym)
        except RateLimitError:
            raise  # every further symbol would hit it too
        except ToolError:
            # An ISIN-shaped symbol Yahoo cannot resolve fails already here,
            # and so does a lookup that failed another way. One symbol does
            # not cost the batch, which the description promises.
            not_found.append(sym)
            continue
        try:
            fast = ticker.fast_info
        except YFRateLimitError as exc:
            raise tickers.wrap_upstream(
                exc, f"Failed to load quote for {sym!r}"
            ) from exc
        except Exception:  # noqa: BLE001 - treat as a per-symbol miss
            not_found.append(sym)
            continue

        row = _quote_row(sym, fast, _QUOTES_FAST_FIELDS)
        if row is None:
            not_found.append(sym)
        else:
            quotes.append(row)

    return {
        "count": len(quotes),
        "quotes": quotes,
        "not_found": not_found,
        "truncated": truncated,
    }


# The look-back windows get_history names to its caller. Yahoo takes any count
# of days, weeks, months or years as well: 7mo, 3y and 2wk answered with data
# on 2026-09-30, so a period passes when it is listed or has that shape.
# yfinance exports no constant for either set.
PERIODS = ("1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max")
_PERIOD_SHAPE = re.compile(r"[1-9][0-9]*(d|wk|mo|y)")

# The bar sizes Yahoo serves, a fixed set unlike the periods: 3h, 2d, 2wk and
# 10m came back empty on 2026-09-30, while 4h, missing from yfinance's own
# docstring, answered with data. 1h and 60m are the same bars.
INTERVALS = (
    "1m",
    "2m",
    "5m",
    "15m",
    "30m",
    "60m",
    "90m",
    "1h",
    "4h",
    "1d",
    "5d",
    "1wk",
    "1mo",
    "3mo",
)

# How many days back Yahoo keeps intraday bars, measured on 2026-09-30: 1m
# answered for 8 days and nothing for 9, 2m to 90m for 60 days and nothing for
# 61, the hourly bars for 730 days and nothing for 3 years. A range beyond
# that comes back empty, which is no sign of an unknown symbol.
_INTRADAY_DAYS = {
    "1m": 8,
    "2m": 60,
    "5m": 60,
    "15m": 60,
    "30m": 60,
    "90m": 60,
    "60m": 730,
    "1h": 730,
    "4h": 730,
}


@cache.cached("history")
def get_history(
    symbol: str,
    *,
    period: str = "1mo",
    interval: str = "1d",
    start: str | None = None,
    end: str | None = None,
    limit: int = MAX_ROWS,
) -> dict[str, Any]:
    """Return historical OHLCV data for ``symbol``.

    ``period`` is ignored when ``start`` is given, and ``end`` is used only
    together with ``start``. Each argument is checked only when it is used.
    Yahoo answers a value it does not know with no rows at all, which would
    read as an unknown symbol, so the check comes first.
    """
    interval = (interval or "").strip().lower()
    if interval not in INTERVALS:
        raise ToolError(
            f"Invalid interval {interval!r}, expected one of {', '.join(INTERVALS)}."
        )
    if start:
        start, end = tickers.checked_range(start, end)
    else:
        end = None
        period = (period or "").strip().lower()
        if period not in PERIODS and not _PERIOD_SHAPE.fullmatch(period):
            raise ToolError(
                f"Invalid period {period!r}, expected one of {', '.join(PERIODS)}, "
                "or a count of d, wk, mo or y such as 7mo."
            )

    ticker = tickers.get_ticker(symbol)
    kwargs: dict[str, Any] = {"interval": interval, "auto_adjust": True}
    if start:
        kwargs["start"] = start
        if end:
            kwargs["end"] = end
    else:
        kwargs["period"] = period

    with tickers.upstream(f"Failed to load history for {symbol!r}"):
        df = ticker.history(**kwargs)

    if df is None or df.empty:
        tickers.reachable(ticker, f"Failed to load history for {symbol!r}")
        if interval in _INTRADAY_DAYS:
            raise ToolError(
                f"No {interval} bars for {tickers.normalize(symbol)!r} in that "
                f"range. Yahoo keeps {interval} bars for the last "
                f"{_INTRADAY_DAYS[interval]} days only, so ask for a range inside "
                "them or a larger interval. If the range is recent, the symbol "
                "may be unknown: use the 'search' tool to look it up."
            )
        if start:
            raise tickers.empty_range(symbol, start, end)
        raise SymbolNotFoundError(symbol)

    rows = dataframe_to_records(df, max_rows=limit, index_name="date")
    return {
        "symbol": tickers.normalize(symbol),
        "interval": interval,
        "period": None if start else period,
        "start": start,
        "end": end,
        "count": len(rows),
        "truncated": len(df) > len(rows),
        "rows": rows,
    }
