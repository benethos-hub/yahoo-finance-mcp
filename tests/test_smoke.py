"""What the smoke run's exit code says. The run itself needs Yahoo."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import curl_cffi.requests.exceptions as curl_errors
import pytest
import requests.exceptions
from yfinance._http import HTTPError
from yfinance.exceptions import YFDataException

import smoke
from benethos_yahoo_finance_mcp import yahoo
from benethos_yahoo_finance_mcp.errors import (
    RateLimitError,
    SymbolNotFoundError,
    ToolError,
)
from benethos_yahoo_finance_mcp.server import mcp
from benethos_yahoo_finance_mcp.yahoo import tickers


@pytest.mark.parametrize("value", [None, [], {}])
def test_an_empty_section_is_named(value):
    assert smoke.empty_fields(value) == [""]


def test_an_empty_field_is_named():
    section = {"symbol": "AAPL", "rows": [], "extra": {}, "price": 1.0}
    assert smoke.empty_fields(section) == ["rows", "extra"]


def test_nothing_announced_is_no_missing_field():
    """get_calendar's `announced` is empty on most days, its calendar is not."""
    assert smoke.empty_fields({"calendar": {"x": 1}, "announced": []}) == []
    assert smoke.empty_fields({"calendar": {}, "announced": []}) == ["calendar"]


def test_a_null_figure_is_not_a_missing_section():
    """Yahoo leaves single figures out, as a market's status outside the US."""
    assert smoke.empty_fields({"key": "EUROPE", "status": None, "indices": [1]}) == []


def test_a_pause_follows_every_section(monkeypatch):
    slept: list[float] = []
    monkeypatch.setattr(smoke.time, "sleep", slept.append)
    monkeypatch.setattr(smoke, "_pause", 1.0)
    smoke.show("one", {"rows": [1]})
    smoke.show("two", {"rows": [1]})
    assert slept == [1.0, 1.0]


def test_no_pause_by_default(monkeypatch):
    def never(seconds):  # pragma: no cover - must not be reached
        raise AssertionError("slept")

    monkeypatch.setattr(smoke.time, "sleep", never)
    smoke.show("one", {"rows": [1]})


def test_the_pause_comes_from_the_command_line():
    assert smoke.pause_from(["--pause", "1"]) == 1.0
    assert smoke.pause_from([]) == 0.0


def _fine():
    pass


def _limited():
    raise RateLimitError()


def test_a_run_with_data_exits_with_0(monkeypatch):
    monkeypatch.setattr(smoke, "_empty", [])
    assert smoke.verdict(_fine) == 0


def test_a_run_with_an_empty_section_exits_with_1(monkeypatch):
    monkeypatch.setattr(smoke, "_empty", ["get_quote: everything"])
    assert smoke.verdict(_fine) == 1


def test_a_rate_limit_has_a_code_of_its_own(monkeypatch):
    """It says nothing about the versions under test, so it must not read as a break."""
    monkeypatch.setattr(smoke, "_empty", [])
    assert smoke.verdict(_limited) == smoke.NO_VERDICT
    assert smoke.NO_VERDICT not in (0, 1, 2)  # 2 is argparse's own


def test_a_rate_limit_outweighs_what_came_back_empty_before_it(monkeypatch):
    monkeypatch.setattr(smoke, "_empty", ["get_quote: everything"])
    assert smoke.verdict(_limited) == smoke.NO_VERDICT


def _unreachable(exc):
    """A run whose call fails the way a tool's does, through ``upstream``."""

    def calls():
        with tickers.upstream("Screen failed"):
            raise exc

    return calls


@pytest.mark.parametrize(
    "exc",
    [
        curl_errors.Timeout("Operation timed out after 30001 milliseconds"),
        curl_errors.ConnectTimeout("Connection timed out"),
        curl_errors.ReadTimeout("Read timed out"),
        requests.exceptions.ReadTimeout("Read timed out"),
        TimeoutError("timed out"),
    ],
    ids=type,
)
def test_a_timeout_says_nothing_about_the_versions(monkeypatch, exc):
    """Yahoo left the call unanswered, as on the day of #252."""
    monkeypatch.setattr(smoke, "_empty", [])
    assert smoke.verdict(_unreachable(exc)) == smoke.NO_VERDICT


@pytest.mark.parametrize(
    "exc",
    [
        curl_errors.SSLError("TLS handshake failed"),
        curl_errors.ConnectionError("Could not connect"),
        requests.exceptions.ConnectionError("Connection refused"),
        ConnectionRefusedError("refused"),
    ],
    ids=type,
)
def test_any_other_failure_to_reach_yahoo_still_ends_the_run(monkeypatch, exc):
    """A new curl_cffi or certifi can break the handshake for every user.

    The error leaves ``verdict``, and Python ends the run with 1.
    """
    monkeypatch.setattr(smoke, "_empty", [])
    with pytest.raises(ToolError, match="could not be reached"):
        smoke.verdict(_unreachable(exc))


def test_an_http_429_that_passed_yfinance_says_nothing_about_the_versions(
    monkeypatch,
):
    """yfinance converts every 429 today. One it let through ended the run with 1."""
    monkeypatch.setattr(smoke, "_empty", [])
    exc = HTTPError("HTTP Error 429: ", response=SimpleNamespace(status_code=429))
    assert smoke.verdict(_unreachable(exc)) == smoke.NO_VERDICT


def _page(html):
    """A run that fails as a tool does when Yahoo answers with ``html``."""

    def calls():
        with tickers.upstream("Failed to load quote"):
            json.loads(html)

    return calls


def test_the_outage_page_says_nothing_about_the_versions(monkeypatch):
    monkeypatch.setattr(smoke, "_empty", [])
    page = "<html><body>Will be right back...</body></html>"
    assert smoke.verdict(_page(page)) == smoke.NO_VERDICT


def test_any_other_page_still_ends_the_run(monkeypatch):
    """A new curl_cffi can answer with something no JSON, as in #253."""
    monkeypatch.setattr(smoke, "_empty", [])
    with pytest.raises(ToolError, match="instead of data"):
        smoke.verdict(_page("<html><body>Captcha</body></html>"))


class _Refusing:
    """A server whose every call fails, as the SDK raises a tool's error."""

    async def call_tool(self, name, arguments):
        raise SymbolNotFoundError(arguments["symbol"])


class _Answering:
    """A server whose every call answers with ``text``."""

    def __init__(self, text):
        self.text = text

    async def call_tool(self, name, arguments):
        return SimpleNamespace(content=[SimpleNamespace(text=self.text)])


def test_the_sizes_call_every_registered_tool():
    """One call per tool for the answer sizes in docs/TOOL-SIZES.md."""
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert {tool for tool, _ in smoke.SIZE_CALLS} == names, (
        "add a call to SIZE_CALLS in tests/smoke.py and a row to the answer "
        "table in docs/TOOL-SIZES.md, measured by its last section"
    )


def test_every_size_call_names_only_what_its_tool_takes():
    """A misspelt optional argument would run silently with its default, and
    the docs would list the size of another call."""
    tools = {t.name: t for t in asyncio.run(mcp.list_tools())}
    for name, arguments in smoke.SIZE_CALLS:
        schema = tools[name].input_schema
        assert set(arguments) <= set(schema.get("properties", {})), name
        assert set(schema.get("required", [])) <= set(arguments), name


def test_the_sizes_go_through_the_real_server(server, monkeypatch, capsys):
    """The fakes below answer what sizes() reads, a change in the SDK's
    result would pass them. Both calls stay offline."""
    monkeypatch.setattr(smoke, "_pause", 0.0)
    status = asyncio.run(server.call_tool("server_status", {}))
    smoke.sizes(
        (("server_status", {}), ("get_quote", {"symbol": "a/b"})), server=server
    )
    out = capsys.readouterr().out
    [measured] = [line for line in out.splitlines() if line.startswith("server_")]
    # The text names the uptime, whose digits may grow between the two calls.
    size = int(measured.rsplit(": ", 1)[1].replace(",", ""))
    assert abs(size - len(status.content[0].text)) <= 3
    assert 'get_quote {"symbol": "a/b"}: -' in out


def test_a_failed_call_shows_a_dash_and_ends_nothing(monkeypatch, capsys):
    monkeypatch.setattr(smoke, "_pause", 0.0)
    smoke.sizes((("get_quote", {"symbol": "NOPE"}),), server=_Refusing())
    assert 'get_quote {"symbol": "NOPE"}: -' in capsys.readouterr().out


def test_a_failed_size_measurement_keeps_the_verdict(monkeypatch, capsys):
    def broken(*args, **kwargs):
        raise RuntimeError("simulated")

    monkeypatch.setattr(smoke, "verdict", lambda run: 0)
    monkeypatch.setattr(smoke, "sizes", broken)
    assert smoke.main([]) == 0
    assert "size measurement failed" in capsys.readouterr().err


def test_no_verdict_measures_no_sizes(monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("sizes ran without a verdict")

    monkeypatch.setattr(smoke, "verdict", lambda run: smoke.NO_VERDICT)
    monkeypatch.setattr(smoke, "sizes", unexpected)
    assert smoke.main([]) == smoke.NO_VERDICT


def test_a_size_is_the_text_block_a_client_receives(monkeypatch, capsys):
    monkeypatch.setattr(smoke, "_pause", 0.0)
    smoke.sizes((("server_status", {}),), server=_Answering("x" * 1234))
    assert "server_status {}: 1,234" in capsys.readouterr().out


_YF_SENTENCE = "*** YAHOO! FINANCE IS CURRENTLY DOWN! ***"


def test_the_outage_page_at_the_search_says_nothing_about_the_versions(monkeypatch):
    """yfinance swallows the page at the search and raises its sentence, and
    the run ended with 1 where the same page at a quote gave 3."""
    monkeypatch.setattr(smoke, "_empty", [])

    def down(query, **kwargs):
        raise YFDataException(_YF_SENTENCE)

    monkeypatch.setattr(tickers.yf, "Search", down)
    assert smoke.verdict(lambda: yahoo.search("Apple")) == smoke.NO_VERDICT


def test_an_error_body_at_the_search_still_ends_the_run(monkeypatch):
    """Yahoo answered, with an error status, so the versions may be at fault."""
    monkeypatch.setattr(smoke, "_empty", [])

    def error(query, **kwargs):
        return SimpleNamespace(response={"finance": {"error": {"code": "x"}}})

    monkeypatch.setattr(tickers.yf, "Search", error)
    with pytest.raises(ToolError, match="answered with an error"):
        smoke.verdict(lambda: yahoo.search("Apple"))


def test_yfinances_sentence_at_the_market_says_nothing_about_the_versions(
    monkeypatch,
):
    monkeypatch.setattr(smoke, "_empty", [])

    def down(key):
        raise YFDataException(_YF_SENTENCE)

    monkeypatch.setattr(tickers.yf, "Market", down)
    assert smoke.verdict(lambda: yahoo.get_market("US")) == smoke.NO_VERDICT
