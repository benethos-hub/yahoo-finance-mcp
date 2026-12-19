"""End-to-end tests for the MCP tool layer.

These complement ``tests/yahoo/`` (which tests the yahoo functions directly)
and ``test_server.py`` (which tests tool registration). Here every tool is
invoked through the MCPServer machinery with the yahoo functions mocked, so the
thin tool functions are actually exercised. This catches wiring bugs the other
suites miss — e.g. forwarding ``limit`` to the wrong keyword — and asserts each
tool's result is JSON-serializable.
"""

from __future__ import annotations

import asyncio
import json

import pandas as pd
import pytest
import yfinance

from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.errors import SymbolNotFoundError, ToolError
from fakes import FakeTicker

# Minimal valid arguments to invoke each tool (one per registered tool). Optional
# parameters are omitted; required ones use a representative value.
TOOL_ARGS: dict[str, dict[str, object]] = {
    "search": {"query": "apple"},
    "get_quote": {"symbol": "AAPL"},
    "get_quotes": {"symbols": ["AAPL", "MSFT"]},
    "get_history": {"symbol": "AAPL"},
    "get_company_info": {"symbol": "AAPL"},
    "get_financials": {"symbol": "AAPL"},
    "get_dividends": {"symbol": "AAPL"},
    "get_news": {"symbol": "AAPL"},
    "get_recommendations": {"symbol": "AAPL"},
    "get_options": {"symbol": "AAPL"},
    "get_earnings": {"symbol": "AAPL"},
    "get_estimates": {"symbol": "AAPL"},
    "get_upgrades_downgrades": {"symbol": "AAPL"},
    "get_holders": {"symbol": "AAPL"},
    "get_insider_activity": {"symbol": "AAPL"},
    "get_sec_filings": {"symbol": "AAPL"},
    "get_calendar": {"symbol": "AAPL"},
    "get_shares": {"symbol": "AAPL"},
    "get_fund_data": {"symbol": "AAPL"},
    "get_sector": {"key": "technology"},
    "get_industry": {"key": "semiconductors"},
    "get_market": {"key": "US"},
    "screen": {"filters": [{"field": "region", "op": "eq", "value": "us"}]},
}


def test_tool_args_table_matches_registered_tools(server):
    """The argument table must stay in sync with the registered tools.

    ``server_status`` has no yahoo function to forward to, test_status.py
    calls it through the SDK instead.
    """
    registered = {t.name for t in asyncio.run(server.list_tools())}
    assert set(TOOL_ARGS) == registered - {"server_status"}


@pytest.mark.parametrize("tool,args", list(TOOL_ARGS.items()))
def test_tool_invokes_client_and_result_serializes(call_tool, monkeypatch, tool, args):
    """Each tool calls its yahoo function exactly once and returns JSON-safe data."""
    calls: list[tuple] = []

    # ``search`` is the only tool that returns a list; all others return a dict.
    # The return value must match the tool's declared output schema.
    payload: object = (
        [{"ok": True, "tool": tool}] if tool == "search" else {"ok": True, "tool": tool}
    )

    def spy(*a, **k):
        calls.append((a, k))
        return payload

    # Wrappers look up ``yahoo.<name>`` at call time, so patching the attribute
    # of the right name suffices.
    monkeypatch.setattr(yahoo, tool, spy)

    result = call_tool(tool, args)

    assert len(calls) == 1, f"{tool} did not forward to its yahoo function once"
    assert not result.is_error, f"{tool} reported an error result"
    # The structured result is what a client consumes, so it must serialize.
    json.dumps(result.structured_content)
    # The SDK wraps a list, the structured copy has to match the schema it
    # published for the tool.
    structured = {"result": payload} if tool == "search" else payload
    assert result.structured_content == structured, tool
    # The text block is one block of compact JSON, also for the list `search`
    # returns, which the SDK would send as one block per item.
    (block,) = result.content
    assert block.type == "text", tool
    assert block.text == json.dumps(payload, separators=(",", ":")), tool


# Every tool with a ``limit`` parameter, forwarded under the same name. The
# client used to call it ``max_rows`` for half of them. get_market is absent on
# purpose: it takes no limit, its payload is a handful of headline indices.
LIMIT_AS_LIMIT = {
    "search": {"query": "apple"},
    "get_news": {"symbol": "AAPL"},
    "get_earnings": {"symbol": "AAPL"},
    "get_sec_filings": {"symbol": "AAPL"},
    "get_upgrades_downgrades": {"symbol": "AAPL"},
    "get_holders": {"symbol": "AAPL"},
    "get_insider_activity": {"symbol": "AAPL"},
    "get_shares": {"symbol": "AAPL"},
    "get_fund_data": {"symbol": "AAPL"},
    "get_sector": {"key": "technology"},
    "get_industry": {"key": "semiconductors"},
    "screen": {"filters": [{"field": "region", "op": "eq", "value": "us"}]},
}


@pytest.mark.parametrize("tool,base", list(LIMIT_AS_LIMIT.items()))
def test_limit_is_forwarded_as_limit(call_tool, monkeypatch, tool, base):
    captured: dict[str, object] = {}

    def spy(*a, **k):
        captured.update(k)
        return [{"ok": True}] if tool == "search" else {"ok": True}

    monkeypatch.setattr(yahoo, tool, spy)
    call_tool(tool, {**base, "limit": 7})
    assert captured.get("limit") == 7, f"{tool} should forward limit as limit"


def test_get_shares_forwards_start_end_and_limit(call_tool, monkeypatch):
    captured: dict[str, object] = {}

    def spy(*a, **k):
        captured.update(k)
        return {"ok": True}

    monkeypatch.setattr(yahoo, "get_shares", spy)
    call_tool(
        "get_shares",
        {"symbol": "AAPL", "start": "2024-01-01", "end": "2024-06-01", "limit": 7},
    )
    assert captured["start"] == "2024-01-01"
    assert captured["end"] == "2024-06-01"
    assert captured["limit"] == 7


def test_get_financials_forwards_statement_and_freq(call_tool, monkeypatch):
    captured: dict[str, object] = {}

    def spy(*a, **k):
        captured.update(k)
        return {"ok": True}

    monkeypatch.setattr(yahoo, "get_financials", spy)
    call_tool(
        "get_financials", {"symbol": "AAPL", "statement": "cashflow", "freq": "ttm"}
    )
    assert captured["statement"] == "cashflow"
    assert captured["freq"] == "ttm"


@pytest.mark.parametrize("tool", ["get_estimates", "get_earnings"])
def test_methodology_is_forwarded(call_tool, monkeypatch, tool):
    captured: dict[str, object] = {}

    def spy(*a, **k):
        captured.update(k)
        return {"ok": True}

    monkeypatch.setattr(yahoo, tool, spy)
    call_tool(tool, {"symbol": "AAPL", "methodology": "gaap"})
    assert captured["methodology"] == "gaap"
    call_tool(tool, {"symbol": "AAPL"})
    assert captured["methodology"] is None


def test_tool_error_message_reaches_the_caller(call_tool, monkeypatch):
    """A ToolError must arrive with its text, not just as a failed call.

    The SDK forwards the message only for errors deriving from its own
    ``ToolError``. Everything else counts as unexpected: it is logged with a
    traceback and the caller learns nothing beyond the name of the tool that
    failed. These messages exist to tell the model what to do next, so losing
    them turns a precise answer into a guess. It happened once already, in
    silence, because every other test stops at the client layer.
    """

    def boom(*a, **k):
        raise SymbolNotFoundError("NOPE")

    monkeypatch.setattr(yahoo, "get_quote", boom)

    with pytest.raises(Exception) as excinfo:  # noqa: B017 - the type is the SDK's
        call_tool("get_quote", {"symbol": "NOPE"})

    message = str(excinfo.value)
    assert "No data found for symbol 'NOPE'" in message, message
    assert "'search' tool" in message, message


def test_screen_forwards_filters_as_tuples(call_tool, monkeypatch):
    """The cache key needs hashable, ordered values, so lists become tuples."""
    captured: dict[str, object] = {}

    def spy(filters, **k):
        captured["filters"] = filters
        captured.update(k)
        return {"total": 0, "count": 0, "offset": 0, "matches": []}

    monkeypatch.setattr(yahoo, "screen", spy)
    call_tool(
        "screen",
        {
            "filters": [
                {"field": "region", "op": "is-in", "value": ["de", "at"]},
                {"field": "dividend_yield", "op": "gt", "value": 3},
            ],
            "sort_by": "dividend_yield",
            "sort_desc": False,
            "offset": 25,
        },
    )
    assert captured["filters"] == (
        ("region", "is-in", ("de", "at")),
        ("dividend_yield", "gt", 3),
    )
    assert captured["sort_by"] == "dividend_yield"
    assert captured["sort_desc"] is False
    assert captured["offset"] == 25


def test_a_bad_screen_filter_reaches_the_model_as_text(call_tool, monkeypatch):
    """The check's own message, before Yahoo is asked at all."""

    def never(*a, **k):  # pragma: no cover - must not be reached
        raise AssertionError("Yahoo was asked")

    monkeypatch.setattr(yfinance, "screen", never)
    with pytest.raises(Exception) as excinfo:  # noqa: B017 - the type is the SDK's
        call_tool("screen", {"filters": [{"field": "sector", "op": "gt", "value": 3}]})

    message = str(excinfo.value)
    assert "is a category, compare it with eq or is-in" in message, message


def test_an_overlong_query_is_refused_and_named_not_quoted(
    call_tool, monkeypatch, caplog
):
    def never(*a, **k):  # pragma: no cover - must not be reached
        raise AssertionError("Yahoo was asked")

    monkeypatch.setattr(yahoo, "search", never)
    with pytest.raises(Exception):  # noqa: B017 - the type is the SDK's
        call_tool("search", {"query": "x" * 201})
    assert "search refused arguments: query" in caplog.text
    assert "xxx" not in caplog.text


@pytest.mark.parametrize(
    ("tool", "argument"),
    [
        ("get_history", "start"),
        ("get_shares", "start"),
        ("get_shares", "end"),
        ("get_options", "expiration"),
        ("get_earnings", "methodology"),
        ("get_estimates", "methodology"),
    ],
)
def test_the_text_null_is_an_argument_and_not_a_missing_one(
    call_tool, monkeypatch, tool, argument
):
    """Since mcp 2.4.0 an optional text argument arrives as it was sent.

    2.3.0 read a text that is JSON as JSON, so ``"null"`` counted as left
    out. The changelog says the server refuses it now, and this holds it:
    a later SDK that reads it as nothing again turns this red.
    """
    captured: dict[str, object] = {}

    def spy(*a, **k):
        captured.update(k)
        return {"ok": True}

    monkeypatch.setattr(yahoo, tool, spy)
    call_tool(tool, {"symbol": "AAPL", argument: "null"})
    assert captured[argument] == "null"


def test_an_argument_the_tool_does_not_have_is_refused(call_tool, monkeypatch, caplog):
    """The SDK dropped it without a word, and get_history answered the
    default period as if it had been asked for it."""
    calls: list[dict[str, object]] = []

    def spy(*a, **k):
        calls.append(k)
        return {"ok": True}

    monkeypatch.setattr(yahoo, "get_history", spy)
    with pytest.raises(ToolError) as excinfo:
        call_tool("get_history", {"symbol": "AAPL", "limit": 5})

    message = str(excinfo.value)
    assert "'limit'" in message and "period" in message, message
    assert calls == []
    assert "get_history refused arguments: unknown argument" in caplog.text
    assert "limit" not in caplog.text
    call_tool("get_history", {"symbol": "AAPL", "period": "1y"})
    assert calls[0]["period"] == "1y"


def test_an_unknown_argument_is_named_with_40_characters_at_most(call_tool):
    """The key is the caller's text, and the message carries a piece of it."""
    with pytest.raises(ToolError) as excinfo:
        call_tool("get_history", {"symbol": "AAPL", "x" * 200: 1})
    message = str(excinfo.value)
    assert "x" * 40 in message and "x" * 41 not in message, message


def test_an_unknown_tool_stays_the_sdks_to_answer(call_tool):
    with pytest.raises(Exception) as excinfo:  # noqa: B017 - the type is the SDK's
        call_tool("no_such_tool", {"a": 1})
    message = str(excinfo.value)
    assert "Unknown tool" in message and "has no argument" not in message, message


def test_of_several_refused_list_entries_the_first_is_named(call_tool, monkeypatch):
    """Since mcp 2.4.0 the check of a list stops at its first refused entry."""

    def never(*a, **k):  # pragma: no cover - must not be reached
        raise AssertionError("Yahoo was asked")

    monkeypatch.setattr(yahoo, "get_quotes", never)
    too_long = "A" * (yahoo.SYMBOL_MAX + 1)
    with pytest.raises(Exception) as excinfo:  # noqa: B017 - the type is the SDK's
        call_tool("get_quotes", {"symbols": [too_long, too_long, "AAPL"]})

    message = str(excinfo.value)
    assert "symbols.0" in message, message
    assert "symbols.1" not in message, message
    assert too_long not in message, message


@pytest.mark.parametrize("value", [True, [1, True]])
def test_a_boolean_screen_value_is_refused_not_read_as_one(
    call_tool, monkeypatch, value
):
    """JSON's true would otherwise pass as 1.0 and screen for something else."""

    def never(*a, **k):  # pragma: no cover - must not be reached
        raise AssertionError("Yahoo was asked")

    monkeypatch.setattr(yahoo, "screen", never)
    with pytest.raises(Exception):  # noqa: B017 - the type is the SDK's
        call_tool(
            "screen", {"filters": [{"field": "beta", "op": "gt", "value": value}]}
        )


class _Answer:
    """One answer of Yahoo's market endpoints, read through the real yfinance."""

    status_code = 200
    headers: dict[str, str] = {}

    def __init__(self, url, payload):
        self.url = url
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self):
        # A fresh copy every time: yfinance changes what it reads in place.
        return json.loads(self.text)


@pytest.fixture
def market_endpoints(monkeypatch):
    """The URLs requested, one per request. The price rises with each summary."""
    from yfinance import data as yf_data

    requested: list[str] = []

    def answer(self, url, *args, **kwargs):
        requested.append(url)
        if url.endswith("/marketSummary"):
            price = 100.0 + sum(u.endswith("/marketSummary") for u in requested)
            result = [{"exchange": "SNP", "symbol": "^GSPC", "shortName": "S&P 500"}]
            result[0]["regularMarketPrice"] = price
            return _Answer(url, {"marketSummaryResponse": {"result": result}})
        market_time = {
            "id": "us",
            "name": "U.S. markets",
            "status": "open",
            "open": "2026-12-17T09:30:00-05:00",
            "close": "2026-12-17T16:00:00-05:00",
            "timezone": [{"gmtoffset": "-5000", "short": "EST"}],
            "time": "2026-12-17T10:00:00-05:00",
        }
        return _Answer(
            url, {"finance": {"marketTimes": [{"marketTime": [market_time]}]}}
        )

    monkeypatch.setattr(yf_data.YfData, "_make_request", answer)
    monkeypatch.setattr(
        yf_data.YfData, "_get_cookie_and_crumb", lambda self, *a, **k: (None, "basic")
    )
    yf_data.YfData.cache_get.cache_clear()
    yield requested
    yf_data.YfData.cache_get.cache_clear()


# These two run the real yfinance: a deprecation it warns about is an error.
@pytest.mark.filterwarnings("error::DeprecationWarning")
def test_every_tool_call_asks_yahoo_anew(call_tool, market_endpoints):
    """yfinance remembers its answers for the process, without expiry.

    A second get_market returned the prices of the first without a request,
    measured live 2026-12-17 with yfinance 1.8.0.
    """
    first = call_tool("get_market", {"key": "US"}).structured_content
    assert len(market_endpoints) == 2
    second = call_tool("get_market", {"key": "US"}).structured_content
    assert len(market_endpoints) == 4
    assert first["indices"][0]["regularMarketPrice"] == 101.0
    assert second["indices"][0]["regularMarketPrice"] == 102.0


@pytest.mark.filterwarnings("error::DeprecationWarning")
def test_within_one_call_yfinance_keeps_what_it_fetched(call_tool, market_endpoints):
    """get_market reads the status, then the summary, which fetches both again
    for any key but US. Within the call yfinance answers that from memory."""
    result = call_tool("get_market", {"key": "EUROPE"}).structured_content
    assert result["count"] == 1
    assert len(market_endpoints) == 2


@pytest.mark.parametrize("tool", ["get_sector", "get_industry", "get_market"])
def test_an_overlong_browse_key_is_refused_by_the_schema(call_tool, monkeypatch, tool):
    asked: list[object] = []

    def answer(*a, **k):
        asked.append(a)
        return {"ok": True}

    monkeypatch.setattr(yahoo, tool, answer)
    with pytest.raises(Exception):  # noqa: B017 - the type is the SDK's
        call_tool(tool, {"key": "a" * (yahoo.KEY_MAX + 1)})
    assert asked == []


def test_a_browse_key_of_the_usual_length_passes_the_schema(call_tool, monkeypatch):
    monkeypatch.setattr(yahoo, "get_sector", lambda *a, **k: {"ok": True})
    assert not call_tool("get_sector", {"key": "technology"}).is_error


def test_get_calendar_brings_the_announced_list_through_the_sdk(
    call_tool, patch_ticker
):
    """The list rides in the structured result and in the text block alike."""
    actions = pd.DataFrame(
        [(pd.Timestamp("2026-12-30"), "SPLIT", None, "5:1", "XXX announces a split")],
        columns=["Date", "Type", "Amount", "Ratio", "Description"],
    ).set_index("Date")
    patch_ticker(
        FakeTicker(calendar={"Earnings Average": 1.0}, corporate_actions=actions)
    )
    result = call_tool("get_calendar", {"symbol": "XXX"})
    announced = [{"date": "2026-12-30", "type": "SPLIT", "ratio": "5:1"}]
    assert not result.is_error
    assert result.structured_content["announced"] == announced
    (block,) = result.content
    assert json.loads(block.text)["announced"] == announced
