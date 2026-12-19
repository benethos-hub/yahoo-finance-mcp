"""An outage is no unknown symbol, run through the real yfinance.

yfinance answers a failed request with nothing in its price history and the
dividends and splits drawn from it, once its timezone cache knows the symbol,
which is the normal case after one earlier call. These tests keep yfinance
whole and make only its transport fail, so a yfinance release that changes
that path turns them red, where a ``FakeTicker`` would stay green. Nothing
leaves the process: every request raises before it is sent, and yfinance's
caches live in ``tmp_path``.
"""

from __future__ import annotations

import json

import curl_cffi.requests.exceptions as curl_errors
import pytest
from yfinance import cache as yf_cache
from yfinance import data as yf_data
from yfinance.search import Search

import smoke
from benethos_yahoo_finance_mcp import cache, yahoo
from benethos_yahoo_finance_mcp.errors import (
    SymbolNotFoundError,
    ToolError,
)
from benethos_yahoo_finance_mcp.settings import Settings
from benethos_yahoo_finance_mcp.yahoo import tickers
from fakes import FakeTicker

# Every test here runs the real yfinance, so a deprecation it starts to warn
# about on every call, as it did for the quick quote in 1.9.0, turns them red
# here rather than going unnoticed. yfinance's deprecated raise_errors is one.
pytestmark = pytest.mark.filterwarnings("error::DeprecationWarning")

OUTAGES = [
    curl_errors.ConnectionError("Failed to connect (simulated)"),
    curl_errors.Timeout("Operation timed out (simulated)"),
]


@pytest.fixture
def yahoo_down(tmp_path, monkeypatch):
    """``down(exc, warm=...)``: every request raises ``exc``, caches in tmp_path."""
    old = yf_cache._TzDBManager.get_location()
    yf_cache.set_cache_location(str(tmp_path / "yfinance"))

    def install(exc, *, warm):
        def fail(self, *args, **kwargs):
            raise exc

        monkeypatch.setattr(yf_data.YfData, "_make_request", fail)
        monkeypatch.setattr(
            yf_data.YfData,
            "_get_cookie_and_crumb",
            lambda self, *a, **k: (None, "basic"),
        )
        if warm:
            # What one earlier successful call leaves behind.
            yf_cache.get_tz_cache().store("AAPL", "America/New_York")
            assert yf_cache.get_tz_cache().lookup("AAPL") == "America/New_York"

    # yfinance remembers answers for the process, and one an earlier test
    # left would reach a call here without a request.
    yf_data.YfData.cache_get.cache_clear()
    yield install
    yf_data.YfData.cache_get.cache_clear()
    yf_cache.set_cache_location(old)


# Every tool that asks Yahoo for one symbol's data, and get_quotes for several.
# Measured 2026-12-17 with yfinance 1.8.0: the first five read the page as an
# unknown symbol or a stock that never paid, the rest as an unexpected
# JSONDecodeError, and get_quotes listed every symbol under not_found.
PAGE_CALLS = [
    ("get_history", ("AAPL",)),
    ("get_dividends", ("AAPL",)),
    ("get_shares", ("AAPL",)),
    ("get_financials", ("AAPL",)),
    ("get_quote", ("AAPL",)),
    ("get_quotes", (["AAPL", "MSFT"],)),
    ("get_company_info", ("AAPL",)),
    ("get_calendar", ("AAPL",)),
    ("get_recommendations", ("AAPL",)),
    ("get_earnings", ("AAPL",)),
    ("get_estimates", ("AAPL",)),
    ("get_upgrades_downgrades", ("AAPL",)),
    ("get_holders", ("AAPL",)),
    ("get_insider_activity", ("AAPL",)),
    ("get_sec_filings", ("AAPL",)),
    ("get_options", ("AAPL",)),
    ("get_fund_data", ("AAPL",)),
]
# Every one of them, and the news, which fall back to the search.
OUTAGE_CALLS = [*PAGE_CALLS, ("get_news", ("AAPL",))]


@pytest.mark.parametrize("warm", [True, False], ids=["warm", "cold"])
@pytest.mark.parametrize("exc", OUTAGES, ids=type)
@pytest.mark.parametrize(
    ("call", "args"), OUTAGE_CALLS, ids=[c for c, _ in OUTAGE_CALLS]
)
def test_an_outage_is_reported_as_one(yahoo_down, real_search, call, args, exc, warm):
    yahoo_down(exc, warm=warm)
    with pytest.raises(ToolError, match="could not be reached"):
        getattr(yahoo, call)(*args)
    answer = tickers.last_answer()
    assert answer is not None and answer.reachable is False


@pytest.mark.parametrize("exc", OUTAGES, ids=type)
@pytest.mark.parametrize(
    "call",
    [
        lambda: yahoo.get_sector("technology"),
        lambda: yahoo.get_industry("semiconductors"),
    ],
    ids=["get_sector", "get_industry"],
)
def test_a_browse_outage_is_reported_as_one(yahoo_down, call, exc):
    """yfinance's sector and industry catch the failure of their request, and
    the empty answer read as "Yahoo returned nothing" with Yahoo reachable."""
    yahoo_down(exc, warm=False)
    with pytest.raises(ToolError, match="could not be reached"):
        call()
    answer = tickers.last_answer()
    assert answer is not None and answer.reachable is False


def test_an_outage_is_not_kept_as_a_stock_that_never_paid(yahoo_down, tmp_path):
    cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path / "results"))
    try:
        yahoo_down(OUTAGES[0], warm=True)
        with pytest.raises(ToolError, match="could not be reached"):
            yahoo.get_dividends("AAPL")
        # Still down: a kept answer would come back here instead of the error.
        with pytest.raises(ToolError, match="could not be reached"):
            yahoo.get_dividends("AAPL")
    finally:
        cache.configure(Settings())


def test_a_timeout_in_the_history_says_nothing_about_the_versions(
    yahoo_down, monkeypatch
):
    """It read as an unknown symbol, and the smoke run raised a false alarm."""
    yahoo_down(OUTAGES[1], warm=True)
    monkeypatch.setattr(smoke, "_empty", [])
    assert smoke.verdict(lambda: yahoo.get_history("AAPL")) == smoke.NO_VERDICT


class _OutagePage:
    """What Yahoo answers every request with while it is down: HTML, HTTP 200."""

    status_code = 200
    text = "<html><body>Will be right back...</body></html>"
    content = text.encode()
    headers: dict[str, str] = {}

    def __init__(self, url):
        self.url = url

    def json(self):
        return json.loads(self.text)  # raises json.JSONDecodeError

    def raise_for_status(self):
        return None


@pytest.fixture
def yahoo_page(tmp_path, monkeypatch):
    """``serve(warm=...)``: every request answers with the outage page."""
    old = yf_cache._TzDBManager.get_location()
    yf_cache.set_cache_location(str(tmp_path / "yfinance"))

    def install(*, warm):
        monkeypatch.setattr(
            yf_data.YfData,
            "_make_request",
            lambda self, url, *args, **kwargs: _OutagePage(url),
        )
        monkeypatch.setattr(
            yf_data.YfData,
            "_get_cookie_and_crumb",
            lambda self, *a, **k: (None, "basic"),
        )
        if warm:
            yf_cache.get_tz_cache().store("AAPL", "America/New_York")

    yf_data.YfData.cache_get.cache_clear()
    yield install
    yf_data.YfData.cache_get.cache_clear()
    yf_cache.set_cache_location(old)


@pytest.mark.parametrize("warm", [True, False], ids=["warm", "cold"])
@pytest.mark.parametrize(("call", "args"), PAGE_CALLS, ids=[c for c, _ in PAGE_CALLS])
def test_the_outage_page_is_reported_as_an_outage(yahoo_page, call, args, warm):
    yahoo_page(warm=warm)
    tickers.answered(True)
    with pytest.raises(ToolError, match="instead of data") as caught:
        getattr(yahoo, call)(*args)
    assert "Will be right back" not in str(caught.value)
    answer = tickers.last_answer()
    assert answer is not None and answer.reachable is False


def test_yfinances_own_outage_sentence_is_an_outage(yahoo_page):
    """yfinance raises "*** YAHOO! FINANCE IS CURRENTLY DOWN! ***" where it sees
    the page itself, the market summary among five places, and its text went
    to the model with Yahoo counted as reachable."""
    yahoo_page(warm=False)
    tickers.answered(True)
    with pytest.raises(ToolError, match="instead of data") as caught:
        yahoo.get_market("US")
    assert "CURRENTLY DOWN" not in str(caught.value)
    answer = tickers.last_answer()
    assert answer is not None and answer.reachable is False


def test_the_outage_page_is_not_kept_as_a_stock_that_never_paid(yahoo_page, tmp_path):
    cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path / "results"))
    try:
        yahoo_page(warm=True)
        with pytest.raises(ToolError, match="instead of data"):
            yahoo.get_dividends("AAPL")
        with pytest.raises(ToolError, match="instead of data"):
            yahoo.get_dividends("AAPL")
    finally:
        cache.configure(Settings())


def test_the_outage_page_in_the_smoke_run_says_nothing_about_the_versions(
    yahoo_page, monkeypatch
):
    yahoo_page(warm=True)
    monkeypatch.setattr(smoke, "_empty", [])
    assert smoke.verdict(lambda: yahoo.get_history("AAPL")) == smoke.NO_VERDICT


class _Status:
    """An answer with an HTTP status and Yahoo's JSON error body."""

    headers: dict[str, str] = {}

    def __init__(self, url, status, body):
        self.url = url
        self.status_code = status
        self.text = json.dumps(body)
        self.content = self.text.encode()

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise curl_errors.HTTPError(
                f"HTTP Error {self.status_code}: ", response=self
            )


def _error(code):
    return {"finance": {"result": None, "error": {"code": code, "description": code}}}


def _refused_crumb(url):
    """The quote endpoints refuse the crumb, the others answer with nothing.

    Nothing at the share series is one result without a series, as Yahoo
    answers a symbol it has none for (measured 2026-12-19). An empty list of
    results, which Yahoo does not send, made yfinance raise an IndexError.
    """
    if "/v7/finance/quote" in url or "quoteSummary" in url:
        return _Status(url, 401, _error("Unauthorized"))
    if "timeseries" in url:
        nothing = {"meta": {"symbol": ["AAPL"], "type": ["annualBasicAverageShares"]}}
        return _Status(url, 200, {"timeseries": {"result": [nothing], "error": None}})
    return _Status(url, 200, {"chart": {"result": None, "error": None}})


def _unavailable(url):
    return _Status(url, 503, _error("Service Unavailable"))


def _unknown_symbol(url):
    """What Yahoo answers a symbol it does not know, measured 2026-12-18.

    Its search answers a term without a match with an empty list of quotes.
    """
    if "/v1/finance/search" in url:
        return _Status(url, 200, {"count": 0, "quotes": [], "news": []})
    if "/v7/finance/quote" in url:
        return _Status(url, 200, {"quoteResponse": {"result": [], "error": None}})
    if "timeseries" in url:
        return _Status(url, 200, {"timeseries": {"result": [], "error": None}})
    not_found = {"code": "Not Found", "description": "No data found"}
    if "quoteSummary" in url:
        body = {"quoteSummary": {"result": None, "error": not_found}}
        return _Status(url, 404, body)
    return _Status(url, 404, {"chart": {"result": None, "error": not_found}})


@pytest.fixture
def yahoo_status(tmp_path, monkeypatch):
    """``serve(answer)``: every request gets ``answer(url)``, caches in tmp_path."""
    old = yf_cache._TzDBManager.get_location()
    yf_cache.set_cache_location(str(tmp_path / "yfinance"))

    def install(answer):
        monkeypatch.setattr(
            yf_data.YfData,
            "_make_request",
            lambda self, url, *args, **kwargs: answer(url),
        )
        monkeypatch.setattr(
            yf_data.YfData,
            "_get_cookie_and_crumb",
            lambda self, *a, **k: (None, "basic"),
        )

    yf_data.YfData.cache_get.cache_clear()
    yield install
    yf_data.YfData.cache_get.cache_clear()
    yf_cache.set_cache_location(old)


STATUS_CALLS = PAGE_CALLS
# get_shares is left out of the unknown symbol: its series needs a body this
# fake does not shape, and live Yahoo answers it with no series at all.
UNKNOWN_CALLS = [
    (call, args)
    for call, args in STATUS_CALLS
    if call not in ("get_quotes", "get_shares")
]


@pytest.mark.parametrize(
    "answer", [_refused_crumb, _unavailable], ids=["crumb refused", "unavailable"]
)
@pytest.mark.parametrize(
    ("call", "args"), STATUS_CALLS, ids=[c for c, _ in STATUS_CALLS]
)
def test_an_error_status_is_no_unknown_symbol(yahoo_status, call, args, answer):
    """yfinance swallows an HTTP status at its quote endpoints, and the empty
    answer read as an unknown symbol or as a stock without such data."""
    yahoo_status(answer)
    with pytest.raises(ToolError) as caught:
        getattr(yahoo, call)(*args)
    assert not isinstance(caught.value, SymbolNotFoundError)
    assert "unexpected" not in str(caught.value)


@pytest.mark.parametrize(
    "answer", [_refused_crumb, _unavailable], ids=["crumb refused", "unavailable"]
)
def test_an_error_status_is_no_market_summary(yahoo_status, answer):
    """yfinance reads the market summary without its HTTP status, and Yahoo's
    error body became an index row of nulls, a success the cache kept."""
    yahoo_status(answer)
    with pytest.raises(ToolError) as caught:
        yahoo.get_market("US")
    assert "unexpected" not in str(caught.value)


@pytest.mark.parametrize(
    ("call", "args"),
    UNKNOWN_CALLS,
    ids=[c for c, _ in UNKNOWN_CALLS],
)
def test_an_unknown_symbol_stays_one(yahoo_status, call, args):
    yahoo_status(_unknown_symbol)
    with pytest.raises(SymbolNotFoundError):
        getattr(yahoo, call)("ZZZZNOTREAL")


def test_unknown_symbols_in_a_batch_stay_not_found(yahoo_status):
    yahoo_status(_unknown_symbol)
    out = yahoo.get_quotes(["ZZZZNOTREAL", "ZZZZNOTREAL2"])
    assert out["count"] == 0
    assert out["not_found"] == ["ZZZZNOTREAL", "ZZZZNOTREAL2"]


@pytest.fixture
def real_search(monkeypatch):
    """yfinance's own Search, which the package's conftest replaces."""
    monkeypatch.setattr(tickers.yf, "Search", Search)


# Every tool that reads Yahoo's search: search itself, an ISIN, which the
# Ticker resolves through it, and the news, which fall back to it.
SEARCH_CALLS = [
    ("search", ("Apple",)),
    ("get_quote", ("US0378331005",)),
    ("get_quotes", (["US0378331005"],)),
    ("get_news", ("AAPL",)),
]


@pytest.mark.parametrize(
    "answer", [_refused_crumb, _unavailable], ids=["crumb refused", "unavailable"]
)
@pytest.mark.parametrize(
    ("call", "args"), SEARCH_CALLS, ids=[c for c, _ in SEARCH_CALLS]
)
def test_an_error_status_at_the_search_is_no_empty_search(
    yahoo_status, real_search, call, args, answer
):
    """yfinance reads the search without its status, and an error body read
    as a search without a match: no results, an unknown ISIN, no news."""
    yahoo_status(answer)
    with pytest.raises(ToolError) as caught:
        getattr(yahoo, call)(*args)
    assert not isinstance(caught.value, SymbolNotFoundError)
    assert "unexpected" not in str(caught.value)
    assert "instead of results" in str(caught.value)
    # Yahoo answered, with an error.
    last = tickers.last_answer()
    assert last is not None and last.reachable is True


def test_an_empty_search_and_an_unknown_isin_stay_what_they_are(
    yahoo_status, real_search
):
    searches: list[str] = []

    def counted(url):
        if "/v1/finance/search" in url:
            searches.append(url)
        return _unknown_symbol(url)

    yahoo_status(counted)
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_quote("US0000000002")
    # The second look at the search is answered from yfinance's memory.
    assert len(searches) == 1
    assert yahoo.search("qzxvwqzxvw") == []
    assert yahoo.get_news("ZZZZNOTREAL")["count"] == 0


@pytest.mark.parametrize(
    ("call", "args"),
    [c for c in SEARCH_CALLS if c[0] != "get_quotes"],
    ids=[c for c, _ in SEARCH_CALLS if c != "get_quotes"],
)
def test_the_outage_page_at_the_search_is_reported_as_an_outage(
    yahoo_page, real_search, call, args
):
    """yfinance raises its own text in capitals for the page at the search,
    which read as an answer, where every other tool reports the page."""
    yahoo_page(warm=True)
    tickers.answered(True)
    with pytest.raises(ToolError, match="instead of data") as caught:
        getattr(yahoo, call)(*args)
    assert "CURRENTLY DOWN" not in str(caught.value)
    last = tickers.last_answer()
    assert last is not None and last.reachable is False


def _with_a_quote_for_aapl(monkeypatch):
    """AAPL answers with a price, every other symbol goes to Yahoo."""
    resolve = tickers.get_ticker
    quote = FakeTicker(info={"regularMarketPrice": 100.0, "currency": "USD"})
    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: quote if s == "AAPL" else resolve(s)
    )


def test_a_failed_isin_search_ends_a_batch(yahoo_status, real_search, monkeypatch):
    """Every further symbol would end the same way. A symbol that answered
    must not turn the outage into a batch with one ISIN not found."""
    yahoo_status(_unavailable)
    _with_a_quote_for_aapl(monkeypatch)
    with pytest.raises(ToolError, match="instead of results"):
        yahoo.get_quotes(["US0378331005", "AAPL"])


def test_the_outage_page_at_an_isin_search_ends_a_batch(
    yahoo_page, real_search, monkeypatch
):
    yahoo_page(warm=True)
    _with_a_quote_for_aapl(monkeypatch)
    with pytest.raises(ToolError, match="instead of data"):
        yahoo.get_quotes(["US0378331005", "AAPL"])


def test_an_error_status_at_the_share_series_is_no_fault_in_code(yahoo_status, caplog):
    """yfinance reads Yahoo's error body there as a series and raises a
    KeyError, which read as an unexpected fault with a traceback."""
    yahoo_status(_unavailable)
    with pytest.raises(ToolError) as caught:
        yahoo.get_shares("AAPL")
    assert not isinstance(caught.value, SymbolNotFoundError)
    assert "unexpected" not in str(caught.value)
    assert "Unexpected" not in caplog.text
