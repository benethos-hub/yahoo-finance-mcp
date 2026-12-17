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

import warnings

import curl_cffi.requests.exceptions as curl_errors
import pytest
from yfinance import cache as yf_cache
from yfinance import data as yf_data
from yfinance.exceptions import YFRateLimitError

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


class _Probe:
    """A ``fast_info`` that records the fields asked for and raises ``exc``."""

    def __init__(self, exc):
        self.exc = exc
        self.asked = []

    def get(self, field):
        self.asked.append(field)
        raise self.exc


class _Ticker:
    def __init__(self, exc):
        self.fast_info = _Probe(exc)


def test_reachable_asks_for_previous_close_and_names_an_outage():
    """``previousClose`` reaches Yahoo and raises a network error, see reachable."""
    ticker = _Ticker(curl_errors.ConnectionError("down"))
    with pytest.raises(ToolError, match="could not be reached"):
        tickers.reachable(ticker, "Failed to load x")
    assert ticker.fast_info.asked == ["previousClose"]


def test_reachable_keeps_a_rate_limit_apart():
    with pytest.raises(RateLimitError):
        tickers.reachable(_Ticker(YFRateLimitError()), "Failed to load x")


def test_reachable_lets_an_unknown_symbol_stand():
    """An unknown symbol raises KeyError there, and the empty answer stands."""
    assert tickers.reachable(_Ticker(KeyError("currentTradingPeriod")), "x") is None
