"""OpenCity CKAN API discovery client.

Resolves the *current* resource URL for a dataset at run time instead of
trusting a hard-coded URL. Falls back to the `resource_url` recorded in
config/sources.yaml (verified 2026-08-13) only if the live CKAN API call
fails, and logs loudly when that happens so a stale fallback is never silent.
"""
from __future__ import annotations

from typing import Any

from src.utilities import http_client
from src.utilities.logging_config import get_logger

logger = get_logger(__name__)

PACKAGE_SHOW = "https://data.opencity.in/api/3/action/package_show"
PACKAGE_SEARCH = "https://data.opencity.in/api/3/action/package_search"


def package_show(dataset_id: str) -> dict[str, Any]:
    resp = http_client.get(PACKAGE_SHOW, params={"id": dataset_id})
    payload = resp.json()
    if not payload.get("success"):
        raise RuntimeError(f"CKAN package_show failed for {dataset_id}: {payload}")
    return payload["result"]


def package_search(query: str) -> list[dict[str, Any]]:
    resp = http_client.get(PACKAGE_SEARCH, params={"q": query})
    payload = resp.json()
    if not payload.get("success"):
        raise RuntimeError(f"CKAN package_search failed for {query!r}: {payload}")
    return payload["result"]["results"]


def resolve_resource(source_cfg: dict[str, Any], source_name: str) -> tuple[str, dict[str, Any]]:
    """Return (resource_url, resource_metadata) using the source's `discovery`
    block, falling back to the static `resource_url` in sources.yaml.
    """
    discovery = source_cfg.get("discovery")
    static_fallback = source_cfg.get("resource_url")

    if not discovery:
        if not static_fallback:
            raise RuntimeError(f"{source_name}: no discovery method and no static resource_url configured")
        return static_fallback, {}

    try:
        dataset_id = discovery["dataset_id"]
        pkg = package_show(dataset_id)
        match = discovery.get("resource_match", {})
        resources = pkg.get("resources", [])
        candidates = [r for r in resources if all(str(r.get(k, "")).upper() == str(v).upper() for k, v in match.items())]
        if not candidates:
            raise RuntimeError(f"No resource in dataset {dataset_id} matches {match}")
        # Prefer the most recently modified matching resource.
        candidates.sort(key=lambda r: r.get("last_modified") or r.get("created") or "", reverse=True)
        chosen = candidates[0]
        url = chosen["url"]
        logger.info("Resolved %s via live CKAN discovery -> %s", source_name, url, extra={"source": source_name})
        return url, chosen
    except Exception as exc:  # noqa: BLE001 — any discovery failure falls back loudly
        if static_fallback:
            logger.warning(
                "Live CKAN discovery failed for %s (%s) — falling back to pinned resource_url from sources.yaml. "
                "This URL was verified 2026-08-13 and may go stale.",
                source_name, exc, extra={"source": source_name},
            )
            return static_fallback, {}
        raise
