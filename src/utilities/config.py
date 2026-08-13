"""Configuration loading: sources.yaml, scoring.yaml, settings.yaml, and .env.

Every other module reads configuration through here rather than opening YAML
files itself, so there is exactly one place that knows the repo layout.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"

load_dotenv(REPO_ROOT / ".env", override=False)


@lru_cache(maxsize=None)
def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    if not path.exists():
        return {}
    with open(path, "r") as f:
        return yaml.safe_load(f) or {}


def load_sources() -> dict[str, Any]:
    return _load_yaml("sources.yaml").get("sources", {})


def get_source(name: str) -> dict[str, Any]:
    sources = load_sources()
    if name not in sources:
        raise KeyError(f"Unknown source '{name}' — not declared in config/sources.yaml")
    return sources[name]


def load_scoring() -> dict[str, Any]:
    return _load_yaml("scoring.yaml")


def env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def data_storage_mode() -> str:
    return env("DATA_STORAGE_MODE", "local").lower()


def cloud_mode() -> bool:
    return env("CLOUD_MODE", "false").lower() == "true"


def data_dir() -> Path:
    return REPO_ROOT / "data"


def raw_dir(*parts: str) -> Path:
    p = data_dir() / "raw"
    for part in parts:
        p = p / part
    p.mkdir(parents=True, exist_ok=True)
    return p


def metadata_dir() -> Path:
    p = data_dir() / "metadata" / "ingestion"
    p.mkdir(parents=True, exist_ok=True)
    return p


def cache_dir() -> Path:
    p = data_dir() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p
