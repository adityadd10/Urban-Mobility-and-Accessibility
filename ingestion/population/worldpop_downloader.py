"""WorldPop population ingestion.

Original design used GDAL's /vsicurl/ virtual filesystem to window-read only
the Hyderabad bbox from the remote India raster without downloading it whole.
**That does not work against data.worldpop.org**: the server advertises
`Accept-Ranges: bytes` but does not actually honor HTTP Range requests (a
live GET with `Range: bytes=0-1023` still returns a full `200 OK` with the
entire Content-Length, not `206 Partial Content` — verified directly during
Phase 2 implementation, independent of which file was requested). GDAL
correctly detects this and refuses windowed reads.

Fallback that keeps everything automated: use WorldPop's **1km aggregated**
product (`ind_ppp_2020_1km_Aggregated.tif`, ~19MB) instead of the 100m
product (~1.72GB). At that size a full download is cheap and the pipeline
still clips automatically to the Hyderabad bbox — no manual step, just a
resolution trade-off (1km cells instead of 100m), which is documented as a
limitation in config/sources.yaml and docs/data_inventory.md.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

import numpy as np
import rasterio
from rasterio.windows import from_bounds

from src.utilities import cache, storage
from src.utilities.config import get_source, raw_dir
from src.utilities.lineage import LineageRecord, write_lineage
from src.utilities.logging_config import get_logger

SOURCE_NAME = "population_worldpop"
logger = get_logger(__name__, source=SOURCE_NAME)


def _load_bbox() -> dict[str, float]:
    bbox_path = raw_dir("boundaries") / "hyderabad_bbox.json"
    if not bbox_path.exists():
        raise RuntimeError("Hyderabad bbox not found — run boundary_downloader first")
    return json.loads(bbox_path.read_text())


def ingest_population(pipeline_run_id: str | None = None, pad_deg: float = 0.02, force: bool = False) -> dict[str, Any]:
    pipeline_run_id = pipeline_run_id or str(uuid.uuid4())
    cfg = get_source(SOURCE_NAME)
    url = cfg["resource_url"]
    bbox = _load_bbox()

    west, east = bbox["min_lon"] - pad_deg, bbox["max_lon"] + pad_deg
    south, north = bbox["min_lat"] - pad_deg, bbox["max_lat"] + pad_deg

    out_dir = raw_dir("population")
    india_path = out_dir / "india_population_2020_1km.tif"
    clipped_path = out_dir / "hyderabad_population_2020_1km.tif"

    try:
        india_path, was_downloaded = cache.download_if_needed(url, india_path, SOURCE_NAME, force=force)
        storage.sync_to_storage(india_path, SOURCE_NAME)

        with rasterio.open(india_path) as src:
            window = from_bounds(west, south, east, north, transform=src.transform)
            data = src.read(1, window=window)
            transform = src.window_transform(window)
            profile = src.profile.copy()
            profile.update({
                "height": data.shape[0],
                "width": data.shape[1],
                "transform": transform,
                "driver": "GTiff",
                "compress": "deflate",
            })
            with rasterio.open(clipped_path, "w", **profile) as dst:
                dst.write(data, 1)
            nodata = profile.get("nodata")
    except Exception as exc:  # noqa: BLE001
        write_lineage(LineageRecord(
            pipeline_run_id=pipeline_run_id, source_name=SOURCE_NAME,
            dataset_name=cfg["dataset_name"], status="failed", error_message=str(exc),
        ))
        raise

    valid = data[data != nodata] if nodata is not None else data.ravel()
    valid = valid[~np.isnan(valid)]
    total_population = float(np.nansum(valid[valid > 0])) if valid.size else 0.0
    n_cells = int(valid.size)

    storage.sync_to_storage(clipped_path, SOURCE_NAME)

    write_lineage(LineageRecord(
        pipeline_run_id=pipeline_run_id,
        source_name=SOURCE_NAME,
        dataset_name=cfg["dataset_name"],
        status="success",
        record_count=n_cells,
        extra={
            "bbox": bbox,
            "total_population_estimate": total_population,
            "raster_shape": list(data.shape),
            "india_source_path": str(india_path),
            "source_was_downloaded_this_run": was_downloaded,
            "resolution": "1km (WorldPop aggregated product — see notes in config/sources.yaml)",
        },
    ))
    logger.info("Clipped population raster: %s cells, estimated population %.0f", n_cells, total_population)
    return {
        "out_path": str(clipped_path),
        "raster_shape": list(data.shape),
        "cell_count": n_cells,
        "total_population_estimate": total_population,
    }


if __name__ == "__main__":
    from src.utilities.logging_config import configure_logging
    configure_logging()
    print(json.dumps(ingest_population(), indent=2))
