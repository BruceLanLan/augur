# -*- coding: utf-8 -*-
"""v15.1 A5: EDGAR statements filed in a currency other than USD.

Some 10-K filers report in their home currency: Imperial Oil (IMO) tags
NetIncomeLoss, Revenues and operating cash flow in CAD and diluted EPS in
CAD/shares (companyfacts, checked 2026-12-17). Before v15.1 those figures
were used as if they were USD: FCF and revenue in CAD billions, P/E as a USD
price over a CAD EPS. Now the statement currency is read from the
companyfacts unit key; amount and per-share fields are withheld (0, the
module's "not computed" sentinel, so the live overlay keeps the provider's
FX-converted value) and ``reporting_currency`` says why. Ratios of two
figures from the same filing (ROE, margins, growth, debt ratio) do not
depend on the currency and are kept.

Offline: synthetic companyfacts only.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from augur import data
from augur.consensus import edgar_fundamentals as ef
from augur.personas.base import MarketContext

_REAL_FETCH = ef.fetch_edgar_fundamentals


@pytest.fixture
def real_fetch(disable_edgar_overlay_by_default, monkeypatch):
    monkeypatch.setattr(ef, "fetch_edgar_fundamentals", _REAL_FETCH)
    monkeypatch.setattr(ef, "fetch_split_history", lambda ticker: [])
    ef.reset_edgar_client()
    yield
    ef.reset_edgar_client()


def _rec(end, val, filed, start=None):
    r = {"end": end, "val": val, "filed": filed, "form": "10-K", "fp": "FY",
         "accn": "0000000000-00-000000", "fy": 2022}
    if start:
        r["start"] = start
    return r


FY = dict(start="2022-01-01")
END, FILED = "2022-12-31", "2023-02-03"


def _facts(ccy: str, eps_unit: str | None = None) -> dict:
    eps_unit = eps_unit or f"{ccy}/shares"
    money = {
        "NetIncomeLoss": [_rec(END, 50e9, FILED, **FY)],
        "Revenues": [_rec(END, 1000e9, FILED, **FY)],
        "Assets": [_rec(END, 800e9, FILED)],
        "Liabilities": [_rec(END, 400e9, FILED)],
        "StockholdersEquity": [_rec(END, 300e9, FILED)],
        "NetCashProvidedByUsedInOperatingActivities": [_rec(END, 90e9, FILED, **FY)],
        "PaymentsToAcquirePropertyPlantAndEquipment": [_rec(END, 30e9, FILED, **FY)],
    }
    gaap = {k: {"units": {ccy: v}} for k, v in money.items()}
    gaap["EarningsPerShareDiluted"] = {"units": {eps_unit: [_rec(END, 5.0, FILED, **FY)]}}
    gaap["CommonStockSharesOutstanding"] = {"units": {"shares": [_rec(END, 10e9, FILED)]}}
    return {"cik": 1, "entityName": "TEST CO", "facts": {"us-gaap": gaap}}


def _run(facts):
    with patch.multiple(ef.EdgarClient, get_cik=lambda self, t: 1,
                        get_company_facts=lambda self, t: facts):
        return ef.fetch_edgar_fundamentals("TEST", "2023-06-01", price=50.0)


def test_usd_filer_unchanged(real_fetch):
    r = _run(_facts("USD"))
    assert "reporting_currency" not in r
    assert r["fcf"] == pytest.approx(60.0)
    assert r["revenue"] == pytest.approx(1000.0)
    assert r["pe"] == pytest.approx(10.0)
    assert r["pb"] == pytest.approx(50.0 / 30.0)
    assert r["ps"] == pytest.approx(0.5)


@pytest.mark.parametrize("ccy", ["CAD", "TWD", "EUR"])
def test_non_usd_filer_withholds_currency_fields(real_fetch, ccy):
    r = _run(_facts(ccy))
    assert r["reporting_currency"] == ccy
    for field in ("fcf", "revenue", "pe", "pb", "ps"):
        assert r[field] == 0.0, field
    assert sorted(r["currency_withheld"]) == ["fcf", "pb", "pe", "ps", "revenue"]
    # Same-filing ratios are currency-free; market cap is price x shares.
    assert r["roe"] == pytest.approx(50 / 300)
    assert r["debt_ratio"] == pytest.approx(0.5)
    assert r["roa"] == pytest.approx(50 / 800)
    assert r["market_cap"] == pytest.approx(500.0)


def test_usd_amounts_with_foreign_eps_still_withheld(real_fetch):
    """Any non-USD monetary unit among the figures used marks the filing."""
    r = _run(_facts("USD", eps_unit="CNY/shares"))
    assert r["reporting_currency"] == "CNY,USD"
    assert r["pe"] == 0.0 and r["fcf"] == 0.0


def test_overlay_keeps_provider_amounts_for_non_usd_filer():
    ctx = MarketContext(ticker="IMO", price=80.0, pe=11.0, fcf=3.4, roe=0.1)
    edgar = {"pe": 0.0, "pb": 0.0, "roe": 0.15, "debt_ratio": 0.47, "fcf": 0.0,
             "market_cap": 37.8, "reporting_currency": "CAD",
             "currency_withheld": ["fcf", "pb", "pe", "ps", "revenue"]}
    with patch.object(ef, "fetch_edgar_fundamentals", return_value=edgar):
        data._overlay_edgar_fundamentals(ctx)
    assert ctx.fcf == pytest.approx(3.4)  # Yahoo, FX-converted
    assert ctx.pe == pytest.approx(11.0)
    assert ctx.roe == pytest.approx(0.15)
    assert ctx.fundamentals_source == "edgar"
    assert ctx.fundamentals_edgar_fields == ["roe", "debt_ratio", "market_cap"]
    assert ctx.fundamentals_reporting_currency == "CAD"

    from augur.cli_helpers import describe_data_source

    ctx.data_source = "yfinance"
    line = describe_data_source(ctx)
    assert "SEC EDGAR fundamentals" in line
    assert "CAD" in line and "provider" in line


def test_overlay_records_applied_fields_only():
    ctx = MarketContext(ticker="AAPL", price=190.0, fcf=100.0)
    edgar = {"pe": 25.0, "fcf": 0.0, "roe": 1.5}
    with patch.object(ef, "fetch_edgar_fundamentals", return_value=edgar):
        data._overlay_edgar_fundamentals(ctx)
    assert ctx.fundamentals_edgar_fields == ["pe", "roe"]
    assert not hasattr(ctx, "fundamentals_reporting_currency")


def test_overlay_nothing_applied_no_edgar_source():
    ctx = MarketContext(ticker="AAPL", price=190.0, fcf=100.0)
    edgar = {"pe": 0.0, "fcf": 0.0, "reporting_currency": "CAD"}
    with patch.object(ef, "fetch_edgar_fundamentals", return_value=edgar):
        data._overlay_edgar_fundamentals(ctx)
    assert not hasattr(ctx, "fundamentals_source")
    assert not hasattr(ctx, "fundamentals_edgar_fields")


# ---- valuation CLI: honest FCF label (A5 c) ----

def _ctx_for_valuation(fields):
    return SimpleNamespace(price=100.0, currency="USD", fx_rate_usd=1.0, fcf=10.0,
                           market_cap=1000.0, total_debt=0.0, total_cash=0.0,
                           fundamentals_source="edgar" if fields else None,
                           fundamentals_edgar_fields=fields)


def test_valuation_label_edgar_fcf(monkeypatch):
    from augur.cli_commands.valuation_cmd import run_valuation

    monkeypatch.setattr(data, "fetch_market_context", lambda t, *a, **k: _ctx_for_valuation(["pe", "fcf"]))
    out = run_valuation("AAPL")
    line = next(x for x in out.splitlines() if "Free Cash Flow:" in x)
    assert "operating cash flow - capex" in line and "10-K" in line
    assert "levered" not in line


def test_valuation_label_provider_fcf(monkeypatch):
    from augur.cli_commands.valuation_cmd import run_valuation

    # EDGAR overlaid other fields but not FCF: the FCF shown is the provider's.
    monkeypatch.setattr(data, "fetch_market_context", lambda t, *a, **k: _ctx_for_valuation(["pe"]))
    out = run_valuation("AAPL")
    line = next(x for x in out.splitlines() if "Free Cash Flow:" in x)
    assert "provider" in line
    assert "10-K" not in line


def test_valuation_label_explicit_fcf():
    from augur.cli_commands.valuation_cmd import run_valuation

    out = run_valuation("AAPL", fcf=5e9, shares=1e9)
    line = next(x for x in out.splitlines() if "Free Cash Flow:" in x)
    assert "as given" in line
    assert "levered" not in line


# ---- filing-delta evidence carries the filing currency ----

def test_annual_financials_and_evidence_carry_currency(real_fetch):
    from augur.skills import handlers

    facts = _facts("CAD")
    with patch.multiple(ef.EdgarClient, get_cik=lambda self, t: 1,
                        get_company_facts=lambda self, t: facts):
        periods = ef.fetch_annual_financials("TEST", years=1)
        assert periods[0]["currency"] == "CAD"
        out = handlers._annual_with_evidence("TEST", 1)
    by_metric = {e["metric"]: e for e in out["evidence_items"]}
    assert by_metric["revenue"]["currency"] == "CAD"
    assert by_metric["revenue"]["unit"] == "CAD"
    assert by_metric["eps_diluted"]["unit"] is None

    usd = _facts("USD")
    with patch.multiple(ef.EdgarClient, get_cik=lambda self, t: 1,
                        get_company_facts=lambda self, t: usd):
        assert ef.fetch_annual_financials("TEST", years=1)[0]["currency"] == "USD"
