"""GHMC boundary/wards/zones ingestion + Hyderabad bounding-box derivation.

This runs first in the pipeline: every other spatial ingester (OSM, WorldPop,
and the TGSRTC state-wide GTFS stop filter) needs the Hyderabad bounding box
this module derives from the real GHMC boundary KML.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from ingestion.opencity.ckan_client import package_show
from src.utilities import cache, storage
from src.utilities.config import get_source, raw_dir
from src.utilities.lineage import LineageRecord, write_lineage
from src.utilities.logging_config import get_logger

logger = get_logger(__name__, source="ghmc_boundaries")

SOURCE_NAME = "ghmc_boundaries"
_COORD_RE = re.compile(r"<coordinates>(.*?)</coordinates>", re.DOTALL | re.IGNORECASE)


def _parse_kml_bbox(kml_path: Path) -> dict[str, float]:
    text = kml_path.read_text(errors="ignore")
    lons: list[float] = []
    lats: list[float] = []
    for block in _COORD_RE.findall(text):
        for triple in block.split():
            parts = triple.strip().split(",")
            if len(parts) >= 2:
                try:
                    lon, lat = float(parts[0]), float(parts[1])
                except ValueError:
                    continue
                lons.append(lon)
                lats.append(lat)
    if not lons or not lats:
        raise ValueError(f"No coordinates parsed from {kml_path}")
    return {"min_lon": min(lons), "max_lon": max(lons), "min_lat": min(lats), "max_lat": max(lats)}


def ingest_boundaries(pipeline_run_id: str | None = None, force: bool = False) -> dict[str, Any]:
    pipeline_run_id = pipeline_run_id or str(uuid.uuid4())
    cfg = get_source(SOURCE_NAME)
    dataset_id = cfg["discovery"]["dataset_id"] if "discovery" in cfg else "15cb7d8d-eed1-4aad-8cd7-f281cbf4f94f"

    try:
        pkg = package_show(dataset_id)
        resources = pkg.get("resources", [])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Live CKAN lookup failed (%s), using pinned resource_url only for boundary", exc)
        resources = [{"name": "GHMC Boundary (pinned)", "format": "KML", "url": cfg["resource_url"]}]

    out_dir = raw_dir("boundaries")
    downloaded: list[dict[str, Any]] = []
    boundary_path: Path | None = None

    for res in resources:
        if str(res.get("format", "")).upper() != "KML":
            continue
        name = res.get("name", "resource")
        safe_name = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()
        dest = out_dir / f"{safe_name}.kml"
        path, was_downloaded = cache.download_if_needed(res["url"], dest, SOURCE_NAME, force=force)
        storage.sync_to_storage(path, SOURCE_NAME)
        downloaded.append({"name": name, "path": str(path), "downloaded": was_downloaded})
        if "boundary" in safe_name:
            boundary_path = path

    if boundary_path is None and downloaded:
        boundary_path = Path(downloaded[0]["path"])  # best effort
    if boundary_path is None:
        raise RuntimeError("No GHMC boundary KML resource found/downloaded")

    bbox = _parse_kml_bbox(boundary_path)
    bbox_path = out_dir / "hyderabad_bbox.json"
    bbox_path.write_text(json.dumps(bbox, indent=2))
    logger.info("Derived Hyderabad bbox: %s", bbox)

    write_lineage(LineageRecord(
        pipeline_run_id=pipeline_run_id,
        source_name=SOURCE_NAME,
        dataset_name="GHMC Boundary/Wards/Zones",
        status="success",
        record_count=len(downloaded),
        extra={"bbox": bbox, "resources": downloaded},
    ))
    return {"bbox": bbox, "resources": downloaded, "bbox_path": str(bbox_path)}


if __name__ == "__main__":
    from src.utilities.logging_config import configure_logging
    configure_logging()
    result = ingest_boundaries()
    print(json.dumps(result, indent=2))
