"""Tests for the GTFS validation hard-fail gate — the master-prompt rule
'if GTFS stops = 0, PIPELINE FAILED, do not silently continue' in code form.
Uses tiny synthetic GTFS fixtures, not the real 1M+ row data.
"""
import pandas as pd
import pytest

from src.validation import gtfs_validation


def _write_feed(base_dir, stops_rows, routes_rows, trips_rows, stop_times_rows, feed="testfeed"):
    extract_dir = base_dir / "gtfs" / feed / "extracted"
    extract_dir.mkdir(parents=True)
    pd.DataFrame(stops_rows).to_csv(extract_dir / "stops.txt", index=False)
    pd.DataFrame(routes_rows).to_csv(extract_dir / "routes.txt", index=False)
    pd.DataFrame(trips_rows).to_csv(extract_dir / "trips.txt", index=False)
    pd.DataFrame(stop_times_rows).to_csv(extract_dir / "stop_times.txt", index=False)
    return extract_dir


VALID_STOPS = [{"stop_id": "S1", "stop_name": "A", "stop_lat": 17.40, "stop_lon": 78.40}]
VALID_ROUTES = [{"route_id": "R1", "route_short_name": "1"}]
VALID_TRIPS = [{"trip_id": "T1", "route_id": "R1"}]
VALID_STOP_TIMES = [{"trip_id": "T1", "stop_id": "S1", "stop_sequence": 1, "arrival_time": "06:00:00", "departure_time": "06:00:00"}]


@pytest.fixture
def patch_raw_dir(tmp_path, monkeypatch):
    def fake_raw_dir(*parts):
        p = tmp_path
        for part in parts:
            p = p / part
        p.mkdir(parents=True, exist_ok=True)
        return p
    monkeypatch.setattr(gtfs_validation, "raw_dir", fake_raw_dir)
    return tmp_path


def test_valid_feed_passes_all_critical_checks(patch_raw_dir):
    _write_feed(patch_raw_dir, VALID_STOPS, VALID_ROUTES, VALID_TRIPS, VALID_STOP_TIMES)
    report = gtfs_validation.validate_gtfs_feed("testfeed")
    assert report.passed
    assert report.critical_failures == []


def test_zero_stops_fails_critical_gate(patch_raw_dir):
    # A real empty GTFS stops.txt still has a header row, just zero data
    # rows — matches the master-prompt example verbatim ("if GTFS stops = 0
    # then PIPELINE FAILED").
    empty_stops = pd.DataFrame(columns=["stop_id", "stop_name", "stop_lat", "stop_lon"])
    extract_dir = patch_raw_dir / "gtfs" / "testfeed" / "extracted"
    extract_dir.mkdir(parents=True)
    empty_stops.to_csv(extract_dir / "stops.txt", index=False)
    pd.DataFrame(VALID_ROUTES).to_csv(extract_dir / "routes.txt", index=False)
    pd.DataFrame(VALID_TRIPS).to_csv(extract_dir / "trips.txt", index=False)
    pd.DataFrame(VALID_STOP_TIMES).to_csv(extract_dir / "stop_times.txt", index=False)

    report = gtfs_validation.validate_gtfs_feed("testfeed")
    assert not report.passed
    assert "stops_non_empty" in [r.check for r in report.critical_failures]


def test_missing_required_file_fails_critical_gate(tmp_path, monkeypatch):
    def fake_raw_dir(*parts):
        p = tmp_path
        for part in parts:
            p = p / part
        p.mkdir(parents=True, exist_ok=True)
        return p
    monkeypatch.setattr(gtfs_validation, "raw_dir", fake_raw_dir)
    (tmp_path / "gtfs" / "testfeed" / "extracted").mkdir(parents=True)
    report = gtfs_validation.validate_gtfs_feed("testfeed")
    assert not report.passed
    assert "required_files_present" in [r.check for r in report.critical_failures]


def test_orphan_stop_time_reference_fails_fk_check(patch_raw_dir):
    bad_stop_times = [{"trip_id": "T1", "stop_id": "DOES_NOT_EXIST", "stop_sequence": 1,
                        "arrival_time": "06:00:00", "departure_time": "06:00:00"}]
    _write_feed(patch_raw_dir, VALID_STOPS, VALID_ROUTES, VALID_TRIPS, bad_stop_times)
    report = gtfs_validation.validate_gtfs_feed("testfeed")
    assert not report.passed
    assert "stop_times_stop_id_fk" in [r.check for r in report.critical_failures]


def test_duplicate_stop_id_fails_critical_gate(patch_raw_dir):
    dup_stops = VALID_STOPS + [{"stop_id": "S1", "stop_name": "A dup", "stop_lat": 17.40, "stop_lon": 78.40}]
    _write_feed(patch_raw_dir, dup_stops, VALID_ROUTES, VALID_TRIPS, VALID_STOP_TIMES)
    report = gtfs_validation.validate_gtfs_feed("testfeed")
    assert not report.passed
    assert "no_duplicate_stop_id" in [r.check for r in report.critical_failures]


def test_tgsrtc_out_of_bbox_is_warning_not_critical(patch_raw_dir):
    # TGSRTC is documented as state-wide (docs/data_inventory.md) — a stop
    # outside the bbox in the raw feed must NOT fail the pipeline; staging
    # filters it, raw validation shouldn't punish an expected shape of data.
    far_away_stop = [{"stop_id": "S1", "stop_name": "Far", "stop_lat": 20.0, "stop_lon": 80.0}]
    _write_feed(patch_raw_dir, far_away_stop, VALID_ROUTES, VALID_TRIPS, VALID_STOP_TIMES, feed="tgsrtc")
    report = gtfs_validation.validate_gtfs_feed("tgsrtc")
    assert report.passed  # only a warning, not critical, for tgsrtc specifically
