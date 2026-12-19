"""Optional persistent result cache with per-tool TTLs.

This caches the *normalized results* of the yahoo functions (not yfinance HTTP
responses — yfinance uses curl_cffi and rejects caching sessions). Results are
stored in a small SQLite file so they survive restarts; each tool category has
its own time-to-live.

The cache is **disabled until :func:`configure` is called** (which the server
entry point does at startup). Importing the package or calling yahoo functions
directly therefore does not touch the disk unless caching is explicitly turned
on — convenient for tests and library use.

Whether it is on, where its file lives and every TTL come from the
:class:`~benethos_yahoo_finance_mcp.settings.Settings` handed to
:func:`configure`. This module does not read the environment.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from collections.abc import Callable, Mapping
from functools import wraps
from pathlib import Path
from typing import Any, ParamSpec, TypeVar

from . import __version__, logbook
from . import settings as settings_mod
from .settings import Settings

P = ParamSpec("P")
R = TypeVar("R")

# Seconds SQLite waits for another process's lock, see ResultCache.__init__.
LOCK_TIMEOUT = 0.5

# PRAGMA auto_vacuum: 0 none, 1 full, 2 incremental.
_INCREMENTAL = 2

# --- module state (set by configure) --------------------------------------
_lock = threading.Lock()
_enabled = False
# The categories and their default time-to-live live with the rest of the
# configuration, in settings.
_ttls: dict[str, float] = dict(settings_mod.DEFAULT_TTLS)
_cache: ResultCache | None = None


class ResultCache:
    """A tiny SQLite-backed key/value store with per-entry expiry.

    An expired entry is deleted when it is read, and every ``PURGE_EVERY``
    writes the whole file is swept. Startup used to be the only sweep, and a
    long-running HTTP server kept every entry nobody asked for again.

    A sweep also keeps at most ``max_entries``, the most recently written
    ones. The TTLs bound how long an entry lives, not how many there are, and
    over HTTP a caller decides how many distinct keys arrive within one TTL.
    Between sweeps the count can run up to ``PURGE_EVERY`` past the limit.
    Write order is the ``rowid``: ``INSERT OR REPLACE`` deletes the old row
    and inserts a new one, which takes a ``rowid`` above every other.

    Every write runs in ``with self._conn:``, which commits it or rolls it
    back. A failed INSERT or DELETE used to leave its transaction open, holding
    the file's lock until the next write committed it along with its own.

    The pages a sweep frees go back to the file system, so the file follows
    what it holds. SQLite reuses freed pages but never hands them back on
    its own, and the file used to stay at its largest size for good.
    """

    PURGE_EVERY = 100

    def __init__(
        self, path: Path, max_entries: int = settings_mod.CACHE_MAX_ENTRIES
    ) -> None:
        # The file holds every symbol looked up, so on POSIX only its owner
        # may read it. The mode reaches the server's own folder only, not the
        # ones above it, and a file that exists already keeps its own: a
        # --cache-dir may be a folder the user shares on purpose. Windows
        # ignores both modes, its folders carry the user's own ACL.
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not path.exists():
            os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        self._max_entries = max_entries
        # Half a second, not SQLite's five, to wait for another process that
        # holds the file. SQLite takes it as a hint: a read or a write gave up
        # after about 1.1 s, measured with SQLite 3.55.0. The wait happens
        # under this cache's lock, and every tool call stood still for as
        # long as it lasted. Past it the call runs without the cache, the
        # fallback for a locked file anyway, and waits again at the write.
        self._conn = sqlite3.connect(
            str(path), timeout=LOCK_TIMEOUT, check_same_thread=False
        )
        try:
            self._make_shrinkable()
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS cache "
                "(key TEXT PRIMARY KEY, expires_at REAL NOT NULL, value TEXT NOT NULL)"
            )
            self._conn.commit()
        except sqlite3.Error:
            # A damaged file fails here. Closed, so it is not held open.
            self._conn.close()
            raise
        self._lock = threading.Lock()
        self._writes = 0

    def _make_shrinkable(self) -> None:
        """Put ``auto_vacuum`` in its incremental mode, which ``_shrink`` needs.

        The mode has to be set before the first table exists. A new file takes
        it as it is. One made without it, by a version before this, is
        rewritten once, which ``VACUUM`` does outside any transaction, and the
        log says so. Called before the table is created, with no lock yet.
        """
        mode = self._conn.execute("PRAGMA auto_vacuum").fetchone()[0]
        if mode == _INCREMENTAL:
            return
        self._conn.execute("PRAGMA auto_vacuum = INCREMENTAL")
        has_tables = self._conn.execute("SELECT 1 FROM sqlite_master LIMIT 1")
        if has_tables.fetchone() is None:
            return
        logbook.cache.file_rewritten()
        self._conn.execute("VACUUM")

    def _shrink(self) -> None:
        """Give the pages a sweep freed back to the file system.

        Called with the lock held, after the sweep is committed. Cheap when
        there is nothing to give back.

        The pragma frees one page per step and returns no rows, so it only
        finishes if something keeps stepping it. ``execute`` does not on Python
        3.11: for a statement without result columns it steps once and stops,
        ``fetchall`` has nothing to fetch, and a sweep gave back one page out
        of hundreds with no error anywhere. 3.12 steps it to the end, so the
        tests passed there and failed only in CI on 3.11. ``executescript``
        steps every statement to completion on every version. It commits an
        open transaction first, which is why this runs only after a commit.
        """
        self._conn.executescript("PRAGMA incremental_vacuum;")

    def get(self, key: str) -> tuple[bool, Any]:
        """Return ``(hit, value)``; a miss or expired entry yields ``(False, None)``."""
        now = time.time()
        with self._lock:
            row = self._conn.execute(
                "SELECT expires_at, value FROM cache WHERE key = ?", (key,)
            ).fetchone()
            if row is None:
                return False, None
            expires_at, value = row
            if expires_at < now:
                with self._conn:
                    self._conn.execute("DELETE FROM cache WHERE key = ?", (key,))
                return False, None
        try:
            return True, json.loads(value)
        except (ValueError, TypeError):
            return False, None

    def set(self, key: str, value: Any, ttl: float) -> None:
        """Store ``value`` under ``key`` for ``ttl`` seconds (no-op if ``ttl <= 0``)."""
        if ttl <= 0:
            return
        try:
            payload = json.dumps(value)
        except (TypeError, ValueError):
            logbook.cache.not_serializable()
            return
        now = time.time()
        with self._lock:
            with self._conn:
                self._conn.execute(
                    "INSERT OR REPLACE INTO cache (key, expires_at, value) "
                    "VALUES (?, ?, ?)",
                    (key, now + ttl, payload),
                )
            self._writes += 1
            if self._writes % self.PURGE_EVERY == 0:
                self._sweep(now)

    def purge_expired(self) -> None:
        """Sweep at startup, so a limit lowered since the last run holds at once."""
        with self._lock:
            self._sweep(time.time())

    def _sweep(self, now: float) -> None:
        """Delete what expired, then the oldest beyond the limit, and shrink.

        Called with the lock held. The newest ``max_entries`` stay: every row
        whose ``rowid`` is at or below the first one past them goes. With
        fewer rows the subquery finds nothing and nothing is dropped.
        """
        with self._conn:
            self._conn.execute("DELETE FROM cache WHERE expires_at < ?", (now,))
            dropped = self._conn.execute(
                "DELETE FROM cache WHERE rowid <= "
                "(SELECT rowid FROM cache ORDER BY rowid DESC LIMIT 1 OFFSET ?)",
                (self._max_entries,),
            ).rowcount
        self._shrink()
        if dropped > 0:
            logbook.cache.capped(dropped, self._max_entries)

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def configure(settings: Settings) -> None:
    """Enable or disable the cache and apply the TTLs, as ``settings`` says.

    Called once at startup. Safe to call again (e.g. in tests); it closes any
    existing cache first. An enabled cache needs ``settings.cache_dir``, which
    ``settings.load_settings`` resolves. A ``Settings`` built by hand without
    it raises ``ValueError``, and nothing changes.
    """
    global _enabled, _ttls, _cache
    directory = settings.cache_dir
    if settings.cache_enabled and directory is None:
        raise ValueError(
            "cache_enabled without cache_dir: load_settings resolves the directory"
        )
    with _lock:
        _ttls = {**settings_mod.DEFAULT_TTLS, **settings.cache_ttls}
        if _cache is not None:
            _cache.close()
            _cache = None
        _enabled = settings.cache_enabled
        if not _enabled or directory is None:
            logbook.cache.disabled()
            return
        # The cache is an optimisation, and a file it cannot use, damaged or
        # held by another process, must not stop the server. It runs without.
        store: ResultCache | None = None
        try:
            store = ResultCache(directory / "cache.sqlite", settings.cache_max_entries)
            store.purge_expired()
        except (sqlite3.Error, OSError) as exc:
            if store is not None:
                store.close()
            _enabled = False
            logbook.cache.unusable(directory, exc)
            return
        _cache = store
        logbook.cache.enabled(directory)


def _canonical(value: Any) -> Any:
    """``value`` as it goes into a key: text trimmed and lower-cased, the rest typed.

    A symbol is case-insensitive, so ``aapl`` and ``AAPL`` share an entry. Every
    other value keeps its type, which JSON writes out: ``True`` and ``"true"``,
    ``5`` and ``"5"`` used to be one key, because everything went through
    ``str()``.
    """
    if isinstance(value, str):
        return value.strip().lower()
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)


def _make_key(category: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    """Build a stable cache key from the call's category and arguments.

    The package version is part of it. A release that changes a result's shape
    would otherwise serve the old shape from the cache for up to a day, so each
    release starts from an empty cache in effect, the old entries expiring on
    their own.
    """
    raw = {
        "v": __version__,
        "c": category,
        "a": [_canonical(a) for a in args],
        "k": {k: _canonical(v) for k, v in sorted(kwargs.items())},
    }
    blob = json.dumps(raw, sort_keys=True)
    # A name for the entry, not a safeguard: nothing secret goes in, and
    # FIPS builds of Python refuse sha1 unless told so.
    return hashlib.sha1(blob.encode("utf-8"), usedforsecurity=False).hexdigest()


def has_content(result: Any) -> bool:
    """The default test of whether a result is worth keeping.

    Not an empty value, a search with no matches say, and not a dict that
    counts nothing. ``get_news`` answers no articles with ``{"count": 0,
    ...}``, which is truthy, and the plain ``bool`` this replaces pinned that
    for the whole TTL.
    """
    if not result:
        return False
    return not (isinstance(result, Mapping) and result.get("count") == 0)


def cached(
    category: str, *, worth_keeping: Callable[[Any], bool] = has_content
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorate a yahoo function to cache its successful results under ``category``.

    ``worth_keeping`` decides whether a result is stored. The default,
    :func:`has_content`, skips empty ones, so a transient empty response is
    not pinned for the whole TTL. A function whose "nothing found" looks
    different passes its own test.

    When caching is disabled the wrapper is a transparent pass-through, and so
    it is for a category whose TTL is 0, which skips reading as well as
    writing: an entry stored under an earlier TTL is not served. Only
    successful returns are stored; exceptions propagate and are never cached.

    The cache is an optimisation, so its own failures never fail the call. A
    second process on the same cache directory can hold the database locked,
    and a file can be damaged. Either way the result is fetched and returned
    as if caching were off, and a warning says why.
    """

    def decorator(fn: Callable[P, R]) -> Callable[P, R]:
        @wraps(fn)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            ttl = _ttls.get(category, 0)
            if not _enabled or _cache is None or ttl <= 0:
                return fn(*args, **kwargs)
            store = _cache
            key = _make_key(category, args, kwargs)
            try:
                hit, value = store.get(key)
            except sqlite3.Error as exc:
                logbook.cache.read_failed(exc)
                hit, value = False, None
            if hit:
                logbook.calls.cache_hit()
                return value
            result = fn(*args, **kwargs)
            if worth_keeping(result):
                try:
                    store.set(key, result, ttl)
                except sqlite3.Error as exc:
                    logbook.cache.write_failed(exc)
            return result

        return wrapper

    return decorator
