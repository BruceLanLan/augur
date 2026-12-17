# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 51b): the time machine skips network work whose
result a reading never uses.

* A fund (SPY: instrumentType ETF) has no SEC reading: companyfacts is not
  downloaded and the result does not wait for the ticker map.
* A non-SEC company (Hong Kong, A-shares) gets no US VIX/SPY regime (v15:
  it had no reading; v15.1: technical half panel, regime not applied).
"""

import threading
import time

from augur import timemachine as tm
from augur.consensus import edgar_fundamentals as ef

from tests.test_timemachine_core import (  # noqa: F401 - _clean is an autouse fixture
    _clean, _patch_downloads, _use_facts, make_facts, make_rows,
)


class _SlowMapClient:
    """Ticker map that never finishes until released; companyfacts must not
    be asked for a fund."""

    def __init__(self):
        self.release = threading.Event()
        self.facts_calls = 0
        self._ticker_to_cik = None

    def _load_ticker_map(self):
        self.release.wait(10)
        return {"SPY": 884394, "XYZ": 1}

    def get_company_facts(self, ticker):
        self.facts_calls += 1
        return make_facts()


def test_fund_does_not_wait_for_sec(monkeypatch):
    client = _SlowMapClient()
    monkeypatch.setattr(ef, "_get_client", lambda: client)
    rows, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"SPY": rows},
                     {"SPY": {"instrumentType": "ETF", "currency": "USD"}},
                     profile={"sector": "", "industry": "", "quote_type": "ETF"})
    t0 = time.perf_counter()
    try:
        r = tm.timemachine("SPY", "2023-06-01", lang="en")
        elapsed = time.perf_counter() - t0
    finally:
        client.release.set()
    assert elapsed < 5.0  # did not wait for the (blocked) ticker map
    assert r["coverage"] == tm.COVERAGE_FUND
    assert r["consensus"] is not None
    # The SEC thread may still be finishing; it must stop before companyfacts.
    for th in threading.enumerate():
        if th.name == "augur-tm-sec":
            th.join(5)
    assert client.facts_calls == 0


def test_company_still_reads_sec(monkeypatch):
    client = _use_facts(monkeypatch, make_facts())
    rows, _ = make_rows()
    spy_rows, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy_rows},
                     {"XYZ": {"instrumentType": "EQUITY", "currency": "USD"},
                      "SPY": {"instrumentType": "ETF", "currency": "USD"}})
    r = tm.timemachine("XYZ", "2023-06-01", lang="en")
    assert client.facts is not None
    assert r["coverage"] == tm.COVERAGE_FULL
    assert r["sec_filing"] is not None


def test_non_sec_company_fetches_no_regime(monkeypatch):
    # v15.1: the company now gets a technical half-panel reading, still
    # without the US VIX/SPY regime (neither here nor in the engine).
    calls = []
    monkeypatch.setattr(tm, "_macro", lambda day: calls.append(day) or {})
    monkeypatch.setattr("augur.consensus.weighting.fetch_macro_features",
                        lambda *a, **k: calls.append("engine") or {})
    rows, _ = make_rows(base=300.0)
    bench, _ = make_rows(base=20.0)
    _patch_downloads(monkeypatch, {"0700.HK": rows, "2800.HK": bench},
                     {"0700.HK": {"instrumentType": "EQUITY", "currency": "HKD"},
                      "2800.HK": {"instrumentType": "ETF", "currency": "HKD"}})
    r = tm.timemachine("0700.HK", "2023-06-01", lang="en")
    assert r["coverage"] == tm.COVERAGE_TECH_HALF
    assert r["consensus"]["regime"] is None and r["consensus"]["regime_not_applied"] is True
    assert calls == []


# ---------------------------------------------------------------------------
# augur timemachine --strip (ROADMAP item 51c)
# ---------------------------------------------------------------------------

def _strip_result(**kw):
    out = {"schema": "augur.timemachine.strip/1", "ticker": "XYZ", "from": "2024-01-02",
           "to": "2024-03-01", "price_basis": "split-adjusted close", "regime_unavailable": False,
           "points": [
               {"date": "2024-01-02", "coverage": "full", "consensus_signal": "neutral",
                "consensus_score": 6.25, "withheld": False},
               {"date": "2024-02-01", "coverage": "withheld_no_pit_fundamentals",
                "consensus_signal": None, "consensus_score": None, "withheld": True},
           ],
           "prices": [{"date": "2024-01-02", "close": 100.0}, {"date": "2024-02-01", "close": 110.5}]}
    out.update(kw)
    return out


def test_cli_strip_text_and_json(monkeypatch):
    import json

    from click.testing import CliRunner

    from augur.cli_commands.timemachine_cmd import timemachine_cmd

    seen = {}

    def fake_strip(ticker, start, end=None, benchmark=""):
        seen.update(ticker=ticker, start=start, end=end)
        return _strip_result()

    monkeypatch.setattr(tm, "timemachine_strip", fake_strip)
    res = CliRunner().invoke(timemachine_cmd, ["XYZ", "--date", "2024-01-02", "--compare",
                                               "2024-03-01", "--strip", "--lang", "en"])
    assert res.exit_code == 0, res.output
    assert seen == {"ticker": "XYZ", "start": "2024-01-02", "end": "2024-03-01"}
    assert "6.3" in res.output  # half-up, like the dashboard
    assert "withheld" in res.output and "110.50" in res.output
    res = CliRunner().invoke(timemachine_cmd, ["XYZ", "--date", "2024-01-02", "--strip", "--json"])
    assert res.exit_code == 0
    assert json.loads(res.output)["schema"] == "augur.timemachine.strip/1"


def test_cli_strip_no_data_exit_3(monkeypatch):
    from click.testing import CliRunner

    from augur.cli_commands.timemachine_cmd import timemachine_cmd

    monkeypatch.setattr(tm, "timemachine_strip",
                        lambda *a, **k: _strip_result(points=[], prices=[], error="no_data"))
    res = CliRunner().invoke(timemachine_cmd, ["XYZ", "--date", "2024-01-02", "--strip",
                                               "--lang", "zh"])
    assert res.exit_code == 3
    assert "没有可用的行情" in res.output
