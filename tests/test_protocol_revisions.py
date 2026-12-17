"""The server over HTTP, as a client of each protocol revision meets it.

Every other suite calls the server in process. Here it runs behind uvicorn on
a loopback port with the bearer guard in front, and the SDK's own client
connects over streamable HTTP: pinned to the 2026-07-28 revision, which drops
the initialize handshake and the session header, through the older handshake,
and negotiating by itself. A change in how the SDK speaks one of them shows
here, not first in a client's hands.
"""

from __future__ import annotations

import asyncio
import logging
import socket
import threading
import time
from collections.abc import Iterator

import httpx2
import pytest
import uvicorn
from mcp.client.client import Client
from mcp.client.streamable_http import streamable_http_client

from benethos_yahoo_finance_mcp import logbook, transport, yahoo
from benethos_yahoo_finance_mcp.errors import SymbolNotFoundError
from benethos_yahoo_finance_mcp.server import build_server

REVISION = "2026-07-28"
TOKEN = "revision-test-token"  # pragma: allowlist secret
HOST = "127.0.0.1"


@pytest.fixture(scope="module")
def served() -> Iterator[tuple[str, list[str]]]:
    """The guarded streamable-HTTP app on a free loopback port, and its tool names.

    Built and served as cli.main does it, so ``server_status`` names the
    transport and uvicorn logs through the logbook instead of its own handlers.
    """
    server = build_server("streamable-http")
    names = [tool.name for tool in asyncio.run(server.list_tools())]
    app = transport.http_app(
        server,
        transport="streamable-http",
        path="/mcp",
        host=HOST,
        transport_security=transport.transport_security_for(HOST, (), ()),
        token=TOKEN,
    )
    sock = socket.socket()
    sock.bind((HOST, 0))
    port = sock.getsockname()[1]
    uv = uvicorn.Server(
        uvicorn.Config(app, lifespan="on", **logbook.access.uvicorn_options())
    )
    thread = threading.Thread(target=uv.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not uv.started:
        assert time.monotonic() < deadline, "the server did not start"
        time.sleep(0.05)
    yield f"http://{HOST}:{port}/mcp", names
    uv.should_exit = True
    thread.join(timeout=10)
    sock.close()


def _client(
    url: str, mode: str, token: str | None = TOKEN, statuses: list[int] | None = None
) -> Client:
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    async def record(response: httpx2.Response) -> None:
        if statuses is not None:
            statuses.append(response.status_code)

    http = httpx2.AsyncClient(headers=headers, event_hooks={"response": [record]})
    return Client(streamable_http_client(url, http_client=http), mode=mode)


async def _session(url: str, mode: str) -> tuple[str, list[str], str]:
    async with _client(url, mode) as client:
        tools = await client.list_tools()
        status = await client.call_tool("server_status", {})
        assert not status.is_error
        return (
            client.protocol_version,
            [tool.name for tool in tools.tools],
            status.content[0].text,
        )


@pytest.mark.parametrize("mode", [REVISION, "legacy", "auto"])
def test_each_revision_lists_and_calls_the_tools(served, mode):
    url, names = served
    version, listed, status = asyncio.run(_session(url, mode))
    if mode == "legacy":
        assert version < REVISION, version
    else:
        assert version >= REVISION, version
    assert listed == names, "the same tools in the same order on every revision"
    assert "name: benethos-yahoo-finance-mcp" in status
    assert "transport: streamable-http" in status


def test_uvicorn_logs_through_the_root_handler_as_in_production(served):
    """uvicorn's default config gives its loggers their own handlers and cuts
    them off the root, for the rest of the run. The production options do not."""
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        logger = logging.getLogger(name)
        assert logger.propagate, name
        assert logger.handlers == [], name


def test_a_tool_error_reaches_a_client_of_the_new_revision(served, monkeypatch):
    """The text of a ToolError travels over HTTP too, see test_tools_integration."""

    def boom(*args, **kwargs):
        raise SymbolNotFoundError("NOPE")

    monkeypatch.setattr(yahoo, "get_quote", boom)

    async def call() -> tuple[bool, str]:
        async with _client(served[0], REVISION) as client:
            result = await client.call_tool("get_quote", {"symbol": "NOPE"})
            return result.is_error, result.content[0].text

    is_error, text = asyncio.run(call())
    assert is_error
    assert "No data found for symbol 'NOPE'" in text, text


def test_the_new_revision_does_not_pass_the_guard_without_the_token(served):
    """Without the session header nothing else carries the token, the guard holds."""
    statuses: list[int] = []

    async def call() -> None:
        async with _client(
            served[0], REVISION, token=None, statuses=statuses
        ) as client:
            await client.list_tools()

    with pytest.raises(Exception):  # noqa: B017 - the SDK wraps the refusal in its own
        asyncio.run(call())
    assert statuses, "no request reached the server"
    assert set(statuses) == {401}, statuses
