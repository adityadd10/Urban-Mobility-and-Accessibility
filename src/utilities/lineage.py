"""Data lineage / ingestion metadata.

Every ingestion call appends one record to
`data/metadata/ingestion/ingestion_log.jsonl` so the question "which version
of the data generated this dashboard?" is always answerable:
source_name, dataset_name, source_last_updated, ingestion_timestamp,
pipeline_run_id, file_hash, record_count, schema_version, status.

This is the local-mode equivalent of the MONITORING.PIPELINE_RUNS table that
Snowflake mode will also populate later (Phase 5/6).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from src.utilities.config import metadata_dir


@dataclass
class LineageRecord:
    pipeline_run_id: str
    source_name: str
    dataset_name: str
    status: str  # success | failed | skipped_unchanged
    ingestion_timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    source_last_updated: str | None = None
    file_hash: str | None = None
    record_count: int | None = None
    schema_version: str | None = None
    error_message: str | None = None
    extra: dict[str, Any] | None = None


def write_lineage(record: LineageRecord) -> None:
    path = metadata_dir() / "ingestion_log.jsonl"
    with open(path, "a") as f:
        f.write(json.dumps(asdict(record), default=str) + "\n")
