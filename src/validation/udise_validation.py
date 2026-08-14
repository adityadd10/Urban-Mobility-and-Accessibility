"""UDISE+ validation — deliberately light, matching its nice_to_have
criticality in config/sources.yaml. No coordinate check (UDISE+ has none,
by design — see docs/data_inventory.md), just duplicate/missing-value checks
on the one file that anchors every join, UDISE_PROFILE_1.
"""
from __future__ import annotations

import pandas as pd

from src.utilities.config import raw_dir
from src.utilities.logging_config import get_logger
from src.validation.gtfs_validation import FeedValidationReport, ValidationResult

logger = get_logger(__name__, source="validation")


def validate_udise() -> FeedValidationReport:
    report = FeedValidationReport(feed="udise")
    path = raw_dir("udise") / "hyderabad_profile_part_1.csv"

    if not path.exists():
        report.results.append(ValidationResult("udise_profile_present", "warning", False, "hyderabad_profile_part_1.csv not found"))
        return report

    df = pd.read_csv(path, dtype=str)
    dup = df["pseudocode"].duplicated().sum()
    missing_pseudocode = df["pseudocode"].isna().sum()

    report.results.append(ValidationResult("udise_profile_present", "warning", True, f"{len(df)} rows"))
    report.results.append(ValidationResult("udise_no_duplicate_pseudocode", "warning", dup == 0, f"{dup} duplicates"))
    report.results.append(ValidationResult("udise_pseudocode_not_null", "warning", missing_pseudocode == 0, f"{missing_pseudocode} missing"))

    for r in report.results:
        level = logger.info if r.passed else logger.warning
        level("udise check=%s passed=%s (%s)", r.check, r.passed, r.detail)
    return report
