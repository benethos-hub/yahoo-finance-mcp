"""Shared test fixtures."""

from __future__ import annotations

import asyncio
import logging

import pytest

from benethos_yahoo_finance_mcp import cache, yahoo
from benethos_yahoo_finance_mcp.server import build_server
from benethos_yahoo_finance_mcp.settings import Settings
from benethos_yahoo_finance_mcp.yahoo import tickers


@pytest.fixture(scope="session")
def server():
    """The server as a client meets it, built once for every test that asks."""
    return build_server()


@pytest.fixture
def call_tool(server):
    """``call_tool(name, arguments)``, through the SDK as a client calls it."""

    def call(tool, arguments):
        return asyncio.run(server.call_tool(tool, arguments))

    return call


@pytest.fixture
def patch_ticker(monkeypatch):
    """Patch ``tickers.get_ticker`` to return a supplied FakeTicker.

    Like ``yf.Ticker``, it knows its symbol upper-cased as ``ticker``, unless
    the test gave it another one (the symbol an ISIN resolves to, say).
    """

    def _install(ticker):
        def lookup(symbol):
            ticker._attrs.setdefault("ticker", tickers.normalize(symbol))
            return ticker

        monkeypatch.setattr(tickers, "get_ticker", lookup)
        return ticker

    return _install


class _Session:
    """yfinance's session, answering every request with ``answer(url)``."""

    def __init__(self, answer):
        self.answer = answer

    def get(self, url, **kwargs):
        return self.answer(url)

    post = get


@pytest.fixture
def yahoo_answers(tmp_path, monkeypatch):
    """``serve(answer, warm=False)``: yfinance's session answers each request
    with ``answer(url)``, which may raise.

    Only the session is replaced, so yfinance's own handling of an answer
    runs, its retry on an error status and its rate-limit check included.
    Its caches live in ``tmp_path``. ``warm`` leaves what one successful call
    before leaves behind, the time zone of AAPL.
    """
    from yfinance import cache as yf_cache
    from yfinance import data as yf_data

    old = yf_cache._TzDBManager.get_location()
    yf_cache.set_cache_location(str(tmp_path / "yfinance"))
    data = yf_data.YfData()

    def install(answer, *, warm=False):
        monkeypatch.setattr(data, "_session", _Session(answer))
        monkeypatch.setattr(
            yf_data.YfData,
            "_get_cookie_and_crumb",
            lambda self, *a, **k: (None, "basic"),
        )
        monkeypatch.setattr(
            yf_data.YfData, "_set_cookie_strategy", lambda self, *a, **k: None
        )
        if warm:
            yf_cache.get_tz_cache().store("AAPL", "America/New_York")
            assert yf_cache.get_tz_cache().lookup("AAPL") == "America/New_York"

    # yfinance remembers answers for the process, and one an earlier test
    # left would reach a call here without a request.
    yf_data.YfData.cache_get.cache_clear()
    yield install
    yf_data.YfData.cache_get.cache_clear()
    yf_cache.set_cache_location(old)


@pytest.fixture(autouse=True)
def _cache_disabled_by_default(monkeypatch):
    """Keep the result cache off for tests unless a test enables it explicitly.

    Sets ``YF_MCP_CACHE=0`` (so CLI defaults resolve to disabled) and resets the
    cache module state after each test so cached results never leak between tests.
    """
    monkeypatch.setenv("YF_MCP_CACHE", "0")
    yield
    cache.configure(Settings())


# Loggers whose level cli.main and logbook.output.configure set. Restored after
# every test, so a level one test chose is not what the next one starts with.
_LOGGERS = (
    "",
    "benethos_yahoo_finance_mcp",
    "uvicorn.access",
    "uvicorn.error",
    "yfinance",
)


@pytest.fixture(autouse=True)
def _logging_levels_restored():
    saved = {name: logging.getLogger(name).level for name in _LOGGERS}
    yield
    for name, level in saved.items():
        logging.getLogger(name).setLevel(level)


@pytest.fixture(autouse=True)
def no_folder_for_yfinance(monkeypatch):
    """``cli.main`` creates yfinance's cache folder, never in a real home."""
    monkeypatch.setattr(yahoo, "private_cache_folder", lambda: None)


@pytest.fixture
def no_request_yet(monkeypatch):
    """No request to Yahoo made in this process, whatever a test does with it.

    The one place above ``tests/yahoo/`` that touches the module's state, since
    the state has no way back to nothing. ``monkeypatch`` restores it afterwards.
    """
    monkeypatch.setattr(tickers, "_last_answer", None)


@pytest.fixture(autouse=True)
def no_name_is_resolved(monkeypatch):
    """The suite is offline, and a bind host that is a name asks the resolver.
    A test that binds one says what it resolves to, as ``resolves`` in
    test_transport.py does, and any other lookup fails the test here."""
    from benethos_yahoo_finance_mcp.transport import http

    def refuse(name):
        raise AssertionError(f"a test asked the resolver for {name!r}")

    monkeypatch.setattr(http, "_resolve", refuse)
