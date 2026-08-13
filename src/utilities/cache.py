"""Download-if-changed caching.

Before downloading anything we HEAD the URL and compare ETag / Last-Modified /
Content-Length against a manifest of what we downloaded last time. If nothing
changed and the destination file already exists, we skip the download
entirely — this is what keeps repeated pipeline runs (and repeated Overpass
queries) from re-hitting public servers for data that hasn't moved.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.utilities import http_client
from src.utilities.config import cache_dir
from src.utilities.logging_config import get_logger

logger = get_logger(__name__)

_MANIFEST_NAME = "download_manifest.json"


def _manifest_path() -> Path:
    return cache_dir() / _MANIFEST_NAME


def _load_manifest() -> dict[str, Any]:
    path = _manifest_path()
    if path.exists():
        with open(path, "r") as f:
            return json.load(f)
    return {}


def _save_manifest(manifest: dict[str, Any]) -> None:
    with open(_manifest_path(), "w") as f:
        json.dump(manifest, f, indent=2, default=str)


def sha256_of_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def needs_download(url: str, dest: Path, source_name: str, force: bool = False) -> bool:
    if force or not dest.exists():
        return True
    manifest = _load_manifest()
    prior = manifest.get(url)
    if prior is None:
        return True
    head_resp = http_client.head(url)
    if head_resp is None:
        # HEAD failed (server may not support it) — fall back to re-downloading,
        # since we cannot cheaply confirm the file is unchanged.
        logger.info("HEAD unsupported/failed for %s — will re-download to be safe", extra={"source": source_name})
        return True
    etag = head_resp.headers.get("ETag")
    last_modified = head_resp.headers.get("Last-Modified")
    content_length = head_resp.headers.get("Content-Length")
    unchanged = (
        (etag and etag == prior.get("etag"))
        or (last_modified and last_modified == prior.get("last_modified"))
        or (content_length and content_length == prior.get("content_length") and not etag and not last_modified)
    )
    if unchanged:
        logger.info("Source unchanged since last download (skip) url=%s", url, extra={"source": source_name})
        return False
    return True


def record_download(url: str, dest: Path) -> dict[str, Any]:
    head_resp = http_client.head(url)
    entry = {
        "dest": str(dest),
        "sha256": sha256_of_file(dest),
        "size_bytes": dest.stat().st_size,
    }
    if head_resp is not None:
        entry["etag"] = head_resp.headers.get("ETag")
        entry["last_modified"] = head_resp.headers.get("Last-Modified")
        entry["content_length"] = head_resp.headers.get("Content-Length")
    manifest = _load_manifest()
    manifest[url] = entry
    _save_manifest(manifest)
    return entry


def download_if_needed(url: str, dest: Path, source_name: str, force: bool = False) -> tuple[Path, bool]:
    """Returns (dest_path, was_downloaded)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not needs_download(url, dest, source_name, force=force):
        return dest, False
    logger.info("Downloading url=%s -> %s", url, dest, extra={"source": source_name})
    resp = http_client.SESSION.get(url, timeout=http_client.DEFAULT_TIMEOUT, stream=True)
    resp.raise_for_status()
    tmp = dest.with_suffix(dest.suffix + ".part")
    with open(tmp, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1 << 20):
            if chunk:
                f.write(chunk)
    tmp.replace(dest)
    record_download(url, dest)
    logger.info("Download complete (%d bytes)", dest.stat().st_size, extra={"source": source_name})
    return dest, True
