"""Serving the tools over HTTP, and the two guards in front of them.

stdio needs none of this. The client starts the server as its own child process
and nothing else can talk to it. A port is different: anything that can route to
it can call every tool. Two independent checks sit at that port. The SDK's
DNS-rebinding guard compares the ``Host`` and ``Origin`` headers against an
allow-list, see :func:`transport_security_for`, and the optional bearer guard
here asks the caller for a token.

The bearer guard is a **single shared secret** compared in constant time, not
an OAuth flow. This server speaks for nobody and has no user to authorize — the
question is only whether the caller is expected. It is **optional**, because the
ordinary case is a server bound to the loopback address on the machine that uses
it, where a token protects against nothing. Set ``YF_MCP_BEARER_TOKEN`` and
every HTTP request has to carry it.

A token does not make a port safe to publish on a network. The data here is
public and read-only, so the realistic threat is somebody spending your rate
limit at Yahoo, not reading something private. For anything beyond a trusted
network, put a reverse proxy with real authentication in front.
"""

from __future__ import annotations

import hmac
import ipaddress
import socket
from collections.abc import Sequence
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from mcp.server.transport_security import TransportSecuritySettings

from .. import __version__
from ..logbook import access, lifecycle
from ..settings import TOKEN_VAR, WEB_SCHEMES

if TYPE_CHECKING:  # pragma: no cover - imported for typing only
    from mcp.server.mcpserver import MCPServer
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

    from ..settings import Settings


def _resolve(name: str) -> list[str]:
    """The addresses a bind to ``name`` listens on, none when it has none.

    Asked the way the event loop asks before it binds, so the answer is the
    one the bind gets. A name nothing resolves gives no address here, and
    the bind that follows reports it.
    """
    try:
        found = socket.getaddrinfo(
            name, None, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE
        )
    except (OSError, UnicodeError):
        return []
    # An IPv6 address may carry its interface after a "%".
    return sorted({str(info[4][0]).partition("%")[0] for info in found})


def _loopback_bind(host: str) -> list[str] | None:
    """The addresses binding ``host`` listens on when each of them keeps the
    server on this machine, and ``None`` for an exposed bind.

    Decided by address, not by spelling: ``LOCALHOST``, ``127.0.0.2`` and
    ``[::1]`` are loopback as much as ``127.0.0.1``, and each used to count
    as an exposed bind, which turned the DNS-rebinding guard off. So did
    ``localhost.``, the fully qualified spelling, whose trailing dot is
    dropped. An empty host counts too, so it errs towards keeping the guard
    on. Any other name is resolved: the machine's own name, which Debian's
    hosts file points at 127.0.1.1, binds loopback, and so do the short
    spellings a Linux resolver reads as an address, ``127.1`` or
    ``2130706433``. A name with one address off this machine is exposed.
    An address needs no lookup and gives an empty list.
    """
    name = host.strip().strip("[]").lower().removesuffix(".")
    if name in ("", "localhost"):
        return []
    try:
        return [] if ipaddress.ip_address(name).is_loopback else None
    except ValueError:
        pass
    addresses = _resolve(name)
    if addresses and all(ipaddress.ip_address(a).is_loopback for a in addresses):
        return addresses
    return None


def _hosts_from_origins(origins: Sequence[str]) -> list[str]:
    """The Host header values the given origins imply, in order, deduplicated.

    An origin's authority is exactly what a browser at that origin sends as
    ``Host``, including a ``:*`` port wildcard, which the SDK understands in
    both lists. That holds for http and https only: the origin of a browser
    extension, ``moz-extension://*`` say, carries an id or a wildcard there
    and gives no host.
    """
    hosts: list[str] = []
    for origin in origins:
        if not origin.startswith(WEB_SCHEMES):
            continue
        netloc = urlsplit(origin).netloc
        if netloc and netloc not in hosts:
            hosts.append(netloc)
    return hosts


def transport_security_for(
    host: str, allowed_hosts: Sequence[str], allowed_origins: Sequence[str]
) -> TransportSecuritySettings:
    """Compute the transport security policy for the host the server binds.

    The SDK defaults this to a localhost-only allow-list. Left alone, an HTTP
    transport bound to a non-localhost host would reject every remote client
    with HTTP 421 ("Invalid Host header"), which is exactly what containers and
    gateways run into. Derive it from the host actually being bound:

    - An explicit allow-list always wins: enable protection with those values.
      Either list is derived from the other when only one is given.
    - A localhost bind keeps the protective localhost defaults, each with and
      without a port, and the address it binds when that is another, such
      as 127.0.0.2, so the server answers on the address it listens on.
    - A deliberately exposed bind (e.g. 0.0.0.0) with no allow-list turns
      DNS-rebinding protection off, mirroring the SDK's own default for a
      non-localhost bind.

    The hosts have to be derived, not left empty. With protection on, the SDK
    checks the Host header of every request against the list, and an empty
    list matches nothing: origins alone used to lock out every client with
    HTTP 421, the browser the origins were meant for included.
    """
    if allowed_hosts or allowed_origins:
        origins = list(allowed_origins) or [
            f"{scheme}://{h}" for h in allowed_hosts for scheme in ("http", "https")
        ]
        hosts = list(allowed_hosts) or _hosts_from_origins(allowed_origins)
        return TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=hosts,
            allowed_origins=origins,
        )
    resolved = _loopback_bind(host)
    if resolved is not None:
        names = ["127.0.0.1", "localhost", "[::1]"]
        # The host as it was given, and the addresses a name stands for: a
        # client may use either, and the server listens on the addresses.
        for bound in [host.strip().strip("[]").lower(), *resolved]:
            if ":" in bound:
                bound = f"[{bound}]"
            if bound and bound not in names:
                names.append(bound)
        # With a port and without one: on port 80 a client sends no port, and
        # the SDK matches a pattern without ":*" exactly.
        return TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[f"{n}:*" for n in names] + names,
            allowed_origins=[f"http://{n}:*" for n in names]
            + [f"http://{n}" for n in names],
        )
    return TransportSecuritySettings(enable_dns_rebinding_protection=False)


def bearer_middleware(app: ASGIApp, token: str) -> ASGIApp:
    """Wrap an ASGI app so every HTTP request must carry the bearer token.

    The lifespan scope passes through untouched, because swallowing it would
    leave the session manager unstarted and the server answering nothing at
    all. It is the only scope that does. The SDK serves no WebSocket route
    today, but a guard that waves through every scope it was not written for
    would open the door the day one appears, so anything else is refused: a
    WebSocket handshake is closed with 1008 (policy violation) before it is
    accepted, and an unknown scope type gets no answer at all.
    """
    expected = token.encode()

    async def guarded(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            return

        headers = dict(scope.get("headers") or [])
        scheme, _, provided = headers.get(b"authorization", b"").partition(b" ")
        # The scheme is case-insensitive per RFC 7235 and is not a secret, so
        # only the token itself needs the constant-time comparison.
        if scheme.lower() != b"bearer" or not hmac.compare_digest(
            provided.strip(), expected
        ):
            await _unauthorized(send)
            return

        await app(scope, receive, send)

    return guarded


def single_response(app: ASGIApp) -> ASGIApp:
    """Wrap the SSE app so a request is answered once, however often it tries.

    The SDK's SSE endpoint returns an empty response after its stream has
    ended, and Starlette sends it as a second answer to the same request.
    When the server stops with a stream still open, on Ctrl+C or a container
    stop, uvicorn refuses that second answer and logs a traceback as an
    "Exception in ASGI application". The client has its stream closed
    cleanly either way. This drops a second ``http.response.start`` and
    everything sent after the closing body. Other scopes, the lifespan
    included, pass through untouched.

    https://github.com/modelcontextprotocol/python-sdk/issues/883 tracks it.
    Once the SDK's endpoint stops answering twice, this can go. Streamable
    HTTP answers once and is not wrapped.
    """

    async def once(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await app(scope, receive, send)
            return
        started = finished = False

        async def send_once(message: Message) -> None:
            nonlocal started, finished
            if finished:
                return
            if message["type"] == "http.response.start":
                if started:
                    return
                started = True
            elif message["type"] == "http.response.body" and not message.get(
                "more_body", False
            ):
                finished = True
            await send(message)

        await app(scope, receive, send_once)

    return once


async def _unauthorized(send: Send) -> None:
    """A 401 that says how to authenticate and nothing else.

    No hint about whether a token was sent, whether it was close, or what this
    server is. An unauthenticated caller learns only that it needs a token.
    """
    await send(
        {
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"www-authenticate", b"Bearer"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": b'{"error":"unauthorized"}'})


def http_app(
    server: MCPServer,
    *,
    transport: str,
    path: str,
    host: str,
    transport_security: TransportSecuritySettings,
    token: str | None,
) -> ASGIApp:
    """The ASGI app to serve, with the bearer guard in front when there is one.

    The sse app is wrapped in :func:`single_response`, so each request gets
    one answer. The bearer guard goes around either app the same way and is
    the only difference a token makes, so the guarded path is not a second,
    less-travelled variant of the unguarded one.
    """
    if transport == "sse":
        app: ASGIApp = single_response(
            server.sse_app(
                sse_path=path,
                transport_security=transport_security,
                host=host,
            )
        )
    else:
        app = server.streamable_http_app(
            streamable_http_path=path,
            transport_security=transport_security,
            host=host,
        )
    if token is None:
        return app
    return bearer_middleware(app, token)


def run_http(server: MCPServer, settings: Settings) -> None:
    """Say what is starting, build the app the settings describe and serve it
    until interrupted. The lines come first, so a start that fails while the
    app is built has already said what it was starting."""
    lifecycle.starting_http(
        __version__,
        settings.transport,
        settings.host,
        settings.port,
        settings.http_path,
    )
    if settings.transport == "sse":
        # A path that was set carries over to streamable-http, the default
        # does not: /sse becomes /mcp.
        lifecycle.sse_deprecated(settings.path or "/mcp")
    if settings.bearer_token is None:
        lifecycle.port_unguarded(TOKEN_VAR, settings.host, settings.port)
    else:
        lifecycle.token_required()
    app = http_app(
        server,
        transport=settings.transport,
        path=settings.http_path,
        host=settings.host,
        transport_security=transport_security_for(
            settings.host, settings.allowed_hosts, settings.allowed_origins
        ),
        token=settings.bearer_token,
    )
    serve(app, host=settings.host, port=settings.port)


def serve(app: ASGIApp, *, host: str, port: int) -> None:
    """Serve the app over HTTP until interrupted.

    The SDK's own runner builds the app and starts uvicorn in one step, which
    leaves nowhere to put the guard. This does the same two things with the
    wrapper in between. uvicorn's log goes where the logbook sends it.

    uvicorn believes ``X-Forwarded-For`` from a loopback peer by default, which
    on the default bind is every peer. This server trusts no forwarded header,
    so that is off.
    """
    # Imported where it is used. It saves stdio nothing: the SDK imports
    # sse_starlette, which imports uvicorn, so it is loaded either way.
    import uvicorn

    uvicorn.Server(
        uvicorn.Config(
            app,
            host=host,
            port=port,
            proxy_headers=False,
            **access.uvicorn_options(),
        )
    ).run()
