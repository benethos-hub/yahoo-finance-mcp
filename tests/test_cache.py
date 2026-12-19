"""Unit tests for the persistent result cache."""

from __future__ import annotations

import os
import sqlite3
import stat
import time
from datetime import date

import pytest

from benethos_yahoo_finance_mcp import cache
from benethos_yahoo_finance_mcp.settings import DEFAULT_TTLS, Settings


@pytest.fixture
def enabled_cache(tmp_path):
    """Enable the cache against a temp dir; disable (and close) on teardown.

    Depends on ``tmp_path`` so its teardown (closing the SQLite connection)
    runs before ``tmp_path`` is removed.
    """
    cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path))
    yield tmp_path
    cache.configure(Settings())


# --- ResultCache ----------------------------------------------------------


def test_result_cache_set_get_roundtrip(tmp_path):
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        rc.set("k", {"v": 1}, ttl=60)
        hit, value = rc.get("k")
        assert hit is True
        assert value == {"v": 1}
    finally:
        rc.close()


def test_result_cache_miss(tmp_path):
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        assert rc.get("absent") == (False, None)
    finally:
        rc.close()


def test_result_cache_expiry(tmp_path, monkeypatch):
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    now = time.time()
    try:
        monkeypatch.setattr(cache.time, "time", lambda: now)
        rc.set("k", "x", ttl=60)
        assert rc.get("k") == (True, "x")
        monkeypatch.setattr(cache.time, "time", lambda: now + 61)
        assert rc.get("k") == (False, None)
    finally:
        rc.close()


def test_result_cache_sweeps_expired_entries_while_running(tmp_path, monkeypatch):
    """Expired entries go on a regular write, not only at startup."""
    monkeypatch.setattr(cache.ResultCache, "PURGE_EVERY", 3)
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        rc.set("stale", 1, ttl=60)
        now = time.time()
        monkeypatch.setattr(cache.time, "time", lambda: now + 120)
        rc.set("a", 1, ttl=60)
        count = "SELECT COUNT(*) FROM cache"
        assert rc._conn.execute(count).fetchone()[0] == 2
        rc.set("b", 1, ttl=60)  # third write sweeps
        assert rc._conn.execute(count).fetchone()[0] == 2
        keys = {row[0] for row in rc._conn.execute("SELECT key FROM cache")}
        assert keys == {"a", "b"}
    finally:
        rc.close()


def _pages(rc: cache.ResultCache) -> tuple[int, int]:
    """``(page_count, freelist_count)`` of the cache file."""
    total = rc._conn.execute("PRAGMA page_count").fetchone()[0]
    free = rc._conn.execute("PRAGMA freelist_count").fetchone()[0]
    return total, free


def _fill(rc: cache.ResultCache, n: int, ttl: float) -> None:
    for i in range(n):
        rc.set(f"k{i}", {"rows": [{"i": i, "pad": "x" * 200}] * 20}, ttl=ttl)


def test_result_cache_file_shrinks_after_a_sweep(tmp_path, monkeypatch):
    """The pages a sweep frees go back to the file system, not to a free list."""
    path = tmp_path / "c.sqlite"
    rc = cache.ResultCache(path)
    try:
        _fill(rc, 300, ttl=60)
        full, _ = _pages(rc)
        now = time.time()
        monkeypatch.setattr(cache.time, "time", lambda: now + 120)
        rc.purge_expired()
        after, free = _pages(rc)
        assert free == 0
        assert after < full / 4
        assert path.stat().st_size < full * 4096
    finally:
        rc.close()


def test_result_cache_write_sweep_shrinks_too(tmp_path, monkeypatch):
    monkeypatch.setattr(cache.ResultCache, "PURGE_EVERY", 301)
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        _fill(rc, 300, ttl=60)
        full, _ = _pages(rc)
        now = time.time()
        monkeypatch.setattr(cache.time, "time", lambda: now + 120)
        rc.set("fresh", 1, ttl=60)  # the 301st write sweeps
        after, free = _pages(rc)
        assert free == 0
        assert after < full / 4
        assert rc.get("fresh") == (True, 1)
    finally:
        rc.close()


def _keys(rc: cache.ResultCache) -> list[str]:
    return [row[0] for row in rc._conn.execute("SELECT key FROM cache ORDER BY key")]


def test_a_sweep_keeps_the_newest_entries_up_to_the_limit(
    tmp_path, monkeypatch, caplog
):
    """The TTLs bound how long entries live, not how many there are."""
    monkeypatch.setattr(cache.ResultCache, "PURGE_EVERY", 50)
    rc = cache.ResultCache(tmp_path / "c.sqlite", max_entries=10)
    try:
        _fill(rc, 49, ttl=3600)
        full, _ = _pages(rc)
        with caplog.at_level("INFO", logger="benethos_yahoo_finance_mcp.cache"):
            rc.set("newest", 1, ttl=30)  # the 50th write sweeps
        assert len(_keys(rc)) == 10
        # Kept by write order, not by expiry: the 30 s entry outlives
        # hour-long ones written before it.
        assert rc.get("newest") == (True, 1)
        assert set(_keys(rc)) == {f"k{i}" for i in range(40, 49)} | {"newest"}
        after, free = _pages(rc)
        assert free == 0
        assert after < full / 2
        [record] = caplog.records
        assert record.getMessage() == (
            "Result cache over its limit of 10 entries, dropped the 40 oldest"
        )
    finally:
        rc.close()


def test_writing_a_key_again_makes_it_the_newest(tmp_path, monkeypatch):
    monkeypatch.setattr(cache.ResultCache, "PURGE_EVERY", 4)
    rc = cache.ResultCache(tmp_path / "c.sqlite", max_entries=2)
    try:
        for key in ("a", "b", "c", "a"):  # the fourth write sweeps
            rc.set(key, 1, ttl=60)
        assert _keys(rc) == ["a", "c"]
    finally:
        rc.close()


def test_a_lowered_limit_holds_at_startup(tmp_path, caplog):
    path = tmp_path / "c.sqlite"
    rc = cache.ResultCache(path)
    _fill(rc, 30, ttl=60)
    rc.close()
    rc = cache.ResultCache(path, max_entries=5)
    try:
        with caplog.at_level("INFO", logger="benethos_yahoo_finance_mcp.cache"):
            rc.purge_expired()
        assert _keys(rc) == [f"k{i}" for i in (25, 26, 27, 28, 29)]
        assert "dropped the 25 oldest" in caplog.text
    finally:
        rc.close()


def test_a_sweep_under_the_limit_drops_nothing_and_says_nothing(tmp_path, caplog):
    rc = cache.ResultCache(tmp_path / "c.sqlite", max_entries=5)
    try:
        _fill(rc, 5, ttl=60)
        with caplog.at_level("INFO", logger="benethos_yahoo_finance_mcp.cache"):
            rc.purge_expired()
        assert len(_keys(rc)) == 5
        assert not caplog.records
    finally:
        rc.close()


def test_a_damaged_cache_file_starts_the_server_without_a_cache(tmp_path, caplog):
    """CONCEPT §8a promises the cache never stops a call. It stopped the start."""
    (tmp_path / "cache.sqlite").write_bytes(b"not a database, " * 20)
    with caplog.at_level("INFO", logger="benethos_yahoo_finance_mcp.cache"):
        cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path))
    try:
        assert cache._enabled is False
        assert cache._cache is None
        [record] = caplog.records
        assert record.levelname == "WARNING"
        assert record.getMessage().startswith(
            f"Result cache at {tmp_path} unusable, running without it: DatabaseError"
        )

        @cache.cached("quote")
        def fetch() -> dict:
            return {"ok": True}

        assert fetch() == {"ok": True}  # served directly
    finally:
        cache.configure(Settings())


def test_a_cache_directory_that_cannot_be_made_starts_without_a_cache(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("a file where the directory should go")
    cache.configure(Settings(cache_enabled=True, cache_dir=blocker / "cache"))
    try:
        assert cache._enabled is False
    finally:
        cache.configure(Settings())


def test_a_failed_write_leaves_no_transaction_holding_the_lock(tmp_path):
    """A nan TTL fails the INSERT. Its transaction stayed open, holding the lock."""
    path = tmp_path / "c.sqlite"
    rc = cache.ResultCache(path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            rc.set("k", {"ok": True}, ttl=float("nan"))
        assert not rc._conn.in_transaction
        other = sqlite3.connect(str(path), timeout=0.1)
        try:
            other.execute("INSERT INTO cache VALUES ('x', 1, '1')")
            other.commit()
        finally:
            other.close()
    finally:
        rc.close()


def test_a_foreign_lock_waits_the_timeout_and_gives_up(tmp_path):
    """The wait holds this cache's lock, and with it every tool call."""
    path = tmp_path / "c.sqlite"
    rc = cache.ResultCache(path)
    holder = sqlite3.connect(str(path))
    try:
        holder.execute("BEGIN EXCLUSIVE")
        started = time.monotonic()
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            rc.set("k", {"ok": True}, ttl=60)
        waited = time.monotonic() - started
        # Measured about 1.1 s (CONCEPT §8a). The upper bound leaves a slow
        # runner room and still catches a wait without its timeout.
        assert cache.LOCK_TIMEOUT <= waited + 0.05 < 2
    finally:
        holder.rollback()
        holder.close()
        rc.close()


def test_the_key_keeps_the_type_and_ignores_the_case():
    key = cache._make_key
    assert key("quote", ("AAPL",), {}) == key("quote", (" aapl ",), {})
    assert key("x", (), {"flag": True}) != key("x", (), {"flag": "true"})
    assert key("x", (), {"n": 5}) != key("x", (), {"n": "5"})


def test_the_key_changes_with_the_release(monkeypatch):
    """A new release never gets an old result shape from the cache."""
    before = cache._make_key("quote", ("AAPL",), {})
    monkeypatch.setattr(cache, "__version__", "99.0.0")
    assert cache._make_key("quote", ("AAPL",), {}) != before


def test_configure_hands_the_limit_on(tmp_path):
    cache.configure(
        Settings(cache_enabled=True, cache_dir=tmp_path, cache_max_entries=7)
    )
    try:
        assert cache._cache is not None
        assert cache._cache._max_entries == 7
    finally:
        cache.configure(Settings())


def test_an_older_cache_file_is_rewritten_once_to_shrink(tmp_path, caplog):
    path = tmp_path / "old.sqlite"
    rc = cache.ResultCache(path)
    rc.set("kept", {"v": 1}, ttl=3600)
    rc.close()
    # As a file made before shrinking existed: no auto_vacuum.
    plain = sqlite3.connect(path)
    plain.execute("PRAGMA auto_vacuum = NONE")
    plain.execute("VACUUM")
    assert plain.execute("PRAGMA auto_vacuum").fetchone()[0] == 0
    plain.close()

    logger = "benethos_yahoo_finance_mcp.cache"
    with caplog.at_level("INFO", logger=logger):
        rc = cache.ResultCache(path)
    try:
        assert rc._conn.execute("PRAGMA auto_vacuum").fetchone()[0] == 2
        assert rc.get("kept") == (True, {"v": 1})  # the rewrite keeps the data
    finally:
        rc.close()
    assert any("rewritten once" in r.getMessage() for r in caplog.records)

    # Not again.
    caplog.clear()
    with caplog.at_level("INFO", logger=logger):
        rc = cache.ResultCache(path)
    rc.close()
    assert not any("rewritten once" in r.getMessage() for r in caplog.records)


def test_result_cache_zero_ttl_not_stored(tmp_path):
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        rc.set("k", "x", ttl=0)
        assert rc.get("k") == (False, None)
    finally:
        rc.close()


# --- cached() decorator ---------------------------------------------------


def test_cached_decorator_caches_results(enabled_cache):
    calls = {"n": 0}

    @cache.cached("quote")
    def fetch(symbol):
        calls["n"] += 1
        return {"symbol": symbol}

    assert fetch("AAPL") == {"symbol": "AAPL"}
    assert fetch("AAPL") == {"symbol": "AAPL"}
    assert calls["n"] == 1  # second call served from cache


def test_cached_decorator_key_is_case_insensitive(enabled_cache):
    calls = {"n": 0}

    @cache.cached("quote")
    def fetch(symbol):
        calls["n"] += 1
        return symbol

    fetch("aapl")
    fetch("AAPL")
    assert calls["n"] == 1


def test_cached_decorator_passthrough_when_disabled():
    cache.configure(Settings())
    calls = {"n": 0}

    @cache.cached("quote")
    def fetch(symbol):
        calls["n"] += 1
        return symbol

    fetch("AAPL")
    fetch("AAPL")
    assert calls["n"] == 2  # no caching


def test_cached_decorator_does_not_cache_empty_results(enabled_cache):
    calls = {"n": 0}

    @cache.cached("search")
    def fetch(query):
        calls["n"] += 1
        return []  # e.g. a search with no matches

    fetch("nothing")
    fetch("nothing")
    assert calls["n"] == 2  # empty result is not pinned


def test_cached_decorator_honours_worth_keeping(enabled_cache):
    calls = {"n": 0}

    @cache.cached("quotes", worth_keeping=lambda r: r["count"] > 0)
    def fetch(symbols):
        calls["n"] += 1
        return {"count": 0, "quotes": [], "not_found": symbols}

    fetch(["AAPL"])
    fetch(["AAPL"])
    assert calls["n"] == 2  # an all-miss answer is not pinned


def test_get_quotes_does_not_pin_a_complete_miss(enabled_cache, monkeypatch):
    from benethos_yahoo_finance_mcp import yahoo
    from benethos_yahoo_finance_mcp.yahoo import tickers
    from fakes import FakeTicker

    built = {"n": 0}

    # Counts each ticker built, which patch_ticker's single fake cannot.
    def fake(symbol):
        built["n"] += 1
        return FakeTicker()

    monkeypatch.setattr(tickers, "get_ticker", fake)
    assert yahoo.get_quotes(["AAPL"])["count"] == 0
    yahoo.get_quotes(["AAPL"])
    assert built["n"] == 2


def test_cached_decorator_does_not_cache_exceptions(enabled_cache):
    calls = {"n": 0}

    @cache.cached("quote")
    def fetch(symbol):
        calls["n"] += 1
        raise ValueError("boom")

    with pytest.raises(ValueError):
        fetch("AAPL")
    with pytest.raises(ValueError):
        fetch("AAPL")
    assert calls["n"] == 2  # error path re-runs every time


def test_an_enabled_cache_without_a_directory_is_refused():
    """load_settings resolves the directory, and it is the one place that does."""
    with pytest.raises(ValueError, match="cache_dir"):
        cache.configure(Settings(cache_enabled=True))
    assert not cache._enabled


def test_ttl_override_zero_disables_category(tmp_path):
    ttls = {**DEFAULT_TTLS, "quote": 0}
    cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path, cache_ttls=ttls))
    try:
        calls = {"n": 0}

        @cache.cached("quote")
        def fetch(symbol):
            calls["n"] += 1
            return symbol

        fetch("AAPL")
        fetch("AAPL")
        assert calls["n"] == 2  # ttl 0 -> not stored
    finally:
        cache.configure(Settings())


def test_ttl_zero_skips_an_entry_stored_under_an_earlier_ttl(tmp_path):
    """A restart with ``--cache-ttl quote=0`` is how to get fresh numbers."""
    calls = {"n": 0}

    @cache.cached("quote")
    def fetch(symbol):
        calls["n"] += 1
        return symbol

    cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path))
    try:
        fetch("AAPL")
        ttls = {**DEFAULT_TTLS, "quote": 0}
        cache.configure(
            Settings(cache_enabled=True, cache_dir=tmp_path, cache_ttls=ttls)
        )
        fetch("AAPL")
        fetch("AAPL")
        assert calls["n"] == 3
    finally:
        cache.configure(Settings())


# --- key building ---------------------------------------------------------


def test_make_key_is_deterministic_and_normalized():
    k = cache._make_key
    base = k("quote", ("AAPL",), {})
    assert k("quote", ("AAPL",), {}) == base  # deterministic
    assert k("quote", (" aapl ",), {}) == base  # strip + lowercase


def test_make_key_stays_byte_for_byte(monkeypatch):
    """A changed key would leave every cache cold, so one is pinned here."""
    monkeypatch.setattr(cache, "__version__", "9.9.9")
    key = cache._make_key("history", ("AAPL",), {"period": "1mo", "limit": 5})
    assert key == "1d6f41044b5d6ead1529c2b3669a3c801aac6a35"


def test_make_key_distinct_by_category_and_args():
    k = cache._make_key
    base = k("quote", ("AAPL",), {})
    assert k("history", ("AAPL",), {}) != base  # category must matter
    assert k("quote", ("MSFT",), {}) != base  # positional arg must matter


def test_make_key_kwargs_order_independent_but_value_sensitive():
    k = cache._make_key
    a = k("history", ("AAPL",), {"period": "1mo", "interval": "1d"})
    b = k("history", ("AAPL",), {"interval": "1d", "period": "1mo"})
    assert a == b  # kwargs are sorted -> order does not matter
    # kwarg values matter
    assert k("history", ("AAPL",), {"period": "1y", "interval": "1d"}) != a


# --- cache failures never fail the call -----------------------------------


class _BrokenStore:
    """A cache whose every operation fails the way a locked database does."""

    def get(self, key):
        raise sqlite3.OperationalError("database is locked")

    def set(self, key, value, ttl):
        raise sqlite3.OperationalError("database is locked")

    def close(self):
        pass


def test_cache_read_failure_falls_back_to_fetching(monkeypatch, caplog):
    monkeypatch.setattr(cache, "_enabled", True)
    monkeypatch.setattr(cache, "_cache", _BrokenStore())

    @cache.cached("quote")
    def fetch(symbol):
        return {"symbol": symbol}

    with caplog.at_level("WARNING", logger="benethos_yahoo_finance_mcp.cache"):
        assert fetch("AAPL") == {"symbol": "AAPL"}
    messages = [r.getMessage() for r in caplog.records]
    assert any("read failed" in m for m in messages)
    assert any("write failed" in m for m in messages)


def test_cache_write_failure_still_returns_the_result(enabled_cache, monkeypatch):
    def locked(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(cache._cache, "set", locked)

    @cache.cached("quote")
    def fetch(symbol):
        return {"symbol": symbol}

    assert fetch("AAPL") == {"symbol": "AAPL"}


# --- categories -------------------------------------------------------------


def test_every_cached_category_has_a_default_ttl_and_a_row_in_specs():
    """A category without a TTL is cached for 0 seconds, which is never."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    yahoo_dir = root / "src" / "benethos_yahoo_finance_mcp" / "yahoo"
    used = {
        name
        for path in yahoo_dir.glob("*.py")
        for name in re.findall(
            r'cache\.cached\(\s*"([a-z_]+)"', path.read_text(encoding="utf-8")
        )
    }
    assert used == set(DEFAULT_TTLS)
    concept = (root / "docs" / "concept" / "output-and-cache.md").read_text(
        encoding="utf-8"
    )
    table = concept.split("## 8a.", 1)[1].split("\n- **Opt-in", 1)[0]
    assert set(re.findall(r"^  \| `([a-z_]+)` \|", table, re.MULTILINE)) == used


@pytest.mark.skipif(os.name == "nt", reason="Windows ignores POSIX modes")
def test_the_cache_is_readable_by_its_owner_only(tmp_path):
    """The file holds every symbol looked up, whatever the umask says."""
    folder = tmp_path / "c"
    old = os.umask(0o022)
    try:
        cache.configure(Settings(cache_enabled=True, cache_dir=folder))
    finally:
        os.umask(old)
        cache.configure(Settings())
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert stat.S_IMODE((folder / "cache.sqlite").stat().st_mode) == 0o600


def test_a_stored_value_that_is_no_json_reads_as_a_miss(tmp_path):
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        with rc._conn:
            rc._conn.execute(
                "INSERT INTO cache (key, expires_at, value) VALUES (?, ?, ?)",
                ("k", time.time() + 60, "{not json"),
            )
        assert rc.get("k") == (False, None)
    finally:
        rc.close()


def test_a_value_that_is_no_json_is_not_stored(tmp_path, caplog):
    rc = cache.ResultCache(tmp_path / "c.sqlite")
    try:
        with caplog.at_level("DEBUG", logger="benethos_yahoo_finance_mcp.cache"):
            rc.set("k", object(), 60)
        count = rc._conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
        assert count == 0
        assert "not JSON-serializable" in caplog.text
    finally:
        rc.close()


def test_a_cache_that_fails_its_first_sweep_is_closed_and_left_off(
    tmp_path, monkeypatch
):
    """The file was opened, so it is closed again, or Windows keeps it held."""
    closed: list[object] = []
    close = cache.ResultCache.close

    def failing_sweep(self):
        raise sqlite3.OperationalError("disk I/O error")

    def counted_close(self):
        closed.append(self)
        close(self)

    monkeypatch.setattr(cache.ResultCache, "purge_expired", failing_sweep)
    monkeypatch.setattr(cache.ResultCache, "close", counted_close)
    try:
        cache.configure(Settings(cache_enabled=True, cache_dir=tmp_path))
        assert cache._enabled is False
        assert cache._cache is None
        assert len(closed) == 1
        (tmp_path / "cache.sqlite").unlink()
    finally:
        cache.configure(Settings())


def test_a_value_of_another_type_goes_into_the_key_as_its_text():
    key = cache._make_key
    assert key("history", (date(2026, 1, 2),), {}) == key(
        "history", ("2026-01-02",), {}
    )
