# -*- coding: utf-8 -*-
"""Pin the English surfaces that scripts/i18n_sweep.py reports clean (v14.3).

A page / API / CLI command listed here must show no Chinese to an English
user. Since v14.4 every dashboard page in the sweep is pinned (the last two
were /create-persona and /hermes-setup).
"""

import importlib.util
import json
from html.parser import HTMLParser
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("i18n_sweep", _ROOT / "scripts" / "i18n_sweep.py")
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)

CLEAN_PAGES = list(sweep.PAGES)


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
    # i18n.js replaces a textarea's placeholder like an input's (v14.4).
    ta = '<textarea data-i18n="k" placeholder="描述"></textarea><textarea placeholder="未翻译"></textarea>'
    assert sweep.scan_html(ta, en)["html"] == ["<textarea placeholder>: 未翻译"]


class _Keyed(HTMLParser):
    """(key, Chinese text) of every ``data-i18n`` element in a template."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self._open = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        key = a.get("data-i18n")
        if key and tag in ("input", "textarea") and "placeholder" in a:
            self.out.append((key, a["placeholder"]))
        elif key:
            self._open.append([key, tag, ""])
            return
        self._open.append(None)

    def handle_data(self, data):
        for item in self._open:
            if item:
                item[2] += data

    def handle_endtag(self, tag):
        while self._open:
            item = self._open.pop()
            if item:
                self.out.append((item[0], item[2]))
            if item is None or item[1] == tag:
                break


@pytest.mark.parametrize("template", ["create_persona.html", "hermes_setup.html"])
def test_v144_pages_zh_catalog_matches_template(template):
    """The zh entries are the template's own Chinese, so a zh UI is unchanged."""
    text = (_ROOT / "src" / "dashboard" / "templates" / template).read_text(encoding="utf-8")
    body = text.split("{% block content %}", 1)[1].split("{% endblock %}", 1)[0]
    parser = _Keyed()
    parser.feed(body)
    zh, en = sweep.load_js_catalog("zh"), sweep.load_js_catalog("en")
    pairs = [(k, v) for k, v in parser.out if k.startswith(("cp-", "hs-"))]
    assert len(pairs) > 20
    for key, shown in pairs:
        assert json.loads(f'"{zh[key]}"') == shown, (key, shown)
        assert key in en and not sweep.CJK.search(en[key]), key


@pytest.mark.parametrize("template", ["create_persona.html", "hermes_setup.html"])
def test_v144_pages_script_keys_exist(template):
    """Every ``t('key', ...)`` in the page script, and the preset text keys
    built at run time, has both a zh and an en entry."""
    import re

    text = (_ROOT / "src" / "dashboard" / "templates" / template).read_text(encoding="utf-8")
    keys = set(re.findall(r"\bt\('([a-z0-9_-]+)'", text)) - {"cp-preset-"}  # prefix of a built key
    if template == "create_persona.html":
        presets = re.findall(r"^    ([a-z_]+): \{$", text, re.M)
        assert presets == ["minimalist_value", "momentum_trader", "contrarian_macro"]
        keys |= {f"cp-preset-{p}-{part}" for p in presets for part in ("identity", "philosophy")}
    zh, en = sweep.load_js_catalog("zh"), sweep.load_js_catalog("en")
    assert len(keys) > 3
    # applyLanguage() rewrites every [data-i18n] element; submitPersona() reads
    # the YAML back from #yaml-preview, so a key there would save the sample.
    assert not re.search(r'id="yaml-preview"[^>]*data-i18n', text)
    missing = sorted(k for k in keys if k not in zh or k not in en)
    assert not missing, missing


# ------------------------------------------------ JS-filled home panels (v14.5)

class _FakeTicker:
    def __init__(self, symbol):
        self.fast_info = type("FI", (), {"last_price": 101.0, "previous_close": 100.0,
                                         "market_cap": 1e9})()

    def history(self, *a, **k):  # pragma: no cover - fast_info is enough
        return None


# endpoint, list key, how index.html picks the shown name outside zh
_HOME_PANELS = [
    ("/api/hot-tickers?refresh=true", "tickers", "_hotName"),
    ("/api/sector-performance?refresh=true", "sectors", "s.en_name"),
    ("/api/crypto-overview", "coins", None),
]


def test_home_panel_names_have_english(monkeypatch, client):
    """Names the home page fills from JSON (hot tickers, sectors, crypto)
    must have an English form the en UI shows. The page sweep cannot see
    them: they arrive after load. A Chinese ``name`` needs an ``en_name``."""
    import sys
    import types

    import augur.data

    fake = types.ModuleType("yfinance")
    fake.Ticker = _FakeTicker
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    monkeypatch.setattr(augur.data, "_get_yfinance", lambda: fake)
    index = (_ROOT / "src" / "dashboard" / "templates" / "index.html").read_text(encoding="utf-8")
    for path, key, picker in _HOME_PANELS:
        rows = client.get(path).json()[key]
        assert rows, path
        for row in rows:
            shown = row.get("en_name") or row["name"]
            assert not sweep.CJK.search(shown), (path, row)
            if sweep.CJK.search(row["name"]):
                assert picker and picker in index, (path, row["name"])
    # the hot-ticker card and the top movers both go through _hotName
    assert index.count("escapeHtml(_hotName(t))") == 2
    assert "escapeHtml(t.name" not in index
