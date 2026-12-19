"""Unit tests for the guards in front of the HTTP transports: the optional bearer
token, the DNS-rebinding check, and how the images and compose files set them.

A guard that lets the wrong caller through is worse than none, because it is
believed. Every rejection path is asserted here, not only the happy one.
"""

from __future__ import annotations

import asyncio
import re
import socket
from typing import Any

import pytest

from benethos_yahoo_finance_mcp import settings, transport
from benethos_yahoo_finance_mcp.transport import http as http_transport

# Taken before conftest.py replaces it for every test.
_RESOLVE = http_transport._resolve


def _call(app, headers: list[tuple[bytes, bytes]], scope_type: str = "http") -> dict:
    """Drive an ASGI app once and collect what it sent back.

    ``reached`` records whether the wrapped app ran at all, which is the
    difference between a request that was refused and one that was served.
    """
    sent: list[dict[str, Any]] = []

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    async def receive() -> dict[str, Any]:  # pragma: no cover - never awaited
        return {"type": "http.request"}

    scope = {"type": scope_type, "headers": headers}
    asyncio.run(app(scope, receive, send))

    start = next((m for m in sent if m["type"] == "http.response.start"), None)
    return {
        "status": start["status"] if start else None,
        "headers": dict(start["headers"]) if start else {},
        "body": b"".join(m.get("body", b"") for m in sent),
    }


@pytest.fixture
def guarded():
    """The middleware around an app that records having been reached."""
    reached: list[str] = []

    async def inner(scope, receive, send) -> None:
        reached.append(scope["type"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"served"})

    return transport.bearer_middleware(inner, "s3cret"), reached


def test_correct_token_is_served(guarded):
    app, reached = guarded
    result = _call(app, [(b"authorization", b"Bearer s3cret")])
    assert result["status"] == 200
    assert result["body"] == b"served"
    assert reached == ["http"]


@pytest.mark.parametrize(
    "header",
    [
        b"Bearer  s3cret",  # pragma: allowlist secret
        b"Bearer s3cret ",  # pragma: allowlist secret
    ],
    ids=["two spaces", "trailing space"],
)
def test_spaces_around_the_token_are_no_part_of_it(guarded, header):
    """Clients and proxies differ in the spaces they write around it."""
    app, reached = guarded
    assert _call(app, [(b"authorization", header)])["status"] == 200


def test_scheme_is_case_insensitive(guarded):
    """RFC 7235 makes the scheme case-insensitive, and clients differ."""
    app, reached = guarded
    assert _call(app, [(b"authorization", b"bearer s3cret")])["status"] == 200
    assert reached == ["http"]


def test_missing_header_is_refused(guarded):
    app, reached = guarded
    result = _call(app, [])
    assert result["status"] == 401
    assert result["headers"][b"www-authenticate"] == b"Bearer"
    assert reached == [], "the wrapped app must not run for a refused request"


def test_wrong_token_is_refused(guarded):
    app, reached = guarded
    assert _call(app, [(b"authorization", b"Bearer wrong")])["status"] == 401
    assert reached == []


def test_token_prefix_is_refused(guarded):
    """A comparison on a prefix would accept every guess that starts right."""
    app, reached = guarded
    assert _call(app, [(b"authorization", b"Bearer s3c")])["status"] == 401
    assert reached == []


def test_other_scheme_is_refused(guarded):
    app, reached = guarded
    assert _call(app, [(b"authorization", b"Basic s3cret")])["status"] == 401
    assert reached == []


def test_bare_token_without_scheme_is_refused(guarded):
    app, reached = guarded
    assert _call(app, [(b"authorization", b"s3cret")])["status"] == 401
    assert reached == []


def test_refusal_says_nothing_about_the_token(guarded):
    """The body must not reveal whether a token was sent or how close it was."""
    app, _ = guarded
    close = _call(app, [(b"authorization", b"Bearer s3cres")])
    absent = _call(app, [])
    assert close["body"] == absent["body"] == b'{"error":"unauthorized"}'


def test_lifespan_passes_through(guarded):
    """The lifespan scope must reach the app or the session manager never starts."""
    app, reached = guarded
    _call(app, [], scope_type="lifespan")
    assert reached == ["lifespan"]


def test_websocket_is_refused_even_with_the_token(guarded):
    """No WebSocket route exists today, and none gets past the guard unchecked."""
    app, reached = guarded
    sent: list[dict[str, Any]] = []

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    async def receive() -> dict[str, Any]:  # pragma: no cover - never awaited
        return {"type": "websocket.connect"}

    scope = {"type": "websocket", "headers": [(b"authorization", b"Bearer s3cret")]}
    asyncio.run(app(scope, receive, send))
    assert reached == []
    assert sent == [{"type": "websocket.close", "code": 1008}]


def test_unknown_scope_never_reaches_the_app(guarded):
    app, reached = guarded
    out = _call(app, [(b"authorization", b"Bearer s3cret")], scope_type="future")
    assert reached == []
    assert out["status"] is None


class TestHttpApp:
    """Which app comes back, and whether the guard is in front of it."""

    def _built(self, monkeypatch, token):
        built: dict[str, Any] = {}

        class FakeServer:
            def streamable_http_app(self, **kwargs):
                built["kind"] = "streamable"
                built["kwargs"] = kwargs
                return "streamable-app"

            def sse_app(self, **kwargs):
                built["kind"] = "sse"
                built["kwargs"] = kwargs
                return "sse-app"

        app = transport.http_app(
            FakeServer(),
            transport="streamable-http",
            path="/mcp",
            host="127.0.0.1",
            transport_security="policy",
            token=token,
        )
        return app, built

    def test_without_a_token_the_app_is_unwrapped(self, monkeypatch):
        app, built = self._built(monkeypatch, None)
        assert app == "streamable-app"
        assert built["kwargs"]["streamable_http_path"] == "/mcp"
        assert built["kwargs"]["transport_security"] == "policy"

    def test_with_a_token_the_app_is_wrapped(self, monkeypatch):
        app, _ = self._built(monkeypatch, "s3cret")
        assert app != "streamable-app", "the guard has to be in front of the app"
        assert callable(app)

    @staticmethod
    def _sse(token):
        built: dict[str, Any] = {}

        class FakeServer:
            def sse_app(self, **kwargs):
                built.update(kwargs)
                return _answers_twice

            def streamable_http_app(self, **kwargs):  # pragma: no cover
                raise AssertionError("sse must not build the streamable app")

        app = transport.http_app(
            FakeServer(),
            transport="sse",
            path="/events",
            host="127.0.0.1",
            transport_security="policy",
            token=token,
        )
        return app, built

    def test_sse_uses_the_sse_app_and_answers_once(self):
        app, built = self._sse(None)
        assert built["sse_path"] == "/events"
        assert _sent(app) == _ONE_ANSWER

    def test_sse_behind_the_token_answers_once(self):
        app, _ = self._sse("s3cret")
        assert _sent(app, [(b"authorization", b"Bearer s3cret")]) == _ONE_ANSWER
        assert _sent(app)[0]["status"] == 401


_START = {"type": "http.response.start", "status": 200, "headers": []}
_ONE_ANSWER = [_START, {"type": "http.response.body", "body": b"stream"}]


async def _answers_twice(scope, receive, send) -> None:
    """What the SDK's SSE endpoint does when the server ends its stream."""
    await send(_START)
    await send({"type": "http.response.body", "body": b"stream"})
    await send(_START)
    await send({"type": "http.response.body", "body": b""})


def _sent(app, headers=None, scope_type: str = "http") -> list[dict[str, Any]]:
    """Every message an ASGI app sent for one scope, in order."""
    sent: list[dict[str, Any]] = []

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    async def receive() -> dict[str, Any]:  # pragma: no cover - never awaited
        return {"type": "http.disconnect"}

    asyncio.run(app({"type": scope_type, "headers": headers or []}, receive, send))
    return sent


class TestSingleResponse:
    """The SSE app answers a request once, see ``single_response``."""

    def test_a_second_answer_is_dropped(self):
        assert _sent(transport.single_response(_answers_twice)) == _ONE_ANSWER

    def test_a_streamed_body_comes_through_whole(self):
        chunks = [
            {"type": "http.response.body", "body": b"a", "more_body": True},
            {"type": "http.response.body", "body": b"b", "more_body": True},
            {"type": "http.response.body", "body": b""},
        ]

        async def streams(scope, receive, send) -> None:
            await send(_START)
            for chunk in chunks:
                await send(chunk)

        assert _sent(transport.single_response(streams)) == [_START, *chunks]

    def test_a_second_start_before_the_body_ends_is_dropped(self):
        async def starts_twice(scope, receive, send) -> None:
            await send(_START)
            await send({**_START, "status": 500})
            await send({"type": "http.response.body", "body": b"stream"})

        assert _sent(transport.single_response(starts_twice)) == _ONE_ANSWER

    def test_lifespan_passes_through_untouched(self):
        """The same scope, receive and send, so the session manager starts."""
        reached: dict[str, Any] = {}

        async def lifespan(scope, receive, send) -> None:
            reached.update(scope=scope, receive=receive, send=send)

        async def receive() -> dict[str, Any]:  # pragma: no cover - never awaited
            return {"type": "lifespan.startup"}

        async def send(message: dict[str, Any]) -> None:  # pragma: no cover
            raise AssertionError("nothing to send")

        scope = {"type": "lifespan"}
        asyncio.run(transport.single_response(lifespan)(scope, receive, send))
        assert reached == {"scope": scope, "receive": receive, "send": send}


def test_the_server_believes_no_forwarded_header(monkeypatch):
    """uvicorn trusts ``X-Forwarded-For`` from a loopback peer unless told not to.

    On the default bind that is every peer, and the header would then choose
    the address in the one log line the printable filter leaves alone.
    """
    import uvicorn
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    configs: list[Any] = []

    class FakeServer:
        def __init__(self, config: Any) -> None:
            configs.append(config)

        def run(self) -> None:
            pass

    async def app(scope: Any, receive: Any, send: Any) -> None:
        pass  # pragma: no cover - never served

    monkeypatch.setattr(uvicorn, "Server", FakeServer)
    transport.http.serve(app, host="127.0.0.1", port=8000)
    [config] = configs
    config.load()
    assert not isinstance(config.loaded_app, ProxyHeadersMiddleware)


# --- DNS-rebinding guard ----------------------------------------------------


def test_transport_security_localhost_keeps_protection():
    ts = transport.transport_security_for("127.0.0.1", [], [])
    assert ts.enable_dns_rebinding_protection is True
    assert "127.0.0.1:*" in ts.allowed_hosts


@pytest.mark.parametrize(
    "host",
    [
        "LOCALHOST",
        "127.0.0.2",
        " 127.0.0.1",
        "[::1]",
        "::1",
        "localhost",
        "localhost.",
        "LOCALHOST.",
    ],
)
def test_every_loopback_spelling_keeps_the_guard_on(host):
    """Decided by address, not by the exact string."""
    ts = transport.transport_security_for(host, [], [])
    assert ts.enable_dns_rebinding_protection is True


@pytest.mark.parametrize(
    "bind,host_header",
    [
        ("127.0.0.1", "127.0.0.1:8000"),
        ("127.0.0.2", "127.0.0.2:8000"),
        ("::1", "[::1]:8000"),
        ("0:0:0:0:0:0:0:1", "[0:0:0:0:0:0:0:1]:8000"),
        # Port 80: a client sends the Host without a port.
        ("127.0.0.1", "127.0.0.1"),
        ("localhost", "localhost"),
    ],
)
def test_a_loopback_bind_answers_its_own_address(bind, host_header):
    """The guard stays on, and the address the server listens on passes it.

    The list held only 127.0.0.1, localhost and [::1], each with a port, so
    every request to 127.0.0.2 or to port 80 got 421.
    """
    from mcp.server.transport_security import TransportSecurityMiddleware

    ts = transport.transport_security_for(bind, [], [])
    guard = TransportSecurityMiddleware(ts)
    assert _refused(guard, host_header) is None
    assert _refused(guard, host_header, f"http://{host_header}") is None
    assert _refused(guard, "attacker.example:8000") == 421
    assert _refused(guard, host_header, "http://attacker.example") == 403


def test_the_guard_ignores_case_and_refuses_what_is_no_host():
    """What CONCEPT §4 says of the SDK's check, which mcp 2.4.0 changed: 2.3.0
    refused a name in capitals and let the other three pass."""
    from mcp.server.transport_security import TransportSecurityMiddleware
    from starlette.requests import Request

    ts = transport.transport_security_for("0.0.0.0", ["Proxy.Example:*"], [])
    guard = TransportSecurityMiddleware(ts)
    assert _refused(guard, "proxy.example:443") is None
    assert _refused(guard, "PROXY.EXAMPLE:443", "HTTPS://proxy.example:8443") is None
    assert _refused(guard, "proxy.example:80a") == 421
    assert _refused(guard, "proxy.example:") == 421
    twice = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [
                (b"host", b"proxy.example:443"),
                (b"host", b"proxy.example:443"),
                (b"content-type", b"application/json"),
            ],
        }
    )
    refusal = asyncio.run(guard.validate_request(twice, is_post=True))
    assert refusal is not None and refusal.status_code == 421


def test_an_extension_origin_passes_beside_a_host_list():
    """The SDK takes a scheme wildcard since mcp 2.4.0. Such an origin is no
    host: derived as one, ``*`` or the extension's id, it refused every
    request."""
    from mcp.server.transport_security import TransportSecurityMiddleware

    extension = "moz-extension://4f3c0e2a-1b2c-4d5e-8f90-123456789abc"
    ts = transport.transport_security_for(
        "127.0.0.1", ["localhost:*"], ["moz-extension://*"]
    )
    guard = TransportSecurityMiddleware(ts)
    assert _refused(guard, "localhost:8000", extension) is None
    assert _refused(guard, "localhost:8000", "http://attacker.example") == 403

    mixed = transport.transport_security_for(
        "127.0.0.1", [], ["moz-extension://*", "http://localhost:3000"]
    )
    assert mixed.allowed_hosts == ["localhost:3000"]


@pytest.fixture
def resolves(monkeypatch):
    """What a name resolves to, filled by the test. A name not in it has no
    address."""
    table: dict[str, list[str]] = {}
    monkeypatch.setattr(http_transport, "_resolve", lambda name: table.get(name, []))
    return table


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.5", "mcp.example"])
def test_a_bind_off_this_machine_is_exposed(host, resolves):
    resolves["mcp.example"] = ["203.0.113.5"]
    ts = transport.transport_security_for(host, [], [])
    assert ts.enable_dns_rebinding_protection is False


@pytest.mark.parametrize(
    "bind,addresses,host_header",
    [
        # The machine's own name, which Debian's hosts file points at 127.0.1.1.
        ("myhost", ["127.0.1.1"], "myhost:8000"),
        ("myhost", ["127.0.1.1"], "127.0.1.1:8000"),
        ("MyHost.", ["127.0.1.1"], "myhost.:8000"),
        # A short spelling a Linux resolver reads as an address.
        ("127.1", ["127.0.0.1"], "127.1:8000"),
        ("six", ["::1"], "[::1]:8000"),
        ("both", ["127.0.0.1", "::1"], "both"),
    ],
)
def test_a_name_that_resolves_to_this_machine_keeps_the_guard_on(
    bind, addresses, host_header, resolves
):
    """It answers by the name it was given and by the address it listens on."""
    from mcp.server.transport_security import TransportSecurityMiddleware

    resolves[bind.lower().removesuffix(".")] = addresses
    ts = transport.transport_security_for(bind, [], [])
    assert ts.enable_dns_rebinding_protection is True
    guard = TransportSecurityMiddleware(ts)
    assert _refused(guard, host_header) is None
    assert _refused(guard, host_header, f"http://{host_header}") is None
    assert _refused(guard, "attacker.example:8000") == 421


@pytest.mark.parametrize(
    "addresses",
    [["127.0.0.1", "192.168.1.5"], ["::1", "2001:db8::5"], []],
    ids=["one address off this machine", "one of two families", "no address"],
)
def test_a_name_with_an_address_off_this_machine_is_exposed(addresses, resolves):
    resolves["mixed"] = addresses
    ts = transport.transport_security_for("mixed", [], [])
    assert ts.enable_dns_rebinding_protection is False


def test_an_allow_list_asks_no_resolver():
    """conftest.py fails any lookup, so this passes only without one."""
    ts = transport.transport_security_for("myhost", ["mcp:8000"], [])
    assert ts.allowed_hosts == ["mcp:8000"]


def test_a_name_is_resolved_the_way_the_bind_resolves_it(monkeypatch):
    asked: list[tuple] = []

    def getaddrinfo(host, port, **kwargs):
        asked.append((host, port, kwargs))
        return [
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fe80::1%eth0", 0, 0, 2)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.1.1", 0)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.1.1", 0)),
        ]

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    assert _RESOLVE("myhost") == ["127.0.1.1", "fe80::1"]
    assert asked == [
        ("myhost", None, {"type": socket.SOCK_STREAM, "flags": socket.AI_PASSIVE})
    ]


@pytest.mark.parametrize(
    "error", [socket.gaierror(-2, "unknown"), UnicodeError("idna")]
)
def test_a_name_nothing_resolves_has_no_address(monkeypatch, error):
    """The bind that follows reports it, the guard does not fail first."""

    def getaddrinfo(*args, **kwargs):
        raise error

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    assert _RESOLVE("no-such-host.invalid") == []


def test_transport_security_exposed_bind_disables_protection():
    ts = transport.transport_security_for("0.0.0.0", [], [])
    assert ts.enable_dns_rebinding_protection is False


def test_transport_security_explicit_allow_list_wins_even_when_exposed():
    ts = transport.transport_security_for("0.0.0.0", ["mcp:8000"], [])
    assert ts.enable_dns_rebinding_protection is True
    assert ts.allowed_hosts == ["mcp:8000"]
    # Origins are derived from the hosts when not given explicitly.
    assert ts.allowed_origins == ["http://mcp:8000", "https://mcp:8000"]


@pytest.mark.parametrize("folder", ["development", "production"])
def test_compose_takes_the_log_level_from_env(folder):
    """A literal under environment: would quietly win over the operator's .env."""
    from pathlib import Path

    path = Path(__file__).parent.parent / "containers" / folder / "compose.yaml"
    compose = path.read_text("utf-8")
    levels = re.findall(r"^ +YF_MCP_LOG_LEVEL: (.+)$", compose, re.M)
    assert levels == ["${YF_MCP_LOG_LEVEL:-INFO}"]


def _compose_guard(folder: str, env: dict[str, str]):
    """The rebinding guard ``folder``'s compose file sets up, under ``env``.

    The allow-list is read from the file and its ``${NAME:+...}`` suffixes
    resolved the way compose does: what follows ``:+``, with ``${NAME}`` in it
    filled in, when NAME is set and not empty, nothing otherwise.
    """
    from pathlib import Path

    from mcp.server.transport_security import TransportSecurityMiddleware

    path = Path(__file__).parent.parent / "containers" / folder / "compose.yaml"
    compose = path.read_text("utf-8")
    [raw] = re.findall(r'^ +YF_MCP_ALLOWED_HOSTS: "([^"]+)"$', compose, re.M)
    raw = re.sub(
        r"\$\{(\w+):\+((?:[^${}]|\$\{\1\})*)\}",
        lambda m: m[2].replace(f"${{{m[1]}}}", env[m[1]]) if env.get(m[1]) else "",
        raw,
    )
    assert "$" not in raw, f"compose interpolates more than this test: {raw}"
    ts = transport.transport_security_for("0.0.0.0", settings.split_csv(raw), [])
    assert ts.enable_dns_rebinding_protection is True
    return TransportSecurityMiddleware(ts)


def _refused(guard, host: str, origin: str | None = None) -> int | None:
    """The status the SDK's own check answers a POST with, None when it passes."""
    from starlette.requests import Request

    headers = [(b"host", host.encode()), (b"content-type", b"application/json")]
    if origin:
        headers.append((b"origin", origin.encode()))
    request = Request(
        {"type": "http", "method": "POST", "path": "/mcp", "headers": headers}
    )
    response = asyncio.run(guard.validate_request(request, is_post=True))
    return None if response is None else response.status_code


@pytest.mark.parametrize("folder", ["development", "production"])
def test_compose_keeps_the_rebinding_guard_on(folder):
    """The container binds 0.0.0.0, which alone turns the guard off.

    A page whose domain points at 127.0.0.1 could then call every tool from a
    browser on the host. Compose sets the allow-list, not as a comment, in
    both folders.
    """
    guard = _compose_guard(folder, {})
    for host in ("localhost:8000", "127.0.0.1:8000", "[::1]:8000"):
        assert _refused(guard, host) is None, host
    assert _refused(guard, "benethos-yahoo-finance-mcp:8000") is None
    assert _refused(guard, "attacker.example:8000") == 421
    assert _refused(guard, "localhost:8000", "http://localhost:8000") is None
    assert _refused(guard, "localhost:8000", "http://attacker.example:8000") == 403


def test_the_image_keeps_the_rebinding_guard_on():
    """A bare ``docker run`` binds 0.0.0.0 too, without compose's allow-list."""
    from pathlib import Path

    from mcp.server.transport_security import TransportSecurityMiddleware

    path = Path(__file__).parent.parent / "containers/images/yahoo-finance-mcp"
    dockerfile = (path / "Dockerfile").read_text("utf-8")
    [raw] = re.findall(r'^ +YF_MCP_ALLOWED_HOSTS="([^"]+)" \\$', dockerfile, re.M)
    hosts = settings.split_csv(raw)
    assert hosts == (
        "localhost:*",
        "127.0.0.1:*",
        "[::1]:*",
        "benethos-yahoo-finance-mcp:*",
    )
    guard = TransportSecurityMiddleware(
        transport.transport_security_for("0.0.0.0", hosts, [])
    )
    assert _refused(guard, "localhost:8000") is None
    assert _refused(guard, "attacker.example:8000") == 421


def test_compose_lets_the_https_domain_through():
    """Caddy keeps the client's Host, so without the domain every call gets 421."""
    guard = _compose_guard("production", {"YAHOO_FINANCE_MCP_DOMAIN": "mcp.test"})
    assert _refused(guard, "mcp.test", "https://mcp.test") is None
    # YAHOO_FINANCE_MCP_HTTPS_PORT moved Caddy, and the client's Host says so.
    assert _refused(guard, "mcp.test:8443", "https://mcp.test:8443") is None
    assert _refused(guard, "localhost:8000") is None
    assert _refused(guard, "attacker.example") == 421
    assert _refused(_compose_guard("production", {}), "mcp.test") == 421


def test_transport_security_explicit_origins_are_kept():
    ts = transport.transport_security_for("0.0.0.0", ["mcp:8000"], ["http://mcp:8000"])
    assert ts.allowed_origins == ["http://mcp:8000"]


def test_transport_security_origins_alone_derive_the_hosts():
    """Origins without hosts must not leave the Host allow-list empty.

    The SDK rejects every Host that is not on the list, so an empty list with
    protection on answered every request with HTTP 421.
    """
    ts = transport.transport_security_for(
        "0.0.0.0",
        [],
        ["https://mcp.example.com", "http://mcp.example.com", "http://localhost:*"],
    )
    assert ts.enable_dns_rebinding_protection is True
    assert ts.allowed_hosts == ["mcp.example.com", "localhost:*"]
    assert ts.allowed_origins == [
        "https://mcp.example.com",
        "http://mcp.example.com",
        "http://localhost:*",
    ]


def test_origins_alone_let_a_matching_request_through():
    """End to end through the SDK's own check, not just the settings object."""
    from mcp.server.transport_security import TransportSecurityMiddleware
    from starlette.requests import Request

    ts = transport.transport_security_for("0.0.0.0", [], ["https://mcp.example.com"])
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/mcp",
            "headers": [
                (b"host", b"mcp.example.com"),
                (b"origin", b"https://mcp.example.com"),
                (b"content-type", b"application/json"),
            ],
        }
    )
    response = asyncio.run(
        TransportSecurityMiddleware(ts).validate_request(request, is_post=True)
    )
    assert response is None


# --- what a transport says when it starts ------------------------------------

# argv, the token, and how each line of the start begins, in order.
_STARTING = "Starting Yahoo Finance MCP server {v}"
STARTS = [
    ([], None, [_STARTING + " (stdio)"]),
    (
        [],
        "invented",  # pragma: allowlist secret
        [_STARTING + " (stdio)", "YF_MCP_BEARER_TOKEN is set"],
    ),
    (
        ["--transport", "streamable-http"],
        None,
        [
            _STARTING + " (streamable-http) on http://127.0.0.1:8000/mcp",
            "No YF_MCP_BEARER_TOKEN set: anything that can reach 127.0.0.1:8000",
        ],
    ),
    (
        ["--transport", "streamable-http", "--host", "0.0.0.0", "--port", "9000"],
        "invented",  # pragma: allowlist secret
        [
            _STARTING + " (streamable-http) on http://0.0.0.0:9000/mcp",
            "Bearer token required",
        ],
    ),
    (
        ["--transport", "streamable-http", "--host", "[::1]"],
        None,
        [
            _STARTING + " (streamable-http) on http://[::1]:8000/mcp",
            "No YF_MCP_BEARER_TOKEN set: anything that can reach [::1]:8000",
        ],
    ),
    (
        ["--transport", "sse", "--path", "/yf"],
        None,
        [
            _STARTING + " (sse) on http://127.0.0.1:8000/yf",
            "The sse transport is deprecated",
            "No YF_MCP_BEARER_TOKEN set: anything that can reach 127.0.0.1:8000",
        ],
    ),
]


@pytest.mark.parametrize(("argv", "token", "starts"), STARTS)
def test_a_transport_says_what_it_starts(monkeypatch, caplog, argv, token, starts):
    """The lines are the transport's, in this order, before anything is served.
    The command line writes none of them, so it is not asked here."""
    from mcp.server.mcpserver import MCPServer

    from benethos_yahoo_finance_mcp import __version__, cli
    from benethos_yahoo_finance_mcp.server import build_server

    for name in ("YF_MCP_HOST", "YF_MCP_PORT", "YF_MCP_PATH", "YF_MCP_TRANSPORT"):
        monkeypatch.delenv(name, raising=False)
    if token is None:
        monkeypatch.delenv(settings.TOKEN_VAR, raising=False)
    else:
        monkeypatch.setenv(settings.TOKEN_VAR, token)
    # How many lines were written when the serving began.
    served: list[int] = []
    monkeypatch.setattr(
        MCPServer, "run", lambda self, **kw: served.append(len(caplog.records))
    )
    monkeypatch.setattr(
        http_transport, "serve", lambda app, **kw: served.append(len(caplog.records))
    )
    resolved = cli.parse_settings(argv)
    run = transport.run_stdio if resolved.transport == "stdio" else transport.run_http
    with caplog.at_level("INFO", logger="benethos_yahoo_finance_mcp"):
        run(build_server(resolved.transport), resolved)
    lines = [
        r.getMessage() for r in caplog.records if r.name == "benethos_yahoo_finance_mcp"
    ]
    assert len(lines) == len(starts), lines
    for line, start in zip(lines, starts, strict=True):
        assert line.startswith(start.format(v=__version__)), line
    assert served == [len(starts)]
