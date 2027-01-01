"""Ctrl+C under stdio, where the SDK waits for a line in a thread nothing can cancel."""

from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import sys

import pytest
from mcp.server.mcpserver import MCPServer

from benethos_yahoo_finance_mcp import cli, transport
from benethos_yahoo_finance_mcp.server import build_server
from benethos_yahoo_finance_mcp.transport import stdio

_INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "0"},
    },
}


@pytest.fixture
def interrupt():
    """Set how this process takes SIGINT, and put back what pytest had."""
    before = signal.getsignal(signal.SIGINT)
    yield lambda handler: signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGINT, before)


def _while_serving(monkeypatch) -> list[object]:
    """How SIGINT is taken while the server serves, the SDK's loop replaced."""
    seen: list[object] = []
    monkeypatch.setattr(
        MCPServer,
        "run",
        lambda self, **kwargs: seen.append(signal.getsignal(signal.SIGINT)),
    )
    resolved = cli.parse_settings([])
    transport.run_stdio(build_server(resolved.transport), resolved)
    return seen


def test_the_interrupt_is_taken_only_while_serving(monkeypatch, interrupt):
    interrupt(signal.default_int_handler)
    assert _while_serving(monkeypatch) == [stdio._interrupted]
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


def test_an_ignored_interrupt_stays_ignored(monkeypatch, interrupt):
    """A shell starts a job in the background this way, Ctrl+C is not for it."""
    interrupt(signal.SIG_IGN)
    assert _while_serving(monkeypatch) == [signal.SIG_IGN]
    assert signal.getsignal(signal.SIGINT) is signal.SIG_IGN


@pytest.mark.parametrize("log_fails", [False, True])
def test_the_interrupt_writes_its_line_and_exits(monkeypatch, caplog, log_fails):
    """It exits without the line too: the signal can arrive while another is written."""

    class Exited(BaseException):
        pass

    codes = []

    def leave(code: int) -> None:
        codes.append(code)
        raise Exited

    monkeypatch.setattr(os, "_exit", leave)
    if log_fails:

        def broken() -> None:
            raise RuntimeError("reentrant call")

        monkeypatch.setattr(stdio.lifecycle, "interrupted", broken)
    with caplog.at_level(logging.INFO), pytest.raises(Exited):
        stdio._interrupted(signal.SIGINT, None)
    assert codes == [130]
    assert ("Stopped by an interrupt" in caplog.messages) is not log_fails


@pytest.mark.skipif(sys.platform == "win32", reason="no SIGINT for one process")
def test_ctrl_c_ends_a_server_whose_input_stays_open(tmp_path):
    """The whole server, which answered a client and waits for its next line."""
    # The handler is set by name: a test run started in the background hands
    # its children an ignored interrupt.
    code = (
        "import signal; signal.signal(signal.SIGINT, signal.default_int_handler); "
        "from benethos_yahoo_finance_mcp import cli; cli.main([])"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("YF_MCP_")}
    env |= {"HOME": str(tmp_path), "XDG_CACHE_HOME": str(tmp_path)}
    with subprocess.Popen(
        [sys.executable, "-c", code],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
    ) as server:
        try:
            assert server.stdin and server.stdout and server.stderr
            server.stdin.write(json.dumps(_INITIALIZE) + "\n")
            server.stdin.flush()
            assert json.loads(server.stdout.readline())["id"] == 1
            server.send_signal(signal.SIGINT)
            assert server.wait(timeout=10) == 130
            log = server.stderr.read()
        finally:
            server.kill()
    assert log.rstrip().endswith("Stopped by an interrupt")
    assert "Traceback" not in log
