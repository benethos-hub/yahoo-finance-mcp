"""Unit tests for the company profile, statements, dividends, news, calendar and shares.

yfinance is mocked completely, nothing here reaches the network.
"""

from __future__ import annotations

import pandas as pd
import pytest
from yfinance.exceptions import YFDataException, YFRateLimitError

from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.errors import (
    RateLimitError,
    SymbolNotFoundError,
    ToolError,
)
from benethos_yahoo_finance_mcp.yahoo import tickers
from fakes import FakeTicker

# --- get_financials -------------------------------------------------------


def test_get_financials_invalid_statement(patch_ticker):
    patch_ticker(FakeTicker())
    with pytest.raises(ToolError):
        yahoo.get_financials("aapl", statement="bogus")


def test_get_financials_invalid_freq(patch_ticker):
    patch_ticker(FakeTicker())
    with pytest.raises(ToolError):
        yahoo.get_financials("aapl", freq="weekly")


def test_get_financials_returns_rows(patch_ticker):
    df = pd.DataFrame(
        {pd.Timestamp("2023-12-31"): [100.0]},
        index=["Total Revenue"],
    )
    patch_ticker(FakeTicker(income_stmt=df))
    # Attribute name for income/annual is "income_stmt".
    out = yahoo.get_financials("aapl", statement="income", freq="annual")
    assert out["statement"] == "income"
    assert out["rows"][0]["item"] == "Total Revenue"


def test_get_financials_keeps_every_line_item_from_the_top(patch_ticker):
    """A long statement loses nothing, and the headline items come first.

    Apple's annual balance sheet has 69 rows. The old cap of 60 kept the tail
    and silently dropped Net Debt, Total Debt and seven more from the top.
    """
    items = ["Net Debt", "Total Debt"] + [f"Item {i}" for i in range(67)]
    df = pd.DataFrame({pd.Timestamp("2025-09-27"): range(len(items))}, index=items)
    patch_ticker(FakeTicker(balance_sheet=df))
    out = yahoo.get_financials("aapl", statement="balance")
    assert len(out["rows"]) == 69
    assert [r["item"] for r in out["rows"][:2]] == ["Net Debt", "Total Debt"]


def test_get_financials_ttm_uses_ttm_attr(patch_ticker):
    df = pd.DataFrame(
        {pd.Timestamp("2026-03-31"): [129174.0]},
        index=["Free Cash Flow"],
    )
    patch_ticker(FakeTicker(ttm_cashflow=df))
    out = yahoo.get_financials("aapl", statement="cashflow", freq="ttm")
    assert out["freq"] == "ttm"
    assert out["rows"][0]["item"] == "Free Cash Flow"


def test_get_financials_ttm_not_available_for_balance(patch_ticker):
    patch_ticker(FakeTicker())
    with pytest.raises(ToolError):
        yahoo.get_financials("aapl", statement="balance", freq="ttm")


# --- get_dividends --------------------------------------------------------


def test_get_dividends_unknown_symbol_raises(patch_ticker):
    """yfinance answers an unknown symbol with None for both series."""
    patch_ticker(FakeTicker(dividends=None, splits=None))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_dividends("nope")


def test_get_dividends_non_payer_is_not_an_error(patch_ticker):
    """A real instrument without dividends or splits gets empty lists."""
    empty = pd.Series([], dtype=float)
    patch_ticker(FakeTicker(dividends=empty, splits=empty))
    out = yahoo.get_dividends("brk-b")
    assert out["dividends"] == []
    assert out["splits"] == []


def test_get_dividends_returns_records(patch_ticker):
    div = pd.Series([0.5, 0.6], index=pd.DatetimeIndex(["2023-01-01", "2023-06-01"]))
    patch_ticker(FakeTicker(dividends=div, splits=None))
    out = yahoo.get_dividends("aapl")
    assert len(out["dividends"]) == 2
    assert out["dividends"][0]["dividend"] == 0.5


# --- get_news -------------------------------------------------------------


def test_get_news_parses_nested_content(patch_ticker):
    news = [
        {
            "content": {
                "title": "Headline",
                "summary": "Body",
                "provider": {"displayName": "Yahoo"},
                "pubDate": "2024-01-01T00:00:00Z",
                "canonicalUrl": {"url": "https://example.com"},
            }
        }
    ]
    patch_ticker(FakeTicker(news=news))
    out = yahoo.get_news("aapl", limit=5)
    assert out["count"] == 1
    assert out["source"] == "ticker"
    article = out["articles"][0]
    assert article["title"] == "Headline"
    assert article["publisher"] == "Yahoo"
    assert article["url"] == "https://example.com"


def _searched(title, *related, stamp=1792681243):
    return {
        "uuid": title,
        "title": title,
        "publisher": "Investing.com",
        "link": f"https://finance.yahoo.com/{title}",
        "providerPublishTime": stamp,
        "type": "STORY",
        "relatedTickers": list(related),
    }


def test_get_news_does_not_search_when_the_ticker_has_articles(
    patch_ticker, patch_search
):
    patch_ticker(FakeTicker(news=[{"content": {"title": "Headline"}}]))
    yahoo.get_news("aapl")
    assert patch_search.calls == []


def test_get_news_falls_back_to_the_articles_the_search_tags_with_the_symbol(
    patch_ticker, patch_search
):
    """The search matches text, so only Yahoo's own tagging decides."""
    patch_ticker(FakeTicker(news=[]))
    patch_search.news = [
        _searched("about-apple", "AAPL", "2317.TW"),
        _searched("about-oracle", "ORCL"),
        _searched("untagged"),
    ]
    out = yahoo.get_news("aapl")
    assert out["source"] == "search"
    assert out["count"] == 1
    assert out["articles"] == [
        {
            "title": "about-apple",
            "summary": None,
            "publisher": "Investing.com",
            "published": "2026-10-22T15:00:43Z",
            "url": "https://finance.yahoo.com/about-apple",
        }
    ]
    [(query, kwargs)] = patch_search.calls
    assert query == "AAPL"
    assert kwargs == {"max_results": 0, "news_count": 30, "lists_count": 0}


def test_get_news_searches_the_symbol_an_isin_resolves_to(patch_ticker, patch_search):
    patch_ticker(FakeTicker(news=[], ticker="AAPL"))
    patch_search.news = [_searched("about-apple", "AAPL")]
    out = yahoo.get_news("us0378331005")
    assert out["symbol"] == "US0378331005"
    assert out["count"] == 1
    assert patch_search.calls[0][0] == "AAPL"


def test_get_news_fallback_keeps_to_the_limit(patch_ticker, patch_search):
    patch_ticker(FakeTicker(news=[]))
    patch_search.news = [_searched(f"a{i}", "AAPL") for i in range(15)]
    out = yahoo.get_news("aapl", limit=4)
    assert [a["title"] for a in out["articles"]] == ["a0", "a1", "a2", "a3"]


def test_get_news_without_articles_anywhere_counts_none(patch_ticker):
    patch_ticker(FakeTicker(news=[]))
    out = yahoo.get_news("sap.de")
    assert out == {"symbol": "SAP.DE", "count": 0, "source": "search", "articles": []}


def test_get_news_articles_have_one_shape_whatever_the_source(
    patch_ticker, patch_search
):
    patch_ticker(FakeTicker(news=[{"content": {"title": "Headline"}}]))
    from_ticker = yahoo.get_news("aapl")["articles"][0]
    patch_ticker(FakeTicker(news=[]))
    patch_search.news = [_searched("about-apple", "AAPL", stamp=None)]
    from_search = yahoo.get_news("aapl")["articles"][0]
    assert from_search["published"] is None
    assert list(from_search) == list(from_ticker)


def test_get_news_fallback_rate_limit_becomes_rate_limit_error(
    patch_ticker, monkeypatch
):
    def throttled(*a, **k):
        raise YFRateLimitError()

    patch_ticker(FakeTicker(news=[]))
    monkeypatch.setattr(tickers.yf, "Search", throttled)
    with pytest.raises(RateLimitError):
        yahoo.get_news("aapl")


def test_get_news_falls_back_when_the_ticker_route_raises(patch_ticker, patch_search):
    """yfinance reads the HTML page of a dropped route as an outage and raises."""
    down = YFDataException("*** YAHOO! FINANCE IS CURRENTLY DOWN! ***")
    patch_ticker(FakeTicker(news_error=down))
    patch_search.news = [_searched("about-apple", "AAPL")]
    out = yahoo.get_news("aapl")
    assert out["source"] == "search"
    assert out["count"] == 1


def test_get_news_falls_back_when_the_ticker_route_breaks_off(
    patch_ticker, patch_search
):
    """Yahoo's 404 page sometimes arrives cut short, curl_cffi's IncompleteRead."""
    patch_ticker(FakeTicker(news_error=ConnectionResetError("665 bytes missing")))
    patch_search.news = [_searched("about-apple", "AAPL")]
    out = yahoo.get_news("aapl")
    assert out["source"] == "search"
    assert out["count"] == 1


def test_get_news_without_a_network_fails_in_the_search(patch_ticker, monkeypatch):
    def unreachable(*a, **k):
        raise ConnectionError("no route to host")

    patch_ticker(FakeTicker(news_error=ConnectionError("no route to host")))
    monkeypatch.setattr(tickers.yf, "Search", unreachable)
    with pytest.raises(ToolError, match="could not be reached"):
        yahoo.get_news("aapl")


def test_get_news_ticker_route_rate_limit_still_raises(patch_ticker, patch_search):
    patch_ticker(FakeTicker(news_error=YFRateLimitError()))
    with pytest.raises(RateLimitError):
        yahoo.get_news("aapl")
    assert patch_search.calls == []


def test_get_news_asks_yahoo_for_the_requested_count(patch_ticker):
    """The count goes upstream. Reading ``.news`` always asked for yfinance's
    default of ten, so the tool's old ceiling of 30 was never reachable."""
    ticker = patch_ticker(FakeTicker(news=[]))
    yahoo.get_news("aapl", limit=3)
    assert ticker.news_kwargs == {"count": 3}


def test_get_news_limit_is_capped(patch_ticker):
    ticker = patch_ticker(FakeTicker(news=[]))
    yahoo.get_news("aapl", limit=50)
    assert ticker.news_kwargs == {"count": yahoo.NEWS_MAX}


def test_get_news_asks_for_ten_by_default(patch_ticker):
    ticker = patch_ticker(FakeTicker(news=[]))
    yahoo.get_news("aapl")
    assert ticker.news_kwargs == {"count": 10}


# --- get_calendar ---------------------------------------------------------


def test_get_calendar_returns_events(patch_ticker):
    import datetime

    cal = {
        "Earnings Date": [datetime.date(2026, 7, 30)],
        "Is Earnings Date Estimate": True,
        "Earnings Average": 1.89,
        "Ex-Dividend Date": datetime.date(2026, 5, 11),
    }
    patch_ticker(FakeTicker(calendar=cal))
    out = yahoo.get_calendar("aapl")
    assert out["symbol"] == "AAPL"
    assert out["calendar"]["Earnings Date"] == ["2026-07-30"]
    assert out["calendar"]["Earnings Average"] == 1.89
    # Since yfinance 1.9.0, whether Yahoo has the date confirmed yet.
    assert out["calendar"]["Is Earnings Date Estimate"] is True


def test_get_calendar_empty_raises(patch_ticker):
    patch_ticker(FakeTicker(calendar={}))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_calendar("nope")


def _actions(*rows):
    """Yahoo's announced actions as yfinance 1.9.0 shapes them."""
    frame = pd.DataFrame(
        list(rows), columns=["Date", "Type", "Amount", "Ratio", "Description"]
    )
    return frame.set_index("Date")


def test_get_calendar_lists_nothing_announced_as_an_empty_list(patch_ticker):
    """The normal state of a stock: 87 of 119 symbols had no entry."""
    patch_ticker(FakeTicker(calendar={"Earnings Average": 1.89}))
    assert yahoo.get_calendar("AAPL")["announced"] == []


def test_get_calendar_names_an_announced_dividend_without_its_amount(patch_ticker):
    """Yahoo labels the declared amount with the listing's quote currency:
    "EUR 1.11" for a US company that declared 1.11 dollars. So neither the
    amount nor the sentence leaves the server."""
    actions = _actions(
        (
            pd.Timestamp("2026-12-28"),
            "DIVIDEND",
            1.11,
            None,
            "XXX.DE announced a cash dividend of EUR 1.11 with an ex-date",
        )
    )
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    out = yahoo.get_calendar("XXX.DE")
    assert out["announced"] == [{"date": "2026-12-28", "type": "DIVIDEND"}]
    assert "1.11" not in str(out)


def test_get_calendar_names_a_split_with_its_ratio_and_a_stock_dividend_with_its_size(
    patch_ticker,
):
    actions = _actions(
        (
            pd.Timestamp("2027-01-06"),
            "STOCK_DIVIDEND",
            None,
            None,
            "XXX announced a 12.5% stock dividend with an ex-date of Jan. 6, 2027",
        ),
        (
            pd.Timestamp("2026-12-30"),
            "SPLIT",
            None,
            "0.7080000042915344:1",
            "XXX announces a split",
        ),
        (
            pd.Timestamp("2026-12-30"),
            "SPLIT",
            None,
            "5:1",
            "XXX announces 5 for 1 split",
        ),
    )
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    assert yahoo.get_calendar("XXX")["announced"] == [
        {"date": "2026-12-30", "type": "SPLIT", "ratio": "0.708:1"},
        {"date": "2026-12-30", "type": "SPLIT", "ratio": "5:1"},
        {"date": "2027-01-06", "type": "STOCK_DIVIDEND", "percent": "12.5%"},
    ]


def test_get_calendar_answers_with_an_announced_action_alone(patch_ticker):
    """Measured for Korean shares before a split: no calendar, one entry."""
    actions = _actions(
        (pd.Timestamp("2026-12-30"), "SPLIT", None, "1:5", "XXX announces")
    )
    patch_ticker(FakeTicker(calendar={}, corporate_actions=actions))
    out = yahoo.get_calendar("XXX")
    assert out["calendar"] == {}
    assert out["announced"] == [{"date": "2026-12-30", "type": "SPLIT", "ratio": "1:5"}]


def test_get_calendar_keeps_the_nearest_announced_actions(patch_ticker):
    rows = [
        (
            pd.Timestamp("2027-01-01") + pd.Timedelta(days=n),
            "DIVIDEND",
            1.0,
            None,
            "text",
        )
        for n in range(30, 0, -1)
    ]
    patch_ticker(
        FakeTicker(
            calendar={"Earnings Average": 1.0}, corporate_actions=_actions(*rows)
        )
    )
    announced = yahoo.get_calendar("XXX")["announced"]
    assert [entry["date"] for entry in announced][:2] == ["2027-01-02", "2027-01-03"]
    assert len(announced) == 10


# --- get_shares -----------------------------------------------------------


def test_get_shares_returns_recent_points(patch_ticker):
    idx = pd.DatetimeIndex(["2024-01-01", "2024-06-01", "2024-12-01"])
    series = pd.Series([100, 110, 120], index=idx)
    ticker = patch_ticker(FakeTicker(shares_full=series))
    out = yahoo.get_shares("aapl", start="2024-01-01", limit=2)
    # Most recent points are kept (tail).
    assert out["count"] == 2
    assert out["shares"][-1]["shares"] == 120
    assert ticker.shares_full_kwargs == {"start": "2024-01-01", "end": None}


@pytest.mark.parametrize(
    "kwargs,starts",
    [
        ({"start": "01.01.2024"}, "Invalid start '01.01.2024'"),
        ({"end": "2024-13-01"}, "Invalid end '2024-13-01'"),
        ({"start": "2024-06-01", "end": "2024-01-01"}, "end '2024-01-01' must be"),
    ],
)
def test_get_shares_checks_its_dates_before_asking_yahoo(patch_ticker, kwargs, starts):
    """A wrong format brought strptime's text to the model, a range the wrong
    way round came back as "not found"."""
    ticker = patch_ticker(FakeTicker(shares_full=None))
    with pytest.raises(ToolError) as info:
        yahoo.get_shares("aapl", **kwargs)
    assert not isinstance(info.value, SymbolNotFoundError)
    assert str(info.value).startswith(starts)
    assert not hasattr(ticker, "shares_full_kwargs")


class _NoSeries(FakeTicker):
    """yfinance reads "timeseries" outside its own try, and an error body
    without one raises a KeyError."""

    def get_shares_full(self, **kwargs):
        raise KeyError("timeseries")


def test_get_shares_without_a_series_in_the_answer(patch_ticker):
    patch_ticker(_NoSeries())
    with pytest.raises(ToolError, match="held no share series") as caught:
        yahoo.get_shares("AAPL")
    assert not isinstance(caught.value, SymbolNotFoundError)


def test_get_shares_empty_raises(patch_ticker):
    patch_ticker(FakeTicker(shares_full=pd.Series(dtype="float64")))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_shares("nope")


def test_get_shares_empty_range_names_the_range_first(patch_ticker):
    patch_ticker(FakeTicker(shares_full=pd.Series(dtype="float64")))
    with pytest.raises(ToolError) as info:
        yahoo.get_shares("aapl", start="2024-01-01", end="2024-02-01")
    assert not isinstance(info.value, SymbolNotFoundError)
    assert "between 2024-01-01 and 2024-02-01" in str(info.value)


def test_get_shares_none_raises(patch_ticker):
    patch_ticker(FakeTicker(shares_full=None))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_shares("nope")


def test_get_shares_upstream_error(monkeypatch):
    class Boom(FakeTicker):
        def get_shares_full(self, **kwargs):
            raise RuntimeError("network down")

    monkeypatch.setattr(tickers, "get_ticker", lambda s: Boom())
    with pytest.raises(ToolError):
        yahoo.get_shares("AAPL")


def test_get_shares_rate_limit(monkeypatch):
    class Throttled(FakeTicker):
        def get_shares_full(self, **kwargs):
            raise YFRateLimitError()

    monkeypatch.setattr(tickers, "get_ticker", lambda s: Throttled())
    with pytest.raises(RateLimitError):
        yahoo.get_shares("AAPL")


# --- get_company_info -----------------------------------------------------


def test_get_company_info_returns_curated_fields(patch_ticker):
    patch_ticker(
        FakeTicker(
            info={
                "quoteType": "EQUITY",
                "shortName": "Apple Inc.",
                "sector": "Technology",
                "marketCap": 3_000_000,
                "irrelevant": "dropped",
            }
        )
    )
    info = yahoo.get_company_info("aapl")
    assert info["symbol"] == "AAPL"
    assert info["shortName"] == "Apple Inc."
    assert info["sector"] == "Technology"
    # Only curated fields are surfaced.
    assert "irrelevant" not in info


def test_get_company_info_names_the_currency_of_the_statements(patch_ticker):
    # An invented foreign listing: priced in dollars, reporting in another.
    patch_ticker(
        FakeTicker(
            info={"quoteType": "EQUITY", "currency": "USD", "financialCurrency": "TWD"}
        )
    )
    info = yahoo.get_company_info("xmpl")
    assert info["currency"] == "USD"
    assert info["financialCurrency"] == "TWD"


def test_get_company_info_empty_raises(patch_ticker):
    patch_ticker(FakeTicker(info={}))
    with pytest.raises(SymbolNotFoundError):
        yahoo.get_company_info("nope")


def test_get_company_info_echoes_the_input_symbol(patch_ticker):
    """An ISIN in must not come back out as a ticker.

    yfinance resolves an ISIN to its ticker, which `info` then reports. That
    used to overwrite the echoed input, so this one tool answered `AAPL` to a
    question asked about `US0378331005` while every other tool echoed the ISIN.
    """
    patch_ticker(
        FakeTicker(
            info={"quoteType": "EQUITY", "shortName": "Apple Inc.", "symbol": "AAPL"}
        )
    )
    info = yahoo.get_company_info("US0378331005")
    assert info["symbol"] == "US0378331005"
    assert info["resolved_symbol"] == "AAPL"


def test_get_company_info_omits_resolved_symbol_when_identical(patch_ticker):
    """A plain ticker resolves to itself, so the extra field is just noise."""
    patch_ticker(
        FakeTicker(
            info={"quoteType": "EQUITY", "shortName": "Apple Inc.", "symbol": "AAPL"}
        )
    )
    info = yahoo.get_company_info("aapl")
    assert info["symbol"] == "AAPL"
    assert "resolved_symbol" not in info


def test_get_shares_holds_its_ceiling(patch_ticker):
    idx = pd.date_range("2020-01-01", periods=300)
    patch_ticker(FakeTicker(shares_full=pd.Series(range(300), index=idx)))
    out = yahoo.get_shares("aapl", limit=10_000)
    assert out["count"] == yahoo.SHARES_MAX


class _ActionsFail(FakeTicker):
    """A ticker whose announced actions raise ``error`` when read."""

    def __init__(self, error, **attrs):
        super().__init__(**attrs)
        self._attrs["error"] = error

    @property
    def corporate_actions(self):
        raise self._attrs["error"]


def test_get_calendar_keeps_its_calendar_when_the_list_cannot_be_read(patch_ticker):
    """yfinance raises for a 200 without the module, and the whole call failed
    as "Failed to load calendar" with the calendar it had read."""
    error = YFDataException("Failed to parse json response from Yahoo Finance")
    patch_ticker(_ActionsFail(error, calendar={"Earnings Average": 1.0}))
    out = yahoo.get_calendar("XXX")
    assert out["calendar"] == {"Earnings Average": 1.0}
    assert out["announced"] == []


def test_get_calendar_still_ends_on_a_rate_limit_at_the_list(patch_ticker):
    patch_ticker(_ActionsFail(YFRateLimitError(), calendar={"Earnings Average": 1.0}))
    with pytest.raises(RateLimitError):
        yahoo.get_calendar("XXX")


@pytest.mark.parametrize("ratio", ["inf:1", "nan:1", "1e400:1"])
def test_get_calendar_passes_on_a_ratio_that_is_no_finite_number(patch_ticker, ratio):
    """int() raised outside the try, and the calendar was lost with it."""
    actions = _actions((pd.Timestamp("2026-12-30"), "SPLIT", None, ratio, "x"))
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    out = yahoo.get_calendar("XXX")
    assert out["calendar"] == {"Earnings Average": 1.0}
    assert out["announced"] == [{"date": "2026-12-30", "type": "SPLIT", "ratio": ratio}]


@pytest.mark.parametrize(
    ("sentence", "percent"),
    [
        ("XXX announced a 1,000% stock dividend with an ex-date", "1000%"),
        ("XXX announced a 12,5% stock dividend with an ex-date", None),
        ("XXX announced a 12.5% stock dividend with an ex-date", "12.5%"),
        ("XXX announced a 10% stock dividend with an ex-date", "10%"),
    ],
)
def test_the_percent_of_a_stock_dividend_is_read_whole_or_not_at_all(
    patch_ticker, sentence, percent
):
    """The unanchored pattern read "1,000%" as "000%" and "12,5%" as "5%"."""
    actions = _actions(
        (pd.Timestamp("2027-01-06"), "STOCK_DIVIDEND", None, None, sentence)
    )
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    (entry,) = yahoo.get_calendar("XXX")["announced"]
    assert entry.get("percent") == percent


@pytest.mark.parametrize("ratio", ["0.00001:1", "1e-5:1"])
def test_a_ratio_too_small_for_four_places_is_passed_on(patch_ticker, ratio):
    actions = _actions((pd.Timestamp("2026-12-30"), "SPLIT", None, ratio, "x"))
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    (entry,) = yahoo.get_calendar("XXX")["announced"]
    assert entry["ratio"] == ratio


def test_a_ratio_that_is_no_number_is_passed_on(patch_ticker):
    actions = _actions((pd.Timestamp("2026-12-30"), "SPLIT", None, "1-for-5", "x"))
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    (entry,) = yahoo.get_calendar("XXX")["announced"]
    assert entry["ratio"] == "1-for-5"


def test_an_empty_ratio_gives_no_ratio(patch_ticker):
    actions = _actions((pd.Timestamp("2026-12-30"), "SPLIT", None, "", "x"))
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    (entry,) = yahoo.get_calendar("XXX")["announced"]
    assert "ratio" not in entry
