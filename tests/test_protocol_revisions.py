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
import json
import logging
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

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


@contextmanager
def _serving() -> Iterator[tuple[str, list[str], uvicorn.Server, threading.Thread]]:
    """The guarded streamable-HTTP app on a free loopback port, its tool names,
    and the uvicorn server with the thread it runs in.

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
    try:
        yield f"http://{HOST}:{port}/mcp", names, uv, thread
    finally:
        uv.should_exit = True
        thread.join(timeout=10)
        # Only a server that hangs is still there, and it is not left behind.
        uv.force_exit = True
        thread.join(timeout=5)
        sock.close()


@pytest.fixture(scope="module")
def served() -> Iterator[tuple[str, list[str]]]:
    """One server for every test that does not stop it."""
    with _serving() as (url, names, _, _):
        yield url, names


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


def _request(method: str, params: dict) -> dict:
    """What httpx2 needs to send one request of the new revision by hand."""
    meta = {
        "io.modelcontextprotocol/protocolVersion": REVISION,
        "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"},
        "io.modelcontextprotocol/clientCapabilities": {},
    }
    return {
        "headers": {
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": REVISION,
            "Mcp-Method": method,
        },
        "json": {
            "jsonrpc": "2.0",
            "id": 1,
            "method": method,
            "params": {**params, "_meta": meta},
        },
    }


def test_the_server_stops_after_a_client_asked_to_listen():
    """The SDK serves ``subscriptions/listen`` unless told not to, and its open
    stream kept uvicorn waiting at the stop until the process was killed."""
    answered = threading.Event()
    statuses: list[int] = []

    def listen(url: str) -> None:
        wanted = {"notifications": {"toolsListChanged": True}}
        try:
            with httpx2.stream(
                "POST", url, timeout=60, **_request("subscriptions/listen", wanted)
            ) as response:
                statuses.append(response.status_code)
                answered.set()
                response.read()
        except httpx2.HTTPError:
            pass  # a stream cut off at the stop, the assertions tell

    with _serving() as (url, _, uv, thread):
        client = threading.Thread(target=listen, args=(url,), daemon=True)
        client.start()
        assert answered.wait(10), "no answer to subscriptions/listen"
        uv.should_exit = True
        thread.join(timeout=5)
        assert not thread.is_alive(), "the open stream keeps the server running"
    assert statuses == [404], "nothing here changes, so nothing is subscribed to"


def test_the_new_revision_announces_no_changes_to_listen_for(served):
    response = httpx2.post(served[0], **_request("server/discover", {}))
    assert response.status_code == 200, response.text
    line = next(x for x in response.text.splitlines() if '"capabilities"' in x)
    capabilities = json.loads(line.removeprefix("data: "))["result"]["capabilities"]
    assert capabilities["tools"] == {"listChanged": False}
    assert capabilities["prompts"] == {"listChanged": False}
