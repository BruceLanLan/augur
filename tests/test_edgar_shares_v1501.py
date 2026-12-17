# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 47): fetch_annual_financials picks shares the way
the replay does (cover page -> shares outstanding -> weighted diluted) and
never CommonStockSharesIssued, which includes treasury stock."""

import pytest

import augur.consensus.edgar_fundamentals as ef


def _rec(val, end, filed, form="10-K", start=None):
    r = {"end": end, "val": val, "form": form, "fp": "FY", "fy": int(end[:4]),
         "filed": filed, "accn": f"a-{filed}"}
    if start:
        r["start"] = start
    return r


def _facts(shares=None):
    gaap = {
        "NetIncomeLoss": {"units": {"USD": [
            _rec(1e9, "2024-12-31", "2025-02-15", start="2024-01-01"),
            _rec(9e8, "2023-12-31", "2024-02-15", start="2023-01-01")]}},
        "CommonStockSharesIssued": {"units": {"shares": [
            _rec(4e9, "2024-12-31", "2025-02-15"), _rec(4e9, "2023-12-31", "2024-02-15")]}},
    }
    gaap.update(shares or {})
    return {"facts": {"us-gaap": gaap}}


class _Client:
    def __init__(self, facts):
        self.facts = facts

    def get_company_facts(self, ticker):
        return self.facts


def _shares(monkeypatch, facts):
    monkeypatch.setattr(ef, "_get_client", lambda: _Client(facts))
    return {p["fiscal_year_end"]: p["metrics"].get("shares_outstanding")
            for p in ef.fetch_annual_financials("XYZ", years=2)}


def test_issued_only_gives_no_share_count(monkeypatch):
    assert _shares(monkeypatch, _facts()) == {"2024-12-31": None, "2023-12-31": None}


def test_cover_page_preferred_then_outstanding_then_diluted(monkeypatch):
    facts = _facts({
        "CommonStockSharesOutstanding": {"units": {"shares": [_rec(2.5e9, "2023-12-31", "2024-02-15")]}},
        "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [
            _rec(2.6e9, "2024-12-31", "2025-02-15", start="2024-01-01")]}},
    })
    facts["facts"]["dei"] = {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        _rec(2.3e9, "2025-02-01", "2025-02-15")]}}}
    got = _shares(monkeypatch, facts)
    assert got["2024-12-31"] == pytest.approx(2.3e9)   # cover page of that 10-K
    assert got["2023-12-31"] == pytest.approx(2.5e9)   # balance sheet, as first filed


def test_weighted_diluted_last_resort(monkeypatch):
    facts = _facts({"WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [
        _rec(2.6e9, "2024-12-31", "2025-02-15", start="2024-01-01")]}}})
    got = _shares(monkeypatch, facts)
    assert got["2024-12-31"] == pytest.approx(2.6e9)
    assert got["2023-12-31"] is None
