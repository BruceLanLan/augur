# -*- coding: utf-8 -*-
"""v15.1: WebSocket handshakes check ``Origin`` like cross-site writes do.

A WebSocket handshake is not covered by CORS: any page can open
``ws://127.0.0.1:8080/ws/...`` and read what the server pushes (workspace
state, analysis results). The handshake bypasses the HTTP middleware, so the
check lives in ``augur.auth.authenticate_websocket``.
"""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from augur.cors import foreign_origin

ROUTES = ["/ws/analyze/AAPL", "/ws/committee", "/ws/prices", "/ws/workflow", "/ws/workspace"]


@pytest.fixture
def dash(tmp_path, monkeypatch):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AUGUR_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("AUGUR_CORS_ALLOW_ORIGINS", raising=False)
    monkeypatch.delenv("AUGUR_API_TOKEN", raising=False)
    from dashboard.app import app
    return TestClient(app, base_url="http://127.0.0.1:8080")


def test_rule():
    assert foreign_origin({"origin": "https://evil.example", "host": "127.0.0.1:8080"})
    assert foreign_origin({"origin": "null", "host": "127.0.0.1:8080"})
    assert not foreign_origin({"origin": "http://127.0.0.1:8080", "host": "127.0.0.1:8080"})
    assert not foreign_origin({"origin": "http://192.168.1.5:8080", "host": "192.168.1.5:8080"})
    assert not foreign_origin({"origin": "http://localhost:3000", "host": "127.0.0.1:8080"})
    assert not foreign_origin({"host": "127.0.0.1:8080"})  # no Origin: not a browser
    assert not foreign_origin({"origin": "https://augur.example.org", "host": "127.0.0.1:8000",
                               "x-forwarded-host": "augur.example.org"})


@pytest.mark.parametrize("path", ROUTES)
def test_foreign_origin_handshake_refused(dash, path):
    with pytest.raises(WebSocketDisconnect) as exc:
        with dash.websocket_connect(path, headers={"Origin": "https://evil.example"}) as ws:
            ws.receive_text()
    assert exc.value.code == 1008


@pytest.mark.parametrize("path", ROUTES)
def test_null_origin_handshake_refused(dash, path):
    with pytest.raises(WebSocketDisconnect) as exc:
        with dash.websocket_connect(path, headers={"Origin": "null"}) as ws:
            ws.receive_text()
    assert exc.value.code == 1008


@pytest.mark.parametrize("origin", [None, "http://127.0.0.1:8080", "http://localhost:5173"])
def test_same_or_local_origin_accepted(dash, origin):
    headers = {"Origin": origin} if origin else {}
    with dash.websocket_connect("/ws/workspace", headers=headers) as ws:
        msg = ws.receive_json()
    assert msg["type"] == "workspace_state"


def test_proxy_host_accepted(dash):
    headers = {"Origin": "https://augur.example.org", "Host": "augur.example.org"}
    with dash.websocket_connect("/ws/workspace", headers=headers) as ws:
        assert ws.receive_json()["type"] == "workspace_state"


def test_listed_origin_accepted(dash, monkeypatch):
    monkeypatch.setenv("AUGUR_CORS_ORIGINS", "https://app.example")
    with dash.websocket_connect("/ws/workspace", headers={"Origin": "https://app.example"}) as ws:
        assert ws.receive_json()["type"] == "workspace_state"
