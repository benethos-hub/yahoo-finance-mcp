"""The one door to yfinance's ``Ticker``, and what every group shares.

:func:`get_ticker` builds a fresh ``Ticker`` for every call, and
:func:`upstream` turns whatever yfinance raises into a ``ToolError``. The
group modules call both through this module, ``tickers.get_ticker(...)``,
never as a name imported from it, so a test that patches
``tickers.get_ticker`` reaches every group.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import date
from pathlib import Path
from typing import Any, NamedTuple

import yfinance as yf
from yfinance.exceptions import YFDataException, YFException, YFRateLimitError

from .. import logbook
from ..errors import RateLimitError, SymbolNotFoundError, ToolError

# What a Yahoo symbol or an ISIN can look like once upper-cased: letters,
# digits and the marks . - ^ = & Yahoo uses, as in ^GSPC, EURUSD=X, BRK-B
# and M&M.NS, at least one letter or digit among them and at most 32. The
# symbol goes into the path of Yahoo's URLs, where a slash, a question mark
# or a "." or ".." made of marks alone has no business, and a name with a
# space is a case for the search tool anyway.
SYMBOL_MAX = 32
_SYMBOL_SHAPE = re.compile(rf"(?=.*[A-Z0-9])[A-Z0-9.\-^=&]{{1,{SYMBOL_MAX}}}")

# For the tools whose data Yahoo keeps for single stocks only. An ETF such as
# SPY answers them with nothing, and the default "look the symbol up" would
# send the caller after a ticker that was right.
EQUITY_ONLY_REASON = (
    "Yahoo keeps this data for single stocks only, so an ETF, fund, index, "
    "currency or crypto is expected to have none."
)

# The error class of yfinance's HTTP backend, curl_cffi or requests. The module
# is semi-internal, and a release that moves it must not stop the server: an
# HTTP error then reads as a network error again, as it did before.
_HTTP_ERRORS: tuple[type[Exception], ...]
try:
    from yfinance import _http

    _HTTP_ERRORS = (_http.HTTPError,)
except (ImportError, AttributeError):  # pragma: no cover - see above
    _HTTP_ERRORS = ()


class SearchFailed(Exception):
    """Yahoo's search answered without results to read."""


# What a request raises when Yahoo is down. A network error is one. Yahoo's
# own outage is another: its endpoints answer HTTP 200 with an HTML page
# ("Will be right back"), and yfinance raises the JSONDecodeError of reading
# it as data, or swallows it and answers with nothing. A search that gave no
# answer to read, an error body or that page, is a third, see searched().
OUTAGE_ERRORS: tuple[type[Exception], ...] = (
    OSError,
    json.JSONDecodeError,
    SearchFailed,
)

# What wrap_upstream, for the page and for yfinance's own sentence about it,
# searched() and get_ticker say of the page Yahoo serves while it is down.
_PAGE = "Yahoo answered with a page instead of data and may be down."
# What yfinance raises where it sees that page itself: the search, the market
# summary, the lookup, a price history and the news.
_YF_DOWN = "YAHOO! FINANCE IS CURRENTLY DOWN"

# What clears yfinance's memory of the answers it fetched, see forget_requests.
# The place is internal to yfinance, and a release that moves it must not stop
# the server: forgetting then does nothing, as before it existed.
_forget: Callable[[], None] | None
try:
    from yfinance import data as _yf_data

    _forget = _yf_data.YfData.cache_get.cache_clear
except (ImportError, AttributeError):  # pragma: no cover - see above
    _forget = None

# Where yfinance keeps its own files, internal to yfinance as well.
try:
    from yfinance import cache as _yf_cache
except ImportError:  # pragma: no cover - see above
    _yf_cache = None

# How the last request to Yahoo ended, for the server's status: whether Yahoo
# answered, whether the answer was a rate limit, and when by the monotonic
# clock. None until the first request. A cached result asks nobody and leaves
# it alone. One tuple replaced whole, so a reader in another worker thread
# sees the old one or the new one.
_last_answer: tuple[bool, bool, float] | None = None

# The HTTP status of a rate limit, should one reach us past yfinance.
_TOO_MANY_REQUESTS = 429


class LastAnswer(NamedTuple):
    """How the last request to Yahoo ended, for the server's status."""

    reachable: bool
    seconds_ago: int
    rate_limited: bool


def answered(reachable: bool, *, rate_limited: bool = False) -> None:
    """Remember that the request just made reached Yahoo, or did not.

    ``rate_limited`` says that Yahoo answered and held the request off.
    """
    global _last_answer
    _last_answer = (reachable, rate_limited, time.monotonic())


def last_answer() -> LastAnswer | None:
    """Whether the last request reached Yahoo, how many seconds ago, and
    whether Yahoo held it off.

    ``None`` before the first. A rate limit counts as reached, Yahoo answered
    and only slowed the server down, and is the one answer with
    ``rate_limited``. An error yfinance raised about the data counts as
    reached, Yahoo answered with it, and so does an HTTP status. A network
    error counts as not reached, and so does an answer without data, the
    page Yahoo serves while it is down.
    """
    last = _last_answer
    if last is None:
        return None
    reachable, rate_limited, at = last
    return LastAnswer(reachable, int(time.monotonic() - at), rate_limited)


def forget_requests() -> None:
    """Make yfinance forget the answers it remembered, so the next call asks.

    yfinance keeps up to 64 answers of Yahoo for as long as the process runs,
    with no expiry: a second ``get_market`` returned the prices and the
    trading status of the first, measured 2026-12-17 with yfinance 1.8.0, and
    so did a repeated search or statement. Under stdio the process lives as
    long as the client. This server has its own cache for that, opt-in and
    with a lifetime per kind of data, so the tool layer calls this once
    before every tool call. Within one call what yfinance remembered stays.

    yfinance keeps the answers in an ``lru_cache``, which is thread-safe, so
    a call running in parallel asks Yahoo once more at worst. Where a later
    yfinance keeps them elsewhere, this does nothing.
    """
    if _forget is not None:
        _forget()


def private_cache_folder() -> None:
    """Create yfinance's own cache folder readable by its owner only.

    yfinance keeps small databases there whatever this server's result cache
    does: the time zone of every ticker whose history, dividends, shares or
    earnings dates it read, and every ISIN it resolved. It creates the folder
    on its first request, without a mode, so on Linux and macOS the umask
    decides, mostly 0755, and another user of the same machine could read
    which symbols were looked up. Called once at the start, before yfinance
    asks anything, it creates the folder with mode 0700 instead.

    A folder that exists already keeps its mode, as the result cache's does.
    Where a later yfinance keeps its files elsewhere, or the folder cannot be
    created, this does nothing and yfinance goes on as it would have.
    """
    manager = getattr(_yf_cache, "_TzDBManager", None)
    get_location = getattr(manager, "get_location", None)
    if get_location is None:
        return
    folder = Path(get_location())
    if folder.exists():
        return
    with suppress(OSError):
        folder.mkdir(mode=0o700, parents=True)


def _http_status(exc: Exception) -> int | None:
    """The status of an HTTP error from Yahoo, ``None`` for anything else."""
    if not isinstance(exc, _HTTP_ERRORS):
        return None
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return status if isinstance(status, int) else None


def wrap_upstream(exc: Exception, message: str) -> ToolError:
    """Normalize an upstream yfinance exception into a ``ToolError``.

    Rate limiting gets a dedicated, actionable message, whether yfinance
    raised its own error for it or an HTTP 429 passed it. Every other failure
    keeps ``message``, so the client knows what was being attempted, but
    only yfinance's own errors bring their text along, since that is written
    for a user. A network error's text can carry the full URL with Yahoo's
    crumb in it, and anything else is a fault in code, this package's or
    yfinance's, whose text tells the model nothing. Both are named by class
    only, and the unexpected kind goes to the log with its traceback. The
    HTTP clients yfinance uses derive their errors from ``OSError``. An HTTP
    status among them is an answer, not a failure to reach Yahoo, so it is
    named by its number. An answer that is no data, the page Yahoo serves
    while it is down, reads as an outage and is named so, without its text,
    and so does the sentence yfinance raises where it sees that page itself.

    The first six also say how the request ended, see :func:`answered`.
    A fault in code says nothing about Yahoo and leaves that alone.
    """
    if isinstance(exc, YFRateLimitError) or _http_status(exc) == _TOO_MANY_REQUESTS:
        # yfinance's own error, or a 429 that passed it unconverted.
        answered(True, rate_limited=True)
        return RateLimitError()
    if isinstance(exc, YFDataException) and _YF_DOWN in str(exc):
        # yfinance saw the page itself and raised its own sentence for it.
        answered(False)
        return ToolError(f"{message}: {_PAGE}")
    if isinstance(exc, YFException):
        answered(True)
        return ToolError(f"{message}: {exc}")
    if isinstance(exc, _HTTP_ERRORS):
        status = _http_status(exc)
        answered(True)
        return ToolError(
            f"{message}: Yahoo answered HTTP {status}."
            if status
            else f"{message}: Yahoo answered with an HTTP error."
        )
    if isinstance(exc, OSError):
        answered(False)
        return ToolError(
            f"{message}: Yahoo could not be reached ({type(exc).__name__})."
        )
    if isinstance(exc, json.JSONDecodeError):
        answered(False)
        return ToolError(f"{message}: {_PAGE}")
    logbook.upstream.unexpected(exc)
    return ToolError(f"{message}: unexpected {type(exc).__name__}.")


@contextmanager
def upstream(
    message: str,
    *,
    not_found: tuple[type[Exception], ...] = (),
    not_found_status: int | None = None,
    not_found_reason: str | None = None,
    symbol: str = "",
) -> Iterator[None]:
    """Run a block of yfinance calls, normalising whatever it raises.

    ``message`` says what was being attempted and ends up in the error the
    client sees, see :func:`wrap_upstream`. ``not_found`` names the
    exceptions that mean ``symbol`` simply has no such data, such as
    yfinance's ``YFDataException`` for the fund data of a stock. They become
    a ``SymbolNotFoundError``, except a rate limit, which keeps its own.
    ``not_found_status`` does the same for one HTTP status of a route that
    answers an unknown symbol with it. Every other status stays an error.
    ``not_found_reason`` says why such a symbol has no data, and goes with
    the ``not_found`` exceptions only. A status names an unknown symbol, for
    which the advice to look it up is right.

    A block that ran through, or ended in ``not_found``, reached Yahoo.

    Either ``not_found`` form needs the ``symbol``, which the error names,
    and without it the block is refused before it runs.
    """
    if (not_found or not_found_status is not None) and not symbol:
        raise TypeError("upstream() needs the symbol for not_found")
    try:
        yield
    except Exception as exc:  # noqa: BLE001 - normalize upstream errors
        status = _http_status(exc)
        no_such_data = isinstance(exc, not_found)
        missing = no_such_data or (status is not None and status == not_found_status)
        if missing and not isinstance(exc, YFRateLimitError):
            answered(True)
            reason = not_found_reason if no_such_data else None
            raise SymbolNotFoundError(symbol, reason=reason) from exc
        raise wrap_upstream(exc, message) from exc
    answered(True)


def searched(query: str, message: str, **kwargs: Any) -> yf.Search:
    """Yahoo's search for ``query``, or the error that it gave no answer to read.

    yfinance reads the search without looking at the HTTP status. An error
    status comes back as Yahoo's error body, and the page Yahoo serves while
    it is down as nothing, its decode error swallowed. Both read as a search
    without a match, so a symbol looked as if it did not exist while Yahoo
    could not tell. A real answer carries ``quotes``, also an empty one, and
    one without it is an error here. An error body counts as reached, Yahoo
    answered with it, and the page as not reached, as in
    :func:`wrap_upstream`. Either error has a :class:`SearchFailed` as its
    cause, which counts among :data:`OUTAGE_ERRORS`.
    """
    with upstream(message):
        try:
            result: yf.Search | None = yf.Search(query, **kwargs)
        except YFDataException:
            # What yfinance raises at the search for Yahoo's page, in
            # capitals, and only for it. A rate limit is no YFDataException.
            result = None
    response = (result.response or {}) if result is not None else {}
    if result is not None and "quotes" in response:
        return result
    if not response:
        answered(False)
        raise ToolError(f"{message}: {_PAGE}") from SearchFailed()
    raise ToolError(
        f"{message}: Yahoo's search answered with an error instead of results."
    ) from SearchFailed()


# The endpoint reachable() asks. It raises on an HTTP error status, where
# Ticker.info swallows one, and answers an unknown symbol with HTTP 200 and an
# empty result: measured for AAPL, VOD.L, ^GSPC, EURUSD=X, BTC-USD, M&M.NS and
# an invented symbol on 2026-12-18.
_PROBE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"


def reachable(ticker: yf.Ticker, message: str) -> None:
    """Raise the error of an unreachable Yahoo, for a result that came back empty.

    yfinance answers a failed request with nothing: an empty price history,
    no dividends, shares or statements, and an ``info`` like that of an
    unknown symbol, since with ``hide_exceptions``, its default, it catches
    an HTTP error status at the quote endpoints and the network errors of
    several others. An outage or a refused crumb then reads as an unknown
    symbol, a stock that never paid, or an ETF without single-stock data.
    So every empty result asks once more, through Yahoo's quote endpoint
    with yfinance's own session, see ``_PROBE_URL``. That raises the error
    of an outage: a network error, an HTTP status, a rate limit, or the
    ``JSONDecodeError`` of the page Yahoo serves while it is down, see
    :data:`OUTAGE_ERRORS`. An unknown symbol raises nothing there.

    It costs one request, on an empty result only. A ticker without
    yfinance's session, as in tests, is asked through ``Ticker.info``
    instead. Anything but an outage or a rate limit leaves the empty result
    standing.
    """
    try:
        _probe(ticker)
    except (YFRateLimitError, *OUTAGE_ERRORS) as exc:
        raise wrap_upstream(exc, message) from exc
    except Exception:  # noqa: BLE001 - any other failure is no outage, and the empty result stands
        return


def _probe(ticker: yf.Ticker) -> None:
    """One request to Yahoo for ``ticker`` that raises when Yahoo is down.

    yfinance's session is semi-internal, so a release that moves it falls
    back to ``Ticker.info``, which raises for a network error and the
    outage page but not for an HTTP status.
    """
    get_raw_json = getattr(getattr(ticker, "_data", None), "get_raw_json", None)
    if get_raw_json is None:
        _ = ticker.info
        return
    get_raw_json(_PROBE_URL, params={"symbols": ticker.ticker, "formatted": "false"})


_DATE_SHAPE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def checked_date(name: str, value: str) -> str:
    """``value`` if it is a real date written YYYY-MM-DD, else a ``ToolError``."""
    value = value.strip()
    with suppress(ValueError):
        if _DATE_SHAPE.fullmatch(value):
            date.fromisoformat(value)
            return value
    raise ToolError(f"Invalid {name} {value!r}, expected a date as YYYY-MM-DD.")


def checked_range(start: str | None, end: str | None) -> tuple[str | None, str | None]:
    """``start`` and ``end`` as real dates, ``end`` after ``start`` when both are set.

    yfinance's ``end`` is exclusive: 2024-01-02 to 2024-01-02 is no day at all,
    and a range the wrong way round is none either. Nor is a ``start`` after
    today. Yahoo answers all three with no rows, which reads as an unknown
    symbol, so they are checked first.
    """
    start = checked_date("start", start) if start else None
    end = checked_date("end", end) if end else None
    if start and start > date.today().isoformat():
        raise ToolError(f"start {start!r} is in the future.")
    if start and end and end <= start:
        raise ToolError(
            f"end {end!r} must be after start {start!r}. end is exclusive: for "
            "one day, pass the day after it as end."
        )
    return start, end


def empty_range(symbol: str, start: str, end: str | None) -> ToolError:
    """The error for a range Yahoo answered with no rows.

    A real date can still lie after the last data point, so the range is named
    first and an unknown symbol second, rather than sending the caller after a
    ticker that may be right.
    """
    return ToolError(
        f"No rows for {normalize(symbol)!r} between {start} and {end or 'today'}. "
        "The range may lie after the last data point, or the symbol may be "
        "unknown: use the 'search' tool to look it up."
    )


def normalize(symbol: str) -> str:
    """The form a symbol is cached under and echoed back in."""
    return (symbol or "").strip().upper()


def get_ticker(symbol: str) -> yf.Ticker:
    """A new ``yf.Ticker`` for ``symbol``, upper-cased, never shared.

    The SDK runs the tools in worker threads, and a ``Ticker`` fills its
    lazily loaded fields without a lock, which yfinance promises nothing
    about. The objects used to be shared for 60 seconds, so two calls on one
    symbol could work on the same one at once. Building one sends no request
    for a ticker. An ISIN is looked up through Yahoo's search, and yfinance
    keeps that answer in a cache file of its own, so a repeat does not ask
    again.
    """
    key = normalize(symbol)
    if not key:
        raise ToolError("A non-empty symbol is required.")
    if not _SYMBOL_SHAPE.fullmatch(key):
        raise SymbolNotFoundError(key)

    # The constructor is the one yfinance call outside every upstream block.
    # An ISIN-shaped string Yahoo cannot resolve raises ValueError there,
    # which reached the model as a bare "Error executing tool". The search
    # behind it reads an error status as no match, so it is asked once more,
    # with yfinance's own arguments: the answer comes from yfinance's memory
    # without a request, and an error in it is the answer.
    try:
        return yf.Ticker(key)
    except ValueError as exc:
        searched(key, f"Failed to resolve {key!r}", max_results=1)
        raise SymbolNotFoundError(key) from exc
    except YFDataException:
        # The search behind an ISIN raises it for Yahoo's page only, see
        # searched().
        answered(False)
        raise ToolError(f"Failed to resolve {key!r}: {_PAGE}") from SearchFailed()
    except Exception as exc:  # noqa: BLE001 - normalize what the constructor raises
        raise wrap_upstream(exc, f"Failed to resolve {key!r}") from exc
