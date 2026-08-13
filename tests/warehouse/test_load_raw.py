"""Tests for the pure-function parts of src.warehouse.load_raw — no
Snowflake connection required (network-touching functions all take `conn`
as an explicit argument and are exercised manually, per docs/roadmap.md
Week 3, not here)."""
import pandas as pd

from src.warehouse.load_raw import _GTFS_TABLE_COLUMNS, _coerce_gtfs


def test_coerce_gtfs_reindexes_missing_columns_as_null():
    # TGSRTC stops.txt has no location_type/parent_station — HMRL's do.
    df = pd.DataFrame({
        "feed_source": ["tgsrtc"], "stop_id": ["S1"], "stop_name": ["Test Stop"],
        "zone_id": ["Z1"], "stop_lat": ["17.4"], "stop_lon": ["78.4"], "stop_desc": ["desc"],
    })
    out = _coerce_gtfs(df, _GTFS_TABLE_COLUMNS["GTFS_STOPS"])
    assert list(out.columns) == _GTFS_TABLE_COLUMNS["GTFS_STOPS"]
    assert out["location_type"].isna().all()
    assert out["stop_lat"].iloc[0] == 17.4


def test_coerce_gtfs_calendar_bool_columns():
    df = pd.DataFrame({
        "feed_source": ["hmrl"], "service_id": ["WK"],
        "monday": ["1"], "tuesday": ["1"], "wednesday": ["1"], "thursday": ["1"],
        "friday": ["1"], "saturday": ["0"], "sunday": ["0"],
        "start_date": ["20260703"], "end_date": ["20300101"],
    })
    out = _coerce_gtfs(df, _GTFS_TABLE_COLUMNS["GTFS_CALENDAR"])
    assert bool(out["monday"].iloc[0]) is True
    assert bool(out["saturday"].iloc[0]) is False


def test_all_gtfs_tables_include_feed_source():
    for table, columns in _GTFS_TABLE_COLUMNS.items():
        assert "feed_source" in columns, f"{table} must be able to distinguish hmrl vs tgsrtc"
