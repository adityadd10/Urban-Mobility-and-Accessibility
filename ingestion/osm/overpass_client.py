"""Overpass API client: small per-category queries, multi-endpoint fallback,
retry with exponential backoff, and on-disk caching so development never
re-hits the public servers for data already fetched.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import requests

from src.utilities.config import env
from src.utilities.logging_config import get_logger

logger = get_logger(__name__, source="osm_overpass")

DEFAULT_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# Public Overpass mirrors reject requests with no/generic User-Agent as
# likely-abusive bot traffic — this identifies us honestly, per Overpass
# etiquette (https://wiki.openstreetmap.org/wiki/Overpass_API).
_HEADERS = {
    "User-Agent": "urban-mobility-intelligence-platform/0.1 (portfolio project; contact: adityadd2000@gmail.com)",
    "Accept": "application/json",
}


def endpoints() -> list[str]:
    raw = env("OVERPASS_ENDPOINTS")
    if raw:
        return [e.strip() for e in raw.split(",") if e.strip()]
    return DEFAULT_ENDPOINTS


def run_query(ql: str, timeout: int = 90, max_retries_per_endpoint: int = 1) -> dict[str, Any]:
    """POST an Overpass QL query, trying each configured endpoint in turn with
    exponential backoff, before giving up.
    """
    last_error: Exception | None = None
    for ep in endpoints():
        backoff = 5.0
        for attempt in range(1, max_retries_per_endpoint + 1):
            try:
                resp = requests.post(ep, data={"data": ql}, timeout=timeout, headers=_HEADERS)
                if resp.status_code == 200 and "json" in resp.headers.get("content-type", ""):
                    return resp.json()
                last_error = RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                logger.warning(
                    "Overpass endpoint %s returned status=%s attempt=%d/%d body=%s",
                    ep, resp.status_code, attempt, max_retries_per_endpoint, resp.text[:200],
                )
            except requests.RequestException as exc:
                last_error = exc
                logger.warning("Overpass endpoint %s failed (%s) attempt=%d/%d", ep, exc, attempt, max_retries_per_endpoint)
            time.sleep(backoff)
            backoff *= 2
        logger.warning("Exhausted retries on endpoint %s, trying next endpoint", ep)
    raise RuntimeError(f"All Overpass endpoints failed. Last error: {last_error}")


def bbox_query(tag_filter: str, element: str, south: float, west: float, north: float, east: float, timeout: int = 60) -> str:
    return (
        f"[out:json][timeout:{timeout}];"
        f"({element}{tag_filter}({south},{west},{north},{east}););"
        f"out geom;"
    )


def cached_query(cache_path: Path, ql: str, force: bool = False) -> dict[str, Any]:
    if cache_path.exists() and not force:
        logger.info("Using cached OSM extract %s (skip Overpass call)", cache_path)
        return json.loads(cache_path.read_text())
    result = run_query(ql)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(result))
    return result
