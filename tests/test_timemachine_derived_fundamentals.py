# -*- coding: utf-8 -*-
"""v15.0.1: derived gross profit and total liabilities (time machine).

Some filers never tag ``GrossProfit`` (GOOGL, AMZN, WMT) or ``Liabilities``
(AMZN, WMT), which left every time machine panel for them "partial".
``fetch_edgar_fundamentals`` now derives them from the same annual period:

  - gross profit = revenue - cost of revenue (CostOfRevenue,
    CostOfGoodsAndServicesSold, CostOfGoodsSold)
  - total liabilities = assets - total equity, preferring equity including
    the noncontrolling interest so that NCI equity is not counted as a
    liability

Only facts for the same period end (and, for duration facts, the same start)
that were filed on or before ``as_of`` are combined; a tagged value always
wins. Derived fields are listed in ``result["derived"]``. Offline: synthetic
companyfacts only.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from augur.consensus import edgar_fundamentals as ef

_REAL_FETCH = ef.fetch_edgar_fundamentals


@pytest.fixture(autouse=True)
def _real_fetch(disable_edgar_overlay_by_default, monkeypatch):
    monkeypatch.setattr(ef, "fetch_edgar_fundamentals", _REAL_FETCH)
    monkeypatch.setattr(ef, "fetch_split_history", lambda ticker: [])
    ef.reset_edgar_client()
    yield
    ef.reset_edgar_client()


def _rec(end, val, filed, start=None, form="10-K", fp="FY"):
    r = {"end": end, "val": val, "filed": filed, "form": form, "fp": fp,
         "accn": "0000000000-00-000000", "fy": 2022}
    if start:
        r["start"] = start
    return r


def _run(concepts, as_of="2023-06-01"):
    facts = {"cik": 1, "entityName": "TEST CO",
             "facts": {"us-gaap": {k: {"units": {"USD": v}} for k, v in concepts.items()}}}
    with patch.multiple(ef.EdgarClient, get_cik=lambda self, t: 1,
                        get_company_facts=lambda self, t: facts):
        return ef.fetch_edgar_fundamentals("TEST", as_of, price=10.0)


FY = dict(start="2022-01-01")
BASE = {
    "NetIncomeLoss": [_rec("2022-12-31", 50.0, "2023-02-03", **FY)],
    "Revenues": [_rec("2022-12-31", 1000.0, "2023-02-03", **FY)],
    "Assets": [_rec("2022-12-31", 800.0, "2023-02-03")],
    "StockholdersEquity": [_rec("2022-12-31", 300.0, "2023-02-03")],
}


@pytest.mark.parametrize("tag", ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"])
def test_gross_margin_derived_from_cost_of_revenue(tag):
    r = _run({**BASE, tag: [_rec("2022-12-31", 760.0, "2023-02-03", **FY)]})
    assert r["gross_margins"] == pytest.approx(0.24)
    assert "gross_margins" in r["derived"]


def test_tagged_gross_profit_wins():
    r = _run({**BASE, "GrossProfit": [_rec("2022-12-31", 400.0, "2023-02-03", **FY)],
              "CostOfRevenue": [_rec("2022-12-31", 760.0, "2023-02-03", **FY)]})
    assert r["gross_margins"] == pytest.approx(0.40)
    assert "gross_margins" not in r.get("derived", {})


def test_cost_of_revenue_from_other_period_is_not_used():
    # Only a prior-year cost figure: different period, never combined.
    r = _run({**BASE, "CostOfRevenue": [_rec("2021-12-31", 700.0, "2022-02-03",
                                              start="2021-01-01")]})
    assert r["gross_margins"] == 0.0
    assert "gross_margins" not in r.get("derived", {})


def test_cost_of_revenue_with_different_start_is_not_used():
    # Same end, but a different (e.g. 53-week vs 52-week) duration.
    r = _run({**BASE, "CostOfRevenue": [_rec("2022-12-31", 760.0, "2023-02-03",
                                              start="2021-12-26")]})
    assert r["gross_margins"] == 0.0


def test_cost_of_revenue_filed_after_as_of_is_not_used():
    r = _run({**BASE, "CostOfRevenue": [_rec("2022-12-31", 760.0, "2023-07-01", **FY)]})
    assert r["gross_margins"] == 0.0


def test_debt_ratio_derived_prefers_equity_including_nci():
    r = _run({**BASE, "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest":
              [_rec("2022-12-31", 400.0, "2023-02-03")]})
    # liabilities = 800 - 400 (equity incl. NCI), not 800 - 300
    assert r["debt_ratio"] == pytest.approx(0.5)
    assert "debt_ratio" in r["derived"]


def test_debt_ratio_derived_from_parent_equity_when_no_nci_tag():
    r = _run(BASE)
    assert r["debt_ratio"] == pytest.approx(500.0 / 800.0)
    assert "debt_ratio" in r["derived"]


def test_tagged_liabilities_win():
    r = _run({**BASE, "Liabilities": [_rec("2022-12-31", 450.0, "2023-02-03")]})
    assert r["debt_ratio"] == pytest.approx(450.0 / 800.0)
    assert "debt_ratio" not in r.get("derived", {})


def test_equity_from_other_period_not_used_for_liabilities():
    concepts = dict(BASE)
    concepts["StockholdersEquity"] = [_rec("2021-12-31", 300.0, "2022-02-03")]
    r = _run(concepts)
    assert r["debt_ratio"] == 0.0


def test_no_derivation_flags_when_nothing_derived():
    r = _run({**BASE, "GrossProfit": [_rec("2022-12-31", 400.0, "2023-02-03", **FY)],
              "Liabilities": [_rec("2022-12-31", 450.0, "2023-02-03")]})
    assert not r.get("derived")
