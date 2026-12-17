# -*- coding: utf-8 -*-
"""v14.5.2: the ETF premium compares the NAV with a close that is not
dividend-adjusted. On QYLD's ex-dividend day (2026-11-23) the adjusted
previous close made the premium -0.996% instead of 0.000%."""

from __future__ import annotations

from unittest.mock import MagicMock

import pandas as pd
import pytest

from augur.datasources import yfinance_provider as yp
from augur.datasources.fund_profile import nav_comparable_closes, premium_on_nav_date

DIV = 0.1770
RAW = [("2026-11-18", 17.85), ("2026-11-19", 17.83), ("2026-11-20", 17.80), ("2026-11-23", 17.62)]
EX = "2026-11-23"


def _frame(bars, dividends=None, splits=None):
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d, _ in bars])
    df = pd.DataFrame({"Close": [c for _, c in bars]}, index=idx)
    df["Dividends"] = [(dividends or {}).get(d, 0.0) for d, _ in bars]
    df["Stock Splits"] = [(splits or {}).get(d, 0.0) for d, _ in bars]
    return df


def _adjusted():
    f = 1.0 - DIV / 17.80
    return [(d, c * f if d < EX else c) for d, c in RAW]


def test_raw_closes_used_as_is():
    closes = nav_comparable_closes(_frame(RAW, {EX: DIV}), _frame(_adjusted(), {EX: DIV}))
    assert closes == RAW
    assert premium_on_nav_date(17.80, closes)["premium_pct"] == pytest.approx(0.0, abs=1e-9)


def test_adjusted_fallback_drops_closes_before_the_distribution():
    closes = nav_comparable_closes(None, _frame(_adjusted(), {EX: DIV}))
    assert closes == [(EX, 17.62)]
    assert premium_on_nav_date(17.80, closes) == {}  # unknown, not -0.996%


def test_raw_closes_before_a_split_dropped():
    closes = nav_comparable_closes(_frame(RAW, splits={"2026-11-20": 2.0}), None)
    assert [d for d, _ in closes] == ["2026-11-20", EX]


def test_provider_premium_on_ex_dividend_day():
    stock = MagicMock()
    stock.funds_data = None
    stock.history.side_effect = lambda **kw: (
        _frame(RAW, {EX: DIV}) if kw.get("auto_adjust") is False else _frame(_adjusted(), {EX: DIV}))
    fields = {"price": 17.62, "avg_volume": 1e6}
    p = yp.YFinanceProvider.__new__(yp.YFinanceProvider)
    p._apply_fund_profile("QYLD", {"navPrice": 17.80, "symbol": "QYLD"}, stock,
                          _frame(_adjusted(), {EX: DIV}), fields,
                          {"converted": False, "cap_rate": None, "price_rate": None}, [])
    etf = fields["etf"]
    assert etf["nav_date"] == "2026-11-20"
    assert etf["premium_pct"] == pytest.approx(0.0, abs=1e-9)
