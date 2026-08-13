"""Shared HTTP session with timeout, retry, and exponential backoff.

Every external call (OpenCity CKAN, GTFS downloads, Overpass, WorldPop) goes
through this so retry/backoff behaviour is consistent and defined once.
"""
from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

DEFAULT_TIMEOUT = 60


def build_session(total_retries: int = 4, backoff_factor: float = 1.5) -> requests.Session:
    retry = Retry(
        total=total_retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "HEAD", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": "urban-mobility-intelligence-platform/0.1 (ingestion bot)"})
    return session


SESSION = build_session()


def get(url: str, timeout: int = DEFAULT_TIMEOUT, **kwargs) -> requests.Response:
    resp = SESSION.get(url, timeout=timeout, **kwargs)
    resp.raise_for_status()
    return resp


def head(url: str, timeout: int = DEFAULT_TIMEOUT, **kwargs) -> requests.Response | None:
    try:
        resp = SESSION.head(url, timeout=timeout, allow_redirects=True, **kwargs)
        if resp.status_code >= 400:
            return None
        return resp
    except requests.RequestException:
        return None
