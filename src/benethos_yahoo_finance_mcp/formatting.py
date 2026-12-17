"""Helpers that turn pandas/yfinance output into compact, JSON-safe values.

yfinance returns rich ``pandas`` objects whose default serialization is large
and not JSON-safe (``NaN``, ``Timestamp``, numpy scalars). These helpers
produce small, deterministic structures suitable for an LLM context window.
"""

from __future__ import annotations

import math
from contextlib import suppress
from datetime import date, datetime
from typing import Any

import pandas as pd

# Hard cap on rows returned for any tabular result. Keeps responses within a
# reasonable token budget; tools may apply a tighter, purpose-specific limit.
MAX_ROWS = 250


def to_jsonable(value: Any) -> Any:
    """Recursively convert a value into a JSON-serializable form.

    Handles the types yfinance commonly emits: numpy scalars, pandas
    ``Timestamp``/``NaT``, ``NaN``/``inf`` floats, datetimes, and nested
    containers. Unknown objects fall back to ``str``.
    """
    # None / NaN / NaT -> null
    if value is None:
        return None
    if isinstance(value, float):
        return value if math.isfinite(value) else None

    # Containers before the missing-value probe: pd.isna of a one-element
    # list is an array whose truth is its element's, so [None] became null.
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    # A numpy array or a pandas Series, which ``.item()`` below would turn
    # into its only element.
    tolist = getattr(value, "tolist", None)
    if callable(tolist) and getattr(value, "ndim", 0) >= 1:
        return [to_jsonable(v) for v in tolist()]

    # pandas missing-value sentinels (NaT, NA) — guarded because pd.isna on
    # what is left can still raise.
    with suppress(TypeError, ValueError):
        if pd.isna(value):
            return None

    if isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    # numpy's datetime64, whose ``.item()`` is an integer at nanosecond
    # precision rather than a datetime.
    if getattr(getattr(value, "dtype", None), "kind", None) == "M":
        return pd.Timestamp(value).isoformat()

    # numpy scalars expose .item()
    item = getattr(value, "item", None)
    if callable(item):
        try:
            return to_jsonable(item())
        except (ValueError, TypeError):
            pass

    return str(value)


def _column_key(col: Any) -> str:
    """A column label as a JSON object key.

    Financial statements label their columns with the period end as a
    midnight ``Timestamp``, which ``str()`` renders as ``2025-09-30 00:00:00``.
    A plain ISO date says the same in ten characters, and every row repeats
    every key. Anything else goes through :func:`to_jsonable` first, so a
    timestamp with a time or a zone keeps its ISO form.
    """
    # NaT is a datetime too, without a time to ask for, and goes the other way.
    if (
        isinstance(col, datetime)
        and col is not pd.NaT
        and col.tzinfo is None
        and col.time() == datetime.min.time()
    ):
        return col.date().isoformat()
    key = to_jsonable(col)
    return key if isinstance(key, str) else str(key)


def dataframe_to_records(
    df: pd.DataFrame | None,
    *,
    max_rows: int = MAX_ROWS,
    index_name: str | None = None,
    head: bool = False,
) -> list[dict[str, Any]]:
    """Convert a DataFrame to a list of JSON-safe row dicts.

    The index is preserved as a column named ``index_name`` (or the frame's own
    index name, defaulting to ``"index"``). At most ``max_rows`` rows are kept.
    By default those are the tail, the most recent rows of a time series. Pass
    ``head=True`` for a frame ranked from the top, a holder list or a statement
    whose headline items come first. ``None`` and an empty frame both give an
    empty list, so callers need no guard of their own.
    """
    if df is None or df.empty:
        return []

    if len(df) > max_rows:
        frame = df.head(max_rows) if head else df.tail(max_rows)
    else:
        frame = df
    key = index_name or frame.index.name or "index"

    # Row by row, but not through iterrows(): it makes each row a Series of one
    # common dtype, which turned every integer column of a frame that also has
    # floats into floats, a history's Volume 56123400 into 56123400.0.
    # itertuples() hands each value over with its own column's type.
    columns = [_column_key(col) for col in frame.columns]
    records: list[dict[str, Any]] = []
    for idx, values in zip(
        frame.index, frame.itertuples(index=False, name=None), strict=True
    ):
        record: dict[str, Any] = {key: to_jsonable(idx)}
        for col, val in zip(columns, values, strict=True):
            record[col] = to_jsonable(val)
        records.append(record)
    return records


def series_to_records(
    series: pd.Series | None, *, value_key: str, max_rows: int = MAX_ROWS
) -> list[dict[str, Any]]:
    """Convert a dated Series to ``{"date", value_key}`` dicts, the tail kept.

    ``None`` and an empty series both give an empty list.
    """
    if series is None or series.empty:
        return []
    return [
        {"date": to_jsonable(idx), value_key: to_jsonable(val)}
        for idx, val in series.tail(max_rows).items()
    ]
