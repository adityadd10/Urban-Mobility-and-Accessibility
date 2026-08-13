"""OSM extraction orchestration: one small Overpass query per POI category,
clipped to the Hyderabad bbox derived from the real GHMC boundary
(ingestion/opencity/boundary_downloader.py), saved under
data/raw/osm/{transport|healthcare|education}/.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from ingestion.osm.overpass_client import bbox_query, cached_query
from src.utilities import storage
from src.utilities.config import raw_dir
from src.utilities.lineage import LineageRecord, write_lineage
from src.utilities.logging_config import get_logger

SOURCE_NAME = "osm_overpass"
logger = get_logger(__name__, source=SOURCE_NAME)

CATEGORIES: dict[str, dict[str, str]] = {
    "hospitals":              {"element": "node", "tag_filter": '["amenity"="hospital"]',        "subdir": "healthcare"},
    "clinics":                {"element": "node", "tag_filter": '["amenity"="clinic"]',           "subdir": "healthcare"},
    "schools":                {"element": "node", "tag_filter": '["amenity"="school"]',           "subdir": "education"},
    "colleges_universities":  {"element": "node", "tag_filter": '["amenity"~"^(college|university)$"]', "subdir": "education"},
    "railway_stations":       {"element": "node", "tag_filter": '["railway"="station"]',          "subdir": "transport"},
    "transit_platforms":      {"element": "node", "tag_filter": '["public_transport"="platform"]', "subdir": "transport"},
    "major_roads":            {"element": "way",  "tag_filter": '["highway"~"^(primary|secondary|tertiary|trunk)$"]', "subdir": "transport"},
}


def _load_bbox() -> dict[str, float]:
    bbox_path = raw_dir("boundaries") / "hyderabad_bbox.json"
    if not bbox_path.exists():
        raise RuntimeError(
            "Hyderabad bbox not found — run ingestion.opencity.boundary_downloader first "
            "(OSM extraction depends on the real GHMC boundary, not a hard-coded box)."
        )
    return json.loads(bbox_path.read_text())


def ingest_osm(pipeline_run_id: str | None = None, force: bool = False, categories: list[str] | None = None) -> dict[str, Any]:
    pipeline_run_id = pipeline_run_id or str(uuid.uuid4())
    bbox = _load_bbox()
    south, west, north, east = bbox["min_lat"], bbox["min_lon"], bbox["max_lat"], bbox["max_lon"]

    results: dict[str, Any] = {}
    selected = categories or list(CATEGORIES.keys())

    for i, name in enumerate(selected):
        spec = CATEGORIES[name]
        out_path = raw_dir("osm", spec["subdir"]) / f"{name}.json"
        ql = bbox_query(spec["tag_filter"], spec["element"], south, west, north, east)
        try:
            data = cached_query(out_path, ql, force=force)
            storage.sync_to_storage(out_path, SOURCE_NAME)
            n_elements = len(data.get("elements", []))
            results[name] = {"path": str(out_path), "element_count": n_elements}
            logger.info("OSM category=%s elements=%d -> %s", name, n_elements, out_path)
            write_lineage(LineageRecord(
                pipeline_run_id=pipeline_run_id, source_name=SOURCE_NAME,
                dataset_name=f"osm:{name}", status="success", record_count=n_elements,
                extra={"bbox": bbox},
            ))
        except Exception as exc:  # noqa: BLE001 — OSM is should_have, one failed category shouldn't kill the run
            logger.error("OSM category=%s failed: %s", name, exc)
            results[name] = {"error": str(exc)}
            write_lineage(LineageRecord(
                pipeline_run_id=pipeline_run_id, source_name=SOURCE_NAME,
                dataset_name=f"osm:{name}", status="failed", error_message=str(exc),
            ))
        if i < len(selected) - 1:
            time.sleep(8)  # be polite between queries to the shared public server

    return {"bbox": bbox, "categories": results}


if __name__ == "__main__":
    from src.utilities.logging_config import configure_logging
    configure_logging()
    print(json.dumps(ingest_osm(), indent=2))
