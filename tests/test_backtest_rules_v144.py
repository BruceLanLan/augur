# -*- coding: utf-8 -*-
"""v14.4: position rules for the replayed persona readings (known answers,
no lookahead, majority unchanged). Pre-registered in
docs/research/SIGNAL_STUDY_2026-12.md."""

import math

import pytest

from augur.backtest_pnl import (
    RULES,
    PnLConfig,
    consensus_signals,
    consensus_targets,
    run_pnl,
    simulate,
    simulate_targets,
)


def _rec(date, agent, signal, score, cov=None):
    return {"date": date, "agent_id": agent, "signal": signal, "score": score,
            "coverage_confidence": cov}


def _day(date, readings, cov=None):
    return [_rec(date, f"a{i}", sig, sc, cov) for i, (sig, sc) in enumerate(readings)]


D = "2024-01-02"


def _bars(closes, opens=None):
    ds = [f"2024-01-{i + 2:02d}" for i in range(len(closes))]
    return [{"date": d, "close": c, "open": (opens[i] if opens else None)}
            for i, (d, c) in enumerate(zip(ds, closes))]


# ---------------------------------------------------------------- known answers

def test_rules_listed_and_default_is_majority():
    assert RULES == ("majority", "mean_score", "net_vote", "agreement")
    assert PnLConfig().rule == "majority"
    with pytest.raises(ValueError):
        PnLConfig(rule="kelly")
    with pytest.raises(ValueError):
        consensus_targets([], rule="kelly")


def test_mean_score_maps_linearly_and_clips():
    # mean 6.25 -> (6.25 - 5) / 2.5 = 0.5
    recs = _day(D, [("bullish", 7.5), ("neutral", 5.0)])
    assert consensus_targets(recs, "mean_score")[D] == pytest.approx(0.5)
    # mean 9 -> clipped to 1; mean 3 -> 0 (flat) or -0.8 (short)
    assert consensus_targets(_day(D, [("bullish", 9.0)]), "mean_score")[D] == 1.0
    assert consensus_targets(_day(D, [("bearish", 3.0)]), "mean_score")[D] == 0.0
    assert consensus_targets(_day(D, [("bearish", 3.0)]), "mean_score",
                             bearish="short")[D] == pytest.approx(-0.8)


def test_net_vote_is_bullish_minus_bearish_share():
    recs = _day(D, [("bullish", 8), ("bullish", 8), ("bullish", 8),
                    ("bearish", 3), ("neutral", 5)])
    assert consensus_targets(recs, "net_vote")[D] == pytest.approx(2 / 5)
    more_bears = _day(D, [("bullish", 8), ("bearish", 3), ("bearish", 3), ("neutral", 5)])
    assert consensus_targets(more_bears, "net_vote")[D] == 0.0
    assert consensus_targets(more_bears, "net_vote", bearish="short")[D] == pytest.approx(-1 / 4)


def test_agreement_damps_mean_score_by_dispersion():
    # scores 6 and 9: mean 7.5 -> 1.0; population sd 1.5 -> 1 - 1.5/2.5 = 0.4
    recs = _day(D, [("neutral", 6.0), ("bullish", 9.0)])
    assert consensus_targets(recs, "agreement")[D] == pytest.approx(0.4)
    # unanimous scores: no damping
    same = _day(D, [("bullish", 7.5), ("bullish", 7.5)])
    assert consensus_targets(same, "agreement")[D] == pytest.approx(1.0)
    # sd >= 2.5: zero
    split = _day(D, [("bearish", 4.0), ("bullish", 10.0)])  # mean 7, sd 3
    assert consensus_targets(split, "agreement")[D] == 0.0


def test_error_signals_are_ignored_by_every_rule():
    recs = _day(D, [("bullish", 7.5), ("neutral", 5.0)]) + [_rec(D, "x", "error", 0.0)]
    assert consensus_targets(recs, "mean_score")[D] == pytest.approx(0.5)
    assert consensus_targets(recs, "net_vote")[D] == pytest.approx(0.5)


def test_majority_targets_match_consensus_signals():
    recs = (_day("2024-01-02", [("bullish", 8), ("bullish", 8), ("neutral", 5)])
            + _day("2024-01-03", [("bullish", 8), ("bearish", 3)])
            + _day("2024-01-04", [("bearish", 3), ("bearish", 2), ("neutral", 5)]))
    sigs = consensus_signals(recs)
    flat = consensus_targets(recs, "majority")
    short = consensus_targets(recs, "majority", bearish="short")
    assert sigs == {"2024-01-02": "bullish", "2024-01-03": "neutral", "2024-01-04": "bearish"}
    assert flat == {"2024-01-02": 1, "2024-01-03": 0, "2024-01-04": 0}
    assert short == {"2024-01-02": 1, "2024-01-03": 0, "2024-01-04": -1}


def test_fund_rules_weight_by_coverage_and_withhold_below_three():
    recs = [_rec(D, "dalio", "bullish", 8.0, 1.0), _rec(D, "marks", "neutral", 5.0, 0.5),
            _rec(D, "soros", "bearish", 2.0, 0.5)]
    # weighted mean = (8 + 2.5 + 1) / 2 = 5.75 -> 0.3
    assert consensus_targets(recs, "mean_score", fund=True)[D] == pytest.approx(0.3)
    # weighted net vote = (1 - 0.5) / 2 = 0.25
    assert consensus_targets(recs, "net_vote", fund=True)[D] == pytest.approx(0.25)
    stats = {}
    two = recs[:2]
    assert consensus_targets(two, "mean_score", fund=True, stats=stats)[D] == 0.0
    assert stats["withheld_days"] == 1


# ---------------------------------------------------------------- simulation

def test_fractional_target_earns_its_fraction_and_pays_cost_on_change():
    bars = _bars([100, 100, 110, 121], [100, 100, 100, 110])
    tg = {bars[0]["date"]: 0.5, bars[1]["date"]: 0.5, bars[2]["date"]: 0.25}
    sim = simulate_targets(tg, bars, PnLConfig(cost_bps=10))
    assert sim["fill"] == "next_open"
    # bar1: buy 0.5 at open (cost 0.5 * 10bps), open->close flat
    # bar2: 0.5 over gap 100->100 and session 100->110 (+5%)
    # bar3: 0.5 over gap 110->110, trade to 0.25 (cost 0.25 * 10bps), 0.25 x (121/110 - 1)
    exp = (1 - 0.0005) * 1.05 * (1 - 0.00025) * (1 + 0.25 * 0.1)
    assert sim["days"][-1]["equity"] == pytest.approx(exp)
    assert sim["turnover"] == pytest.approx(0.75)
    assert [d["position"] for d in sim["days"]] == [0.5, 0.5, 0.25]


def test_signal_simulation_is_target_simulation_of_integer_targets():
    closes = [100, 101, 99, 102, 104, 103, 107]
    bars = _bars(closes, closes)
    sigs = {b["date"]: s for b, s in zip(bars, ["bullish", "neutral", "bullish", "bearish",
                                                "bullish", "neutral"])}
    for bearish in ("flat", "short"):
        cfg = PnLConfig(cost_bps=5, bearish=bearish)
        a = simulate(sigs, bars, cfg)
        t = consensus_targets(
            [_rec(d, "a", s, 5.0) for d, s in sigs.items()], "majority", bearish=bearish)
        b = simulate_targets(t, bars, cfg)
        assert a == b


def test_score_rule_target_on_day_t_uses_only_day_t_records():
    recs = (_day("2024-01-02", [("bullish", 7.5), ("neutral", 5.0)])
            + _day("2024-01-03", [("bullish", 10.0), ("bullish", 10.0)]))
    base = consensus_targets(recs, "agreement")
    later = recs + _day("2024-01-04", [("bearish", 0.0)]) + [_rec("2024-01-05", "z", "bullish", 10)]
    alt = consensus_targets(later, "agreement")
    assert alt["2024-01-02"] == base["2024-01-02"]
    assert alt["2024-01-03"] == base["2024-01-03"]


def test_future_prices_do_not_change_fractional_trades():
    closes = [100, 101, 99, 102, 104, 103, 107]
    bars = _bars(closes, closes)
    tg = {b["date"]: v for b, v in zip(bars, [0.3, 0.7, 0.0, 1.0, 0.2, 0.5])}
    base = simulate_targets(tg, bars, PnLConfig(cost_bps=5))
    shocked = [dict(b) for b in bars]
    for b in shocked[4:]:
        b["close"] *= 3
        b["open"] *= 0.5
    alt = simulate_targets(tg, shocked, PnLConfig(cost_bps=5))
    for a, b in list(zip(base["days"], alt["days"]))[:3]:
        assert a["position"] == b["position"]
        assert a["equity"] == pytest.approx(b["equity"])


# ---------------------------------------------------------------- run_pnl

def _recs_for(bars, readings):
    out = []
    for b in bars[:-1]:
        out += _day(b["date"], readings)
    return out


def test_run_pnl_default_is_unchanged_majority():
    bars = _bars([100, 102, 101, 105, 107, 106], [100, 101, 102, 104, 106, 107])
    recs = _recs_for(bars, [("bullish", 8), ("bullish", 7), ("neutral", 5)])
    default = run_pnl(recs, bars, PnLConfig())
    explicit = run_pnl(recs, bars, PnLConfig(rule="majority"))
    assert default == explicit
    assert default["rule"] == "majority"
    assert default["position_rule"].startswith("long 100% when bullish")
    assert all(isinstance(p["position"], int) for p in default["equity_curve"])


def test_run_pnl_score_rule_reports_rule_and_average_position():
    bars = _bars([100, 102, 101, 105, 107, 106], [100, 101, 102, 104, 106, 107])
    recs = _recs_for(bars, [("bullish", 7.5), ("neutral", 5.0)])  # mean 6.25 -> 0.5
    out = run_pnl(recs, bars, PnLConfig(rule="mean_score", cost_bps=0), include_agents=False)
    assert out["rule"] == "mean_score"
    assert "mean score" in out["position_rule"]
    assert out["strategy"]["avg_position"] == pytest.approx(0.5)
    assert out["strategy"]["exposure"] == 1.0
    # half the benchmark's daily move every day (next-open fills)
    rows = bars
    exp = 1.0
    for k in range(1, len(rows)):
        exp *= 1 + 0.5 * (rows[k]["open"] / rows[k - 1]["close"] - 1) if k > 1 else 1
        exp *= 1 + 0.5 * (rows[k]["close"] / rows[k]["open"] - 1)
    assert out["strategy"]["final_equity"] == pytest.approx(round(exp, 6), abs=1e-6)
    assert not math.isnan(out["strategy"]["sharpe_ratio"])


def test_sma_trend_targets_use_only_past_closes():
    from augur.backtest_pnl import sma_trend_targets

    closes = [10, 11, 12, 9, 15, 8]
    bars = _bars(closes)
    t = sma_trend_targets(bars, window=3)
    ds = [b["date"] for b in bars]
    # day 2: mean(10,11,12)=11, 12>11 -> 1; day 3: mean(11,12,9)=10.67, 9 -> 0
    # day 4: mean(12,9,15)=12, 15 -> 1; day 5: mean(9,15,8)=10.67, 8 -> 0
    assert t == {ds[2]: 1, ds[3]: 0, ds[4]: 1, ds[5]: 0}
    shocked = [dict(b) for b in bars]
    shocked[5]["close"] = 1000
    assert sma_trend_targets(shocked, window=3)[ds[4]] == 1
    assert sma_trend_targets(bars, window=3, dates=[ds[3]]) == {ds[3]: 0}


# ---------------------------------------------------------------- surfaces

def test_api_rule_param_and_validation(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from augur.backtest import Backtester
    from dashboard.app import app

    monkeypatch.setattr(Backtester, "RECORDS_DIR", tmp_path)
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    c = TestClient(app)
    default = c.get("/api/backtest/run?mode=demo&days=80").json()
    assert default["pnl"]["rule"] == "majority"
    r = c.get("/api/backtest/run?mode=demo&days=80&rule=mean_score")
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["pnl"]["rule"] == "mean_score"
    assert "mean score" in data["pnl"]["position_rule"]
    assert data["metrics"]["avg_position"] == data["pnl"]["strategy"]["avg_position"]
    bad = c.get("/api/backtest/run?mode=demo&rule=kelly")
    assert bad.status_code == 400


def test_cli_rule_option(tmp_path, monkeypatch):
    import json
    import re

    from click.testing import CliRunner

    from augur.backtest import Backtester
    from augur.cli import main

    monkeypatch.setattr(Backtester, "RECORDS_DIR", tmp_path)
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    en = CliRunner().invoke(main, ["--lang", "en", "backtest", "AAPL", "--demo", "--days", "80",
                                   "--rule", "agreement"])
    assert en.exit_code == 0, en.output
    assert "agreement exposure" in en.output and "Average position" in en.output
    assert not re.search(r"[一-鿿]", en.output)
    zh = CliRunner().invoke(main, ["--lang", "zh", "backtest", "AAPL", "--demo", "--days", "80",
                                   "--rule", "net_vote"])
    assert zh.exit_code == 0, zh.output
    assert "净票数仓位" in zh.output and "平均仓位" in zh.output
    js = CliRunner().invoke(main, ["backtest", "AAPL", "--demo", "--json", "--rule", "mean_score"])
    assert json.loads(js.output)["pnl"]["rule"] == "mean_score"
    bad = CliRunner().invoke(main, ["backtest", "AAPL", "--demo", "--rule", "kelly"])
    assert bad.exit_code != 0


def test_dashboard_rule_keys_in_all_four_locales_and_selector():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "src" / "dashboard"
    js = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    keys = ["backtest-rule-label", "backtest-rule-hint", "backtest-equity-rule-scored",
            "backtest-m-avg-position"] + [f"backtest-rule-{r}" for r in RULES]
    import re
    for key in keys:
        assert len(re.findall(rf'"{key}":', js)) == 4, key
    html = (root / "templates" / "backtest.html").read_text(encoding="utf-8")
    for r in RULES:
        assert f'<option value="{r}"' in html
    assert "'&rule=' + rule" in html
