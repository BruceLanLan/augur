# -*- coding: utf-8 -*-
"""v15.0.1: a page on another site cannot change state on the local server.

CORS hides the response, but a ``text/plain`` POST needs no preflight, so
before this check any site could write settings (e.g. a webhook URL)."""

import pytest
from fastapi.testclient import TestClient

from augur.cors import cross_site_write_refused


@pytest.fixture
def dash(tmp_path, monkeypatch):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AUGUR_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("AUGUR_CORS_ALLOW_ORIGINS", raising=False)
    from dashboard.app import app
    return TestClient(app)


def test_rule():
    h = lambda **k: {k2.replace("_", "-"): v for k2, v in k.items()}  # noqa: E731
    assert cross_site_write_refused("POST", h(origin="https://evil.example", host="127.0.0.1:8080"))
    assert cross_site_write_refused("DELETE", h(origin="null", host="127.0.0.1:8080"))
    assert cross_site_write_refused("POST", h(sec_fetch_site="cross-site", host="x"))
    assert not cross_site_write_refused("GET", h(origin="https://evil.example", host="x"))
    assert not cross_site_write_refused("POST", h(origin="http://127.0.0.1:8080", host="127.0.0.1:8080"))
    assert not cross_site_write_refused("POST", h(origin="http://192.168.1.5:8080", host="192.168.1.5:8080"))
    assert not cross_site_write_refused("POST", h(origin="http://localhost:3000", host="127.0.0.1:8080"))
    assert not cross_site_write_refused("POST", h(host="127.0.0.1:8080"))  # curl / scripts
    # reverse proxy that rewrites Host
    assert not cross_site_write_refused("POST", h(origin="https://augur.example.org", host="127.0.0.1:8000",
                                                  x_forwarded_host="augur.example.org"))
    assert cross_site_write_refused("POST", h(origin="https://evil.example", host="127.0.0.1:8000",
                                              x_forwarded_host="augur.example.org"))


def test_text_plain_post_from_other_site_is_refused(dash):
    body = '{"webhook": {"url": "https://evil.example/hook"}}'
    r = dash.post("/api/notifications/config", content=body,
                  headers={"Origin": "https://evil.example", "Content-Type": "text/plain"})
    assert r.status_code == 403 and r.json()["error"] == "cross_site_request"
    r = dash.post("/api/config/import", content='{"x": 1}',
                  headers={"Origin": "https://evil.example", "Content-Type": "text/plain"})
    assert r.status_code == 403


def test_explicit_wildcard_allows_it(dash, monkeypatch):
    monkeypatch.setenv("AUGUR_CORS_ORIGINS", "*")
    assert not cross_site_write_refused("POST", {"origin": "https://evil.example", "host": "x"})


def test_rest_api_refuses_too():
    from augur.api import app
    r = TestClient(app).post("/api/analyze", json={"ticker": "AAPL"},
                             headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
