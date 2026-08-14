"""Week 3: load the already-ingested, already-validated local data
(data/raw/...) into Snowflake's RAW schema.

    python -m src.warehouse.load_raw                 # load everything available
    python -m src.warehouse.load_raw --only gtfs osm  # just these

This is deliberately a plain Python + pandas + snowflake-connector script,
not dbt — dbt (Week 6) transforms data that's *already in* the warehouse; this
script is what gets it there in the first place. GTFS tables were hand-defined
in snowflake/03_raw_tables.sql (schema is fully known); OSM/UDISE/population
use write_pandas(auto_create_table=True) because their schemas are messier or
weren't fully known ahead of time — see the comment at the top of that file.

Every load is a full overwrite (`overwrite=True`), not an incremental upsert.
GTFS/UDISE/population update at most weekly and are small enough that a full
refresh is simpler to reason about than merge logic — a legitimate choice for
this data volume, not a shortcut being hidden.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import rasterio
from snowflake.connector.pandas_tools import write_pandas

from src.utilities.config import raw_dir
from src.utilities.logging_config import configure_logging, get_logger
from src.utilities.snowflake_client import get_connection

logger = get_logger(__name__, source="warehouse_load")

# Column -> pandas dtype, applied wherever that column name appears across
# the GTFS tables (see snowflake/03_raw_tables.sql for the table DDL this
# has to line up with).
_GTFS_DTYPES: dict[str, str] = {
    "feed_source": "string", "agency_id": "string", "agency_name": "string",
    "agency_url": "string", "agency_timezone": "string", "agency_lang": "string",
    "stop_id": "string", "stop_name": "string", "stop_lat": "float64", "stop_lon": "float64",
    "zone_id": "string", "location_type": "string", "parent_station": "string", "stop_desc": "string",
    "route_id": "string", "route_short_name": "string", "route_long_name": "string",
    "route_type": "string", "route_color": "string", "route_text_color": "string",
    "trip_id": "string", "service_id": "string", "direction_id": "string",
    "trip_headsign": "string", "trip_short_name": "string", "shape_id": "string",
    "stop_sequence": "Int64", "arrival_time": "string", "departure_time": "string", "timepoint": "string",
    "start_date": "string", "end_date": "string",
    "shape_pt_lat": "float64", "shape_pt_lon": "float64", "shape_pt_sequence": "Int64",
}
_GTFS_BOOL_COLS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_GTFS_TABLE_COLUMNS: dict[str, list[str]] = {
    "GTFS_AGENCY": ["feed_source", "agency_id", "agency_name", "agency_url", "agency_timezone", "agency_lang"],
    "GTFS_STOPS": ["feed_source", "stop_id", "stop_name", "stop_lat", "stop_lon", "zone_id",
                   "location_type", "parent_station", "stop_desc"],
    "GTFS_ROUTES": ["feed_source", "route_id", "agency_id", "route_short_name", "route_long_name",
                     "route_type", "route_color", "route_text_color"],
    "GTFS_TRIPS": ["feed_source", "route_id", "trip_id", "service_id", "direction_id",
                    "trip_headsign", "trip_short_name", "shape_id"],
    "GTFS_STOP_TIMES": ["feed_source", "trip_id", "stop_sequence", "stop_id",
                         "arrival_time", "departure_time", "timepoint"],
    "GTFS_CALENDAR": ["feed_source", "service_id", *_GTFS_BOOL_COLS, "start_date", "end_date"],
    "GTFS_SHAPES": ["feed_source", "shape_id", "shape_pt_lat", "shape_pt_lon", "shape_pt_sequence"],
}


def _coerce_gtfs(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    df = df.reindex(columns=columns)
    for col in columns:
        if col in _GTFS_BOOL_COLS:
            df[col] = df[col].map({1: True, 0: False, "1": True, "0": False}).astype("boolean")
        elif col in _GTFS_DTYPES:
            df[col] = df[col].astype(_GTFS_DTYPES[col])
    return df


def _write(conn, df: pd.DataFrame, table: str, schema: str = "RAW", auto_create: bool = False) -> int:
    df = df.copy()
    if auto_create and "loaded_at" not in [c.lower() for c in df.columns]:
        # Hand-defined tables (GTFS) get loaded_at via a DDL DEFAULT; auto-created
        # tables have no DDL to put a default on, so stamp it here instead — every
        # RAW table ends up with the same "when was this loaded" column either way,
        # which staging dedup views (QUALIFY ROW_NUMBER() ... ORDER BY loaded_at) rely on.
        df["loaded_at"] = datetime.now(timezone.utc).replace(tzinfo=None)  # naive UTC, matches TIMESTAMP_NTZ (see snowflake/03_raw_tables.sql)
    df.columns = [c.upper() for c in df.columns]
    success, n_chunks, n_rows, _ = write_pandas(
        conn, df, table_name=table.upper(), schema=schema, database="URBAN_MOBILITY_DB",
        auto_create_table=auto_create, overwrite=True, quote_identifiers=True,
    )
    if not success:
        raise RuntimeError(f"write_pandas reported failure for {schema}.{table}")
    logger.info("Loaded %d rows -> %s.%s", n_rows, schema, table)
    return n_rows


def load_gtfs(conn) -> dict[str, int]:
    frames: dict[str, list[pd.DataFrame]] = {t: [] for t in _GTFS_TABLE_COLUMNS}
    for feed, filename_map in [
        ("hmrl", {"agency": "agency.txt", "stops": "stops.txt", "routes": "routes.txt",
                   "trips": "trips.txt", "stop_times": "stop_times.txt", "calendar": "calendar.txt",
                   "shapes": "shapes.txt"}),
        ("tgsrtc", {"agency": "agency.txt", "stops": "stops.txt", "routes": "routes.txt",
                     "trips": "trips.txt", "stop_times": "stop_times.txt", "calendar": "calendar.txt"}),
    ]:
        extract_dir = raw_dir("gtfs", feed) / "extracted"
        if not extract_dir.exists():
            logger.warning("No extracted GTFS found for feed=%s (run ingestion first) — skipping", feed)
            continue
        for key, fname in filename_map.items():
            path = extract_dir / fname
            if not path.exists():
                continue
            df = pd.read_csv(path, dtype=str)  # read everything as str first; _coerce_gtfs retypes
            df["feed_source"] = feed
            table = {"agency": "GTFS_AGENCY", "stops": "GTFS_STOPS", "routes": "GTFS_ROUTES",
                     "trips": "GTFS_TRIPS", "stop_times": "GTFS_STOP_TIMES",
                     "calendar": "GTFS_CALENDAR", "shapes": "GTFS_SHAPES"}[key]
            frames[table].append(_coerce_gtfs(df, _GTFS_TABLE_COLUMNS[table]))

    counts: dict[str, int] = {}
    for table, dfs in frames.items():
        if not dfs:
            continue
        combined = pd.concat(dfs, ignore_index=True)
        counts[table] = _write(conn, combined, table, auto_create=False)
    return counts


def load_osm(conn) -> dict[str, int]:
    osm_root = raw_dir("osm")
    rows: list[dict[str, Any]] = []
    for json_path in sorted(osm_root.glob("*/*.json")):
        category = json_path.stem
        data = json.loads(json_path.read_text())
        for el in data.get("elements", []):
            if el.get("type") == "node":
                lat, lon = el.get("lat"), el.get("lon")
            else:
                geom = el.get("geometry") or []
                if not geom:
                    continue
                lat = sum(p["lat"] for p in geom) / len(geom)
                lon = sum(p["lon"] for p in geom) / len(geom)
            rows.append({
                "category": category,
                "osm_id": el.get("id"),
                "element_type": el.get("type"),
                "lat": lat,
                "lon": lon,
                "tags_json": json.dumps(el.get("tags", {})),
            })
    if not rows:
        logger.warning("No OSM extracts found under data/raw/osm/ — skipping")
        return {}
    df = pd.DataFrame(rows)
    n = _write(conn, df, "OSM_FEATURES", auto_create=True)
    return {"OSM_FEATURES": n}


def load_udise(conn) -> dict[str, int]:
    udise_dir = raw_dir("udise")
    counts: dict[str, int] = {}
    name_to_table = {
        "hyderabad_profile_part_1": "UDISE_PROFILE_1",
        "hyderabad_profile_part_2": "UDISE_PROFILE_2",
        "hyderabad_facilities": "UDISE_FACILITIES",
        "hyderabad_enrolment_data_part_1": "UDISE_ENROLMENT_1",
        "hyderabad_enrolment_data_part_2": "UDISE_ENROLMENT_2",
        "hyderabad_teachers_data": "UDISE_TEACHERS",
    }
    for csv_path in sorted(udise_dir.glob("*.csv")):
        table = name_to_table.get(csv_path.stem)
        if not table:
            continue
        df = pd.read_csv(csv_path, dtype=str)
        counts[table] = _write(conn, df, table, auto_create=True)
    if not counts:
        logger.warning("No UDISE CSVs found under data/raw/udise/ — skipping")
    return counts


def load_population(conn) -> dict[str, int]:
    pop_path = raw_dir("population") / "hyderabad_population_2020_1km.tif"
    if not pop_path.exists():
        logger.warning("No clipped population raster found — skipping")
        return {}
    with rasterio.open(pop_path) as src:
        band = src.read(1)
        nodata = src.nodata
        rows = []
        for r in range(band.shape[0]):
            for c in range(band.shape[1]):
                val = float(band[r, c])
                if nodata is not None and val == nodata:
                    continue
                if val <= 0:
                    continue
                lon, lat = src.xy(r, c)
                rows.append({"lon": lon, "lat": lat, "population_estimate": val})
    if not rows:
        return {}
    df = pd.DataFrame(rows)
    n = _write(conn, df, "POPULATION_GRID_CELLS", auto_create=True)
    return {"POPULATION_GRID_CELLS": n}


def load_boundaries(conn) -> dict[str, int]:
    boundary_dir = raw_dir("boundaries")
    rows = []
    for kml_path in sorted(boundary_dir.glob("*.kml")):
        rows.append({"resource_name": kml_path.stem, "kml_text": kml_path.read_text(errors="ignore")})
    if not rows:
        logger.warning("No boundary KML files found — skipping")
        return {}
    df = pd.DataFrame(rows)
    n = _write(conn, df, "GHMC_BOUNDARIES_RAW", auto_create=True)
    return {"GHMC_BOUNDARIES_RAW": n}


STEPS = {
    "gtfs": load_gtfs,
    "osm": load_osm,
    "udise": load_udise,
    "population": load_population,
    "boundaries": load_boundaries,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Load data/raw/ into Snowflake RAW schema")
    parser.add_argument("--only", nargs="*", choices=list(STEPS.keys()), help="Run only these steps")
    args = parser.parse_args()
    configure_logging()

    conn = get_connection()
    try:
        results: dict[str, Any] = {}
        for name, fn in STEPS.items():
            if args.only and name not in args.only:
                continue
            logger.info("=== Loading %s ===", name)
            try:
                results[name] = fn(conn)
            except Exception as exc:  # noqa: BLE001
                logger.error("Loading %s failed: %s", name, exc)
                results[name] = {"error": str(exc)}
        print(json.dumps(results, indent=2, default=str))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    import sys
    sys.exit(main())
