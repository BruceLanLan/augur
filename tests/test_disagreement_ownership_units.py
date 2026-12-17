# -*- coding: utf-8 -*-
"""Ownership evidence is a percent number (yfinance heldPercentInsiders * 100);
the disagreement formatter multiplied it by 100 again (5.2 -> 520.0%)."""

import re

import pytest

from augur.disagreement import _format_metric


def _num(text):
    return float(re.search(r"(-?[0-9.]+)%", text).group(1))


@pytest.mark.parametrize("metric, value, shown", [
    ("insider_ownership", 5.2, 5.2),
    ("institutional_ownership", 61.0, 61.0),
    ("roe", 0.25, 25.0),  # fraction fields keep the * 100
    ("debt_ratio", 0.4, 40.0),
])
def test_format_metric_percent_units(metric, value, shown):
    assert _num(_format_metric(metric, value)) == pytest.approx(shown)


def test_fcf_text_names_its_source_and_period_v1501():
    """The dossier's "fcf $X.XB" says which free cash flow it is: the 10-K's
    operating cash flow minus capex, or Yahoo's levered FCF (TTM)."""
    sec = _format_metric("fcf", 66.987, source="edgar")
    assert "$67.0B" in sec and "10-K" in sec and "capex" in sec
    assert "10-K" in _format_metric("fcf", 136.056, source="sec_edgar")
    yahoo = _format_metric("fcf", 2.994, source="yfinance")
    assert "$3.0B" in yahoo and "levered" in yahoo and "TTM" in yahoo
    assert _format_metric("fcf", 1.0) == "fcf $1.0B"
