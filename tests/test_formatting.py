"""Unit tests for the formatting helpers (no network access)."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from benethos_yahoo_finance_mcp import formatting


def test_to_jsonable_handles_missing_and_special_floats():
    assert formatting.to_jsonable(None) is None
    assert formatting.to_jsonable(float("nan")) is None
    assert formatting.to_jsonable(float("inf")) is None
    assert formatting.to_jsonable(pd.NaT) is None


def test_to_jsonable_passthrough_scalars():
    assert formatting.to_jsonable("x") == "x"
    assert formatting.to_jsonable(3) == 3
    assert formatting.to_jsonable(True) is True
    assert formatting.to_jsonable(1.5) == 1.5


def test_to_jsonable_timestamps_become_iso():
    ts = pd.Timestamp("2024-01-02T03:04:05")
    assert formatting.to_jsonable(ts) == ts.isoformat()
    dt = datetime(2024, 1, 2, 3, 4, 5)
    assert formatting.to_jsonable(dt) == dt.isoformat()


def test_to_jsonable_recurses_into_containers():
    out = formatting.to_jsonable({"a": [1, float("nan")], "b": (2, 3)})
    assert out == {"a": [1, None], "b": [2, 3]}


@pytest.mark.parametrize(
    "value,expected",
    [
        ([None], [None]),
        ([float("nan")], [None]),
        ((pd.NaT,), [None]),
        ({"Earnings Date": [None]}, {"Earnings Date": [None]}),
        ({None}, [None]),
    ],
)
def test_to_jsonable_keeps_a_container_of_one(value, expected):
    """pd.isna of a one-element list is truthy when its element is missing."""
    assert formatting.to_jsonable(value) == expected


def test_to_jsonable_numpy_arrays_and_datetimes():
    import numpy as np

    assert formatting.to_jsonable(np.array([1])) == [1]
    assert formatting.to_jsonable(np.array([1.5, np.nan])) == [1.5, None]
    assert formatting.to_jsonable(np.array([])) == []
    moment = np.datetime64("2024-01-01T00:00:00.000000000")
    assert formatting.to_jsonable(moment) == "2024-01-01T00:00:00"
    assert formatting.to_jsonable(np.datetime64("NaT", "ns")) is None


def test_to_jsonable_numpy_scalar():
    import numpy as np

    assert formatting.to_jsonable(np.int64(7)) == 7
    assert formatting.to_jsonable(np.float64(2.5)) == 2.5


def test_to_jsonable_falls_back_to_str_for_unknown_objects():
    class NoItem:
        def __str__(self):
            return "custom-repr"

    # An object without a usable ``.item()`` falls back to ``str``.
    assert formatting.to_jsonable(NoItem()) == "custom-repr"


def test_to_jsonable_str_fallback_when_item_raises():
    class BadItem:
        def item(self):
            raise TypeError("no scalar")

        def __str__(self):
            return "bad-item"

    # A failing ``.item()`` is swallowed and we fall back to ``str``.
    assert formatting.to_jsonable(BadItem()) == "bad-item"


def test_dataframe_to_records_empty():
    assert formatting.dataframe_to_records(pd.DataFrame()) == []


def test_dataframe_to_records_preserves_index_and_columns():
    df = pd.DataFrame(
        {"Close": [10.0, 11.0]},
        index=pd.DatetimeIndex(["2024-01-01", "2024-01-02"], name="date"),
    )
    records = formatting.dataframe_to_records(df)
    assert records[0]["date"].startswith("2024-01-01")
    assert records[1]["Close"] == 11.0


def test_dataframe_to_records_truncates_to_tail():
    df = pd.DataFrame({"v": list(range(10))})
    records = formatting.dataframe_to_records(df, max_rows=3)
    assert len(records) == 3
    # Tail is kept, so the last value (9) must be present.
    assert records[-1]["v"] == 9


def test_dataframe_to_records_custom_index_name():
    df = pd.DataFrame({"v": [1]}, index=["Revenue"])
    records = formatting.dataframe_to_records(df, index_name="item")
    assert records[0]["item"] == "Revenue"


def test_an_integer_column_stays_integer_next_to_floats():
    """iterrows() made a row one dtype, so every history Volume came as 56123400.0."""
    df = pd.DataFrame(
        {"Close": [189.5, 190.25], "Volume": [56123400, 48000100]},
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03"], name="Date"),
    )
    rows = formatting.dataframe_to_records(df, index_name="date")
    assert [r["Volume"] for r in rows] == [56123400, 48000100]
    assert all(type(r["Volume"]) is int for r in rows)
    assert rows[0]["Close"] == 189.5


def test_dataframe_to_records_none_is_empty():
    assert formatting.dataframe_to_records(None) == []


def test_dataframe_to_records_head_keeps_the_top():
    df = pd.DataFrame({"v": range(10)})
    tail = formatting.dataframe_to_records(df, max_rows=3)
    head = formatting.dataframe_to_records(df, max_rows=3, head=True)
    assert [r["v"] for r in tail] == [7, 8, 9]
    assert [r["v"] for r in head] == [0, 1, 2]


def test_dataframe_to_records_date_columns_become_iso_dates():
    """Statement periods are midnight timestamps and come out as plain dates."""
    df = pd.DataFrame(
        {pd.Timestamp("2025-09-30"): [1.0], pd.Timestamp("2025-09-30 16:00"): [2.0]},
        index=["Total Debt"],
    )
    record = formatting.dataframe_to_records(df, index_name="item")[0]
    assert list(record) == ["item", "2025-09-30", "2025-09-30T16:00:00"]


def test_a_missing_period_is_a_key_and_no_crash():
    """A NaN among a statement's timestamps becomes NaT, which has no time."""
    df = pd.DataFrame(
        {pd.NaT: [1.0], pd.Timestamp("2024-01-01"): [2.0]}, index=["Total Debt"]
    )
    record = formatting.dataframe_to_records(df, index_name="item")[0]
    assert record == {"item": "Total Debt", "None": 1.0, "2024-01-01": 2.0}


def test_dataframe_to_records_non_string_columns_are_strings():
    df = pd.DataFrame({0: [1], 1: [2]})
    assert list(formatting.dataframe_to_records(df)[0]) == ["index", "0", "1"]


def test_series_to_records_none_and_empty_are_empty():
    assert formatting.series_to_records(None, value_key="v") == []
    assert formatting.series_to_records(pd.Series(dtype="float64"), value_key="v") == []


def test_series_to_records_keeps_the_tail():
    index = pd.DatetimeIndex(["2024-01-01", "2024-01-02", "2024-01-03"])
    series = pd.Series([1.0, 2.0, 3.0], index=index)
    assert formatting.series_to_records(series, value_key="v", max_rows=2) == [
        {"date": "2024-01-02T00:00:00", "v": 2.0},
        {"date": "2024-01-03T00:00:00", "v": 3.0},
    ]
