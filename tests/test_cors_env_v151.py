# -*- coding: utf-8 -*-
"""v15.1: ``AUGUR_CORS_ORIGINS=""`` means "no cross-origin access at all".

Unset keeps the v15.0.1 default (local origins). Set, even empty, wins over
the deprecated ``AUGUR_CORS_ALLOW_ORIGINS``.
"""

from augur.cors import cors_settings, cross_site_write_refused, foreign_origin


def _env(monkeypatch, **env):
    monkeypatch.delenv("AUGUR_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("AUGUR_CORS_ALLOW_ORIGINS", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)


def test_unset_is_local_default(monkeypatch):
    _env(monkeypatch)
    s = cors_settings()
    assert s["allow_origins"] == [] and s["allow_origin_regex"]


def test_empty_allows_no_cross_origin(monkeypatch):
    for raw in ("", "  ", ","):
        _env(monkeypatch, AUGUR_CORS_ORIGINS=raw)
        s = cors_settings()
        assert s == {"allow_origins": [], "allow_origin_regex": None, "allow_credentials": False}
    _env(monkeypatch, AUGUR_CORS_ORIGINS="")
    # another local port is now a foreign origin ...
    assert cross_site_write_refused("POST", {"origin": "http://localhost:3000", "host": "127.0.0.1:8080"})
    assert foreign_origin({"origin": "http://localhost:3000", "host": "127.0.0.1:8080"})
    # ... while the dashboard's own page still works
    assert not cross_site_write_refused("POST", {"origin": "http://127.0.0.1:8080", "host": "127.0.0.1:8080"})


def test_new_variable_wins_even_when_empty(monkeypatch):
    _env(monkeypatch, AUGUR_CORS_ORIGINS="", AUGUR_CORS_ALLOW_ORIGINS="https://old.example")
    assert cors_settings()["allow_origins"] == []
    _env(monkeypatch, AUGUR_CORS_ORIGINS="https://new.example", AUGUR_CORS_ALLOW_ORIGINS="https://old.example")
    assert cors_settings()["allow_origins"] == ["https://new.example"]


def test_deprecated_variable_still_read(monkeypatch):
    _env(monkeypatch, AUGUR_CORS_ALLOW_ORIGINS="https://old.example")
    assert cors_settings()["allow_origins"] == ["https://old.example"]
    _env(monkeypatch, AUGUR_CORS_ALLOW_ORIGINS="")
    assert cors_settings()["allow_origin_regex"] is None
