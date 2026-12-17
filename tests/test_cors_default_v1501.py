# -*- coding: utf-8 -*-
"""v15.0.1: CORS defaults to local origins only (was ``*``) on both the
dashboard and the REST API; ``*`` only when set explicitly."""

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient


def _client(monkeypatch, env=None):
    from augur.cors import cors_settings
    monkeypatch.delenv("AUGUR_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("AUGUR_CORS_ALLOW_ORIGINS", raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    app = FastAPI()
    app.add_middleware(CORSMiddleware, **cors_settings(), allow_methods=["*"], allow_headers=["*"])

    @app.get("/x")
    def x():
        return {"ok": True}
    return TestClient(app)


def _acao(client, origin):
    return client.get("/x", headers={"Origin": origin}).headers.get("access-control-allow-origin")


def test_default_blocks_foreign_origins(monkeypatch):
    c = _client(monkeypatch)
    assert _acao(c, "https://evil.example") is None
    assert _acao(c, "http://localhost.evil.example") is None
    for ok in ("http://localhost:8000", "http://127.0.0.1:5173", "http://[::1]:8000",
               "http://localhost"):
        assert _acao(c, ok) == ok


def test_explicit_list_and_wildcard(monkeypatch):
    c = _client(monkeypatch, {"AUGUR_CORS_ORIGINS": "https://app.example"})
    assert _acao(c, "https://app.example") == "https://app.example"
    assert _acao(c, "http://localhost:8000") is None
    c = _client(monkeypatch, {"AUGUR_CORS_ORIGINS": "*"})
    assert _acao(c, "https://evil.example") == "*"
    c = _client(monkeypatch, {"AUGUR_CORS_ALLOW_ORIGINS": "https://old.example"})
    assert _acao(c, "https://old.example") == "https://old.example"


@pytest.mark.parametrize("module", ["dashboard.app", "augur.api"])
def test_real_apps_do_not_default_to_wildcard(module, monkeypatch):
    import importlib
    if "AUGUR_CORS_ORIGINS" in __import__("os").environ:
        pytest.skip("AUGUR_CORS_ORIGINS set in the environment")
    app = importlib.import_module(module).app
    c = TestClient(app)
    r = c.get("/health", headers={"Origin": "https://evil.example"})
    assert r.headers.get("access-control-allow-origin") is None
    r = c.get("/health", headers={"Origin": "http://localhost:8000"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:8000"
