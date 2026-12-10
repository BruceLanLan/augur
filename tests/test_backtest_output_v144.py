# -*- coding: utf-8 -*-
"""`augur backtest` output polish and `/api/backtest/run` summary language (v14.4)."""
import re

import pytest
from click.testing import CliRunner

from augur.cli_commands.backtest import _width, format_pnl

CJK = re.compile(r"[　-〿一-鿿＀-￯]")


@pytest.fixture(autouse=True)
def _hermetic(monkeypatch, tmp_path):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    monkeypatch.delenv("AUGUR_LANG", raising=False)


@pytest.mark.parametrize("lang,label", [("en", "Consensus IC (20d)"), ("zh", "共识IC(20d)")])
def test_consensus_ic_printed_once(lang, label):
    from augur.cli import main

    res = CliRunner().invoke(main, ["--lang", lang, "backtest", "AAPL", "--demo", "--days", "30"])
    assert res.exit_code == 0, res.output
    assert res.output.count(label) == 1


def _worst_case_pnl(bearish="short"):
    return {
        "status": "ok", "fill": "next_open", "start_date": "2025-12-10", "end_date": "2026-12-10",
        "n_bars": 25000, "signal_days": 24999, "carried_days": 24999, "low_sample": True, "min_bars": 60,
        "config": {"bearish": bearish, "cost_bps": 12.5, "risk_free": 0.0425},
        "strategy": {k: -0.123456 for k in ("total_return", "annualized_return", "volatility",
                                            "sharpe_ratio", "max_drawdown", "exposure")},
        "benchmark": {k: -0.123456 for k in ("total_return", "annualized_return", "volatility",
                                             "sharpe_ratio", "max_drawdown", "exposure")},
        "excess_return": 0.01,
    }


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("bearish", ["flat", "short"])
def test_rule_window_and_warning_fit_80_columns(lang, bearish):
    text = format_pnl(_worst_case_pnl(bearish), lang=lang)
    head = text.split("\n")
    start = next(i for i, ln in enumerate(head) if ln.startswith(("Rule:", "规则")))
    # Rule (3 lines), window (2), low-sample warning (2).
    for line in head[start:start + 7]:
        assert _width(line) <= 80, (line, _width(line))
    # Breaks fall between words, never inside "t+1".
    assert "t+1" in text
    assert not re.search(r"t\+?\n\s*\+?1", text)


def test_api_summary_follows_lang():
    from fastapi.testclient import TestClient

    from dashboard.app import app

    client = TestClient(app)
    en = client.get("/api/backtest/run?ticker=AAPL&days=30&mode=demo&lang=en").json()
    assert en["lang"] == "en"
    assert en["summary"].startswith("=== AAPL backtest report ===")
    assert "Consensus IC (20d)" in en["summary"]
    assert not CJK.search(en["summary"])

    zh = client.get("/api/backtest/run?ticker=AAPL&days=30&mode=demo").json()
    assert zh["summary"].startswith("=== AAPL 历史回测报告 ===")
    # Cookie set by the dashboard's language switch.
    client.cookies.set("augur_lang", "en")
    ck = client.get("/api/backtest/run?ticker=AAPL&days=30&mode=demo").json()
    assert ck["summary"] == en["summary"]
