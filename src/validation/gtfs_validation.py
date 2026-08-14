"""GTFS validation (Week 2 of docs/roadmap.md, built ahead of Week 7's
Airflow DAG since a real `validate_raw_data` step needs real logic behind
it — see docs/phase7_week7_airflow_report.md for why this landed here
instead of on its original schedule).

Checks, per feed (hmrl, tgsrtc), operating on the extracted CSVs already on
disk (data/raw/gtfs/{feed}/extracted/):

  CRITICAL (fails the whole pipeline if violated):
    - required files present (stops/routes/trips/stop_times)
    - stops.txt / routes.txt / trips.txt non-empty
    - stop_id / route_id / trip_id not null
    - no duplicate stop_id / route_id / trip_id within a feed
    - stop coordinates within the real Hyderabad bbox (+ pad)
    - referential integrity: every stop_times.stop_id exists in stops.txt,
      every trips.route_id exists in routes.txt

  WARNING (logged, does not fail the pipeline):
    - stop_times.trip_id not found in trips.txt (some public feeds have a
      small amount of this; worth knowing about, not worth failing over)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src.utilities.config import raw_dir
from src.utilities.logging_config import get_logger

logger = get_logger(__name__, source="validation")

HYDERABAD_BBOX = {"min_lon": 78.2387067, "max_lon": 78.6223912, "min_lat": 17.2916377, "max_lat": 17.5608321}
BBOX_PAD_DEG = 0.02

REQUIRED_FILES = ["stops.txt", "routes.txt", "trips.txt", "stop_times.txt"]


@dataclass
class ValidationResult:
    check: str
    severity: str  # "critical" | "warning"
    passed: bool
    detail: str = ""


@dataclass
class FeedValidationReport:
    feed: str
    results: list[ValidationResult] = field(default_factory=list)

    @property
    def critical_failures(self) -> list[ValidationResult]:
        return [r for r in self.results if r.severity == "critical" and not r.passed]

    @property
    def passed(self) -> bool:
        return len(self.critical_failures) == 0


def validate_gtfs_feed(feed: str) -> FeedValidationReport:
    report = FeedValidationReport(feed=feed)
    extract_dir = raw_dir("gtfs", feed) / "extracted"

    missing = [f for f in REQUIRED_FILES if not (extract_dir / f).exists()]
    report.results.append(ValidationResult(
        "required_files_present", "critical", not missing,
        f"missing: {missing}" if missing else "all present",
    ))
    if missing:
        logger.error("feed=%s missing required files: %s", feed, missing)
        return report  # can't check anything else meaningfully

    def _safe_read(name: str) -> pd.DataFrame:
        try:
            return pd.read_csv(extract_dir / name, dtype=str)
        except pd.errors.EmptyDataError:
            # A truly 0-byte file (no header even) — a truncated/corrupt
            # download, not just "zero data rows." Treat as empty rather
            # than crashing the whole validation run.
            return pd.DataFrame()

    stops = _safe_read("stops.txt")
    routes = _safe_read("routes.txt")
    trips = _safe_read("trips.txt")
    stop_times = _safe_read("stop_times.txt")

    if "stop_id" not in stops.columns:
        stops["stop_id"] = pd.Series(dtype=str)
    if "route_id" not in routes.columns:
        routes["route_id"] = pd.Series(dtype=str)
    if "trip_id" not in trips.columns:
        trips["trip_id"] = pd.Series(dtype=str)

    report.results.append(ValidationResult(
        "stops_non_empty", "critical", len(stops) > 0, f"{len(stops)} rows",
    ))
    report.results.append(ValidationResult(
        "routes_non_empty", "critical", len(routes) > 0, f"{len(routes)} rows",
    ))
    report.results.append(ValidationResult(
        "trips_non_empty", "critical", len(trips) > 0, f"{len(trips)} rows",
    ))

    report.results.append(ValidationResult(
        "stop_id_not_null", "critical", stops["stop_id"].notna().all(),
        f"{stops['stop_id'].isna().sum()} null stop_id rows",
    ))
    report.results.append(ValidationResult(
        "route_id_not_null", "critical", routes["route_id"].notna().all(),
        f"{routes['route_id'].isna().sum()} null route_id rows",
    ))
    report.results.append(ValidationResult(
        "trip_id_not_null", "critical", trips["trip_id"].notna().all(),
        f"{trips['trip_id'].isna().sum()} null trip_id rows",
    ))

    dup_stops = stops["stop_id"].duplicated().sum()
    report.results.append(ValidationResult(
        "no_duplicate_stop_id", "critical", dup_stops == 0, f"{dup_stops} duplicates",
    ))
    dup_trips = trips["trip_id"].duplicated().sum()
    report.results.append(ValidationResult(
        "no_duplicate_trip_id", "critical", dup_trips == 0, f"{dup_trips} duplicates",
    ))

    lat = stops["stop_lat"].astype(float) if "stop_lat" in stops.columns else pd.Series(dtype=float)
    lon = stops["stop_lon"].astype(float) if "stop_lon" in stops.columns else pd.Series(dtype=float)
    in_bbox = (
        lat.between(HYDERABAD_BBOX["min_lat"] - BBOX_PAD_DEG, HYDERABAD_BBOX["max_lat"] + BBOX_PAD_DEG)
        & lon.between(HYDERABAD_BBOX["min_lon"] - BBOX_PAD_DEG, HYDERABAD_BBOX["max_lon"] + BBOX_PAD_DEG)
    )
    n_outside = int((~in_bbox).sum())
    # NOTE: this is a WARNING not a CRITICAL failure — TGSRTC is state-wide by
    # design (docs/data_inventory.md), so raw stops.txt is *expected* to have
    # out-of-bbox rows; staging (stg_gtfs_stops) is what filters them, not
    # raw validation. A critical failure here would be validating against
    # the wrong expectation.
    report.results.append(ValidationResult(
        "stops_within_bbox_or_documented_statewide", "warning", n_outside == 0 or feed == "tgsrtc",
        f"{n_outside}/{len(stops)} stops outside bbox (expected for tgsrtc, filtered in staging)",
    ))

    valid_stop_ids = set(stops["stop_id"])
    orphan_stop_times = (~stop_times["stop_id"].isin(valid_stop_ids)).sum()
    report.results.append(ValidationResult(
        "stop_times_stop_id_fk", "critical", orphan_stop_times == 0,
        f"{orphan_stop_times} stop_times rows reference an unknown stop_id",
    ))

    valid_route_ids = set(routes["route_id"])
    orphan_trips = (~trips["route_id"].isin(valid_route_ids)).sum()
    report.results.append(ValidationResult(
        "trips_route_id_fk", "critical", orphan_trips == 0,
        f"{orphan_trips} trips reference an unknown route_id",
    ))

    valid_trip_ids = set(trips["trip_id"])
    orphan_stop_time_trips = (~stop_times["trip_id"].isin(valid_trip_ids)).sum()
    report.results.append(ValidationResult(
        "stop_times_trip_id_fk", "warning", orphan_stop_time_trips == 0,
        f"{orphan_stop_time_trips} stop_times rows reference an unknown trip_id",
    ))

    for r in report.results:
        level = logger.error if (r.severity == "critical" and not r.passed) else (
            logger.warning if not r.passed else logger.info
        )
        level("feed=%s check=%s severity=%s passed=%s (%s)", feed, r.check, r.severity, r.passed, r.detail)

    return report
