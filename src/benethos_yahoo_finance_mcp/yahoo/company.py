"""What a company reports: its profile, statements, dividends, shares,
news and corporate calendar."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from yfinance.exceptions import YFDataException

from .. import cache
from ..errors import SymbolNotFoundError, ToolError
from ..formatting import (
    MAX_ROWS,
    dataframe_to_records,
    series_to_records,
    to_jsonable,
)
from . import tickers

# Fields surfaced from Ticker.info for get_company_info. A curated subset keeps
# the response small; the full info dict is large and noisy.
#
# "symbol" is deliberately absent. It used to sit first here, which meant the
# copy loop overwrote the echoed input with Yahoo's resolved ticker before
# returning — invisible for a ticker, but an ISIN went in and AAPL came back,
# while every other tool echoes what it was given. The resolved ticker is
# reported as "resolved_symbol" instead, and only when it actually differs.
_COMPANY_INFO_FIELDS = (
    "shortName",
    "longName",
    "quoteType",
    "exchange",
    "currency",
    "financialCurrency",
    "sector",
    "industry",
    "country",
    "city",
    "website",
    "fullTimeEmployees",
    "marketCap",
    "trailingPE",
    "forwardPE",
    "priceToBook",
    "dividendYield",
    "beta",
    "fiftyTwoWeekHigh",
    "fiftyTwoWeekLow",
    "longBusinessSummary",
)

# Maps the public ``statement`` argument to the Ticker attribute names. Only the
# income and cash-flow statements have a trailing-twelve-month (``ttm``) variant
# upstream; a balance sheet is a point-in-time snapshot, so it has none.
_STATEMENT_ATTRS = {
    "income": {
        "annual": "income_stmt",
        "quarterly": "quarterly_income_stmt",
        "ttm": "ttm_income_stmt",
    },
    "balance": {"annual": "balance_sheet", "quarterly": "quarterly_balance_sheet"},
    "cashflow": {
        "annual": "cashflow",
        "quarterly": "quarterly_cashflow",
        "ttm": "ttm_cashflow",
    },
}

_VALID_FREQS = ("annual", "quarterly", "ttm")


@cache.cached("company_info")
def get_company_info(symbol: str) -> dict[str, Any]:
    """Return a curated company profile and key statistics for ``symbol``."""
    ticker = tickers.get_ticker(symbol)
    with tickers.upstream(f"Failed to load company info for {symbol!r}"):
        info = ticker.info or {}

    if not info or (info.get("quoteType") is None and info.get("shortName") is None):
        tickers.reachable(ticker, f"Failed to load company info for {symbol!r}")
        raise SymbolNotFoundError(symbol)

    profile: dict[str, Any] = {"symbol": tickers.normalize(symbol)}
    # yfinance swaps an ISIN for its ticker, found through Yahoo's search,
    # when it builds the Ticker, and `info` reports that ticker. Surface it,
    # since the caller has no other way to learn it, but never in place of
    # the echo.
    resolved = info.get("symbol")
    if resolved and resolved != profile["symbol"]:
        profile["resolved_symbol"] = resolved
    for field in _COMPANY_INFO_FIELDS:
        if field in info:
            profile[field] = to_jsonable(info.get(field))
    return profile


@cache.cached("financials")
def get_financials(
    symbol: str,
    *,
    statement: str = "income",
    freq: str = "annual",
    limit: int = MAX_ROWS,
) -> dict[str, Any]:
    """Return a financial statement for ``symbol``.

    ``statement`` is one of ``income``, ``balance``, ``cashflow``. ``freq`` is
    ``annual``, ``quarterly``, or ``ttm`` (trailing twelve months; income and
    cash-flow only). Each returned row is a line item; columns are reporting
    periods (most recent first). Equity-only: an ETF, fund or crypto symbol
    raises SymbolNotFoundError with ``tickers.EQUITY_ONLY_REASON``.
    """
    statement = (statement or "").strip().lower()
    freq = (freq or "").strip().lower()
    if statement not in _STATEMENT_ATTRS:
        raise ToolError(
            f"Invalid statement {statement!r}, expected one of "
            f"{', '.join(_STATEMENT_ATTRS)}."
        )
    if freq not in _VALID_FREQS:
        raise ToolError(
            f"Invalid freq {freq!r}, expected one of {', '.join(_VALID_FREQS)}."
        )

    freq_map = _STATEMENT_ATTRS[statement]
    if freq not in freq_map:
        raise ToolError(
            f"Frequency {freq!r} is not available for the {statement!r} "
            f"statement. Available: {', '.join(freq_map)}."
        )

    attr = freq_map[freq]
    ticker = tickers.get_ticker(symbol)
    with tickers.upstream(f"Failed to load {statement} statement for {symbol!r}"):
        df = getattr(ticker, attr)

    if df is None or df.empty:
        tickers.reachable(
            ticker, f"Failed to load {statement} statement for {symbol!r}"
        )
        raise SymbolNotFoundError(symbol, reason=tickers.EQUITY_ONLY_REASON)

    # A statement is a set of line items, not a series, so no end of it is
    # safe to drop. It used to be capped at 60 rows with the tail kept, and
    # Apple's annual balance sheet has 69: Net Debt, Total Debt, Working
    # Capital and Tangible Book Value were among the nine that vanished
    # without a word. No statement comes near MAX_ROWS, so nothing is cut now,
    # and should one ever get there the rows keep Yahoo's order from the top.
    rows = dataframe_to_records(df, max_rows=limit, index_name="item", head=True)
    return {
        "symbol": tickers.normalize(symbol),
        "statement": statement,
        "freq": freq,
        "rows": rows,
    }


@cache.cached("dividends")
def get_dividends(symbol: str, *, limit: int = MAX_ROWS) -> dict[str, Any]:
    """Return historical dividends and stock splits for ``symbol``."""
    ticker = tickers.get_ticker(symbol)
    with tickers.upstream(f"Failed to load dividends for {symbol!r}"):
        dividends = ticker.dividends
        splits = ticker.splits

    # yfinance tells the two empty cases apart, and so must the answer. A
    # symbol it cannot find yields None for both series, while a real
    # instrument that never paid or split, BRK-B or BTC-USD, yields empty
    # series. Only the first is an error. Probed live 2026-09-25.
    if dividends is None and splits is None:
        tickers.reachable(ticker, f"Failed to load dividends for {symbol!r}")
        raise SymbolNotFoundError(symbol)
    # Two empty series are also what an outage leaves, see tickers.reachable.
    if (dividends is None or dividends.empty) and (splits is None or splits.empty):
        tickers.reachable(ticker, f"Failed to load dividends for {symbol!r}")

    return {
        "symbol": tickers.normalize(symbol),
        "dividends": series_to_records(dividends, value_key="dividend", max_rows=limit),
        "splits": series_to_records(splits, value_key="split_ratio", max_rows=limit),
    }


# The most articles one call returns, what Yahoo's news route serves for
# most symbols since yfinance 1.8.0. Asked for 150 on 2026-11-03, ALV.DE and
# NESN.SW gave 50 and AAPL 79. An article is about 500 characters, so the
# tool asks for 10 unless the caller wants more.
NEWS_MAX = 50

# How many articles the fallback asks the search for. It serves 30 when asked,
# and the ones that do not name the symbol are dropped afterwards.
_SEARCH_NEWS = 30


@cache.cached("news")
def get_news(symbol: str, *, limit: int = 10) -> dict[str, Any]:
    """Return recent news headlines for ``symbol``.

    The articles come from the ticker's own news when Yahoo serves any, and
    otherwise from Yahoo's search, keeping those tagged with the symbol.
    ``source`` says which. The search is the fallback for a symbol without
    news of its own and for a route Yahoo drops, as it dropped the one
    before in October 2026 (yfinance issue #3004, fixed in 1.8.0). It finds
    little outside the US, and its articles carry no summary.
    """
    limit = max(1, min(int(limit), NEWS_MAX))
    ticker = tickers.get_ticker(symbol)
    with tickers.upstream(f"Failed to load news for {symbol!r}"):
        try:
            raw = ticker.get_news(count=limit) or []
        except (YFDataException, OSError):
            # What a dropped route looks like. Yahoo answers it with an HTML
            # page that says "Will be right back", and yfinance reads that
            # as an outage and raises, in 1.8.0 as before. That is how the
            # previous route ended in November 2026, and about one read in
            # 25 of that page also broke off, an IncompleteRead, which is an
            # OSError. Either way the ticker has no articles, and the search
            # follows. When the network is really gone, the search fails
            # too and says so. A rate limit is neither class and still ends
            # the call.
            raw = []
    articles = [_ticker_article(item) for item in raw[:limit]]
    source = "ticker"

    if not articles:
        # The search matches text, so a query of AAPL also returns articles
        # about other companies. relatedTickers is Yahoo's own tagging, and
        # for an ISIN the ticker knows the symbol it was resolved to.
        resolved = tickers.normalize(ticker.ticker)
        found = tickers.searched(
            resolved,
            f"Failed to load news for {symbol!r}",
            max_results=0,
            news_count=_SEARCH_NEWS,
            lists_count=0,
        ).news
        tagged = [
            item
            for item in found or []
            if resolved in (item.get("relatedTickers") or [])
        ]
        articles = [_searched_article(item) for item in tagged[:limit]]
        source = "search"

    return {
        "symbol": tickers.normalize(symbol),
        "count": len(articles),
        "source": source,
        "articles": articles,
    }


def _ticker_article(item: Any) -> dict[str, Any]:
    """One article of ``Ticker.get_news`` in the tool's shape."""
    # yfinance nests the article under "content"; fall back to the item.
    content = item.get("content", item) if isinstance(item, dict) else {}
    provider = content.get("provider") or {}
    canonical = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
    return {
        "title": content.get("title"),
        "summary": content.get("summary") or content.get("description"),
        "publisher": provider.get("displayName"),
        "published": content.get("pubDate") or content.get("displayTime"),
        "url": canonical.get("url"),
    }


def _searched_article(item: dict[str, Any]) -> dict[str, Any]:
    """One article of ``Search.news`` in the same shape as ``_ticker_article``.

    The search gives the publish time in Unix seconds, written here the way
    the ticker's news writes its ``pubDate``.
    """
    stamp = item.get("providerPublishTime")
    published = (
        datetime.fromtimestamp(stamp, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        if isinstance(stamp, int | float)
        else None
    )
    return {
        "title": item.get("title"),
        "summary": None,
        "publisher": item.get("publisher"),
        "published": published,
        "url": item.get("link"),
    }


# The most announced actions get_calendar lists, the nearest first. Two for one
# symbol is the most Yahoo was seen to hold.
_ANNOUNCED_ROWS = 10
# Yahoo's sentence for a stock dividend, the one place its size survives in:
# "announced a 10% stock dividend with an ex-date of ...". Anchored, so that a
# thousands separator reads whole ("1,000%") and a decimal comma ("12,5%")
# matches nothing rather than its last digits.
_STOCK_DIVIDEND_SIZE = re.compile(
    r"(?<![0-9.,])((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?)% stock dividend"
)


def _ratio(value: Any) -> str | None:
    """A split's ratio as new:old, without the float noise of an odd one.

    Yahoo sends "5:1", and for an odd ratio "0.7080000042915344:1".
    """
    if not isinstance(value, str) or not value:
        return None
    parts = []
    for part in value.split(":"):
        # "nan" and "inf" pass float() and fail int(), and either failure
        # leaves the ratio as Yahoo wrote it.
        try:
            exact = float(part)
            number = round(exact, 4)
            whole = int(number)
        except (ValueError, OverflowError):
            return value
        if number == 0 and exact != 0:
            # Too small for four places, and "0:1" would be no ratio at all.
            return value
        parts.append(str(whole) if number == whole else str(number))
    return ":".join(parts)


def _announced(frame: Any) -> list[dict[str, Any]]:
    """What Yahoo shows as announced, one entry per action, the nearest first.

    The amount of a dividend and Yahoo's sentence are left out on purpose.
    The amount is the one the company declared, and the sentence writes the
    listing's quote currency before it: "EUR 1.11" for the Xetra listing of a
    US company that declared 1.11 dollars, "GBp 0.613" for 61.3 pence
    (measured 2026-12-19, ten of ten such listings).
    """
    if frame is None or len(frame) == 0:
        return []
    entries: list[dict[str, Any]] = []
    for day, row in frame.sort_index().head(_ANNOUNCED_ROWS).iterrows():
        entry: dict[str, Any] = {
            "date": to_jsonable(day.date()),
            "type": to_jsonable(row.get("Type")),
        }
        ratio = _ratio(row.get("Ratio"))
        if ratio is not None:
            entry["ratio"] = ratio
        size = _STOCK_DIVIDEND_SIZE.search(str(row.get("Description") or ""))
        if size is not None:
            entry["percent"] = size.group(1).replace(",", "") + "%"
        entries.append(entry)
    return entries


@cache.cached("calendar")
def get_calendar(symbol: str) -> dict[str, Any]:
    """Return upcoming corporate-calendar events for ``symbol``.

    Includes the next earnings date(s) with analyst estimate ranges and the next
    dividend / ex-dividend dates, and under ``announced`` the dividends, splits
    and stock dividends Yahoo shows as announced, from the day before to
    about a month ahead. That list is empty for most symbols on most days,
    and costs a second request.

    Equity-only: an ETF, fund or crypto symbol, which has neither, raises
    SymbolNotFoundError with ``tickers.EQUITY_ONLY_REASON``. A symbol without
    a calendar but with an announced action answers with the list alone.
    """
    ticker = tickers.get_ticker(symbol)
    message = f"Failed to load calendar for {symbol!r}"
    with tickers.upstream(message):
        cal = ticker.calendar
    # The list is an addition to the calendar, so an answer for it yfinance
    # cannot read, a 200 without the module say, leaves the calendar standing.
    # A rate limit or an outage still ends the call.
    with tickers.upstream(message):
        try:
            actions = ticker.corporate_actions
        except YFDataException:
            actions = None
    announced = _announced(actions)

    if not cal and not announced:
        tickers.reachable(ticker, message)
        raise SymbolNotFoundError(symbol, reason=tickers.EQUITY_ONLY_REASON)

    return {
        "symbol": tickers.normalize(symbol),
        "calendar": to_jsonable(cal or {}),
        "announced": announced,
    }


# The most points get_shares returns, the same cap as a history's rows.
SHARES_MAX = MAX_ROWS


@cache.cached("shares")
def get_shares(
    symbol: str,
    *,
    start: str | None = None,
    end: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Return the shares-outstanding time series for ``symbol``.

    Each point is a date and the reported shares outstanding. ``start`` / ``end``
    (``YYYY-MM-DD``) optionally bound the range. Without ``start``, yfinance
    looks back 548 days (18 months) from ``end``, not over the whole history.
    Only the most recent ``limit`` points are returned. Yahoo keeps the
    series for single stocks only, so another kind without a range raises
    SymbolNotFoundError with ``tickers.EQUITY_ONLY_REASON``.
    """
    limit = max(1, min(int(limit), SHARES_MAX))
    start, end = tickers.checked_range(start, end)
    ticker = tickers.get_ticker(symbol)
    message = f"Failed to load shares for {symbol!r}"
    no_series = False
    with tickers.upstream(message):
        try:
            series = ticker.get_shares_full(start=start, end=end)
        except KeyError:
            # yfinance reads the answer's "timeseries" outside its own try, and
            # an error body other than "Bad Request", an HTTP 503 say, has
            # none. That is no fault in code to log with a traceback.
            series, no_series = None, True
    if no_series:
        tickers.reachable(ticker, message)
        raise ToolError(f"{message}: Yahoo's answer held no share series.")

    if series is None or len(series) == 0:
        tickers.reachable(ticker, message)
        if start:
            raise tickers.empty_range(symbol, start, end)
        raise SymbolNotFoundError(symbol, reason=tickers.EQUITY_ONLY_REASON)

    rows = series_to_records(series, value_key="shares", max_rows=limit)
    return {"symbol": tickers.normalize(symbol), "count": len(rows), "shares": rows}
