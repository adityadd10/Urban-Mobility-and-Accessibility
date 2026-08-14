"""OSM + population spatial validation. See gtfs_validation.py for the
overall shape (ValidationResult / severity convention).
"""
from __future__ import annotations

import json

import numpy as np
import rasterio

from src.utilities.config import raw_dir
from src.utilities.logging_config import get_logger
from src.validation.gtfs_validation import BBOX_PAD_DEG, HYDERABAD_BBOX, FeedValidationReport, ValidationResult

logger = get_logger(__name__, source="validation")


def validate_osm() -> FeedValidationReport:
    report = FeedValidationReport(feed="osm")
    osm_root = raw_dir("osm")
    json_files = sorted(osm_root.glob("*/*.json"))

    if not json_files:
        report.results.append(ValidationResult("osm_categories_present", "warning", False, "no OSM extracts found on disk"))
        return report

    total_elements = 0
    total_outside_bbox = 0
    total_missing_coords = 0

    for path in json_files:
        data = json.loads(path.read_text())
        elements = data.get("elements", [])
        total_elements += len(elements)
        for el in elements:
            if el.get("type") == "node":
                lat, lon = el.get("lat"), el.get("lon")
            else:
                geom = el.get("geometry") or []
                if not geom:
                    total_missing_coords += 1
                    continue
                lat = sum(p["lat"] for p in geom) / len(geom)
                lon = sum(p["lon"] for p in geom) / len(geom)
            if lat is None or lon is None:
                total_missing_coords += 1
                continue
            if not (
                HYDERABAD_BBOX["min_lat"] - BBOX_PAD_DEG <= lat <= HYDERABAD_BBOX["max_lat"] + BBOX_PAD_DEG
                and HYDERABAD_BBOX["min_lon"] - BBOX_PAD_DEG <= lon <= HYDERABAD_BBOX["max_lon"] + BBOX_PAD_DEG
            ):
                total_outside_bbox += 1

    report.results.append(ValidationResult(
        "osm_categories_present", "warning", len(json_files) >= 5,
        f"{len(json_files)}/7 categories present (see docs/phase2_ingestion_report.md for known Overpass outages)",
    ))
    report.results.append(ValidationResult(
        "osm_coordinates_present", "critical", total_missing_coords == 0,
        f"{total_missing_coords}/{total_elements} elements missing coordinates",
    ))
    report.results.append(ValidationResult(
        "osm_within_bbox", "warning", total_outside_bbox == 0,
        f"{total_outside_bbox}/{total_elements} elements outside bbox (Overpass queries were already bbox-scoped at extraction)",
    ))

    for r in report.results:
        level = logger.error if (r.severity == "critical" and not r.passed) else (
            logger.warning if not r.passed else logger.info
        )
        level("osm check=%s severity=%s passed=%s (%s)", r.check, r.severity, r.passed, r.detail)
    return report


def validate_population() -> FeedValidationReport:
    report = FeedValidationReport(feed="population")
    pop_path = raw_dir("population") / "hyderabad_population_2020_1km.tif"

    if not pop_path.exists():
        report.results.append(ValidationResult("population_raster_present", "critical", False, "clipped raster not found"))
        return report

    with rasterio.open(pop_path) as src:
        band = src.read(1)
        nodata = src.nodata
        crs_ok = src.crs is not None
        valid = band[band != nodata] if nodata is not None else band
        negative = int((valid < 0).sum())
        n_valid = int(np.sum(valid > 0))

    report.results.append(ValidationResult("population_raster_present", "critical", True, str(pop_path)))
    report.results.append(ValidationResult("population_has_valid_crs", "critical", crs_ok, str(src.crs) if crs_ok else "no CRS"))
    report.results.append(ValidationResult("population_no_negative_values", "critical", negative == 0, f"{negative} negative cells"))
    report.results.append(ValidationResult("population_has_coverage", "critical", n_valid > 0, f"{n_valid} populated cells"))

    for r in report.results:
        level = logger.error if (r.severity == "critical" and not r.passed) else logger.info
        level("population check=%s severity=%s passed=%s (%s)", r.check, r.severity, r.passed, r.detail)
    return report
