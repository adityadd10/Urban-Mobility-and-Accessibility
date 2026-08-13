"""Tests for src.utilities.cache — network calls are monkeypatched out."""
import hashlib
import types

import pytest

from src.utilities import cache


def test_sha256_of_file_matches_hashlib(tmp_path):
    p = tmp_path / "f.txt"
    p.write_bytes(b"hello world")
    expected = hashlib.sha256(b"hello world").hexdigest()
    assert cache.sha256_of_file(p) == expected


def test_needs_download_true_when_dest_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "cache_dir", lambda: tmp_path)
    dest = tmp_path / "nope.txt"
    assert cache.needs_download("https://example.com/f", dest, "test_source") is True


def test_needs_download_false_when_unchanged(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "cache_dir", lambda: tmp_path)
    dest = tmp_path / "f.txt"
    dest.write_bytes(b"data")

    # First, "record" a prior download so the manifest has a baseline.
    def fake_head(url, **kwargs):
        return types.SimpleNamespace(headers={"ETag": '"abc123"', "Last-Modified": None, "Content-Length": "4"})

    monkeypatch.setattr(cache.http_client, "head", fake_head)
    cache.record_download("https://example.com/f", dest)

    assert cache.needs_download("https://example.com/f", dest, "test_source") is False


def test_needs_download_true_when_etag_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "cache_dir", lambda: tmp_path)
    dest = tmp_path / "f.txt"
    dest.write_bytes(b"data")

    def fake_head_old(url, **kwargs):
        return types.SimpleNamespace(headers={"ETag": '"v1"', "Last-Modified": None, "Content-Length": "4"})

    monkeypatch.setattr(cache.http_client, "head", fake_head_old)
    cache.record_download("https://example.com/f", dest)

    def fake_head_new(url, **kwargs):
        return types.SimpleNamespace(headers={"ETag": '"v2"', "Last-Modified": None, "Content-Length": "4"})

    monkeypatch.setattr(cache.http_client, "head", fake_head_new)
    assert cache.needs_download("https://example.com/f", dest, "test_source") is True


def test_needs_download_true_when_force(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "cache_dir", lambda: tmp_path)
    dest = tmp_path / "f.txt"
    dest.write_bytes(b"data")
    assert cache.needs_download("https://example.com/f", dest, "test_source", force=True) is True
