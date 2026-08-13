"""Tests for GTFS row counting / required-file logic — pure functions, no network."""
from ingestion.gtfs.gtfs_downloader import CORE_REQUIRED_FILES, _count_rows


def test_count_rows_excludes_header(tmp_path):
    p = tmp_path / "stops.txt"
    p.write_text("stop_id,stop_name\n1,A\n2,B\n3,C\n")
    assert _count_rows(p) == 3


def test_count_rows_zero_for_header_only(tmp_path):
    p = tmp_path / "stops.txt"
    p.write_text("stop_id,stop_name\n")
    assert _count_rows(p) == 0


def test_core_required_files_covers_stops_routes_trips_stop_times():
    # These four are required for both HMRL and TGSRTC feeds even though the
    # two feeds otherwise differ (shapes.txt, fares present only in HMRL).
    assert set(CORE_REQUIRED_FILES) == {"stops.txt", "routes.txt", "trips.txt", "stop_times.txt"}
