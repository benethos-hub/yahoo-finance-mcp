"""What the log says, at which level, and what it never says.

Each call goes through the real server with the client mocked, so the line is
the one an operator would read.
"""

from __future__ import annotations

import importlib.util
import io
import logging

import pytest
from starlette.testclient import TestClient

from benethos_yahoo_finance_mcp import cache, cli, transport, yahoo
from benethos_yahoo_finance_mcp.errors import RateLimitError, SymbolNotFoundError
from benethos_yahoo_finance_mcp.logbook import access, formats, output
from benethos_yahoo_finance_mcp.server import build_server
from benethos_yahoo_finance_mcp.settings import Settings
from benethos_yahoo_finance_mcp.yahoo import tickers
from fakes import FakeTicker

PACKAGE = "benethos_yahoo_finance_mcp"
TOOLS = "benethos_yahoo_finance_mcp.tools"
YAHOO = "benethos_yahoo_finance_mcp.yahoo"


def _ours(caplog) -> list[logging.LogRecord]:
    return [
        r for r in caplog.records if r.name.startswith("benethos_yahoo_finance_mcp")
    ]


def test_a_call_that_returned_is_one_info_line(call_tool, monkeypatch, caplog):
    rows = [{"close": 1.0}] * 250
    monkeypatch.setattr(
        yahoo, "get_history", lambda *a, **k: {"rows": rows, "truncated": True}
    )
    with caplog.at_level(logging.INFO):
        call_tool("get_history", {"symbol": "sap.de"})
    [record] = _ours(caplog)
    assert (record.name, record.levelno) == (TOOLS, logging.INFO)
    message = record.getMessage()
    assert message.startswith("get_history SAP.DE 250 rows, truncated, ")
    assert message.endswith(" ms")


def test_a_quotes_call_counts_found_and_missing(call_tool, monkeypatch, caplog):
    answer = {"count": 2, "quotes": [{}, {}], "not_found": ["X"], "truncated": False}
    monkeypatch.setattr(yahoo, "get_quotes", lambda *a, **k: answer)
    with caplog.at_level(logging.INFO):
        call_tool("get_quotes", {"symbols": ["A", "B", "X"]})
    [record] = _ours(caplog)
    assert record.getMessage().startswith("get_quotes 3 symbols, 2 found, 1 missing, ")


def test_a_search_line_never_carries_the_query(call_tool, monkeypatch, caplog):
    """A query is free text a person typed. Only the number of matches is logged."""
    monkeypatch.setattr(yahoo, "search", lambda *a, **k: [{"symbol": "AAPL"}])
    with caplog.at_level(logging.DEBUG):
        call_tool("search", {"query": "my private shopping list"})
    [record] = _ours(caplog)
    assert record.getMessage().startswith("search 1 matches, ")
    assert all("shopping" not in r.getMessage() for r in caplog.records)


def test_a_failed_call_is_a_warning_naming_the_class_not_the_text(
    call_tool, monkeypatch, caplog
):
    def boom(*a, **k):
        raise SymbolNotFoundError("NOPE")

    monkeypatch.setattr(yahoo, "get_options", boom)
    with caplog.at_level(logging.INFO), pytest.raises(Exception):  # noqa: B017
        call_tool("get_options", {"symbol": "nope"})
    [record] = _ours(caplog)
    assert (record.name, record.levelno) == (TOOLS, logging.WARNING)
    assert record.getMessage().startswith(
        "get_options NOPE failed: SymbolNotFoundError, "
    )
    assert "search" not in record.getMessage()  # the model's hint stays out


def test_a_rate_limit_is_named_for_the_operator(call_tool, monkeypatch, caplog):
    def limited(*a, **k):
        raise RateLimitError()

    monkeypatch.setattr(yahoo, "get_news", limited)
    with caplog.at_level(logging.INFO), pytest.raises(Exception):  # noqa: B017
        call_tool("get_news", {"symbol": "aapl"})
    [record] = _ours(caplog)
    assert (record.name, record.levelno) == (YAHOO, logging.WARNING)
    assert record.getMessage() == "Yahoo rate limited get_news for AAPL"


def test_a_symbol_cannot_forge_a_line_or_colour_the_terminal(
    call_tool, monkeypatch, caplog
):
    """The caller chooses the symbol, and it is logged before Yahoo is asked."""

    def boom(*a, **k):
        raise SymbolNotFoundError("X")

    monkeypatch.setattr(yahoo, "get_quote", boom)
    forged = "AAPL\n2026 INFO x\x1b[31m"
    with caplog.at_level(logging.INFO), pytest.raises(Exception):  # noqa: B017
        call_tool("get_quote", {"symbol": forged})
    [record] = _ours(caplog)
    message = record.getMessage()
    assert "\n" not in message
    assert "\x1b" not in message
    assert message.startswith("get_quote AAPL2026 INFO X[31M failed")


def test_a_long_key_is_cut_in_the_line():
    from benethos_yahoo_finance_mcp.logbook import _describe

    subject = _describe.subject({"key": "k" * 500})
    assert subject == "k" * 29 + "..."


def test_a_line_keeps_as_much_of_a_symbol_as_the_schema_lets_through():
    """The logbook may not import the yahoo package, so a test ties the two."""
    from benethos_yahoo_finance_mcp.logbook import _describe

    assert _describe._SUBJECT_MAX == tickers.SYMBOL_MAX


def test_a_symbol_longer_than_any_ticker_is_refused_by_the_schema(call_tool, caplog):
    with caplog.at_level(logging.INFO), pytest.raises(Exception):  # noqa: B017
        call_tool("get_quote", {"symbol": "A" * 33})
    [record] = _ours(caplog)
    assert record.getMessage() == "get_quote refused arguments: symbol"


def test_refused_arguments_name_the_field_not_the_value(call_tool, caplog):
    with caplog.at_level(logging.INFO), pytest.raises(Exception):  # noqa: B017
        call_tool("get_news", {"symbol": "AAPL", "limit": 31337})
    [record] = _ours(caplog)
    assert (record.name, record.levelno) == (TOOLS, logging.WARNING)
    assert record.getMessage() == "get_news refused arguments: limit"
    assert all("31337" not in r.getMessage() for r in _ours(caplog))


def test_an_answer_from_the_result_cache_says_so(
    call_tool, patch_ticker, caplog, tmp_path
):
    cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path))
    patch_ticker(FakeTicker(info={"regularMarketPrice": 1.0}))
    with caplog.at_level(logging.INFO, logger=TOOLS):
        call_tool("get_quote", {"symbol": "AAPL"})
        call_tool("get_quote", {"symbol": "AAPL"})
    first, second = [r.getMessage() for r in caplog.records if r.name == TOOLS]
    assert not first.endswith("cached")
    assert second.endswith(", cached")


def test_an_unusable_environment_value_is_reported(monkeypatch, caplog):
    monkeypatch.setenv("YF_MCP_PORT", "eighty")
    monkeypatch.setattr(transport, "run_stdio", lambda server, settings: None)
    with caplog.at_level(logging.WARNING):
        cli.main([])
    messages = [r.getMessage() for r in _ours(caplog)]
    assert "Ignoring invalid YF_MCP_PORT: 'eighty'" in messages


def test_the_start_line_names_the_version(monkeypatch, caplog):
    """A log handed in with a bug report says which release wrote it."""
    from mcp.server.mcpserver import MCPServer

    from benethos_yahoo_finance_mcp import __version__

    # The transport writes the line, so it runs and only the SDK's loop is replaced.
    monkeypatch.setattr(MCPServer, "run", lambda self, **kwargs: None)
    with caplog.at_level(logging.INFO):
        cli.main([])
    messages = [r.getMessage() for r in _ours(caplog)]
    assert f"Starting Yahoo Finance MCP server {__version__} (stdio)" in messages


@pytest.mark.parametrize("where", ["run_stdio", "run_http"])
def test_ctrl_c_ends_with_a_line_not_a_traceback(monkeypatch, caplog, where):
    """uvicorn shuts down cleanly and then raises the interrupt again."""

    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(transport, where, interrupted)
    argv = [] if where == "run_stdio" else ["--transport", "streamable-http"]
    with caplog.at_level(logging.INFO), pytest.raises(SystemExit) as info:
        cli.main(argv)
    assert info.value.code == 130
    assert info.value.__context__ is None or info.value.__suppress_context__
    assert [r.getMessage() for r in _ours(caplog)][-1] == "Stopped by an interrupt"


class TestAccessLog:
    def _record(self, path: str, status: int) -> logging.LogRecord:
        return logging.LogRecord(
            "uvicorn.access",
            logging.INFO,
            __file__,
            1,
            '%s - "%s %s HTTP/%s" %d',
            ("10.0.0.7:5555", "POST", path, "1.1", status),
            None,
        )

    def test_the_query_string_is_dropped(self):
        record = self._record("/mcp?session=abc", 401)
        assert access.AccessFilter().filter(record)
        assert record.getMessage() == '10.0.0.7:5555 - "POST /mcp HTTP/1.1" 401'

    def test_the_client_field_is_made_printable(self):
        record = logging.LogRecord(
            "uvicorn.access",
            logging.INFO,
            __file__,
            1,
            '%s - "%s %s HTTP/%s" %d',
            ("[31mx[0m:1", "POST", "/mcp", "1.1", 401),
            None,
        )
        access.AccessFilter().filter(record)
        assert record.getMessage() == '[31mx[0m:1 - "POST /mcp HTTP/1.1" 401'

    def test_a_refused_request_stays_info(self):
        record = self._record("/mcp", 421)
        access.AccessFilter().filter(record)
        assert record.levelno == logging.INFO

    def test_a_served_request_is_debug(self):
        record = self._record("/mcp", 200)
        access.AccessFilter().filter(record)
        assert (record.levelno, record.levelname) == (logging.DEBUG, "DEBUG")

    def test_uvicorn_gets_no_handlers_of_its_own(self):
        assert access.uvicorn_options()["log_config"] is None


@pytest.fixture
def stderr_lines():
    """The stream behind a handler of this server's, as ``configure`` sets it up.

    Under pytest the root logger has handlers of its own, so ``configure`` adds
    none and only shapes the ones of ours it finds.
    """
    stream = io.StringIO()
    handler = output._Handler(stream)
    handler.setFormatter(formats.Plain())
    root = logging.getLogger()
    root.addHandler(handler)
    output.configure("INFO")
    try:
        yield stream
    finally:
        root.removeHandler(handler)


def test_a_library_line_cannot_forge_a_second_one(stderr_lines):
    """The SDK's SSE transport logs a rejected session_id from the query string."""
    app = transport.http_app(
        build_server(),
        transport="sse",
        path="/sse",
        host="127.0.0.1",
        transport_security=transport.transport_security_for("127.0.0.1", (), ()),
        token=None,
    )
    forged = "x\n2026-10-28T00:00:00.000+00:00 ERROR    server: forged \x1b[31m"
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    response = client.post("/messages/", params={"session_id": forged}, json={})
    assert response.status_code == 400
    lines = stderr_lines.getvalue().splitlines()
    assert len(lines) == 1, lines
    assert "mcp.server.sse" in lines[0]
    assert "\x1b" not in lines[0]


@pytest.mark.parametrize(
    ("msg", "args"),
    [("%s and %s", ("only-one",)), ("100% sure %s", ("x",)), ("plain %d", ("text",))],
    ids=["too few", "stray percent", "wrong type"],
)
def test_a_library_line_that_does_not_format_goes_out_as_written(
    stderr_lines, msg, args
):
    """logging lets a filter's error through to the library that logged."""
    logging.getLogger("some.library").warning(msg, *args)
    lines = stderr_lines.getvalue().splitlines()
    assert len(lines) == 1, lines
    assert lines[0].endswith(msg)


@pytest.mark.parametrize(
    ("name", "msg", "args"),
    [
        (f"{PACKAGE}.tools", "%s%s%s", ("get_quote SAP.DE", " ", "12 ms")),
        ("uvicorn.access", '%s - "%s %s HTTP/%s" %d', ("a", "POST", "/", "1.1", 421)),
    ],
)
def test_lines_of_ours_pass_the_library_filter_untouched(name, msg, args):
    record = logging.LogRecord(name, logging.INFO, __file__, 1, msg, args, None)
    assert output._ForeignLines().filter(record)
    assert (record.msg, record.args) == (msg, args)


def test_chatty_libraries_are_held_at_warning():
    """The SDK quotes every failed call's text at INFO, and yfinance is loud."""
    output.configure("DEBUG")
    for name in output.QUIET:
        assert logging.getLogger(name).level == logging.WARNING, name


def test_every_held_library_is_installed():
    """A pin on a name no installed module logs under holds nothing.

    The mcp 2.x SDK moved from httpx and httpcore to httpx2 and httpcore2,
    and the old names stayed in QUIET without a single line to hold.
    """
    missing = [name for name in output.QUIET if importlib.util.find_spec(name) is None]
    assert missing == []


def test_yfinance_stays_out_of_the_log():
    """It logs an unknown symbol as ERROR lines, one with Yahoo's whole answer."""
    output.configure("DEBUG")
    assert logging.getLogger("yfinance").level == logging.CRITICAL
    assert not logging.getLogger("yfinance.base").isEnabledFor(logging.ERROR)


def test_debug_lowers_this_server_and_the_request_log_only():
    """A library nobody named, asyncio say, stays at the root's WARNING."""
    output.configure("DEBUG")
    level = {
        name: logging.getLogger(name).getEffectiveLevel()
        for name in ("", "asyncio", TOOLS, "uvicorn.access", "uvicorn.error")
    }
    assert level == {
        "": logging.WARNING,
        "asyncio": logging.WARNING,
        TOOLS: logging.DEBUG,
        "uvicorn.access": logging.DEBUG,
        "uvicorn.error": logging.INFO,
    }


def test_streamed_responses_never_reach_the_log():
    """sse_starlette logs every chunk at DEBUG, and a chunk is a whole tool result."""
    assert {"mcp", "sse_starlette"} <= set(output.QUIET)


def test_a_library_traceback_keeps_its_frames_but_not_its_text(stderr_lines):
    """The SDK's SSE transport logs a malformed message with its traceback, and
    pydantic's error text quotes the body the caller sent."""
    # Built here, since a frame shows its source line and the raise below would
    # carry a literal into the log.
    sent = "SEC" + "RET\x1b[31m body\nsecond line"
    try:
        try:
            raise KeyError(sent)
        except KeyError as cause:
            raise ValueError(sent) from cause
    except ValueError:
        logging.getLogger("mcp.server.sse").exception("Failed to parse message")
    out = stderr_lines.getvalue()
    assert "Failed to parse message" in out
    assert out.count("Traceback (most recent call last):") == 2
    assert "\nKeyError" in out
    assert "\nValueError" in out
    assert "test_a_library_traceback_keeps_its_frames_but_not_its_text" in out
    assert "SECRET" not in out
    assert "\x1b" not in out


def test_a_traceback_of_ours_keeps_its_text(stderr_lines):
    """This package's own lines are shaped already, upstream.unexpected say."""
    try:
        raise ValueError("kept as it is")
    except ValueError:
        logging.getLogger(f"{PACKAGE}.yahoo").exception("Unexpected")
    assert "ValueError: kept as it is" in stderr_lines.getvalue()
