# -*- coding: utf-8 -*-
"""v15.0.1: leftover single-language strings found by the audit."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
TPL = ROOT / "src" / "dashboard" / "templates"
JS = (ROOT / "src" / "dashboard" / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
CJK = re.compile(r"[\u4e00-\u9fff]")


def _block(lang):
    start = JS.index(f"    {lang}: {{")
    return JS[start:JS.index("\n    },", start)]


def test_datasources_api_follows_lang():
    from dashboard.app import app
    c = TestClient(app)
    en = c.get("/api/datasources?lang=en").json()["catalog"]
    zh = c.get("/api/datasources?lang=zh").json()["catalog"]
    assert not any(CJK.search(v["coverage"]) for v in en.values())
    assert all(CJK.search(v["coverage"]) for v in zh.values())


NEW_KEYS = [
    "page-title-chat", "page-title-earnings", "page-title-inbox", "page-title-optimizer",
    "page-title-portfolio", "page-title-scanner", "page-title-settings", "page-title-valuation",
    "page-title-login", "page-title-register", "page-title-dashboard",
    "tj-subtitle", "tj-empty-active", "tj-empty-decisions", "sc-lead", "sc-none-title",
    "sc-next-dossier", "eq-lead", "eq-no-dossier", "val-live-hint", "val-sens-title",
    "chat-page-desc",
]


def test_new_ui_keys_in_zh_and_en():
    zh, en = _block("zh"), _block("en")
    for key in NEW_KEYS:
        assert f'"{key}":' in zh and f'"{key}":' in en, key


def test_pages_without_ticker_in_title_have_a_title_key():
    for name in ("chat", "earnings_queue", "inbox", "optimizer", "portfolio", "scanner",
                 "settings", "valuation", "login", "register", "index"):
        text = (TPL / f"{name}.html").read_text(encoding="utf-8")
        title = re.search(r"{% block title %}(.*?){% endblock %}", text).group(1)
        assert "title_i18n" in text and title, name
