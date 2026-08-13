"""Generic GTFS ZIP ingester, driven by config/sources.yaml.

Used for both `hmrl_gtfs` and `tgsrtc_gtfs` — the two feeds have different
file sets (TGSRTC has no shapes.txt, no fares) so this module adapts to
whatever is actually inside the archive rather than assuming a fixed file
list, per the master-prompt rule "inspect the actual downloaded GTFS archive
and adapt the pipeline to the available files."
"""
from __future__ import annotations

import csv
import uuid
import zipfile
from pathlib import Path
from typing import Any

from ingestion.opencity.ckan_client import resolve_resource
from src.utilities import cache, storage
from src.utilities.config import get_source, raw_dir
from src.utilities.lineage import LineageRecord, write_lineage
from src.utilities.logging_config import get_logger

# GTFS files that are always required for a feed to be usable at all.
CORE_REQUIRED_FILES = ["stops.txt", "routes.txt", "trips.txt", "stop_times.txt"]


def _count_rows(csv_path: Path) -> int:
    with open(csv_path, "r", newline="", errors="ignore") as f:
        return sum(1 for _ in csv.reader(f)) - 1  # minus header


def ingest_gtfs(source_name: str, pipeline_run_id: str | None = None, force: bool = False) -> dict[str, Any]:
    logger = get_logger(__name__, source=source_name)
    pipeline_run_id = pipeline_run_id or str(uuid.uuid4())
    cfg = get_source(source_name)

    try:
        url, resource_meta = resolve_resource(cfg, source_name)
    except Exception as exc:  # noqa: BLE001
        write_lineage(LineageRecord(
            pipeline_run_id=pipeline_run_id, source_name=source_name,
            dataset_name=cfg["dataset_name"], status="failed", error_message=str(exc),
        ))
        raise

    subdir = "hmrl" if source_name == "hmrl_gtfs" else "tgsrtc" if source_name == "tgsrtc_gtfs" else source_name
    out_dir = raw_dir("gtfs", subdir)
    zip_dest = out_dir / Path(url).name
    zip_path, was_downloaded = cache.download_if_needed(url, zip_dest, source_name, force=force)
    storage.sync_to_storage(zip_path, source_name)

    extract_dir = out_dir / "extracted"
    extract_dir.mkdir(exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        zf.extractall(extract_dir)

    present_files = sorted(p.name for p in extract_dir.glob("*.txt"))
    missing_core = [f for f in CORE_REQUIRED_FILES if f not in present_files]

    counts = {f: _count_rows(extract_dir / f) for f in present_files}
    logger.info("GTFS files present: %s", present_files)
    logger.info("Row counts: %s", counts)

    status = "success"
    error_message = None
    if missing_core or counts.get("stops.txt", 0) == 0 or counts.get("routes.txt", 0) == 0:
        status = "failed"
        error_message = f"Missing core files or zero stops/routes: missing={missing_core}, counts={counts}"
        logger.error(error_message)

    write_lineage(LineageRecord(
        pipeline_run_id=pipeline_run_id,
        source_name=source_name,
        dataset_name=cfg["dataset_name"],
        status=status,
        source_last_updated=resource_meta.get("last_modified"),
        file_hash=cache.sha256_of_file(zip_path),
        record_count=counts.get("stops.txt"),
        error_message=error_message,
        extra={"files_present": present_files, "row_counts": counts, "was_downloaded": was_downloaded},
    ))

    if status == "failed":
        raise RuntimeError(f"{source_name}: {error_message}")

    return {
        "source_name": source_name,
        "zip_path": str(zip_path),
        "extract_dir": str(extract_dir),
        "files_present": present_files,
        "row_counts": counts,
        "was_downloaded": was_downloaded,
    }


if __name__ == "__main__":
    import json
    import sys

    from src.utilities.logging_config import configure_logging
    configure_logging()
    name = sys.argv[1] if len(sys.argv) > 1 else "hmrl_gtfs"
    print(json.dumps(ingest_gtfs(name), indent=2))
