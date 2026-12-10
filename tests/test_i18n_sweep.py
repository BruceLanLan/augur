# -*- coding: utf-8 -*-
"""Pin the English surfaces that scripts/i18n_sweep.py reports clean (v14.3).

A page / API / CLI command listed here must show no Chinese to an English
user. Pages still listed as known leftovers in the sweep (create-persona,
hermes-setup) are not pinned yet.
"""

import importlib.util
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("i18n_sweep", _ROOT / "scripts" / "i18n_sweep.py")
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)

CLEAN_PAGES = [
    "/", "/backtest", "/chat", "/committee", "/compare", "/debate", "/earnings", "/history", "/inbox",
    "/login", "/optimizer", "/performance", "/portfolio", "/register", "/report/AAPL",
    "/personas", "/scanner", "/scorecard", "/settings", "/signals", "/stocks", "/thesis", "/valuation", "/watchlist",
]


@pytest.fixture
def stub_fetch(monkeypatch, tmp_path):
    import augur.data

    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    monkeypatch.delenv("AUGUR_LANG", raising=False)
    # stub_market_data() replaces augur.data.fetch_market_context; monkeypatch
    # records the original first so it is restored after the test.
    monkeypatch.setattr(augur.data, "fetch_market_context", augur.data.fetch_market_context)
    sweep.stub_market_data()


@pytest.fixture
def client(stub_fetch):
    from fastapi.testclient import TestClient

    from dashboard.app import app
    return TestClient(app)


def test_english_pages_have_no_chinese(client):
    report = sweep.sweep_pages(client, CLEAN_PAGES)
    dirty = {p: v for p, v in report.items() if any(v.values())}
    assert not dirty, dirty


def test_english_apis_have_no_chinese(client):
    report = sweep.sweep_api(client)
    dirty = {k: v for k, v in report.items() if v}
    assert not dirty, dirty


def test_english_cli_has_no_chinese(stub_fetch):
    report = sweep.sweep_cli()
    dirty = {k: v for k, v in report.items() if v}
    assert not dirty, dirty


def test_sweep_detects_leaks():
    """The scanner itself: untranslated text is caught, i18n'd text is not."""
    en = {"k": "Hello"}
    html = ('<div data-i18n="k">你好</div><p>未翻译</p><input placeholder="请输入">'
            "<script>var a = isEN ? 'x' : '中文'; var b = t('k', '中文'); alert('漏网');</script>")
    hits = sweep.scan_html(html, en)
    assert hits["html"] == ["text: 未翻译", "<input placeholder>: 请输入"]
    assert hits["script"] == ["漏网"]
