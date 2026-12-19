"""Unit tests for building a Ticker and how upstream errors are mapped.

yfinance is mocked completely, nothing here reaches the network.
"""

from __future__ import annotations

import json
import os
import stat
from datetime import date, timedelta
from types import SimpleNamespace

import curl_cffi.requests.exceptions as curl_errors
import pytest
from yfinance._http import HTTPError
from yfinance.exceptions import YFException, YFRateLimitError

from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.errors import (
    RateLimitError,
    SymbolNotFoundError,
    ToolError,
)
from benethos_yahoo_finance_mcp.yahoo import tickers
from fakes import FakeTicker

# --- checked_range --------------------------------------------------------


def test_a_start_after_today_is_refused_before_yahoo_answers_nothing():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    with pytest.raises(ToolError, match="future") as info:
        tickers.checked_range(tomorrow, None)
    assert not isinstance(info.value, SymbolNotFoundError)
    today = date.today().isoformat()
    assert tickers.checked_range(today, None) == (today, None)


# --- get_ticker -----------------------------------------------------------


def test_every_call_gets_a_ticker_of_its_own(monkeypatch):
    """The tools run in worker threads, and a Ticker fills its fields unlocked.

    Two calls on one symbol used to share an object for 60 seconds.
    """
    monkeypatch.setattr(tickers.yf, "Ticker", lambda symbol: FakeTicker())
    assert tickers.get_ticker("AAPL") is not tickers.get_ticker("AAPL")


def test_get_ticker_is_case_insensitive(monkeypatch):
    constructed: list[str] = []

    def fake_ticker(symbol):
        constructed.append(symbol)
        return FakeTicker()

    monkeypatch.setattr(tickers.yf, "Ticker", fake_ticker)
    tickers.get_ticker(" aapl ")
    tickers.get_ticker("AAPL")
    assert constructed == ["AAPL", "AAPL"]


@pytest.mark.parametrize(
    "symbol", ["^GSPC", "EURUSD=X", "BRK-B", "M&M.NS", "BTC-USD", "US0378331005"]
)
def test_get_ticker_takes_every_shape_yahoo_uses(monkeypatch, symbol):
    monkeypatch.setattr(tickers.yf, "Ticker", lambda s: FakeTicker())
    tickers.get_ticker(symbol.lower())


@pytest.mark.parametrize(
    "symbol",
    ["../quote", "AAPL/X", "AAPL?crumb=1", "APPLE INC", "A" * 33, "AA\nPL"]
    + [".", "..", "-=^"],
)
def test_a_symbol_of_another_shape_never_reaches_yahoo(monkeypatch, symbol):
    """The symbol goes into the path of Yahoo's URLs."""
    built: list[str] = []
    monkeypatch.setattr(tickers.yf, "Ticker", lambda s: built.append(s))
    with pytest.raises(SymbolNotFoundError):
        tickers.get_ticker(symbol)
    assert built == []


def test_get_ticker_unresolvable_isin_is_symbol_not_found(monkeypatch):
    """yfinance resolves ISIN-shaped input in the constructor and raises
    ValueError when Yahoo knows no such ISIN. That must not escape raw."""

    def unresolvable(symbol):
        raise ValueError(f"Invalid ISIN number: {symbol}")

    monkeypatch.setattr(tickers.yf, "Ticker", unresolvable)
    with pytest.raises(SymbolNotFoundError) as info:
        tickers.get_ticker("zz0000000009")
    assert info.value.symbol == "ZZ0000000009"


def test_get_ticker_rate_limit_while_resolving(monkeypatch):
    def throttled(symbol):
        raise YFRateLimitError()

    monkeypatch.setattr(tickers.yf, "Ticker", throttled)
    with pytest.raises(RateLimitError):
        tickers.get_ticker("US0378331005")


def test_get_ticker_empty_symbol_raises():
    with pytest.raises(ToolError):
        tickers.get_ticker("   ")


# --- upstream error normalization -----------------------------------------


def test_yfinances_own_error_keeps_its_text():
    from yfinance.exceptions import YFTickerMissingError

    err = tickers.wrap_upstream(YFTickerMissingError("XYZ", "no timezone"), "Failed")
    assert "XYZ" in str(err) and "no timezone" in str(err)


def test_a_network_error_is_named_without_its_url():
    """A curl error's text carries the full URL, Yahoo's crumb included."""
    from curl_cffi.requests.exceptions import ConnectionError as CurlConnectionError

    exc = CurlConnectionError(
        "Failed to perform, curl: (7) https://query2.finance.yahoo.com/v10/x?crumb=s3cr3t"
    )
    text = str(tickers.wrap_upstream(exc, "Failed to load quote for 'AAPL'"))
    assert text == (
        "Failed to load quote for 'AAPL': Yahoo could not be reached (ConnectionError)."
    )
    assert "crumb" not in text


def test_an_unexpected_error_is_named_to_the_model_and_traced_for_the_operator(
    caplog,
):
    text = ""
    with caplog.at_level("WARNING", logger="benethos_yahoo_finance_mcp.yahoo"):
        try:
            {}["price"]
        except KeyError as exc:
            text = str(tickers.wrap_upstream(exc, "Failed to load quote"))
    assert text == "Failed to load quote: unexpected KeyError."
    [record] = caplog.records
    assert record.getMessage() == "Unexpected KeyError while asking Yahoo"
    assert record.exc_info is not None


def _ticker_raising_on(attr, exc):
    """A FakeTicker subclass whose ``attr`` access raises ``exc``."""

    def _raise(self):
        raise exc

    return type("Raising", (FakeTicker,), {attr: property(_raise)})()


# (attribute that fails, call that should trigger it)
_UPSTREAM_CASES = [
    ("info", lambda: yahoo.get_quote("AAPL")),
    ("info", lambda: yahoo.get_company_info("AAPL")),
    ("income_stmt", lambda: yahoo.get_financials("AAPL")),
    ("dividends", lambda: yahoo.get_dividends("AAPL")),
    ("get_news", lambda: yahoo.get_news("AAPL")),
    ("recommendations", lambda: yahoo.get_recommendations("AAPL")),
    ("options", lambda: yahoo.get_options("AAPL")),
    ("get_earnings_dates", lambda: yahoo.get_earnings("AAPL")),
    ("get_earnings_estimate", lambda: yahoo.get_estimates("AAPL")),
    ("upgrades_downgrades", lambda: yahoo.get_upgrades_downgrades("AAPL")),
    ("major_holders", lambda: yahoo.get_holders("AAPL")),
    ("insider_transactions", lambda: yahoo.get_insider_activity("AAPL")),
    ("sec_filings", lambda: yahoo.get_sec_filings("AAPL")),
    ("calendar", lambda: yahoo.get_calendar("AAPL")),
]


@pytest.mark.parametrize("attr,call", _UPSTREAM_CASES)
def test_upstream_error_becomes_toolerror(monkeypatch, attr, call):
    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: _ticker_raising_on(attr, RuntimeError("boom"))
    )
    with pytest.raises(ToolError) as exc_info:
        call()
    # A generic upstream error maps to a plain ToolError, not RateLimitError.
    assert not isinstance(exc_info.value, RateLimitError)


@pytest.mark.parametrize("attr,call", _UPSTREAM_CASES)
def test_upstream_rate_limit_becomes_rate_limit_error(monkeypatch, attr, call):
    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: _ticker_raising_on(attr, YFRateLimitError())
    )
    with pytest.raises(RateLimitError):
        call()


class _NoSuchData(Exception):
    pass


def test_upstream_not_found_names_the_symbol():
    with pytest.raises(SymbolNotFoundError, match="'SPY'"):
        with tickers.upstream("Failed", not_found=(_NoSuchData,), symbol="SPY"):
            raise _NoSuchData()


def test_upstream_not_found_leaves_other_errors_alone():
    with pytest.raises(ToolError, match="Failed: unexpected RuntimeError") as excinfo:
        with tickers.upstream("Failed", not_found=(_NoSuchData,), symbol="SPY"):
            raise RuntimeError("boom")
    assert not isinstance(excinfo.value, SymbolNotFoundError)


def test_upstream_not_found_never_hides_a_rate_limit():
    """A rate limit is not a missing symbol, even when the class would match."""
    with pytest.raises(RateLimitError):
        with tickers.upstream("Failed", not_found=(Exception,), symbol="SPY"):
            raise YFRateLimitError()


@pytest.mark.parametrize(
    "kwargs", [{"not_found": (_NoSuchData,)}, {"not_found_status": 404}]
)
def test_upstream_not_found_without_a_symbol_is_refused(kwargs):
    """A not-found error names its symbol, an empty one would read as nothing."""
    ran = []
    with pytest.raises(TypeError, match="symbol"):
        with tickers.upstream("Failed", **kwargs):
            ran.append(True)
    assert ran == []


def test_get_options_chain_upstream_error(monkeypatch):
    ticker = FakeTicker(options=("2024-01-19",))

    def boom(expiration):
        raise RuntimeError("chain failed")

    ticker.option_chain = boom
    monkeypatch.setattr(tickers, "get_ticker", lambda s: ticker)
    with pytest.raises(ToolError):
        yahoo.get_options("AAPL", expiration="2024-01-19")


def test_get_options_chain_rate_limit(monkeypatch):
    ticker = FakeTicker(options=("2024-01-19",))

    def boom(expiration):
        raise YFRateLimitError()

    ticker.option_chain = boom
    monkeypatch.setattr(tickers, "get_ticker", lambda s: ticker)
    with pytest.raises(RateLimitError):
        yahoo.get_options("AAPL", expiration="2024-01-19")


# --- how the last request ended -------------------------------------------


def test_nothing_is_known_before_the_first_request(no_request_yet):
    assert tickers.last_answer() is None


def test_a_block_that_ran_through_reached_yahoo(no_request_yet):
    with tickers.upstream("Failed"):
        pass
    assert tickers.last_answer() == (True, 0, False)


def test_a_missing_symbol_reached_yahoo(no_request_yet):
    with pytest.raises(SymbolNotFoundError):
        with tickers.upstream("Failed", not_found=(_NoSuchData,), symbol="SPY"):
            raise _NoSuchData()
    assert tickers.last_answer() == (True, 0, False)


def test_yfinances_own_error_reached_yahoo(no_request_yet):
    from yfinance.exceptions import YFTickerMissingError

    tickers.wrap_upstream(YFTickerMissingError("XYZ", "no timezone"), "Failed")
    assert tickers.last_answer() == (True, 0, False)


def test_a_rate_limit_reached_yahoo_and_held_the_server_off(no_request_yet):
    """Yahoo answered, it only slowed the server down."""
    with pytest.raises(RateLimitError):
        with tickers.upstream("Failed"):
            raise YFRateLimitError()
    assert tickers.last_answer() == (True, 0, True)


def test_a_network_error_did_not_reach_yahoo(no_request_yet):
    with pytest.raises(ToolError):
        with tickers.upstream("Failed"):
            raise ConnectionError("down")
    assert tickers.last_answer() == (False, 0, False)


def test_the_next_answer_clears_the_rate_limit(no_request_yet):
    tickers.wrap_upstream(YFRateLimitError(), "Failed")
    with tickers.upstream("Failed"):
        pass
    assert tickers.last_answer() == (True, 0, False)


def test_a_fault_in_code_says_nothing_about_yahoo(monkeypatch):
    monkeypatch.setattr(tickers, "_last_answer", (False, False, 0.0))
    with pytest.raises(ToolError):
        with tickers.upstream("Failed"):
            raise RuntimeError("boom")
    assert tickers.last_answer() is not None
    assert tickers.last_answer()[0] is False


def test_the_last_answer_names_its_fields(no_request_yet):
    tickers.answered(True)
    last = tickers.last_answer()
    assert isinstance(last, yahoo.LastAnswer)
    assert (last.reachable, last.seconds_ago, last.rate_limited) == (True, 0, False)


def test_the_age_is_counted_in_whole_seconds(monkeypatch):
    # A set clock: a stall of the real one past 0.1 s would read 18.
    monkeypatch.setattr(tickers.time, "monotonic", lambda: 1000.0)
    monkeypatch.setattr(tickers, "_last_answer", (True, False, 1000.0 - 17.9))
    assert tickers.last_answer() == (True, 17, False)


def test_a_rate_limit_in_a_batch_of_quotes_is_remembered(no_request_yet, monkeypatch):
    """get_quotes reads info outside every upstream block."""

    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: FakeTicker(info=YFRateLimitError())
    )
    with pytest.raises(RateLimitError):
        yahoo.get_quotes(["AAPL"])
    assert tickers.last_answer() == (True, 0, True)


def test_a_batch_of_quotes_that_came_back_reached_yahoo(no_request_yet, monkeypatch):
    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: FakeTicker(info={"regularMarketPrice": 1.0})
    )
    yahoo.get_quotes(["AAPL"])
    assert tickers.last_answer() == (True, 0, False)


def _http_error(status: int | None) -> HTTPError:
    """The backend's error, with a response as yfinance's raise_for_status gives it."""
    response = None if status is None else SimpleNamespace(status_code=status)
    return HTTPError(f"HTTP Error {status}: ", response=response)


@pytest.mark.parametrize("status", [404, 503])
def test_an_http_status_is_an_answer_and_is_named(no_request_yet, status):
    error = tickers.wrap_upstream(_http_error(status), "Failed")
    assert str(error) == f"Failed: Yahoo answered HTTP {status}."
    assert tickers.last_answer() == (True, 0, False)


def test_an_http_429_that_passed_yfinance_is_a_rate_limit(no_request_yet):
    """Should one pass yfinance unconverted, it is still a rate limit.

    The smoke run, the rate-limit log line and the model read the class,
    and a plain ToolError told each of them something else.
    """
    error = tickers.wrap_upstream(_http_error(429), "Failed")
    assert isinstance(error, RateLimitError)
    assert tickers.last_answer() == (True, 0, True)


def test_an_http_error_without_a_response_is_still_an_answer(no_request_yet):
    error = tickers.wrap_upstream(_http_error(None), "Failed")
    assert str(error) == "Failed: Yahoo answered with an HTTP error."
    assert tickers.last_answer() == (True, 0, False)


def test_the_text_of_an_http_error_stays_out(no_request_yet):
    """The requests backend's text carries the URL with Yahoo's crumb."""
    exc = HTTPError(
        "404 for url: https://x/?crumb=s3cret",
        response=SimpleNamespace(status_code=404),
    )
    message = str(tickers.wrap_upstream(exc, "Failed"))
    assert "s3cret" not in message
    assert "answered HTTP 404" in message


def test_a_network_error_is_still_one(no_request_yet):
    error = tickers.wrap_upstream(ConnectionError("down"), "Failed")
    assert str(error) == "Failed: Yahoo could not be reached (ConnectionError)."
    assert tickers.last_answer() == (False, 0, False)


def test_forget_requests_empties_what_yfinance_remembered(yahoo_answers):
    from yfinance import data as yf_data

    yahoo_answers(lambda url: SimpleNamespace(url=url, status_code=200))
    yf_data.YfData().cache_get("https://example.invalid/answer")
    assert yf_data.YfData.cache_get.cache_info().currsize == 1
    tickers.forget_requests()
    assert yf_data.YfData.cache_get.cache_info().currsize == 0


# --- reachable, the second look after an empty answer ---------------------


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


class _Session:
    """yfinance's session on a ticker, answering or raising ``exc``."""

    def __init__(self, exc=None):
        self.exc = exc
        self.asked = []

    def get_raw_json(self, url, params=None):
        self.asked.append((url, params))
        if self.exc is not None:
            raise self.exc
        return {"quoteResponse": {"result": [], "error": None}}


def _with_session(session):
    ticker = _Ticker(info={"trailingPegRatio": None})
    ticker._data = session
    ticker.ticker = "AAPL"
    return ticker


def test_reachable_asks_the_quote_endpoint_not_info():
    """info swallows an HTTP status, the quote endpoint raises it."""
    session = _Session()
    ticker = _with_session(session)
    assert tickers.reachable(ticker, "x") is None
    assert ticker.reads == 0
    [(url, params)] = session.asked
    assert url.endswith("/v7/finance/quote")
    assert params["symbols"] == "AAPL"


def test_reachable_names_an_http_status():
    response = type("Response", (), {"status_code": 401})()
    error = curl_errors.HTTPError("HTTP Error 401: ", response=response)
    with pytest.raises(ToolError, match="Yahoo answered HTTP 401") as caught:
        tickers.reachable(_with_session(_Session(error)), "Failed to load x")
    assert not isinstance(caught.value, SymbolNotFoundError)


def test_reachable_names_the_outage_page():
    ticker = _Ticker(json.JSONDecodeError("Expecting value", "<html>", 0))
    with pytest.raises(ToolError, match="instead of data"):
        tickers.reachable(ticker, "Failed to load x")


# --- private_cache_folder -------------------------------------------------


@pytest.fixture
def yfinance_folder(tmp_path, monkeypatch):
    """yfinance's cache folder moved into ``tmp_path``, not created yet."""
    from yfinance import cache as yf_cache

    folder = tmp_path / "c" / "py-yfinance"
    monkeypatch.setattr(yf_cache._TzDBManager, "_cache_dir", str(folder))
    return folder


@pytest.mark.skipif(os.name == "nt", reason="Windows ignores POSIX modes")
def test_yfinances_folder_is_readable_by_its_owner_only(yfinance_folder):
    """It names every ticker and ISIN looked up, whatever the umask says."""
    old = os.umask(0o022)
    try:
        tickers.private_cache_folder()
    finally:
        os.umask(old)
    assert stat.S_IMODE(yfinance_folder.stat().st_mode) == 0o700


@pytest.mark.skipif(os.name == "nt", reason="Windows ignores POSIX modes")
def test_yfinances_folder_that_exists_keeps_its_mode(yfinance_folder):
    yfinance_folder.mkdir(parents=True, mode=0o755)
    yfinance_folder.chmod(0o755)
    tickers.private_cache_folder()
    assert stat.S_IMODE(yfinance_folder.stat().st_mode) == 0o755


def test_yfinances_folder_is_created_before_yfinance_asks(yfinance_folder):
    tickers.private_cache_folder()
    assert yfinance_folder.is_dir()


def test_a_yfinance_without_that_folder_is_left_alone(yfinance_folder, monkeypatch):
    from yfinance import cache as yf_cache

    monkeypatch.delattr(yf_cache, "_TzDBManager")
    tickers.private_cache_folder()
    assert not yfinance_folder.exists()
