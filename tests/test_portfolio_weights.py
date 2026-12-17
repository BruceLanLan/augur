# -*- coding: utf-8 -*-
"""v15: `augur portfolio --weights` compares current holdings with the suggestion;
`--days` (never read) is gone."""

import json

import click
import pytest
from click.testing import CliRunner

from augur.cli import main
from augur.cli_commands.monitor import _compare_with_current, _parse_current_weights


def test_parse_pairs_and_json():
    assert _parse_current_weights("aapl:0.5, NVDA:0.3") == {"AAPL": 0.5, "NVDA": 0.3}
    assert _parse_current_weights('{"AAPL": 0.25}') == {"AAPL": 0.25}
    assert _parse_current_weights(None) == {}


@pytest.mark.parametrize("bad", ["AAPL", "AAPL:x", "AAPL:1.5", "AAPL:0.7,NVDA:0.6",
                                 "[1, 2]", "{bad json", "AAPL:-0.1", ""])
def test_parse_rejects_bad_input(bad):
    with pytest.raises(click.BadParameter):
        _parse_current_weights(bad)


def test_comparison_rows():
    rows = [
        {"ticker": "AAPL", "position_pct": 20.0},
        {"ticker": "SPY", "position_pct": 0.0, "fund": True},
    ]
    cmp_rows = _compare_with_current(rows, {"AAPL": 0.5, "SPY": 0.2, "TSLA": 0.1}, cash_pct=80.0)
    by = {r["ticker"]: r for r in cmp_rows}
    assert by["AAPL"]["change_pct"] == pytest.approx(-30.0)
    assert by["SPY"]["suggested_pct"] is None          # fund: no sizing, not "sell to 0"
    assert by["TSLA"]["suggested_pct"] is None         # analysis failed
    assert by["CASH"]["current_pct"] == pytest.approx(20.0)
    assert by["CASH"]["suggested_pct"] is None         # unsized holdings: not comparable

    full = _compare_with_current(rows[:1], {"AAPL": 0.5}, cash_pct=80.0)
    cash = {r["ticker"]: r for r in full}["CASH"]
    assert cash["current_pct"] == pytest.approx(50.0)
    assert cash["change_pct"] == pytest.approx(30.0)


def test_cli_rejects_bad_weights_before_any_fetch(monkeypatch):
    import augur.data as data_module

    def boom(*a, **k):
        raise AssertionError("must not fetch")

    monkeypatch.setattr(data_module, "fetch_market_context", boom)
    result = CliRunner().invoke(main, ["portfolio", "AAPL", "--weights", "AAPL:2"])
    assert result.exit_code == 2
    assert "--weights" in result.output


def test_days_option_removed():
    result = CliRunner().invoke(main, ["portfolio", "AAPL", "--days", "30"])
    assert result.exit_code == 2
    assert "No such option" in result.output


def test_cli_json_includes_comparison(monkeypatch):
    """Held tickers are added to the analysis and compared in the JSON payload."""
    from augur.personas.base import MarketContext

    analysed = []

    def fake_ctx(ticker):
        analysed.append(ticker)
        ctx = MarketContext(ticker=ticker)
        ctx.data_source = "none"     # no data -> consensus withheld, 0% size
        ctx.data_error = "offline"
        return ctx

    monkeypatch.setattr("augur.cli_commands.monitor._auto_fetch_context", fake_ctx)
    monkeypatch.setattr("augur.registry._get_learning_engine", lambda: None, raising=False)
    result = CliRunner().invoke(
        main, ["portfolio", "AAPL", "--weights", "AAPL:0.4,NVDA:0.3", "--format", "json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert analysed == ["AAPL", "NVDA"]
    by = {r["ticker"]: r for r in payload["current_vs_suggested"]}
    assert by["AAPL"]["current_pct"] == pytest.approx(40.0)
    assert by["NVDA"]["current_pct"] == pytest.approx(30.0)
    assert by["CASH"]["current_pct"] == pytest.approx(30.0)


def test_weights_use_canonical_tickers():
    # v15: holdings are keyed like the analysed rows, so they join.
    assert _parse_current_weights("700.HK:0.2,600519:0.1") == {
        "0700.HK": pytest.approx(0.2), "600519.SS": pytest.approx(0.1)}
    assert _parse_current_weights("00700.HK:0.1,0700.HK:0.1") == {"0700.HK": pytest.approx(0.2)}
