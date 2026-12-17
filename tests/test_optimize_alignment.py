# -*- coding: utf-8 -*-
"""v15: /api/optimize aligns on dates and never invents returns."""

import random
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from augur.optimizer import MIN_COMMON_RETURNS, fetch_aligned_returns
from dashboard.app import app, get_endpoint_bucket


def _hist(ticker, n=60, skip=()):
    """Seeded random-walk closes on business days (fixture, not market data)."""
    rng = random.Random(ticker)
    out, price, d = [], 100.0, date(2026, 9, 1)
    while len(out) < n:
        if d.weekday() < 5 and d not in skip:
            price *= 1 + rng.gauss(0.0005, 0.015)
            out.append({"date": d.isoformat(), "close": price})
        d += timedelta(days=1)
    return out


# A US holiday and two HK holidays inside the window.
_US_SKIP = {date(2026, 9, 7)}
_HK_SKIP = {date(2026, 9, 28), date(2026, 10, 1)}


def test_returns_are_aligned_on_common_dates():
    hists = {"AAPL": _hist("AAPL", skip=_US_SKIP), "0700.HK": _hist("0700.HK", skip=_HK_SKIP)}
    with patch("augur.data.fetch_history", side_effect=lambda t, **kw: hists[t]):
        returns, no_data, dates = fetch_aligned_returns(["AAPL", "0700.HK"])
    assert no_data == []
    assert len(returns["AAPL"]) == len(returns["0700.HK"]) == len(dates) - 1
    for skipped in _US_SKIP | _HK_SKIP:
        assert skipped.isoformat() not in dates
    # each return spans the same two dates for both tickers
    a = {h["date"]: h["close"] for h in hists["AAPL"]}
    i = dates.index("2026-09-29")  # day after an HK-only holiday
    assert returns["AAPL"][i - 1] == pytest.approx(a["2026-09-29"] / a[dates[i - 1]] - 1)
    assert dates[i - 1] == "2026-09-25"


def test_failed_ticker_is_dropped_and_reported():
    def fake(t, **kw):
        if t == "BAD":
            raise RuntimeError("network down")
        return _hist(t)

    with patch("augur.data.fetch_history", side_effect=fake):
        returns, no_data, _ = fetch_aligned_returns(["AAPL", "BAD", "MSFT"])
    assert set(returns) == {"AAPL", "MSFT"}
    assert [d["ticker"] for d in no_data] == ["BAD"]


@pytest.fixture
def client():
    get_endpoint_bucket("api_optimize").reset()
    return TestClient(app)


def test_api_partial_data_excludes_missing_ticker(client):
    def fake(t, **kw):
        return [] if t == "ZZZZ" else _hist(t)

    with patch("augur.data.fetch_history", side_effect=fake):
        resp = client.post("/api/optimize", json={"tickers": ["AAPL", "MSFT", "ZZZZ"]})
    assert resp.status_code == 200
    data = resp.json()
    assert data["data_source"] == "partial"
    assert set(data["portfolio"]["weights"]) == {"AAPL", "MSFT"}
    assert data["tickers"] == ["AAPL", "MSFT"]
    assert [d["ticker"] for d in data["no_data"]] == ["ZZZZ"]
    assert "ZZZZ" in data["no_data_message"]
    assert data["common_days"] == 59


def test_api_all_missing_is_422_not_simulated(client):
    with patch("augur.data.fetch_history", side_effect=RuntimeError("offline")):
        resp = client.post("/api/optimize", json={"tickers": ["AAPL", "MSFT"]},
                           headers={"Accept-Language": "en"})
    assert resp.status_code == 422
    assert "AAPL" in resp.json()["detail"]


def test_api_too_little_overlap_is_422(client):
    # Two series with disjoint dates: nothing in common.
    late = [{"date": (date(2027, 3, 1) + timedelta(days=i)).isoformat(), "close": 100 + i}
            for i in range(40)]
    hists = {"AAPL": _hist("AAPL"), "MSFT": late}
    with patch("augur.data.fetch_history", side_effect=lambda t, **kw: hists[t]):
        resp = client.post("/api/optimize", json={"tickers": ["AAPL", "MSFT"]},
                           headers={"Accept-Language": "en"})
    assert resp.status_code == 422
    assert str(MIN_COMMON_RETURNS) in resp.json()["detail"]
