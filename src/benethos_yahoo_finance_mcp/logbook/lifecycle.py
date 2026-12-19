"""Start and stop: what is served, how the port is guarded, what was ignored."""

from __future__ import annotations

import logging

from ._describe import PACKAGE

_log = logging.getLogger(PACKAGE)


def setting_ignored(variable: str, value: str) -> None:
    """An environment value that could not be used, replaced by its default.

    A TTL variable of no cached kind is not used at all. The value is quoted:
    these are ports under stdio, the cache switch, levels, sizes and TTLs,
    and the token is never among them, since any value is a valid token.
    """
    _log.warning("Ignoring invalid %s: %r", variable, value)


def starting_stdio(version: str) -> None:
    _log.info("Starting Yahoo Finance MCP server %s (stdio)", version)


def token_ignored_under_stdio(variable: str) -> None:
    _log.warning(
        "%s is set, but stdio has no port for anyone to reach. The client owns "
        "this process, so the token is ignored.",
        variable,
    )


def _authority(host: str, port: int) -> str:
    """``host:port`` as a URL writes it, an IPv6 address in brackets."""
    name = host.strip("[]")
    return f"[{name}]:{port}" if ":" in name else f"{name}:{port}"


def starting_http(
    version: str, transport: str, host: str, port: int, path: str
) -> None:
    _log.info(
        "Starting Yahoo Finance MCP server %s (%s) on http://%s%s",
        version,
        transport,
        _authority(host, port),
        path,
    )


def sse_deprecated(path: str) -> None:
    _log.warning(
        "The sse transport is deprecated by the MCP specification and stays, "
        "deprecated, for as long as the MCP SDK serves it. Serve "
        "streamable-http instead, which clients reach on %s.",
        path,
    )


def port_unguarded(variable: str, host: str, port: int) -> None:
    _log.warning(
        "No %s set: anything that can reach %s can call every tool. That is "
        "fine for a loopback bind on your own machine and is not fine anywhere "
        "else.",
        variable,
        _authority(host, port),
    )


def token_required() -> None:
    _log.info("Bearer token required: requests without it get HTTP 401.")


def interrupted() -> None:
    _log.info("Stopped by an interrupt")
