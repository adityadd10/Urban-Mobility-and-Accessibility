"""Tests for ingestion.opencity.ckan_client.resolve_resource — the
discovery-first / pinned-URL-fallback logic is the important behaviour to
lock down here (rule: never silently trust a stale hard-coded URL, but also
never hard-fail just because live discovery is briefly unavailable).
"""
import pytest

from ingestion.opencity import ckan_client


def test_resolve_resource_uses_live_discovery_when_available(monkeypatch):
    def fake_package_show(dataset_id):
        return {
            "resources": [
                {"format": "ZIP", "url": "https://live.example.com/current.zip", "last_modified": "2026-08-01"},
                {"format": "CSV", "url": "https://live.example.com/other.csv", "last_modified": "2026-08-01"},
            ]
        }

    monkeypatch.setattr(ckan_client, "package_show", fake_package_show)

    cfg = {
        "discovery": {"dataset_id": "abc", "resource_match": {"format": "ZIP"}},
        "resource_url": "https://stale.example.com/old.zip",
    }
    url, meta = ckan_client.resolve_resource(cfg, "test_source")
    assert url == "https://live.example.com/current.zip"


def test_resolve_resource_falls_back_to_pinned_url_when_discovery_fails(monkeypatch):
    def broken_package_show(dataset_id):
        raise RuntimeError("CKAN API unreachable")

    monkeypatch.setattr(ckan_client, "package_show", broken_package_show)

    cfg = {
        "discovery": {"dataset_id": "abc", "resource_match": {"format": "ZIP"}},
        "resource_url": "https://stale.example.com/old.zip",
    }
    url, meta = ckan_client.resolve_resource(cfg, "test_source")
    assert url == "https://stale.example.com/old.zip"


def test_resolve_resource_raises_when_no_discovery_and_no_fallback():
    cfg = {}
    with pytest.raises(RuntimeError):
        ckan_client.resolve_resource(cfg, "test_source")


def test_resolve_resource_picks_most_recently_modified_match(monkeypatch):
    def fake_package_show(dataset_id):
        return {
            "resources": [
                {"format": "ZIP", "url": "https://example.com/older.zip", "last_modified": "2026-01-01"},
                {"format": "ZIP", "url": "https://example.com/newer.zip", "last_modified": "2026-07-01"},
            ]
        }

    monkeypatch.setattr(ckan_client, "package_show", fake_package_show)
    cfg = {"discovery": {"dataset_id": "abc", "resource_match": {"format": "ZIP"}}}
    url, _ = ckan_client.resolve_resource(cfg, "test_source")
    assert url == "https://example.com/newer.zip"
