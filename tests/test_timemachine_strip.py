# -*- coding: utf-8 -*-
"""Consensus-over-time strip for the dashboard time machine page (v15)."""

import sys
import types

import pytest

from augur import timemachine as tm
from augur.consensus import macro_features as mf

from tests.test_timemachine_core import _FakeClient, _patch_downloads, make_facts, make_rows  # noqa: F401
from tests.test_timemachine_core import edgar  # noqa: F401  (fixture)


@pytest.fixture(autouse=True)
def _clear():
    tm.clear_caches()
    yield
    tm.clear_caches()


def _fake_macro_data(n=900):
    """Deterministic VIX/SPY daily closes with regime changes."""
    from tests.test_timemachine_core import _bdays

    days = _bdays("2022-01-03", n)
    vix = [14.0 + 18.0 * (((i // 60) % 3) == 2) + (i % 7) * 0.3 for i in range(n)]
    spy = [400.0 * (1.0 + 0.0008 * i) * (1.0 - 0.15 * (((i // 90) % 4) == 3)) for i in range(n)]
    return days, vix, spy


def _fake_yfinance(monkeypatch):
    import pandas as pd

    days, vix, spy = _fake_macro_data()
    idx = pd.DatetimeIndex(pd.to_datetime(days)).tz_localize("America/New_York")
    frames = {"^VIX": pd.DataFrame({"Close": vix}, index=idx),
              "SPY": pd.DataFrame({"Close": spy}, index=idx)}
    calls = []

    class _Ticker:
        def __init__(self, sym):
            self.sym = sym

        def history(self, start=None, end=None, **_kw):
            calls.append((self.sym, start, end))
            df = frames[self.sym]
            keep = [(start <= d.strftime("%Y-%m-%d") < end) for d in df.index]
            return df[keep]

    fake = types.ModuleType("yfinance")
    fake.Ticker = _Ticker
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    monkeypatch.delenv("AUGUR_SKIP_MACRO_FETCH", raising=False)
    return calls


def test_macro_on_matches_fetch_macro_features(monkeypatch):
    calls = _fake_yfinance(monkeypatch)
    rng = tm._download_macro_range("2022-01-01", "2025-06-01")
    assert len(calls) == 2
    for day in ("2022-06-01", "2023-02-28", "2023-09-05", "2024-04-01", "2025-03-03",
                "2023-07-04"):   # a holiday-like day with no bar on it
        assert tm.macro_on(day, rng) == mf._macro_from_market(day), day


def test_strip_points_monthly_and_capped():
    rows, _ = make_rows(n=900)
    bars = tm.prepare_bars(rows)
    days = tm.strip_points(bars, "2022-03-15", "2024-12-31")
    assert days[0] == "2022-03-15"            # the first trading day on or after start
    assert days[1] == "2022-04-01" and all(d[8:] <= "07" for d in days[1:])
    assert len({d[:7] for d in days}) == len(days)
    capped = tm.strip_points(bars, "2022-01-01", "2025-06-30", max_points=10)
    assert 0 < len(capped) <= 10


def test_strip_point_equals_single_day_consensus(monkeypatch, edgar):  # noqa: F811
    _fake_yfinance(monkeypatch)
    rows, _ = make_rows()
    spy_rows, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy_rows},
                     {"XYZ": {"instrumentType": "EQUITY", "currency": "USD"},
                      "SPY": {"instrumentType": "ETF", "currency": "USD"}})
    # The single-day path fetches its regime per day (through the fake too).
    strip = tm.timemachine_strip("XYZ", "2023-03-01", "2024-06-30")
    assert not strip["regime_unavailable"]
    rng = tm._download_macro_range("2022-01-01", "2025-01-01")
    regimes = {tm.macro_on(p["date"], rng)["regime"] for p in strip["points"]}
    assert len(regimes) >= 2   # the regime matters for the comparison below
    reading = [p for p in strip["points"] if not p["withheld"]]
    assert len(reading) >= 10
    for p in strip["points"][::4]:
        tm.clear_caches()
        one = tm.timemachine("XYZ", p["date"], lang="en")
        assert one["as_of"] == p["date"]
        assert one["coverage"] == p["coverage"]
        cons = one["consensus"]
        if p["withheld"]:
            assert cons is None or cons["withheld"]
        else:
            assert cons["signal"] == p["consensus_signal"]
            assert cons["score"] == pytest.approx(p["consensus_score"])
    assert strip["prices"] and strip["prices"][0]["date"] >= "2023-03-01"
    for key in ("hit", "hit_rate", "correct", "return"):
        assert all(key not in p for p in strip["points"])


def test_strip_withheld_ticker_has_prices_but_no_signals(monkeypatch):
    # A US ticker that is not an SEC filer (TSM): price line, no signals.
    rows, _ = make_rows()
    client = _FakeClient(make_facts())
    monkeypatch.setattr("augur.consensus.edgar_fundamentals._get_client", lambda: client)
    _patch_downloads(monkeypatch, {"TSM": rows},
                     {"TSM": {"instrumentType": "EQUITY", "currency": "USD"}})
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    strip = tm.timemachine_strip("TSM", "2023-03-01", "2023-12-31")
    assert strip["points"]
    assert all(p["withheld"] and p["consensus_signal"] is None for p in strip["points"])
    assert all(p["coverage"] == tm.COVERAGE_NO_PIT for p in strip["points"])
    assert strip["prices"]


def test_strip_rejects_future_dates():
    with pytest.raises(tm.TimeMachineError):
        tm.timemachine_strip("XYZ", "2999-01-01")


# ---------------------------------------------------------------------------
# dashboard page and strip endpoint
# ---------------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    from fastapi.testclient import TestClient
    from dashboard.app import app
    return TestClient(app)


def test_page_renders_and_is_in_the_sidebar(client):
    r = client.get("/timemachine", cookies={"augur_lang": "en"})
    assert r.status_code == 200
    assert 'data-i18n="tm-title"' in r.text
    assert 'href="/timemachine"' in r.text


def test_strip_endpoint(client, monkeypatch):
    rows, _ = make_rows()
    _patch_downloads(monkeypatch, {"600519.SS": rows},
                     {"600519.SS": {"instrumentType": "EQUITY", "currency": "CNY"}})
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    r = client.get("/api/timemachine/600519.SS/strip", params={"from": "2023-03-01", "to": "2023-09-30"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["schema"] == "augur.timemachine.strip/1"
    assert len(body["points"]) == 7
    assert client.get("/api/timemachine/XYZ/strip").status_code == 400
    assert client.get("/api/timemachine/XYZ/strip", params={"from": "x"}).status_code == 400
    r = client.get("/api/timemachine/XYZ/strip", params={"from": "2999-01-01"},
                   cookies={"augur_lang": "en"})
    assert r.status_code == 400 and r.json()["error"] == "future_date"
