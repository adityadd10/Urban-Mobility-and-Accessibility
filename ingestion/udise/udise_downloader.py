"""UDISE+ 2024-25 ingestion.

Attribute-only source (no coordinates — verified in docs/data_inventory.md).
Downloads every CSV resource of the Hyderabad UDISE+ 2024-25 dataset; the
schema PDF is downloaded too for reference but not parsed.
"""
from __future__ import annotations

import csv
import re
import uuid
from pathlib import Path
from typing import Any

from ingestion.opencity.ckan_client import package_show
from src.utilities import cache, storage
from src.utilities.config import get_source, raw_dir
from src.utilities.lineage import LineageRecord, write_lineage
from src.utilities.logging_config import get_logger

SOURCE_NAME = "udise_schools"
logger = get_logger(__name__, source=SOURCE_NAME)


def _count_rows(csv_path: Path) -> int:
    with open(csv_path, "r", newline="", errors="ignore") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def ingest_udise(pipeline_run_id: str | None = None, force: bool = False) -> dict[str, Any]:
    pipeline_run_id = pipeline_run_id or str(uuid.uuid4())
    cfg = get_source(SOURCE_NAME)
    dataset_id = cfg["discovery"]["dataset_id"]

    try:
        pkg = package_show(dataset_id)
        resources = pkg.get("resources", [])
    except Exception as exc:  # noqa: BLE001
        write_lineage(LineageRecord(
            pipeline_run_id=pipeline_run_id, source_name=SOURCE_NAME,
            dataset_name=cfg["dataset_name"], status="failed", error_message=str(exc),
        ))
        raise

    out_dir = raw_dir("udise")
    downloaded: list[dict[str, Any]] = []
    total_rows = 0

    for res in resources:
        fmt = str(res.get("format", "")).upper()
        if fmt not in ("CSV", "PDF"):
            continue
        name = res.get("name", "resource")
        safe_name = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()
        ext = "csv" if fmt == "CSV" else "pdf"
        dest = out_dir / f"{safe_name}.{ext}"
        path, was_downloaded = cache.download_if_needed(res["url"], dest, SOURCE_NAME, force=force)
        storage.sync_to_storage(path, SOURCE_NAME)
        rows = _count_rows(path) if fmt == "CSV" else None
        if rows:
            total_rows = max(total_rows, rows)  # each CSV covers the same school roster
        downloaded.append({"name": name, "format": fmt, "path": str(path), "rows": rows, "downloaded": was_downloaded})

    if not any(d["format"] == "CSV" for d in downloaded):
        msg = "No CSV resources found for UDISE+ dataset"
        write_lineage(LineageRecord(
            pipeline_run_id=pipeline_run_id, source_name=SOURCE_NAME,
            dataset_name=cfg["dataset_name"], status="failed", error_message=msg,
        ))
        raise RuntimeError(msg)

    write_lineage(LineageRecord(
        pipeline_run_id=pipeline_run_id,
        source_name=SOURCE_NAME,
        dataset_name=cfg["dataset_name"],
        status="success",
        record_count=total_rows,
        extra={"resources": downloaded, "spatial_layer": "none — see docs/data_inventory.md limitation note"},
    ))
    logger.info("UDISE+ ingestion complete: %d resources, ~%d school rows", len(downloaded), total_rows)
    return {"resources": downloaded, "record_count": total_rows}


if __name__ == "__main__":
    import json
    from src.utilities.logging_config import configure_logging
    configure_logging()
    print(json.dumps(ingest_udise(), indent=2))
