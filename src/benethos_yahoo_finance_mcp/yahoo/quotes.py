"""Finding an instrument and its price: search, quotes, history."""

from __future__ import annotations

import re
from typing import Any

from yfinance.exceptions import YFRateLimitError

from .. import cache
from ..errors import RateLimitError, SymbolNotFoundError, ToolError
from ..formatting import MAX_ROWS, dataframe_to_records, to_jsonable
from . import tickers

# The fields of get_quote, each with the key of Ticker.info it is read from.
# yearChange is the one field not read there, see _year_change.
_QUOTE_FIELDS = {
    "currency": "currency",
    "exchange": "exchange",
    "quoteType": "quoteType",
    "lastPrice": "regularMarketPrice",
    "previousClose": "regularMarketPreviousClose",
    "open": "regularMarketOpen",
    "dayHigh": "regularMarketDayHigh",
    "dayLow": "regularMarketDayLow",
    "lastVolume": "regularMarketVolume",
    "marketCap": "marketCap",
    "fiftyDayAverage": "fiftyDayAverage",
    "twoHundredDayAverage": "twoHundredDayAverage",
    "yearHigh": "fiftyTwoWeekHigh",
    "yearLow": "fiftyTwoWeekLow",
}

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
    result = tickers.searched(
        query,
        f"Search failed for {query!r}",
        max_results=limit,
        news_count=0,
        lists_count=0,
    )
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
    message = f"Failed to load quote for {symbol!r}"
    with tickers.upstream(message):
        info = ticker.info or {}

    quote = _quote_row(symbol, info, _QUOTE_FIELDS)
    if quote is None:
        tickers.reachable(ticker, message)
        raise SymbolNotFoundError(symbol)

    with tickers.upstream(message):
        year = ticker.history(period="1y", interval="1d", auto_adjust=False)
    quote["yearChange"] = _year_change(quote["lastPrice"], year)
    return quote


def _quote_row(
    symbol: str, info: dict[str, Any], fields: dict[str, str]
) -> dict[str, Any] | None:
    """The quote of ``symbol`` from its ``info``, ``None`` without a price."""
    row = {
        "symbol": tickers.normalize(symbol),
        **{name: to_jsonable(info.get(key)) for name, key in fields.items()},
    }
    return row if row["lastPrice"] is not None else None


def _year_change(price: Any, year: Any) -> float | None:
    """The change of ``price`` against the first close of ``year``, daily bars.

    The one figure this server computes itself, since Yahoo's own does not
    hold. On 2026-12-18 its ``fiftyTwoWeekChangePercent`` had the wrong sign
    for EURUSD=X and GBPUSD=X, and its ``52WeekChange`` is a percentage for
    an index and a fraction for a share. A history shorter than a year gives
    the change since the first price. ``None`` where nothing can be said.
    """
    if not isinstance(price, (int, float)) or year is None or year.empty:
        return None
    closes = year["Close"].dropna() if "Close" in year else None
    if closes is None or closes.empty:
        return None
    first = float(closes.iloc[0])
    if first == 0:
        return None
    change = to_jsonable((price - first) / first)
    return change if isinstance(change, float) else None


# Compact field subset for multi-symbol quotes (smaller per-symbol payload than
# get_quote, so many symbols stay within the client's token budget).
_QUOTES_FIELDS = {
    name: _QUOTE_FIELDS[name]
    for name in (
        "currency",
        "lastPrice",
        "previousClose",
        "open",
        "dayHigh",
        "dayLow",
        "marketCap",
    )
}

# Hard cap on the number of symbols a single get_quotes call may return.
QUOTES_MAX = 50


# A call where every symbol missed is still a non-empty dict, so the default
# test would store it, and a momentary upstream hiccup would then answer every
# repeat of the call with "none found" for the whole TTL.
@cache.cached("quotes", worth_keeping=lambda result: result["count"] > 0)
def get_quotes(symbols: list[str], *, limit: int = QUOTES_MAX) -> dict[str, Any]:
    """Return compact current quotes for several symbols at once.

    Each symbol is looked up individually, and symbols that return no data
    are reported under ``not_found`` instead of failing the whole call. When
    no quote came and at least one symbol failed, the call reports that
    failure. A rate limit or an outage at any symbol ends the whole call,
    since every further symbol would end the same way.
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
    failed: ToolError | None = None
    probed = False
    for sym in cleaned:
        try:
            ticker = tickers.get_ticker(sym)
        except RateLimitError:
            raise  # every further symbol would hit it too
        except SymbolNotFoundError:
            # An ISIN-shaped symbol Yahoo cannot resolve fails already here.
            # One symbol does not cost the batch, which the description
            # promises.
            not_found.append(sym)
            continue
        except ToolError as exc:
            if isinstance(exc.__cause__, tickers.OUTAGE_ERRORS):
                raise  # every further symbol would end the same way
            if failed is None:
                failed = exc
            not_found.append(sym)
            continue
        try:
            info = ticker.info or {}
        except (YFRateLimitError, *tickers.OUTAGE_ERRORS) as exc:
            # Every further symbol would end the same way.
            raise tickers.wrap_upstream(
                exc, f"Failed to load quote for {sym!r}"
            ) from exc
        except Exception as exc:  # noqa: BLE001 - one symbol does not cost the batch
            # Wrapped at once, so the fault reaches the log even when another
            # symbol answers and the call succeeds. The first one only, one
            # line per call.
            if failed is None:
                failed = tickers.wrap_upstream(exc, "Failed to load quotes")
                failed.__cause__ = exc
            not_found.append(sym)
            continue
        tickers.answered(True)

        row = _quote_row(sym, info, _QUOTES_FIELDS)
        if row is None:
            # One look per call tells an outage from unknown symbols, so 50
            # of them cost one request more, not 50.
            if not probed:
                probed = True
                tickers.reachable(ticker, f"Failed to load quote for {sym!r}")
            not_found.append(sym)
        else:
            quotes.append(row)

    # No quote at all while a symbol failed: "none found" would mislead, the
    # failure is the answer.
    if not quotes and failed is not None:
        raise failed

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

# The longest count of each unit, 100 years. On 2026-12-18 AAPL answered 100y,
# 1000y, 40000d, 1200mo and 5000wk alike with its whole history, while 9999y
# failed inside yfinance (a start year below 1) and 99999999999y came back
# empty, which read as an unknown symbol. "max" covers anything longer.
PERIOD_YEARS_MAX = 100
_PERIOD_LONGEST = {
    "d": 365 * PERIOD_YEARS_MAX,
    "wk": 52 * PERIOD_YEARS_MAX,
    "mo": 12 * PERIOD_YEARS_MAX,
    "y": PERIOD_YEARS_MAX,
}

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
        shape = _PERIOD_SHAPE.fullmatch(period)
        if period not in PERIODS and (
            shape is None
            or int(period[: shape.start(1)]) > _PERIOD_LONGEST[shape.group(1)]
        ):
            raise ToolError(
                f"Invalid period {period!r}, expected one of {', '.join(PERIODS)}, "
                "or a count of d, wk, mo or y such as 7mo, "
                f"at most {PERIOD_YEARS_MAX} years, or max for the whole history."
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
