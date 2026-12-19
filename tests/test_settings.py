"""Unit tests for resolving the configuration: flag, then environment, then default."""

from __future__ import annotations

from pathlib import Path

import pytest

from benethos_yahoo_finance_mcp import settings
from benethos_yahoo_finance_mcp.settings import (
    CACHE_MAX_ENTRIES,
    DEFAULT_TTLS,
    TOKEN_VAR,
    Settings,
    SettingsError,
    load_settings,
)
from benethos_yahoo_finance_mcp.transport.http import transport_security_for


def test_a_bare_start_gets_the_dataclass_defaults():
    assert load_settings({}, {}) == Settings()


def test_the_flag_wins_over_the_environment():
    env = {"YF_MCP_TRANSPORT": "sse", "YF_MCP_PORT": "9000", "YF_MCP_HOST": "a"}
    resolved = load_settings({"transport": "streamable-http", "port": 8123}, env)
    assert resolved.transport == "streamable-http"
    assert resolved.port == 8123
    assert resolved.host == "a"


@pytest.mark.parametrize(
    ("flag", "variable", "flag_value", "env_value", "attr"),
    [
        ("host", "YF_MCP_HOST", "127.0.0.1", "0.0.0.0", "host"),
        ("path", "YF_MCP_PATH", "/flag", "/env", "path"),
        (
            "allowed_hosts",
            "YF_MCP_ALLOWED_HOSTS",
            "flag.example:*",
            "env.example:*",
            "allowed_hosts",
        ),
        (
            "allowed_origins",
            "YF_MCP_ALLOWED_ORIGINS",
            "https://flag.example",
            "https://env.example",
            "allowed_origins",
        ),
        ("log_level", "YF_MCP_LOG_LEVEL", "DEBUG", "ERROR", "log_level"),
    ],
    ids=["host", "path", "allowed_hosts", "allowed_origins", "log_level"],
)
def test_each_flag_wins_over_its_environment_variable(
    flag, variable, flag_value, env_value, attr
):
    """A Compose .env must not overrule --allowed-hosts without a word."""
    both = load_settings({flag: flag_value}, {variable: env_value})
    resolved = getattr(both, attr)
    assert resolved == getattr(load_settings({flag: flag_value}, {}), attr)
    assert resolved != getattr(load_settings({}, {variable: env_value}), attr)


def test_a_port_of_zero_on_the_command_line_is_given_not_missing():
    assert load_settings({"port": 0}, {"YF_MCP_PORT": "9000"}).port == 0


class TestCacheSwitch:
    def test_off_unless_set(self):
        assert load_settings({}, {}).cache_enabled is False

    @pytest.mark.parametrize("raw", ["0", "off", "false", "no", ""])
    def test_falsy_values_keep_it_off(self, raw):
        assert load_settings({}, {"YF_MCP_CACHE": raw}).cache_enabled is False

    @pytest.mark.parametrize("raw", ["1", "true", "YES", " on "])
    def test_a_truthy_value_turns_it_on(self, tmp_path, raw):
        env = {"YF_MCP_CACHE": raw, "YF_MCP_CACHE_DIR": str(tmp_path)}
        resolved = load_settings({}, env)
        assert resolved.cache_enabled is True
        assert resolved.ignored == ()

    @pytest.mark.parametrize("raw", ["disabled", "nein", "flase", "2"])
    def test_any_other_word_keeps_it_off_and_is_named(self, tmp_path, raw):
        """A word that means off, or a typo, wrote the file it meant to forbid."""
        env = {"YF_MCP_CACHE": raw, "YF_MCP_CACHE_DIR": str(tmp_path)}
        resolved = load_settings({}, env)
        assert resolved.cache_enabled is False
        assert resolved.ignored == (("YF_MCP_CACHE", raw),)

    def test_no_cache_on_the_command_line_wins(self):
        assert (
            load_settings({"cache": False}, {"YF_MCP_CACHE": "1"}).cache_enabled
            is False
        )


class TestCacheDir:
    def test_the_environment_names_it(self, tmp_path):
        env = {"YF_MCP_CACHE": "1", "YF_MCP_CACHE_DIR": str(tmp_path)}
        assert load_settings({}, env).cache_dir == tmp_path

    def test_the_flag_wins(self, tmp_path):
        flags = {"cache": True, "cache_dir": str(tmp_path / "flag")}
        env = {"YF_MCP_CACHE_DIR": str(tmp_path / "env")}
        assert load_settings(flags, env).cache_dir == tmp_path / "flag"

    def test_not_looked_up_while_the_cache_is_off(self, monkeypatch):
        """Finding the platform default can fail without a home directory.

        A server that does not cache must not trip over that.
        """

        def no_home() -> Path:
            raise RuntimeError("Could not determine home directory.")

        monkeypatch.setattr(settings.Path, "home", staticmethod(no_home))
        monkeypatch.setattr(settings.sys, "platform", "linux")
        assert load_settings({}, {}).cache_dir is None

    def test_windows_without_localappdata_stays_under_home(self, monkeypatch, tmp_path):
        """Not the shared temp directory, where another user could plant a file."""
        monkeypatch.setattr(settings.sys, "platform", "win32")
        monkeypatch.setattr(settings.Path, "home", staticmethod(lambda: tmp_path))
        cache_dir = load_settings({}, {"YF_MCP_CACHE": "1"}).cache_dir
        assert (
            cache_dir == tmp_path / "AppData" / "Local" / "benethos-yahoo-finance-mcp"
        )

    def test_no_home_with_the_cache_on_says_what_to_set(self, monkeypatch):
        def no_home() -> Path:
            raise RuntimeError("Could not determine home directory.")

        monkeypatch.setattr(settings.Path, "home", staticmethod(no_home))
        monkeypatch.setattr(settings.sys, "platform", "linux")
        with pytest.raises(SettingsError, match="YF_MCP_CACHE_DIR"):
            load_settings({}, {"YF_MCP_CACHE": "1"})

    def test_the_platform_default_when_on(self, monkeypatch, tmp_path):
        monkeypatch.setattr(settings.sys, "platform", "linux")
        env = {"YF_MCP_CACHE": "1", "XDG_CACHE_HOME": str(tmp_path)}
        assert (
            load_settings({}, env).cache_dir == tmp_path / "benethos-yahoo-finance-mcp"
        )


class TestTtls:
    def test_defaults_when_nothing_is_set(self):
        assert load_settings({}, {}).cache_ttls == DEFAULT_TTLS

    def test_the_environment_overrides_one(self):
        ttls = load_settings({}, {"YF_MCP_CACHE_TTL_QUOTE": "15"}).cache_ttls
        assert ttls["quote"] == 15.0
        assert ttls["news"] == DEFAULT_TTLS["news"]

    def test_an_invalid_environment_value_is_ignored_and_recorded(self):
        resolved = load_settings({}, {"YF_MCP_CACHE_TTL_NEWS": "not-a-number"})
        assert resolved.cache_ttls["news"] == DEFAULT_TTLS["news"]
        assert resolved.ignored == (("YF_MCP_CACHE_TTL_NEWS", "not-a-number"),)

    def test_a_misspelt_name_is_recorded_not_dropped(self):
        resolved = load_settings({}, {"YF_MCP_CACHE_TTL_QUOT": "15"})
        assert resolved.ignored == (("YF_MCP_CACHE_TTL_QUOT", "15"),)
        assert resolved.cache_ttls == DEFAULT_TTLS

    def test_a_known_name_is_not_recorded(self):
        resolved = load_settings({}, {"YF_MCP_CACHE_TTL_QUOTE": "15"})
        assert resolved.ignored == ()
        assert resolved.cache_ttls["quote"] == 15

    def test_the_flag_wins_over_the_environment(self):
        flags = {"cache_ttl": ["quote=5"]}
        ttls = load_settings(flags, {"YF_MCP_CACHE_TTL_QUOTE": "15"}).cache_ttls
        assert ttls["quote"] == 5.0

    @pytest.mark.parametrize("item", ["quote", "bogus=5", "quote=soon"])
    def test_an_unusable_flag_is_an_error(self, item):
        with pytest.raises(SettingsError, match="--cache-ttl"):
            load_settings({"cache_ttl": [item]}, {})


class TestCacheMaxEntries:
    def test_the_default(self):
        assert load_settings({}, {}).cache_max_entries == CACHE_MAX_ENTRIES == 10_000

    def test_from_the_environment(self):
        env = {"YF_MCP_CACHE_MAX_ENTRIES": "500"}
        assert load_settings({}, env).cache_max_entries == 500

    def test_the_flag_wins_over_the_environment(self):
        env = {"YF_MCP_CACHE_MAX_ENTRIES": "500"}
        assert load_settings({"cache_max_entries": 50}, env).cache_max_entries == 50

    @pytest.mark.parametrize("raw", ["many", "0", "-5", "1.5"])
    def test_an_unusable_environment_value_is_ignored_and_recorded(self, raw):
        resolved = load_settings({}, {"YF_MCP_CACHE_MAX_ENTRIES": raw})
        assert resolved.cache_max_entries == CACHE_MAX_ENTRIES
        assert resolved.ignored == (("YF_MCP_CACHE_MAX_ENTRIES", raw),)

    @pytest.mark.parametrize("value", [0, -1])
    def test_a_flag_below_one_is_an_error(self, value):
        with pytest.raises(SettingsError, match="--cache-max-entries"):
            load_settings({"cache_max_entries": value}, {})


def test_the_token_stays_out_of_repr():
    token = "s3cr3t-token"  # pragma: allowlist secret
    resolved = load_settings({}, {TOKEN_VAR: token})
    assert resolved.bearer_token == token
    assert "s3cr3t" not in repr(resolved)


class TestTtlBounds:
    """float() takes nan, inf and negatives: nan broke every write, inf never
    expired."""

    @pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "-1"])
    def test_the_environment_value_is_ignored(self, raw):
        resolved = load_settings({}, {"YF_MCP_CACHE_TTL_QUOTE": raw})
        assert resolved.cache_ttls["quote"] == DEFAULT_TTLS["quote"]
        assert resolved.ignored == (("YF_MCP_CACHE_TTL_QUOTE", raw),)

    @pytest.mark.parametrize("raw", ["nan", "inf", "-5"])
    def test_the_flag_is_an_error(self, raw):
        with pytest.raises(SettingsError, match="finite"):
            load_settings({"cache_ttl": [f"quote={raw}"]}, {})

    def test_zero_still_turns_a_category_off(self):
        assert load_settings({"cache_ttl": ["quote=0"]}, {}).cache_ttls["quote"] == 0


def test_a_port_out_of_range_under_http_is_a_settings_error():
    with pytest.raises(SettingsError, match="--port must be between 1 and 65535"):
        load_settings({"transport": "streamable-http", "port": 0}, {})
    assert load_settings({"transport": "stdio", "port": 0}, {}).port == 0


def test_an_unusable_variable_other_than_the_port_only_records_under_http():
    """Only the port and the transport stop a start among the values from_env
    reads. A loud log level or a TTL of no kind of data is recorded."""
    env = {"YF_MCP_LOG_LEVEL": "loud", "YF_MCP_CACHE_TTL_QUOTEZ": "5"}
    resolved = load_settings({"transport": "streamable-http"}, env)
    assert set(resolved.ignored) == {
        ("YF_MCP_LOG_LEVEL", "loud"),
        ("YF_MCP_CACHE_TTL_QUOTEZ", "5"),
    }


@pytest.mark.parametrize("raw", ["70000", "0"])
def test_an_environment_port_out_of_range_names_the_variable(raw):
    """It named --port, a flag nobody had set, and under stdio went unrecorded.
    Port 0 would bind a random port, which an HTTP start must not do."""
    env = {"YF_MCP_PORT": raw}
    with pytest.raises(SettingsError, match="YF_MCP_PORT must be a whole number"):
        load_settings({"transport": "streamable-http"}, env)
    assert load_settings({}, env).ignored == (("YF_MCP_PORT", raw),)


def test_a_path_without_a_leading_slash_is_a_settings_error():
    with pytest.raises(SettingsError, match="--path or YF_MCP_PATH must start"):
        load_settings({"path": "mcp"}, {})
    with pytest.raises(SettingsError, match="--path or YF_MCP_PATH must start"):
        load_settings({}, {"YF_MCP_PATH": "mcp"})


class TestOrigins:
    def test_a_final_slash_is_dropped(self):
        env = {"YF_MCP_ALLOWED_ORIGINS": "http://localhost:8000/, https://a.example"}
        assert load_settings({}, env).allowed_origins == (
            "http://localhost:8000",
            "https://a.example",
        )

    def test_an_extension_origin_alone_stops_the_start(self):
        """It names no host, and the list derived from it refused everyone."""
        given = {"transport": "streamable-http"}
        env = {"YF_MCP_ALLOWED_ORIGINS": "moz-extension://*"}
        with pytest.raises(SettingsError, match="names no http or https origin"):
            load_settings(given, env)
        hosts = {**env, "YF_MCP_ALLOWED_HOSTS": "localhost:*"}
        assert load_settings(given, hosts).allowed_origins == ("moz-extension://*",)
        web = {"YF_MCP_ALLOWED_ORIGINS": "moz-extension://*, http://localhost:3000"}
        assert len(load_settings(given, web).allowed_origins) == 2
        # stdio binds nothing and reads neither list.
        assert load_settings({}, env).allowed_origins == ("moz-extension://*",)

    def test_a_port_wildcard_is_kept(self):
        env = {"YF_MCP_ALLOWED_ORIGINS": "http://localhost:*"}
        assert load_settings({}, env).allowed_origins == ("http://localhost:*",)

    @pytest.mark.parametrize("origin", ["localhost:8000", "http://", "http://a/x"])
    def test_an_origin_without_scheme_or_host_stops_the_start(self, origin):
        """Ignoring it would leave the guard on with no hosts: 421 for everyone."""
        with pytest.raises(SettingsError, match="scheme://host"):
            load_settings({}, {"YF_MCP_ALLOWED_ORIGINS": origin})

    @pytest.mark.parametrize(
        "origin",
        [
            "http://localhost:8000?x=1",
            "http://user@localhost:8000",
            "http://localhost:8000#frag",
        ],
    )
    def test_an_origin_with_more_than_scheme_and_host_stops_the_start(self, origin):
        """The SDK compares Origin exactly, so no browser would ever match it."""
        with pytest.raises(SettingsError, match="scheme://host"):
            load_settings({}, {"YF_MCP_ALLOWED_ORIGINS": origin})

    @pytest.mark.parametrize("transport", ["stdio", "streamable-http"])
    @pytest.mark.parametrize(
        ("variable", "value"),
        [
            ("YF_MCP_ALLOWED_ORIGINS", "http://*"),
            ("YF_MCP_ALLOWED_ORIGINS", "https://*.example.com"),
            ("YF_MCP_ALLOWED_HOSTS", "*"),
            ("YF_MCP_ALLOWED_HOSTS", "*.example.com"),
        ],
    )
    def test_a_wildcard_host_stops_the_start(self, variable, value, transport):
        """The SDK takes only :* for any port, so the host * refused everyone."""
        with pytest.raises(SettingsError, match="Only the port may be :\\*"):
            load_settings({"transport": transport}, {variable: value})

    def test_a_port_wildcard_and_an_extension_origin_still_load(self):
        env = {
            "YF_MCP_ALLOWED_ORIGINS": "http://localhost:*, moz-extension://*",
            "YF_MCP_ALLOWED_HOSTS": "localhost:*",
        }
        loaded = load_settings({"transport": "streamable-http"}, env)
        assert loaded.allowed_hosts == ("localhost:*",)
        assert loaded.allowed_origins == ("http://localhost:*", "moz-extension://*")


def test_hosts_follow_from_web_origins_only():
    assert settings.hosts_from_origins(
        ("moz-extension://*", "http://a:1", "http://a:1")
    ) == ["a:1"]
    assert settings.hosts_from_origins(("http://localhost:*",)) == ["localhost:*"]


@pytest.mark.parametrize(
    "origins",
    [
        "http://a:1",
        "https://b.example",
        "http://localhost:*",
        "moz-extension://*, http://c:3",
        "chrome-extension://abc, https://d.example/",
        "moz-extension://*",
        "chrome-extension://abc",
    ],
)
def test_no_origin_list_an_http_start_takes_leaves_the_hosts_empty(origins):
    """The start check and the transport's derivation share one rule, so an
    accepted list of origins alone always gives the guard a host."""
    try:
        loaded = load_settings(
            {"transport": "streamable-http"}, {"YF_MCP_ALLOWED_ORIGINS": origins}
        )
    except SettingsError:
        return
    assert settings.hosts_from_origins(loaded.allowed_origins)


def test_unusable_environment_values_fall_back_and_are_recorded():
    env = {"YF_MCP_PORT": "eighty", "YF_MCP_LOG_LEVEL": "loud"}
    resolved = load_settings({}, env)
    assert (resolved.transport, resolved.port, resolved.log_level) == (
        "stdio",
        8000,
        "INFO",
    )
    assert {variable for variable, _ in resolved.ignored} == set(env)


@pytest.mark.parametrize("raw", ["http", "streamable_http", "carrier-pigeon"])
def test_an_unusable_transport_stops_every_start(raw):
    """In the image it started stdio, which ended at once on the closed
    stdin, and the container restarted it in a silent loop."""
    with pytest.raises(SettingsError, match="YF_MCP_TRANSPORT must be one of"):
        load_settings({}, {"YF_MCP_TRANSPORT": raw})


def test_a_transport_flag_wins_over_an_unusable_variable():
    resolved = load_settings({"transport": "sse"}, {"YF_MCP_TRANSPORT": "http"})
    assert (resolved.transport, resolved.ignored) == ("sse", ())


@pytest.mark.parametrize("transport", ["streamable-http", "sse"])
def test_an_unreadable_port_stops_an_http_start(transport):
    """It moved the server to 8000 in silence, and the image's healthcheck,
    which reads the same variable, stayed unhealthy for good."""
    env = {"YF_MCP_TRANSPORT": transport, "YF_MCP_PORT": "90O0"}
    with pytest.raises(SettingsError, match="YF_MCP_PORT must be a whole number"):
        load_settings({}, env)


def test_an_unreadable_port_is_only_recorded_under_stdio():
    resolved = load_settings({}, {"YF_MCP_PORT": "90O0"})
    assert resolved.ignored == (("YF_MCP_PORT", "90O0"),)


def test_a_port_flag_wins_over_an_unreadable_variable():
    env = {"YF_MCP_TRANSPORT": "streamable-http", "YF_MCP_PORT": "90O0"}
    assert load_settings({"port": 9000}, env).port == 9000


def test_log_level_and_transport_are_case_insensitive():
    env = {"YF_MCP_LOG_LEVEL": "debug", "YF_MCP_TRANSPORT": " SSE "}
    resolved = load_settings({}, env)
    assert (resolved.log_level, resolved.transport) == ("DEBUG", "sse")


class TestHttpPath:
    def test_defaults_per_transport(self):
        assert Settings(transport="streamable-http").http_path == "/mcp"
        assert Settings(transport="sse").http_path == "/sse"

    def test_an_explicit_path_wins(self):
        assert Settings(transport="sse", path="/events").http_path == "/events"


class TestToken:
    def test_unset_is_none(self):
        assert load_settings({}, {}).bearer_token is None

    def test_blank_counts_as_unset(self):
        """`YF_MCP_BEARER_TOKEN=` reads as "off" to everyone who writes it."""
        assert load_settings({}, {TOKEN_VAR: "   "}).bearer_token is None

    def test_value_is_stripped(self):
        assert load_settings({}, {TOKEN_VAR: "  s3cret\n"}).bearer_token == "s3cret"


@pytest.mark.parametrize(
    ("flags", "says"),
    [
        ({"allowed_origins": "http://:8000"}, "names no host"),
        ({"allowed_origins": "https://:*"}, "names no host"),
        ({"allowed_hosts": "http://localhost:8000"}, "without a scheme or a path"),
        ({"allowed_hosts": "localhost:8000/mcp"}, "without a scheme or a path"),
        ({"allowed_hosts": ":8000"}, "without a scheme or a path"),
        ({"allowed_hosts": "user@localhost"}, "without a scheme or a path"),
    ],
)
def test_a_host_no_client_sends_stops_the_start(flags, says):
    """Every request got 421, as for a ``*`` in a host."""
    with pytest.raises(SettingsError, match=says):
        load_settings(flags, {})


@pytest.mark.parametrize("host", ["localhost:*", "[::1]:8000", "example.com"])
def test_a_host_and_port_is_an_allowed_host(host):
    assert load_settings({"allowed_hosts": host}, {}).allowed_hosts == (host,)


@pytest.mark.parametrize("origin", ["http://[::1", "http://[::1]x:8000"])
def test_a_broken_ipv6_origin_is_a_settings_error(origin):
    """urlsplit raised its own ValueError, which ended the start with a
    traceback and exit 1."""
    with pytest.raises(SettingsError, match="expected scheme://host"):
        load_settings({"allowed_origins": origin}, {})


@pytest.mark.parametrize("given", ["[::1]", " [::1] ", "::1"])
def test_an_ipv6_host_is_bound_without_its_brackets(given):
    """getaddrinfo("[::1]") fails under Linux, after the start lines."""
    assert load_settings({"host": given}, {}).host == "::1"


def test_the_guard_still_allows_the_bracketed_host():
    host = load_settings({}, {"YF_MCP_HOST": "[::1]"}).host
    guard = transport_security_for(host, (), ())
    assert "[::1]:*" in guard.allowed_hosts
