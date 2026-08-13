"""Structured logging setup shared by every ingestion/pipeline module.

Every log line carries a `source` and (when available) a `pipeline_run_id`,
so a single run's activity can be grep'd out of a shared log stream. Never
log credentials — env.py values (passwords, keys) are never passed to these
loggers.
"""
from __future__ import annotations

import logging
import sys

_CONFIGURED = False


class _RunContextFilter(logging.Filter):
    def __init__(self, pipeline_run_id: str | None = None):
        super().__init__()
        self.pipeline_run_id = pipeline_run_id or "-"

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "pipeline_run_id"):
            record.pipeline_run_id = self.pipeline_run_id
        if not hasattr(record, "source"):
            record.source = "-"
        return True


def configure_logging(pipeline_run_id: str | None = None, level: int = logging.INFO) -> None:
    global _CONFIGURED
    root = logging.getLogger()
    root.setLevel(level)
    if not _CONFIGURED:
        handler = logging.StreamHandler(sys.stdout)
        fmt = "%(asctime)s | %(levelname)-7s | run=%(pipeline_run_id)s | src=%(source)-20s | %(name)s | %(message)s"
        handler.setFormatter(logging.Formatter(fmt))
        handler.addFilter(_RunContextFilter(pipeline_run_id))
        root.addHandler(handler)
        _CONFIGURED = True
    else:
        for h in root.handlers:
            for f in h.filters:
                if isinstance(f, _RunContextFilter) and pipeline_run_id:
                    f.pipeline_run_id = pipeline_run_id


def get_logger(name: str, source: str | None = None) -> logging.LoggerAdapter:
    logger = logging.getLogger(name)
    return logging.LoggerAdapter(logger, {"source": source or "-"})
