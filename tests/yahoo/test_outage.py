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
import warnings

import curl_cffi.requests.exceptions as curl_errors
import pytest
from yfinance import cache as yf_cache
from yfinance import data as yf_data
from yfinance.exceptions import YFException, YFRateLimitError

import smoke
from benethos_yahoo_finance_mcp import cache, yahoo
from benethos_yahoo_finance_mcp.errors import RateLimitError, ToolError
from benethos_yahoo_finance_mcp.settings import Settings
from benethos_yahoo_finance_mcp.yahoo import tickers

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

    yield install
    yf_cache.set_cache_location(old)


@pytest.mark.parametrize("warm", [True, False], ids=["warm", "cold"])
@pytest.mark.parametrize("exc", OUTAGES, ids=type)
@pytest.mark.parametrize(
    "call", ["get_history", "get_dividends", "get_shares", "get_financials"]
)
def test_an_outage_is_reported_as_one(yahoo_down, call, exc, warm):
    yahoo_down(exc, warm=warm)
    with warnings.catch_warnings():
        # yfinance's deprecated raise_errors would warn here, and is not used.
        warnings.simplefilter("error", DeprecationWarning)
        with pytest.raises(ToolError, match="could not be reached"):
            getattr(yahoo, call)("AAPL")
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


class _Ticker:
    """A ticker whose ``info`` counts its reads and raises ``exc`` or answers."""

    def __init__(self, exc=None, info=None):
        self.exc = exc
        self.answer = info
        self.reads = 0

    @property
    def info(self):
        self.reads += 1
        if self.exc is not None:
            raise self.exc
        return self.answer


def test_reachable_reads_info_and_names_an_outage():
    """``info`` reaches Yahoo and raises a network error, see reachable."""
    ticker = _Ticker(curl_errors.ConnectionError("down"))
    with pytest.raises(ToolError, match="could not be reached"):
        tickers.reachable(ticker, "Failed to load x")
    assert ticker.reads == 1


def test_reachable_keeps_a_rate_limit_apart():
    with pytest.raises(RateLimitError):
        tickers.reachable(_Ticker(YFRateLimitError()), "Failed to load x")


def test_reachable_lets_an_unknown_symbol_stand():
    """An unknown symbol gets an almost empty ``info``, and the empty answer stands."""
    ticker = _Ticker(info={"trailingPegRatio": None})
    assert tickers.reachable(ticker, "x") is None
    assert ticker.reads == 1


@pytest.mark.parametrize("exc", [KeyError("x"), YFException("simulated")], ids=type)
def test_reachable_lets_any_other_failure_stand(exc):
    assert tickers.reachable(_Ticker(exc), "x") is None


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


def test_reachable_names_the_outage_page():
    ticker = _Ticker(json.JSONDecodeError("Expecting value", "<html>", 0))
    with pytest.raises(ToolError, match="instead of data"):
        tickers.reachable(ticker, "Failed to load x")
