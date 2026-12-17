# -*- coding: utf-8 -*-
"""v15.1: dashboard pages that used to hard-code English text now look every
string up in the i18n.js catalog. A typo'd key would silently show English in
zh / ja / ko (the catalog-parity test compares catalogs, not pages), so every
key these templates use must exist in all four catalogs."""

import importlib.util
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_DASH = _ROOT / "src" / "dashboard"
_spec = importlib.util.spec_from_file_location("i18n_sweep_tpl", _ROOT / "scripts" / "i18n_sweep.py")
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)

FILES = [
    "templates/base.html", "templates/optimizer.html", "templates/login.html",
    "templates/register.html", "templates/scorecard.html", "templates/thesis.html",
    "templates/valuation.html", "templates/earnings_queue.html", "templates/inbox.html",
    "templates/chat.html", "templates/index.html", "templates/personas.html",
    "templates/create_persona.html", "static/js/saved-views.js",
]
_ATTR = re.compile(r'data-i18n(?:-aria|-title|-meta)?="([a-z0-9_-]+)"')
# t('key', ...) and the per-page guarded wrappers (vt, ot, sct, ...). A key
# followed by `' +` is a prefix built at run time and is checked separately.
_CALL = re.compile(r"\b(?:t|_t|vt|ot|sct|tjt|eqt|eqfmt|ibt|cht|authT)\('([a-z0-9_-]+)'\s*[,)]")
# Keys built at run time from a prefix + a known value set.
_BUILT = {
    "tj-status-": ["active", "weakened", "refuted", "confirmed", "open", "answered"],
    "tj-action-": ["buy", "sell", "hold", "wait"],
    "inbox-type-": ["earnings", "filing", "thesis", "guidance", "risk"],
    "inbox-prio-": ["high", "medium", "low"],
    "sc-verdict-": ["confirmed", "refuted", "partially_correct", "unknown"],
}


def _keys(name):
    text = (_DASH / name).read_text(encoding="utf-8")
    return set(_ATTR.findall(text)) | set(_CALL.findall(text))


@pytest.mark.parametrize("name", FILES)
def test_template_keys_exist_in_every_catalog(name):
    keys = _keys(name)
    assert keys
    for lang in ("zh", "en", "ja", "ko"):
        cat = sweep.load_js_catalog(lang)
        missing = sorted(k for k in keys if k not in cat and not k.startswith("cp-preset-"))
        assert not missing, (lang, missing)


def test_runtime_built_keys_exist():
    for lang in ("zh", "en", "ja", "ko"):
        cat = sweep.load_js_catalog(lang)
        missing = [p + v for p, vals in _BUILT.items() for v in vals if p + v not in cat]
        assert not missing, (lang, missing)


# The listed strings were shown in English to zh / ja / ko users; each now
# sits in an element the catalog rewrites (or goes through t()).
_LISTED = {
    "optimizer.html": ["Input Assets", "Tickers (comma-separated, max 10)", "Risk-Free Rate (%)", "Optimize Portfolio"],
    "scorecard.html": ["Generate Scorecard", "Pick a ticker to generate a scorecard"],
    "thesis.html": ["Active Theses", "+ Add Question", "+ Record Decision"],
    "valuation.html": ["Base-Case Fair Value", "Scenario Fair Value Comparison", "Reset Defaults", "Export Results"],
    "earnings_queue.html": ["Total Events", "Lookahead:", "No upcoming earnings events"],
    "chat.html": ["Oracle Council", "Random Master", "Welcome to the HD-2D Oracle Hall."],
    "personas.html": ["Eighteen legends. One verdict.", "The Council of Masters"],
}


@pytest.mark.parametrize("name", sorted(_LISTED))
def test_listed_text_is_catalog_driven(name):
    text = (_DASH / "templates" / name).read_text(encoding="utf-8")
    for s in _LISTED[name]:
        for m in re.finditer(re.escape(s), text):
            # Either inside an element carrying data-i18n, or a t()-style fallback.
            line_start = text.rfind("\n", 0, m.start()) + 1
            line = text[line_start:text.find("\n", m.end())]
            if line.strip().startswith("<!--"):
                continue
            prev = text[max(0, m.start() - 300):m.start()]
            tag_open = prev[prev.rfind("<"):]
            assert ("data-i18n=" in tag_open) or _CALL.search(line) or "VAL_TEXT" in line, (name, s, line.strip())


def test_valuation_fcfe_wording_follows_cli():
    """The CLI describes FCFE input as free cash flow (operating cash flow -
    capex from the 10-K, or provider FCF); the page no longer says levered."""
    for lang in ("zh", "en", "ja", "ko"):
        cat = sweep.load_js_catalog(lang)
        for k in ("val-lead", "val-method-fcfe", "val-fcf-hint-fcfe"):
            assert not re.search(r"levered|杠杆|レバード|레버드", cat[k], re.I), (lang, k)
    html = (_DASH / "templates" / "valuation.html").read_text(encoding="utf-8")
    # "unlevered" (FCFF) stays
    assert not re.search(r"(?<![Uu]n)[Ll]evered", html)


def test_earnings_confidence_badges_in_every_catalog():
    """v15.1 review: the CONFIRMED / ESTIMATED badge keys are built
    dynamically (``'eq-conf-' + c``), so the scan above cannot see them."""
    src = (_ROOT / "src/dashboard/static/js/i18n.js").read_text(encoding="utf-8")
    for key in ("eq-conf-confirmed", "eq-conf-estimated", "eq-conf-historical", "eq-conf-unknown"):
        assert src.count(f'"{key}":') == 4, key
