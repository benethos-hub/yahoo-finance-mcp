"""Everything this server can be configured with, resolved once.

A setting comes from a command-line flag, a ``YF_MCP_*`` environment variable,
or its default, in that order of precedence. :func:`load_settings` is the one
place that reads the environment, and every other module gets its values from
the :class:`Settings` it returns.

This module stands on nothing else in the package, so it cannot log. A value it
has to throw away is recorded in :attr:`Settings.ignored` instead, and the
caller reports it once logging is set up, which needs the log level resolved
here first.
"""

from __future__ import annotations

import math
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar
from urllib.parse import urlsplit

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
TRANSPORTS = ("stdio", "streamable-http", "sse")
# Where streamable-http serves without --path, read by the SSE warning too.
STREAMABLE_HTTP_PATH = "/mcp"
# Where sse serves without --path.
SSE_PATH = "/sse"

# There is deliberately no command-line flag for the token. An argument is
# visible in the process list to every other user on the machine and lands in
# shell history, and neither is where a secret belongs.
TOKEN_VAR = "YF_MCP_BEARER_TOKEN"

# Default time-to-live per tool category, in seconds. Tuned to the volatility of
# each data type: quotes change constantly, fundamentals rarely. Each category
# is one ``@cache.cached("<category>")`` in the yahoo package, and each can be
# overridden with ``YF_MCP_CACHE_TTL_<CATEGORY>`` or ``--cache-ttl``.
DEFAULT_TTLS: dict[str, float] = {
    "search": 3600,
    "quote": 30,
    "quotes": 30,
    "history": 600,
    "company_info": 6 * 3600,
    "financials": 24 * 3600,
    "dividends": 6 * 3600,
    "news": 600,
    "recommendations": 6 * 3600,
    "options": 600,
    "earnings": 6 * 3600,
    "estimates": 6 * 3600,
    "upgrades_downgrades": 6 * 3600,
    "holders": 24 * 3600,
    "insider_activity": 6 * 3600,
    "sec_filings": 6 * 3600,
    "calendar": 6 * 3600,
    "shares": 24 * 3600,
    "fund_data": 24 * 3600,
    "sector": 24 * 3600,
    "industry": 24 * 3600,
    # Index prices move constantly, the open/closed status changes twice a day.
    "market": 60,
    # A screen ranks thousands of stocks by figures that move with the price.
    "screen": 600,
}

# The start of the variable that overrides one category's TTL.
_TTL_PREFIX = "YF_MCP_CACHE_TTL_"

# How many entries the result cache keeps at most. The TTLs bound how long an
# entry lives, not how many there are, and over HTTP a caller decides how many
# distinct keys arrive within one TTL.
CACHE_MAX_ENTRIES = 10_000

# What a parser of an environment value returns, and so the value it resolves to.
_T = TypeVar("_T")

_FALSY = {"0", "false", "no", "off", ""}
_TRUTHY = {"1", "true", "yes", "on"}


# How an origin starts whose authority is the Host a browser sends. Any other
# scheme, a browser extension's, carries an id there.
_WEB_SCHEMES = ("http://", "https://")


class SettingsError(ValueError):
    """A value that cannot be used, from a flag, or from the environment where
    ignoring it would change what the server guards or where it listens
    (transport, port, path, origins, hosts, cache directory). The message is
    written for the user."""


@dataclass(frozen=True)
class Settings:
    """The resolved configuration. The defaults are what a bare start gets."""

    transport: str = "stdio"
    host: str = "127.0.0.1"
    port: int = 8000
    # ``None`` means the transport's own default, see :attr:`http_path`.
    path: str | None = None
    allowed_hosts: tuple[str, ...] = ()
    allowed_origins: tuple[str, ...] = ()
    log_level: str = "INFO"
    cache_enabled: bool = False
    # Resolved only when the cache is on: finding the platform default can
    # fail on a machine without a home directory, and a server that does not
    # cache has no reason to look.
    cache_dir: Path | None = None
    cache_ttls: Mapping[str, float] = field(default_factory=lambda: dict(DEFAULT_TTLS))
    cache_max_entries: int = CACHE_MAX_ENTRIES
    # Out of repr, so a Settings that ends up in a log line or a traceback
    # does not carry the secret with it.
    bearer_token: str | None = field(default=None, repr=False)
    # ``(variable, value)`` for every environment value that was unusable and
    # replaced by its default, and for a ``YF_MCP_CACHE_TTL_<NAME>`` whose name
    # is no cached kind of data, which is not used at all.
    ignored: tuple[tuple[str, str], ...] = ()

    @property
    def http_path(self) -> str:
        """The URL path an HTTP transport serves on, defaulted per transport."""
        if self.path:
            return self.path
        return SSE_PATH if self.transport == "sse" else STREAMABLE_HTTP_PATH


def load_settings(
    flags: Mapping[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Resolve every setting: flag first, then environment, then default.

    ``flags`` maps a setting to the value given on the command line, with
    ``None`` (or a missing key) for a flag that was not given. ``cache_ttl``
    takes the raw ``<NAME>=<SECONDS>`` items. Raises :class:`SettingsError`
    for a value that cannot be used, from a flag, or from the environment
    where ignoring it would change what the server guards or where it listens
    (transport, port, path, origins, hosts, cache directory). The port and an
    origin list with no http or https origin stop an HTTP start only. Any other
    unusable environment value falls back to the default and is recorded in
    :attr:`Settings.ignored`, because a variable set somewhere out of sight
    should not stop the server.
    """
    flags = flags or {}
    env = os.environ if environ is None else environ
    ignored: list[tuple[str, str]] = []

    def given(name: str) -> Any:
        return flags.get(name)

    def from_env(var: str, parse: Callable[[str], _T], default: _T) -> _T:
        raw = env.get(var)
        if raw is None:
            return default
        try:
            return parse(raw)
        except ValueError:
            ignored.append((var, raw))
            return default

    transport = given("transport") or from_env(
        "YF_MCP_TRANSPORT", _choice(TRANSPORTS, str.lower), Settings.transport
    )
    # The transport cannot fall back: it says where the server listens, and in
    # the image an unusable value started stdio, which ended at once on the
    # closed stdin, and the container restarted it in a silent loop. Whether
    # an HTTP start was meant cannot be told from the value, so every start
    # stops.
    for variable, raw in ignored:
        if variable == "YF_MCP_TRANSPORT":
            raise SettingsError(
                f"YF_MCP_TRANSPORT must be one of {', '.join(TRANSPORTS)}, got {raw!r}"
            )
    log_level = given("log_level") or from_env(
        "YF_MCP_LOG_LEVEL", _choice(LOG_LEVELS, str.upper), Settings.log_level
    )
    port = given("port")
    if port is None:
        port = from_env("YF_MCP_PORT", _port, Settings.port)

    cache_enabled = given("cache")
    if cache_enabled is None:
        cache_enabled = from_env("YF_MCP_CACHE", _switch, False)
    cache_dir_raw = given("cache_dir") or env.get("YF_MCP_CACHE_DIR")
    cache_dir: Path | None = Path(cache_dir_raw) if cache_dir_raw else None
    if cache_enabled and cache_dir is None:
        try:
            cache_dir = default_cache_dir(env)
        except RuntimeError:
            raise SettingsError(
                "the cache is on, but there is no home directory to keep it in. "
                "Set YF_MCP_CACHE_DIR or --cache-dir."
            ) from None

    cache_max_entries = given("cache_max_entries")
    if cache_max_entries is None:
        cache_max_entries = from_env(
            "YF_MCP_CACHE_MAX_ENTRIES", _positive_int, CACHE_MAX_ENTRIES
        )
    elif cache_max_entries < 1:
        raise SettingsError(
            f"invalid --cache-max-entries {cache_max_entries}, expected at least 1"
        )

    ttls = dict(DEFAULT_TTLS)
    for name in DEFAULT_TTLS:
        ttls[name] = from_env(f"{_TTL_PREFIX}{name.upper()}", _seconds, ttls[name])
    # A misspelt name would otherwise vanish without a trace, while the same
    # name given to --cache-ttl stops the start.
    known = {f"{_TTL_PREFIX}{name.upper()}" for name in DEFAULT_TTLS}
    ignored.extend(
        (var, env[var])
        for var in sorted(env)
        if var.startswith(_TTL_PREFIX) and var not in known
    )
    ttls.update(parse_ttl_items(given("cache_ttl") or ()))

    settings = Settings(
        transport=transport,
        host=_bind_host(given("host") or env.get("YF_MCP_HOST")),
        port=port,
        path=given("path") or env.get("YF_MCP_PATH") or None,
        allowed_hosts=split_csv(
            given("allowed_hosts") or env.get("YF_MCP_ALLOWED_HOSTS")
        ),
        allowed_origins=origins_from(
            given("allowed_origins") or env.get("YF_MCP_ALLOWED_ORIGINS")
        ),
        log_level=log_level,
        cache_enabled=bool(cache_enabled),
        cache_dir=cache_dir,
        cache_ttls=ttls,
        cache_max_entries=cache_max_entries,
        bearer_token=token_from(env),
        ignored=tuple(ignored),
    )
    # Of the values from_env parses, the transport and the port do not fall
    # back, the transport above. The port: a server that silently moved to
    # 8000 would listen on the wrong port, and
    # the image's healthcheck, which reads the same variable, would fail for
    # good. Only an HTTP transport binds it, so stdio does not trip over a
    # stray value and only records it.
    if settings.transport != "stdio":
        for variable, raw in ignored:
            if variable == "YF_MCP_PORT":
                raise SettingsError(
                    "YF_MCP_PORT must be a whole number between 1 and 65535, "
                    f"got {raw!r}"
                )
    # An environment value out of range is recorded above with the rest.
    if (
        settings.transport != "stdio"
        and given("port") is not None
        and not 1 <= settings.port <= 65535
    ):
        raise SettingsError(f"--port must be between 1 and 65535, got {settings.port}")
    # The SDK takes a host as it is, with :* at the end for any port, and
    # nothing else as a wildcard. "*" was a Host no client sends, so every
    # request got 421. It stops every start, as a malformed origin does.
    for allowed in settings.allowed_hosts:
        if _wildcard_host(allowed):
            raise SettingsError(
                f"invalid allowed host {allowed!r} in --allowed-hosts or "
                "YF_MCP_ALLOWED_HOSTS, a host takes no wildcard, list each "
                "host. Only the port may be :*, localhost:* for instance. To "
                "accept any Host, leave both lists empty, an exposed bind "
                "such as 0.0.0.0 then has the guard off"
            )
        # A Host header is a name and a port, nothing else. A scheme, a path or
        # no name at all is a Host no client sends, so every request got 421.
        if _not_a_host(allowed):
            raise SettingsError(
                f"invalid allowed host {allowed!r} in --allowed-hosts or "
                "YF_MCP_ALLOWED_HOSTS, expected host[:port] such as "
                "localhost:8000, without a scheme or a path"
            )
    # Starlette asserts on a route path without a leading slash, which ended
    # the server with an AssertionError after its start line.
    if settings.path is not None and not settings.path.startswith("/"):
        raise SettingsError(
            f"--path or YF_MCP_PATH must start with '/', got {settings.path!r}"
        )
    # The origin of a browser extension, moz-extension://* say, names no host
    # a client sends, so no Host list can be derived from it, and the guard
    # would refuse every request with 421. The same rule the transport
    # derives its hosts with, so the two cannot drift apart.
    if (
        settings.transport != "stdio"
        and settings.allowed_origins
        and not settings.allowed_hosts
        and not hosts_from_origins(settings.allowed_origins)
    ):
        raise SettingsError(
            "--allowed-origins or YF_MCP_ALLOWED_ORIGINS names no http or https "
            "origin, so no Host can be derived from it. Set --allowed-hosts or "
            "YF_MCP_ALLOWED_HOSTS as well, to localhost:* for instance"
        )
    return settings


def _choice(
    allowed: tuple[str, ...], normalize: Callable[[str], str]
) -> Callable[[str], str]:
    """A parser that accepts one of ``allowed`` after ``normalize``."""

    def parse(raw: str) -> str:
        value = normalize(raw.strip())
        if value not in allowed:
            raise ValueError(raw)
        return str(value)

    return parse


def _port(raw: str) -> int:
    """A port to bind, a whole number from 1 to 65535."""
    value = int(raw)
    if not 1 <= value <= 65535:
        raise ValueError(raw)
    return value


def _positive_int(raw: str) -> int:
    value = int(raw)
    if value < 1:
        raise ValueError(raw)
    return value


def _seconds(raw: str) -> float:
    """A TTL: a finite number of seconds, zero or more.

    ``float`` alone takes ``nan``, ``inf`` and negative values. A nan TTL made
    every write fail with an IntegrityError, inf kept entries for ever.
    """
    value = float(raw)
    if not math.isfinite(value) or value < 0:
        raise ValueError(raw)
    return value


def _switch(raw: str) -> bool:
    """On or off, in the few words either takes, in any case.

    Any other word is unusable and not a yes: ``disabled`` or a misspelt
    ``flase`` turned the cache on, which wrote the file its operator meant
    to forbid.
    """
    word = raw.strip().lower()
    if word in _TRUTHY:
        return True
    if word in _FALSY:
        return False
    raise ValueError(raw)


def split_csv(value: str | None) -> tuple[str, ...]:
    """Split a comma-separated option value into a clean tuple of items."""
    if not value:
        return ()
    return tuple(item.strip() for item in value.split(",") if item.strip())


def parse_ttl_items(items: Any) -> dict[str, float]:
    """Parse ``<NAME>=<SECONDS>`` ``--cache-ttl`` items into a mapping."""
    overrides: dict[str, float] = {}
    for item in items:
        name, sep, raw = item.partition("=")
        name = name.strip().lower()
        if not sep or name not in DEFAULT_TTLS:
            raise SettingsError(
                f"invalid --cache-ttl {item!r}, expected <NAME>=<SECONDS> with <NAME> "
                f"one of {', '.join(DEFAULT_TTLS)}"
            )
        try:
            overrides[name] = _seconds(raw)
        except ValueError:
            raise SettingsError(
                f"invalid --cache-ttl seconds in {item!r}, expected a finite "
                "number of 0 or more"
            ) from None
    return overrides


def origins_from(value: str | None) -> tuple[str, ...]:
    """The allowed origins, each a scheme and a host, without a final slash.

    A browser sends ``Origin`` as ``scheme://host[:port]`` and nothing more.
    An origin without a scheme left the derived host list empty while the
    guard stayed on, so every client got HTTP 421, and one with a final slash
    never matched, so every browser got 403. A final slash is dropped, and an
    origin without scheme or host, or with anything beyond them (a path, a
    query, a fragment, a user name), stops the start: ignoring the whole list
    would switch the guard off for an exposed bind, which is worse. It comes
    from ``--allowed-origins`` or ``YF_MCP_ALLOWED_ORIGINS``, and the message
    names both. An http or https origin without a host, ``http://:8000``
    say, stops the start, since it derived the host ``:8000`` no client
    sends. One with a ``*`` in its host stops the
    start too: the SDK takes only ``:*`` at the end for any port, so
    ``http://*`` derived the host ``*`` and every request got 421.
    """
    origins = []
    for item in split_csv(value):
        origin = item.rstrip("/")
        malformed = SettingsError(
            f"invalid allowed origin {item!r} in --allowed-origins or "
            "YF_MCP_ALLOWED_ORIGINS, expected scheme://host[:port] in lower "
            "case such as http://localhost:8000"
        )
        try:
            parts = urlsplit(origin)
        except ValueError:
            # An unbalanced bracket of an IPv6 address, http://[::1 say.
            raise malformed from None
        if origin != f"{parts.scheme}://{parts.netloc}" or "@" in parts.netloc:
            raise malformed
        if origin.startswith(_WEB_SCHEMES) and not parts.hostname:
            raise SettingsError(
                f"invalid allowed origin {item!r} in --allowed-origins or "
                "YF_MCP_ALLOWED_ORIGINS, it names no host. Expected "
                "scheme://host[:port] such as http://localhost:8000"
            )
        if origin.startswith(_WEB_SCHEMES) and _wildcard_host(parts.netloc):
            raise SettingsError(
                f"invalid allowed origin {item!r} in --allowed-origins or "
                "YF_MCP_ALLOWED_ORIGINS, an http or https origin takes no "
                "wildcard host, list each origin. Only the port may be :*"
            )
        origins.append(origin)
    return tuple(origins)


def hosts_from_origins(origins: Sequence[str]) -> list[str]:
    """The Host header values the given origins imply, in order, deduplicated.

    An origin's authority is exactly what a browser at that origin sends as
    ``Host``, including a ``:*`` port wildcard, which the SDK understands in
    both lists. That holds for http and https only: the origin of a browser
    extension, ``moz-extension://*`` say, carries an id or a wildcard there
    and gives no host.
    """
    hosts: list[str] = []
    for origin in origins:
        if not origin.startswith(_WEB_SCHEMES):
            continue
        netloc = urlsplit(origin).netloc
        if netloc and netloc not in hosts:
            hosts.append(netloc)
    return hosts


def _bind_host(value: str | None) -> str:
    """The address to bind, an IPv6 address without the brackets of a URL.

    ``[::1]`` is how a URL writes it, but the resolver under Linux knows no
    such name, so uvicorn failed after the start lines while Windows bound
    it. The guard puts the brackets back for the Host it allows.
    """
    host = (value or "").strip() or Settings.host
    if host.startswith("[") and host.endswith("]"):
        return host[1:-1]
    return host


def _not_a_host(host: str) -> bool:
    """Whether ``host`` cannot be a Host header: no name before its port, or a
    scheme, a path, a user name or a blank in it."""
    return (
        host.startswith(":")
        or any(c in host for c in "/@")
        or any(c.isspace() for c in host)
    )


def _wildcard_host(host: str) -> bool:
    """Whether a ``*`` stands in ``host`` beyond a ``:*`` for any port."""
    return "*" in host.removesuffix(":*")


def token_from(environ: Mapping[str, str]) -> str | None:
    """The configured bearer token, or ``None`` when the port is left unguarded.

    An empty or blank value counts as unset rather than as a token nobody can
    guess, because ``YF_MCP_BEARER_TOKEN=`` in a Compose file or a shell profile
    reads as "off" to everyone who writes it.
    """
    return (environ.get(TOKEN_VAR) or "").strip() or None


def default_cache_dir(environ: Mapping[str, str] | None = None) -> Path:
    """The OS user cache directory for this app.

    Follows the platform convention. On Windows without ``LOCALAPPDATA`` it is
    the same place under the home directory. It used to be the system temp
    directory, which every user shares, and another user could leave a cache
    file there whose contents were then served as tool results. Raises
    ``RuntimeError`` when there is no home directory either.
    """
    env = os.environ if environ is None else environ
    if sys.platform == "win32":
        base = env.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Caches")
    else:
        base = env.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "benethos-yahoo-finance-mcp"
