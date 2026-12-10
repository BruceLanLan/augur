# -*- coding: utf-8 -*-
"""Loopback clients are exempt from the 60/min per-IP /api limit (v14.5).

The home page alone fires ~22 /api calls, so a local user hit 429s in
normal use. Remote clients, proxied requests and an explicit opt-in keep
the limit.
"""

import pytest
from fastapi.testclient import TestClient

from dashboard.app import app


def _burst(client, n=61, headers=None):
    codes = [client.get("/api/personas", headers=headers or {}).status_code for _ in range(n)]
    return codes


@pytest.mark.parametrize("host", ["127.0.0.1", "::1"])
def test_loopback_client_is_not_rate_limited(monkeypatch, host):
    monkeypatch.delenv("AUGUR_RATE_LIMIT_LOOPBACK", raising=False)
    client = TestClient(app, client=(host, 50000))
    codes = _burst(client, 70)
    assert 429 not in codes
    # No quota header either: the request never entered the limiter.
    assert "X-RateLimit-Remaining" not in client.get("/api/personas").headers


def test_remote_client_is_still_rate_limited(monkeypatch):
    monkeypatch.delenv("AUGUR_RATE_LIMIT_LOOPBACK", raising=False)
    client = TestClient(app, client=("203.0.113.7", 50000))
    codes = _burst(client, 61)
    assert codes[:60].count(429) == 0
    assert codes[60] == 429


@pytest.mark.parametrize("header", ["X-Forwarded-For", "X-Real-IP", "Forwarded"])
def test_proxied_loopback_request_is_still_limited(monkeypatch, header):
    """A reverse proxy on the same host connects from 127.0.0.1 too."""
    monkeypatch.delenv("AUGUR_RATE_LIMIT_LOOPBACK", raising=False)
    client = TestClient(app, client=("127.0.0.1", 50000))
    value = "for=203.0.113.7" if header == "Forwarded" else "203.0.113.7"
    codes = _burst(client, 61, headers={header: value})
    assert codes[60] == 429


def test_env_opt_in_limits_loopback(monkeypatch):
    monkeypatch.setenv("AUGUR_RATE_LIMIT_LOOPBACK", "1")
    client = TestClient(app, client=("127.0.0.1", 50000))
    codes = _burst(client, 61)
    assert codes[60] == 429
