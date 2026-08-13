"""Storage adapter: local filesystem (always) + optional S3 mirror.

Every ingester writes to `data/raw/...` on the local filesystem regardless of
mode — that's what makes local dev/testing/CI possible without any cloud
credentials. When DATA_STORAGE_MODE=s3, `sync_to_storage` additionally
uploads the same file to S3 under the equivalent `raw/...` key. boto3 is
imported lazily so it is not a hard dependency for local-only use.
"""
from __future__ import annotations

from pathlib import Path

from src.utilities.config import REPO_ROOT, data_storage_mode, env
from src.utilities.logging_config import get_logger

logger = get_logger(__name__)


def relative_raw_key(local_path: Path) -> str:
    """local data/raw/gtfs/hmrl/x.zip -> raw/gtfs/hmrl/x.zip (S3 key convention)."""
    raw_root = REPO_ROOT / "data" / "raw"
    rel = local_path.resolve().relative_to(raw_root.resolve())
    return f"raw/{rel.as_posix()}"


def sync_to_storage(local_path: Path, source_name: str) -> str | None:
    mode = data_storage_mode()
    if mode == "local":
        return None
    if mode != "s3":
        raise ValueError(f"Unknown DATA_STORAGE_MODE={mode!r} (expected 'local' or 's3')")

    try:
        import boto3
    except ImportError as e:
        raise RuntimeError(
            "DATA_STORAGE_MODE=s3 requires boto3 (pip install boto3) and AWS credentials"
        ) from e

    bucket = env("S3_BUCKET")
    if not bucket:
        raise RuntimeError("DATA_STORAGE_MODE=s3 requires S3_BUCKET to be set in .env")

    key = relative_raw_key(local_path)
    client = boto3.client("s3", region_name=env("AWS_REGION", "ap-south-1"))
    client.upload_file(str(local_path), bucket, key)
    uri = f"s3://{bucket}/{key}"
    logger.info("Synced to %s", uri, extra={"source": source_name})
    return uri
