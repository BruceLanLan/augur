# -*- coding: utf-8 -*-
"""One UI language for server and browser (v14.5).

i18n.js resolves cookie > localStorage > navigator and the server resolves
?lang= > cookie > Accept-Language > AUGUR_LANG, so a first visit with an
English browser (no cookie yet) gets English persona cards from the server
as well as English chrome from the client.
"""

import re
from pathlib import Path

import pytest
from starlette.requests import Request

from dashboard.deps import _accept_language_lang, request_lang

_ROOT = Path(__file__).resolve().parents[1]
_I18N_JS = (_ROOT / "src" / "dashboard" / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
CJK = re.compile(r"[一-鿿]")


def _req(query="", headers=None, cookie=None):
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    if cookie:
        raw.append((b"cookie", f"augur_lang={cookie}".encode()))
    return Request({"type": "http", "method": "GET", "path": "/", "query_string": query.encode(),
                    "headers": raw})


@pytest.mark.parametrize("header, lang", [
    ("en-US,en;q=0.9", "en"),
    ("zh-CN,zh;q=0.9,en;q=0.8", "zh"),
    ("zh-TW", "zh"),
    ("ja-JP,ja;q=0.9", "en"),   # ja UI is partial; the server serves ja as en
    ("fr-FR", "en"),            # i18n.js: anything not zh/ja/ko is en
    ("", None),
    ("*", None),
])
def test_accept_language_mirrors_navigator_step(header, lang):
    assert _accept_language_lang(header) == lang


def test_request_lang_precedence(monkeypatch):
    monkeypatch.setenv("AUGUR_LANG", "zh")
    en_browser = {"Accept-Language": "en-US,en;q=0.9"}
    # first visit, no cookie: the browser's language, not AUGUR_LANG
    assert request_lang(_req(headers=en_browser)) == "en"
    # the cookie (the user's choice) beats the browser
    assert request_lang(_req(headers=en_browser, cookie="zh")) == "zh"
    # ?lang= beats the cookie, an explicit argument beats everything
    assert request_lang(_req("lang=en", cookie="zh")) == "en"
    assert request_lang(_req("lang=en", cookie="zh"), explicit="zh") == "zh"
    # no header at all (curl, scripts): AUGUR_LANG as before
    assert request_lang(_req()) == "zh"
    monkeypatch.setenv("AUGUR_LANG", "en")
    assert request_lang(_req()) == "en"


def test_first_visit_personas_page_follows_browser(monkeypatch, tmp_path):
    """The live bug: English browser, no cookie -> Chinese persona names."""
    from fastapi.testclient import TestClient

    from dashboard.app import app
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AUGUR_LANG", raising=False)
    client = TestClient(app)
    en = client.get("/personas", headers={"Accept-Language": "en-US,en;q=0.9"}).text
    zh = client.get("/personas", headers={"Accept-Language": "zh-CN"}).text
    assert "Warren Buffett" in en and "沃伦·巴菲特" not in en
    assert "沃伦·巴菲特" in zh


def test_i18n_js_reads_cookie_before_local_storage():
    body = _I18N_JS[_I18N_JS.index("function _detectLang()"):]
    body = body[:body.index("\n    }\n")]
    assert body.index("_readCookie()") < body.index("localStorage.getItem") < body.index("navigator.language")


def test_i18n_js_language_writes_go_through_one_setter():
    # cookie and localStorage are written together, in one place
    assert _I18N_JS.count("document.cookie = ") == 1
    assert _I18N_JS.count("localStorage.setItem(") == 1
    settings = (_ROOT / "src" / "dashboard" / "templates" / "settings.html").read_text(encoding="utf-8")
    assert "setLanguage(lang)" in settings
    assert "localStorage.setItem('augur-lang'" not in settings


def test_toggle_flips_zh_en_and_ja_ko_stay_in_settings():
    toggle = _I18N_JS[_I18N_JS.index("function toggleLanguage()"):]
    toggle = toggle[:toggle.index("\n    }\n")]
    assert "_currentLang === 'zh' ? 'en' : 'zh'" in toggle
    labels = re.search(r"_LANG_NEXT_LABEL = \{([^}]*)\}", _I18N_JS).group(1)
    assert "en: '\\u4E2D'" in labels      # the en UI offers 中, not 日
    settings = (_ROOT / "src" / "dashboard" / "templates" / "settings.html").read_text(encoding="utf-8")
    assert "setAppLang('ja')" in settings and "setAppLang('ko')" in settings


def test_theme_fab_and_shortcut_hint_placement():
    """v14.5 cosmetics: the theme FAB no longer sits bottom-right over the
    mobile bottom nav / desktop cards, and keyboard hints hide on touch."""
    css = (_ROOT / "src" / "dashboard" / "static" / "css" / "colors_and_type.css").read_text(encoding="utf-8")
    tail = css[css.index("@media (min-width: 769px) {\n  .theme-toggle-fab { display: none; }"):]
    mobile = tail[tail.index("@media (max-width: 768px)"):]
    assert "top: 10px;" in mobile and "bottom: auto;" in mobile
    bloomberg = (_ROOT / "src" / "dashboard" / "static" / "css" / "bloomberg.css").read_text(encoding="utf-8")
    assert re.search(r"\(hover: none\) and \(pointer: coarse\) \{\s*\.shortcut-hint \{ display: none", bloomberg)
