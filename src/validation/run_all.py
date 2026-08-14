"""Data quality gate: runs every validator, writes a report, and exits
non-zero if ANY critical check failed — "if GTFS stops = 0, PIPELINE FAILED,
do not silently continue," applied for real.

    python -m src.validation.run_all

Called as the `validate_raw_data` task in airflow/dags/urban_mobility_pipeline.py,
between ingestion and the Snowflake load — bad data is caught before it
reaches the warehouse, not after.
"""
from __future__ import annotations

import json
import sys

from src.utilities.config import metadata_dir
from src.utilities.logging_config import configure_logging, get_logger
from src.validation.gtfs_validation import validate_gtfs_feed
from src.validation.spatial_validation import validate_osm, validate_population
from src.validation.udise_validation import validate_udise

logger = get_logger(__name__, source="validation")


def main() -> int:
    configure_logging()
    reports = {
        "hmrl_gtfs": validate_gtfs_feed("hmrl"),
        "tgsrtc_gtfs": validate_gtfs_feed("tgsrtc"),
        "osm": validate_osm(),
        "population": validate_population(),
        "udise": validate_udise(),
    }

    summary = {}
    any_critical_failure = False
    for name, report in reports.items():
        failures = [r.check for r in report.critical_failures]
        summary[name] = {
            "status": "PASS" if report.passed else "FAIL",
            "checks_run": len(report.results),
            "critical_failures": failures,
            "warnings": [r.check for r in report.results if r.severity == "warning" and not r.passed],
        }
        if not report.passed:
            any_critical_failure = True

    overall = "FAILED" if any_critical_failure else "PASS"
    logger.info("=== Validation summary: %s ===", overall)
    for name, s in summary.items():
        logger.info("  %-12s %s (%d checks, %d critical failures, %d warnings)",
                    name, s["status"], s["checks_run"], len(s["critical_failures"]), len(s["warnings"]))

    out_path = metadata_dir().parent / "validation_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"overall_status": overall, "sources": summary}, indent=2))
    print(json.dumps({"overall_status": overall, "sources": summary}, indent=2))

    if any_critical_failure:
        logger.error("PIPELINE FAILED: one or more critical data quality checks did not pass. See %s", out_path)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
