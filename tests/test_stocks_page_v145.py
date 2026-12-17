# -*- coding: utf-8 -*-
"""Stock page honesty and i18n (v14.5).

* A failed fetch must not look like a reading: the page reads ``data_error``
  (old servers) and ``consensus_withheld`` / ``withheld_reason: "no_data"``
  (newer servers, top level or in the consensus) and shows a warning, no
  score, no Kelly size, no "yfinance live" badge.
* The result area is localized: its labels come from the i18n catalog.
"""

import importlib.util
import json
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_TPL = _ROOT / "src" / "dashboard" / "templates"
STOCKS = (_TPL / "stocks.html").read_text(encoding="utf-8")
INDEX = (_TPL / "index.html").read_text(encoding="utf-8")

_spec = importlib.util.spec_from_file_location("i18n_sweep", _ROOT / "scripts" / "i18n_sweep.py")
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)


def _js_function(src, name):
    start = src.index(f"function {name}(")
    return src[start:src.index("\n}\n", start)]


def test_no_data_detection_reads_old_and_new_shapes():
    body = _js_function(STOCKS, "analysisNoData")
    assert "data.data_error" in body
    assert "withheldCode(data) === 'no_data'" in body
    assert "_NO_DATA_SOURCES.indexOf(data.data_source)" in body
    assert "var _NO_DATA_SOURCES = ['none', 'error', 'fallback'];" in STOCKS
    code = _js_function(STOCKS, "withheldCode")
    for where in ("data.withheld_code", "cons.withheld_code", "meta.withheld_code"):
        assert where in code
    # consensus_withheld is honoured at the consensus top level too
    assert "cons.consensus_withheld" in _js_function(STOCKS, "consensusWithheld")


def test_no_data_hides_live_badge_score_and_kelly():
    badge = _js_function(STOCKS, "_renderDataSourceBadge")
    assert "!noData && src && src !== 'manual'" in badge   # any real provider, never no-data
    assert "data.data_source === 'yfinance'" not in STOCKS
    render = _js_function(STOCKS, "renderResults")
    assert "var withheld = noData ||" in render
    assert "no-data-banner" in render
    # score ring shows -- when withheld; Kelly shows -- for no data
    # (v15: consScoreText keeps the shown score on the signal's side)
    assert "withheld ? '--' : consScoreText(score, cons.signal)" in render
    assert "noData ? '--' : 'n/a'" in render
    # per-master scores of an empty context are hidden, not shown as readings
    assert "'sc-section', 'debate-section'" in render
    assert 'id="no-data-banner"' in STOCKS and 'role="alert"' in STOCKS


def test_home_hero_withholds_on_no_data():
    assert "var withheld = noData || augurIsWithheld(cons) || augurIsWithheld(data);" in INDEX
    assert "wCode === 'no_data'" in INDEX
    assert "!!data.data_error" in INDEX


def test_analyze_api_still_reports_data_error(monkeypatch, tmp_path):
    """The contract the page reads: a failed fetch carries data_error."""
    import augur.data
    from fastapi.testclient import TestClient

    from augur.personas.base import MarketContext
    from dashboard.app import app

    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))

    def failed(ticker, *a, **k):
        ctx = MarketContext(ticker=ticker.upper())
        ctx.data_source = "none"
        ctx.data_error = f"all providers failed for {ticker}: stub"
        return ctx

    monkeypatch.setattr(augur.data, "fetch_market_context", failed)
    data = TestClient(app).get("/api/analyze/ZZZZ?lang=en").json()
    assert data.get("data_error")


def _an_pairs():
    """(key, shown text) for every data-i18n="an-*" element in stocks.html."""
    return [(k, html_text) for k, html_text in re.findall(
        r'data-i18n="(an-[a-z0-9-]+)"[^>]*>([^<]*)<', STOCKS)]


def test_stock_page_labels_come_from_the_catalog():
    zh, en = sweep.load_js_catalog("zh"), sweep.load_js_catalog("en")
    pairs = _an_pairs()
    assert len(pairs) >= 20
    for key, shown in pairs:
        if key == "an-nodata-msg":
            shown = shown.strip()
        assert json.loads(f'"{zh[key]}"') == shown, (key, shown)
        assert key in en and not sweep.CJK.search(en[key]), key
    # every an-* key used by the script exists in both languages
    used = set(re.findall(r"_t\('(an-[a-z0-9-]+)'", STOCKS))
    assert used and not used - set(zh) and not used - set(en)


@pytest.mark.parametrize("literal", [
    "↻ Re-run</button>", "⤓ Export</button>", ">Deep Report</button>",
    "<span>BULLISH</span>", "<span>NEUTRAL</span>", "<span>BEARISH</span>",
    ">Bull vs. Bear Debate<", ">18-Master Scorecard<", "▲ The Bull Case<",
    "'◈ Council Consensus'", "'Agent Divergence — ' +", "'Conf: '",
    ">Key Findings</div>'", ">Download MD<", "The Oracle of Augur</div>",
    ": 'The council has spoken.",
])
def test_hard_coded_english_is_gone(literal):
    assert literal not in STOCKS


def test_results_rerender_on_language_change():
    js = (_ROOT / "src" / "dashboard" / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    assert "new CustomEvent('augur:lang-change'" in js
    assert "addEventListener('augur:lang-change'" in STOCKS
    assert "renderResults(lastAnalysisData, true)" in STOCKS
    assert "if (refreshOnly) return;" in _js_function(STOCKS, "renderResults")


def test_no_data_skips_the_deep_report():
    render = _js_function(STOCKS, "renderResults")
    assert "genBtn.disabled = noData" in render
    assert "if (!noData) generateReport();" in render
