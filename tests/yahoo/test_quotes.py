"""Unit tests for search, get_quote, get_quotes and get_history.

yfinance is mocked completely, nothing here reaches the network.
"""

from __future__ import annotations

import json

import pandas as pd
import pytest
from curl_cffi.requests.exceptions import ConnectionError as CurlConnectionError
from yfinance.exceptions import YFException, YFRateLimitError

from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.errors import (
    RateLimitError,
    SymbolNotFoundError,
    ToolError,
)
from benethos_yahoo_finance_mcp.yahoo import tickers
from fakes import FakeSearch, FakeTicker

# --- search ---------------------------------------------------------------


def test_search_requires_query():
    with pytest.raises(ToolError):
        yahoo.search("   ")


def test_search_maps_quote_fields(monkeypatch):
    apple = {
        "symbol": "AAPL",
        "longname": "Apple Inc.",
        "exchDisp": "NASDAQ",
        "typeDisp": "Equity",
        "sector": "Technology",
        "industry": "Consumer Electronics",
    }
    monkeypatch.setattr(tickers.yf, "Search", FakeSearch(quotes=[apple]))
    out = yahoo.search("apple", limit=5)
    assert out == [
        {
            "symbol": "AAPL",
            "name": "Apple Inc.",
            "exchange": "NASDAQ",
            "type": "Equity",
            "sector": "Technology",
            "industry": "Consumer Electronics",
        }
    ]


def test_search_wraps_upstream_error(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr(tickers.yf, "Search", boom)
    with pytest.raises(ToolError):
        yahoo.search("apple")


def test_search_maps_rate_limit_to_rate_limit_error(monkeypatch):
    def throttled(*a, **k):
        raise YFRateLimitError()

    monkeypatch.setattr(tickers.yf, "Search", throttled)
    with pytest.raises(RateLimitError):
        yahoo.search("apple")


def test_history_maps_rate_limit_to_rate_limit_error(monkeypatch):
    class Throttled(FakeTicker):
        def history(self, **kwargs):
            raise YFRateLimitError()

    monkeypatch.setattr(tickers, "get_ticker", lambda symbol: Throttled())
    with pytest.raises(RateLimitError):
        yahoo.get_history("aapl")


# --- get_quote ------------------------------------------------------------


def test_get_quote_returns_fields(patch_ticker):
    patch_ticker(FakeTicker(info={"regularMarketPrice": 100.0, "currency": "USD"}))
    quote = yahoo.get_quote("aapl")
    assert quote["symbol"] == "AAPL"
    assert quote["lastPrice"] == 100.0
    assert quote["currency"] == "USD"


def test_get_quote_without_price_raises(patch_ticker):
    patch_ticker(FakeTicker(info={"currency": "USD"}))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_quote("nope")


# Every key of Ticker.info get_quote reads, each with a value of its own.
_INFO = {
    "currency": "EUR",
    "exchange": "GER",
    "quoteType": "EQUITY",
    "regularMarketPrice": 101.0,
    "regularMarketPreviousClose": 102.0,
    "regularMarketOpen": 103.0,
    "regularMarketDayHigh": 104.0,
    "regularMarketDayLow": 105.0,
    "regularMarketVolume": 106,
    "marketCap": 107,
    "fiftyDayAverage": 108.0,
    "twoHundredDayAverage": 109.0,
    "fiftyTwoWeekHigh": 110.0,
    "fiftyTwoWeekLow": 111.0,
}


def test_get_quote_reads_each_field_from_its_key(patch_ticker):
    patch_ticker(FakeTicker(info=_INFO))
    quote = yahoo.get_quote("abc.de")
    assert quote == {
        "symbol": "ABC.DE",
        "currency": "EUR",
        "exchange": "GER",
        "quoteType": "EQUITY",
        "lastPrice": 101.0,
        "previousClose": 102.0,
        "open": 103.0,
        "dayHigh": 104.0,
        "dayLow": 105.0,
        "lastVolume": 106,
        "marketCap": 107,
        "fiftyDayAverage": 108.0,
        "twoHundredDayAverage": 109.0,
        "yearHigh": 110.0,
        "yearLow": 111.0,
        "yearChange": None,
    }
    # In the order docs/concept/tools.md names them, yearChange last.
    assert list(quote) == [
        "symbol",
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
    ]


def _closes(*values):
    index = pd.date_range("2025-12-18", periods=len(values), freq="D")
    return pd.DataFrame({"Close": list(values)}, index=index)


def test_year_change_is_the_price_against_the_first_close(patch_ticker):
    ticker = patch_ticker(
        FakeTicker(
            info={"regularMarketPrice": 100.0},
            history=_closes(float("nan"), 80.0, 90.0),
        )
    )
    assert yahoo.get_quote("abc")["yearChange"] == 0.25
    assert ticker.history_kwargs == {
        "period": "1y",
        "interval": "1d",
        "auto_adjust": False,
    }


@pytest.mark.parametrize(
    "history",
    [pd.DataFrame(), _closes(0.0, 90.0), _closes(float("nan"), float("nan"))],
    ids=["empty", "zero", "nan"],
)
def test_year_change_is_none_where_nothing_can_be_said(patch_ticker, history):
    patch_ticker(FakeTicker(info={"regularMarketPrice": 100.0}, history=history))
    quote = yahoo.get_quote("abc")
    assert quote["lastPrice"] == 100.0
    assert quote["yearChange"] is None


def test_an_unknown_symbol_asks_no_history(patch_ticker):
    """Measured: an unknown symbol's info holds trailingPegRatio and nothing else."""
    fake = patch_ticker(FakeTicker(info={"trailingPegRatio": None}))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_quote("zzzz")
    assert not hasattr(fake, "history_kwargs")


def test_a_rate_limit_in_the_year_is_one(patch_ticker):
    class Throttled(FakeTicker):
        def history(self, **kwargs):
            raise YFRateLimitError()

    patch_ticker(Throttled(info={"regularMarketPrice": 100.0}))
    with pytest.raises(RateLimitError):
        yahoo.get_quote("abc")


# --- get_quotes -----------------------------------------------------------


def _patch_tickers(monkeypatch, mapping):
    """Patch get_ticker to resolve each symbol from a {SYMBOL: FakeTicker} map."""
    monkeypatch.setattr(tickers, "get_ticker", lambda s: mapping[s.strip().upper()])


def test_get_quotes_unresolvable_isin_is_a_per_symbol_miss(monkeypatch):
    """One bad ISIN must not fail the whole batch."""
    good = FakeTicker(info={"regularMarketPrice": 1.0})

    def resolve(symbol):
        if symbol == "ZZ0000000009":
            raise SymbolNotFoundError(symbol)
        return good

    monkeypatch.setattr(tickers, "get_ticker", resolve)
    out = yahoo.get_quotes(["AAPL", "ZZ0000000009"])
    assert [q["symbol"] for q in out["quotes"]] == ["AAPL"]
    assert out["not_found"] == ["ZZ0000000009"]


def test_get_quotes_returns_rows(monkeypatch):
    _patch_tickers(
        monkeypatch,
        {
            "AAPL": FakeTicker(info={"regularMarketPrice": 100.0, "currency": "USD"}),
            "MSFT": FakeTicker(info={"regularMarketPrice": 200.0, "currency": "USD"}),
        },
    )
    out = yahoo.get_quotes(["aapl", "msft"])
    assert out["count"] == 2
    assert out["not_found"] == []
    assert out["truncated"] is False
    assert {q["symbol"] for q in out["quotes"]} == {"AAPL", "MSFT"}


def test_a_get_quotes_row_is_the_compact_set_in_order(monkeypatch):
    """docs/concept/tools.md names these fields, in this order."""
    _patch_tickers(monkeypatch, {"ABC.DE": FakeTicker(info=_INFO)})
    [row] = yahoo.get_quotes(["abc.de"])["quotes"]
    assert list(row.items()) == [
        ("symbol", "ABC.DE"),
        ("currency", "EUR"),
        ("lastPrice", 101.0),
        ("previousClose", 102.0),
        ("open", 103.0),
        ("dayHigh", 104.0),
        ("dayLow", 105.0),
        ("marketCap", 107),
    ]


def test_get_quotes_reports_not_found_per_symbol(monkeypatch):
    _patch_tickers(
        monkeypatch,
        {
            "AAPL": FakeTicker(info={"regularMarketPrice": 100.0}),
            "BADSYM": FakeTicker(info={"currency": "USD"}),  # no price
        },
    )
    out = yahoo.get_quotes(["AAPL", "BADSYM"])
    assert out["count"] == 1
    assert out["quotes"][0]["symbol"] == "AAPL"
    assert out["not_found"] == ["BADSYM"]


def test_get_quotes_dedupes_and_is_case_insensitive(monkeypatch):
    _patch_tickers(
        monkeypatch,
        {"AAPL": FakeTicker(info={"regularMarketPrice": 100.0})},
    )
    out = yahoo.get_quotes(["aapl", "AAPL", " aapl "])
    assert out["count"] == 1


def test_get_quotes_caps_symbols(monkeypatch):
    _patch_tickers(
        monkeypatch,
        {f"S{i}": FakeTicker(info={"regularMarketPrice": float(i)}) for i in range(10)},
    )
    out = yahoo.get_quotes([f"s{i}" for i in range(10)], limit=3)
    assert out["count"] == 3
    assert out["truncated"] is True


def test_get_quotes_empty_input_raises():
    with pytest.raises(ToolError):
        yahoo.get_quotes([])


def test_get_quotes_blank_only_raises():
    with pytest.raises(ToolError):
        yahoo.get_quotes(["   ", ""])


def test_get_quotes_rate_limit(monkeypatch):
    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: FakeTicker(info=YFRateLimitError())
    )
    with pytest.raises(RateLimitError):
        yahoo.get_quotes(["AAPL"])


def test_get_quotes_asks_no_history(monkeypatch):
    fake = FakeTicker(info={"regularMarketPrice": 1.0})
    _patch_tickers(monkeypatch, {"AAPL": fake})
    assert "yearChange" not in yahoo.get_quotes(["AAPL"])["quotes"][0]
    assert not hasattr(fake, "history_kwargs")


def test_get_quotes_one_failure_is_a_per_symbol_miss(monkeypatch):
    _patch_tickers(
        monkeypatch,
        {
            "AAPL": FakeTicker(info={"regularMarketPrice": 1.0}),
            "BOOM": FakeTicker(info=RuntimeError("simulated")),
        },
    )
    out = yahoo.get_quotes(["AAPL", "BOOM"])
    assert out["count"] == 1
    assert out["not_found"] == ["BOOM"]


def test_a_fault_beside_a_quote_reaches_the_log(monkeypatch, caplog):
    """A fault in code read as an unknown symbol when another symbol
    answered, and nothing reached the log."""
    _patch_tickers(
        monkeypatch,
        {
            "MSFT": FakeTicker(info={"regularMarketPrice": 1.0}),
            "BAD": FakeTicker(info=KeyError("regularMarketPrice")),
        },
    )
    out = yahoo.get_quotes(["MSFT", "BAD"])
    assert out["not_found"] == ["BAD"]
    lines = [r for r in caplog.records if "Unexpected KeyError" in r.getMessage()]
    assert len(lines) == 1
    with pytest.raises(
        ToolError, match=r"Failed to load quotes: unexpected KeyError\."
    ):
        yahoo.get_quotes(["BAD"])


def test_get_quotes_reports_the_failure_when_every_symbol_fails(monkeypatch):
    monkeypatch.setattr(
        tickers, "get_ticker", lambda s: FakeTicker(info=RuntimeError("simulated"))
    )
    with pytest.raises(ToolError, match=r"Failed to load quotes: unexpected Runtime"):
        yahoo.get_quotes(["AAPL", "MSFT"])


def test_a_failure_beside_an_unknown_symbol_is_reported(monkeypatch):
    _patch_tickers(
        monkeypatch,
        {
            "BOOM": FakeTicker(info=RuntimeError("simulated")),
            "ZZZZ": FakeTicker(info={"trailingPegRatio": None}),
        },
    )
    with pytest.raises(ToolError, match="Failed to load quotes"):
        yahoo.get_quotes(["BOOM", "ZZZZ"])


@pytest.mark.parametrize(
    "exc,text",
    [
        (CurlConnectionError("down"), "could not be reached"),
        (json.JSONDecodeError("Expecting value", "<html>", 0), "instead of data"),
    ],
    ids=["network", "outage page"],
)
def test_an_outage_mid_batch_ends_the_call(monkeypatch, exc, text):
    _patch_tickers(
        monkeypatch,
        {
            "AAPL": FakeTicker(info={"regularMarketPrice": 1.0}),
            "MSFT": FakeTicker(info=exc),
        },
    )
    with pytest.raises(ToolError, match=text):
        yahoo.get_quotes(["AAPL", "MSFT"])


def test_a_batch_where_every_lookup_fails_reports_that_failure(monkeypatch):
    """A lookup that failed is no unknown symbol, so it is not "none found"."""

    def resolve(symbol):
        exc = YFException("nope")
        raise tickers.wrap_upstream(exc, f"Failed to resolve {symbol!r}") from exc

    monkeypatch.setattr(tickers, "get_ticker", resolve)
    with pytest.raises(ToolError, match="Failed to resolve 'ZZ0000000001'") as err:
        yahoo.get_quotes(["ZZ0000000001", "ZZ0000000002"])
    assert not isinstance(err.value, SymbolNotFoundError)
    assert "unexpected" not in str(err.value)


def test_an_outage_while_resolving_ends_the_batch_at_once(monkeypatch):
    calls = []

    def resolve(symbol):
        calls.append(symbol)
        exc = CurlConnectionError("down")
        raise tickers.wrap_upstream(exc, f"Failed to resolve {symbol!r}") from exc

    monkeypatch.setattr(tickers, "get_ticker", resolve)
    with pytest.raises(ToolError, match="could not be reached"):
        yahoo.get_quotes(["ZZ0000000001", "ZZ0000000002", "ZZ0000000003"])
    assert calls == ["ZZ0000000001"]


def test_unknown_symbols_alone_are_no_failure(monkeypatch):
    def resolve(symbol):
        raise SymbolNotFoundError(symbol)

    monkeypatch.setattr(tickers, "get_ticker", resolve)
    out = yahoo.get_quotes(["ZZ0000000001", "ZZ0000000002"])
    assert out["count"] == 0
    assert out["not_found"] == ["ZZ0000000001", "ZZ0000000002"]


def test_unknown_symbols_cost_one_look_at_yahoo_per_call(monkeypatch):
    """An outage reads like an unknown symbol, and one look tells them apart."""
    looks = []
    monkeypatch.setattr(tickers, "reachable", lambda ticker, msg: looks.append(msg))
    unknown = FakeTicker(info={"trailingPegRatio": None})
    _patch_tickers(monkeypatch, {"A": unknown, "B": unknown, "C": unknown})
    out = yahoo.get_quotes(["A", "B", "C"])
    assert out["not_found"] == ["A", "B", "C"]
    assert looks == ["Failed to load quote for 'A'"]


def test_a_failed_lookup_beside_a_quote_is_a_miss(monkeypatch):
    good = FakeTicker(info={"regularMarketPrice": 1.0})

    def resolve(symbol):
        if symbol == "AAPL":
            return good
        exc = YFException("nope")
        raise tickers.wrap_upstream(exc, f"Failed to resolve {symbol!r}") from exc

    monkeypatch.setattr(tickers, "get_ticker", resolve)
    out = yahoo.get_quotes(["AAPL", "ZZ0000000001"])
    assert out["count"] == 1
    assert out["not_found"] == ["ZZ0000000001"]


# --- get_history ----------------------------------------------------------


def test_get_history_uses_period_when_no_start(patch_ticker):
    df = pd.DataFrame(
        {"Close": [1.0, 2.0]},
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"], name="Date"),
    )
    ticker = patch_ticker(FakeTicker(history=df))
    out = yahoo.get_history("aapl", period="5d", interval="1d")
    assert out["count"] == 2
    assert "period" in ticker.history_kwargs
    assert "start" not in ticker.history_kwargs


def test_get_history_uses_start_end_when_given(patch_ticker):
    df = pd.DataFrame({"Close": [1.0]}, index=pd.DatetimeIndex(["2024-01-01"]))
    ticker = patch_ticker(FakeTicker(history=df))
    yahoo.get_history("aapl", start="2024-01-01", end="2024-01-31")
    assert ticker.history_kwargs["start"] == "2024-01-01"
    assert ticker.history_kwargs["end"] == "2024-01-31"
    assert "period" not in ticker.history_kwargs


def test_get_history_empty_raises(patch_ticker):
    patch_ticker(FakeTicker(history=pd.DataFrame()))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_history("nope")


def test_not_found_names_the_symbol_as_answers_echo_it(patch_ticker):
    patch_ticker(FakeTicker(history=pd.DataFrame()))
    with pytest.raises(SymbolNotFoundError) as info:
        yahoo.get_history(" aapl ")
    assert "'AAPL'" in str(info.value)
    assert "' aapl '" not in str(info.value)


def test_get_history_empty_range_names_the_range_first(patch_ticker):
    """A real date can lie after the last data point of a symbol that exists."""
    patch_ticker(FakeTicker(history=pd.DataFrame()))
    with pytest.raises(ToolError) as info:
        yahoo.get_history("aapl", start="2024-01-01")
    assert not isinstance(info.value, SymbolNotFoundError)
    assert "between 2024-01-01 and today" in str(info.value)


# --- get_history arguments ------------------------------------------------
#
# Yahoo answers a period or interval it does not know with no rows, which used
# to come back as "symbol not found" and sent the model looking for a ticker
# that was right all along.


@pytest.mark.parametrize(
    "kwargs,named",
    [
        ({"period": "banana"}, "period"),
        ({"period": "0d"}, "period"),
        ({"period": "101y"}, "period"),
        ({"period": "9999y"}, "period"),
        ({"period": "99999999999y"}, "period"),
        ({"period": "36501d"}, "period"),
        ({"interval": "3d"}, "interval"),
        ({"interval": "2h"}, "interval"),
        ({"start": "01.01.2024"}, "start"),
        ({"start": "2024-1-1"}, "start"),
        ({"start": "2024-02-30"}, "start"),
        ({"start": "2024-01-01", "end": "tomorrow"}, "end"),
    ],
)
def test_get_history_rejects_an_argument_before_asking_yahoo(
    patch_ticker, kwargs, named
):
    ticker = patch_ticker(FakeTicker(history=pd.DataFrame()))
    with pytest.raises(ToolError) as info:
        yahoo.get_history("aapl", **kwargs)
    assert not isinstance(info.value, SymbolNotFoundError)
    assert str(info.value).startswith(f"Invalid {named} ")
    assert not hasattr(ticker, "history_kwargs")  # Yahoo was never asked


@pytest.mark.parametrize(
    "start,end", [("2024-01-02", "2024-01-02"), ("2024-01-05", "2024-01-02")]
)
def test_get_history_wants_end_after_start(patch_ticker, start, end):
    """end is exclusive, so the same day is no day, and Yahoo answers no rows."""
    ticker = patch_ticker(FakeTicker(history=pd.DataFrame()))
    with pytest.raises(ToolError) as info:
        yahoo.get_history("aapl", start=start, end=end)
    assert not isinstance(info.value, SymbolNotFoundError)
    assert "end is exclusive" in str(info.value)
    assert not hasattr(ticker, "history_kwargs")


def test_a_rejected_interval_lists_every_valid_one(patch_ticker):
    patch_ticker(FakeTicker())
    with pytest.raises(ToolError) as info:
        yahoo.get_history("aapl", interval="3d")
    assert ", ".join(yahoo.INTERVALS) in str(info.value)


def test_a_rejected_period_lists_the_named_ones_and_the_shape(patch_ticker):
    patch_ticker(FakeTicker())
    with pytest.raises(ToolError) as info:
        yahoo.get_history("aapl", period="banana")
    assert ", ".join(yahoo.PERIODS) in str(info.value)
    assert "7mo" in str(info.value)
    assert "at most 100 years" in str(info.value)


@pytest.mark.parametrize(
    "period",
    ["7mo", "3y", "2wk", "100y", "1200mo", "5200wk", "36500d", "YTD", " 1MO "],
)
def test_get_history_passes_any_counted_period(patch_ticker, period):
    """Yahoo serves any count of d, wk, mo or y, not only the listed ones."""
    df = pd.DataFrame({"Close": [1.0]}, index=pd.DatetimeIndex(["2024-01-01"]))
    ticker = patch_ticker(FakeTicker(history=df))
    out = yahoo.get_history("aapl", period=period)
    assert ticker.history_kwargs["period"] == period.strip().lower()
    assert out["period"] == period.strip().lower()


def test_get_history_passes_4h_and_writes_the_interval_as_yahoo_does(patch_ticker):
    df = pd.DataFrame({"Close": [1.0]}, index=pd.DatetimeIndex(["2024-01-01"]))
    ticker = patch_ticker(FakeTicker(history=df))
    yahoo.get_history("aapl", interval="4H")
    assert ticker.history_kwargs["interval"] == "4h"


def test_no_intraday_bars_is_not_called_an_unknown_symbol(patch_ticker):
    """1m over a year is valid on its own and still empty: Yahoo keeps 8 days."""
    patch_ticker(FakeTicker(history=pd.DataFrame()))
    with pytest.raises(ToolError) as info:
        yahoo.get_history("aapl", period="1y", interval="1m")
    assert not isinstance(info.value, SymbolNotFoundError)
    message = str(info.value)
    assert message.startswith("No 1m bars for 'AAPL' in that range.")
    assert "last 8 days" in message
    assert "'search' tool" in message  # the symbol may still be the reason


def test_every_intraday_interval_knows_how_far_back_it_reaches():
    from benethos_yahoo_finance_mcp.yahoo import quotes

    daily_and_up = set(yahoo.INTERVALS) - set(quotes._INTRADAY_DAYS)
    assert daily_and_up == {"1d", "5d", "1wk", "1mo", "3mo"}


def test_get_history_checks_only_what_it_uses(patch_ticker):
    """``period`` is ignored next to ``start`` and ``end`` without it, so
    neither is checked there."""
    df = pd.DataFrame({"Close": [1.0]}, index=pd.DatetimeIndex(["2024-01-01"]))
    patch_ticker(FakeTicker(history=df))
    assert yahoo.get_history("aapl", period="banana", start="2024-01-01")["count"]
    assert yahoo.get_history("aapl", end="tomorrow")["count"]


def test_get_history_echoes_no_end_it_did_not_use(patch_ticker):
    df = pd.DataFrame({"Close": [1.0]}, index=pd.DatetimeIndex(["2024-01-01"]))
    patch_ticker(FakeTicker(history=df))
    assert yahoo.get_history("aapl", end="tomorrow")["end"] is None


# --- search limit clamping ------------------------------------------------


def test_search_clamps_limit(patch_search):
    yahoo.search("x", limit=999)
    assert patch_search.calls[-1][1]["max_results"] == 25

    yahoo.search("x", limit=0)
    assert patch_search.calls[-1][1]["max_results"] == 1


# --- get_history truncation -----------------------------------------------


def test_get_history_truncates_and_flags(patch_ticker):
    idx = pd.date_range("2024-01-01", periods=10, freq="D")
    df = pd.DataFrame({"Close": list(range(10))}, index=idx)
    patch_ticker(FakeTicker(history=df))
    out = yahoo.get_history("aapl", limit=3)
    assert out["count"] == 3
    assert out["truncated"] is True
    # The most recent rows are kept (tail).
    assert out["rows"][-1]["Close"] == 9
