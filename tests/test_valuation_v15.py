# -*- coding: utf-8 -*-
"""v15 DCF fixes: sensitivity offsets, input guards, reverse DCF contract."""

import pytest

from augur.valuation import (
    DCFInputError,
    DCFInputs,
    compute_dcf,
    reverse_dcf,
    sensitivity_grid,
)


def _base(**kw):
    args = dict(free_cash_flow=100e9, growth_rate_stage1=0.08, stage1_years=5,
                growth_rate_terminal=0.025, wacc=0.10, shares_outstanding=15e9)
    args.update(kw)
    return DCFInputs(**args)


def test_sensitivity_is_plus_minus_two_points_around_base():
    sens = compute_dcf(_base()).sensitivity
    waccs = sorted(float(k[len("wacc_"):]) for k in sens)
    assert waccs == pytest.approx([0.08 + 0.005 * i for i in range(9)])
    growths = [c["growth"] for c in sens["wacc_0.1000"]]
    assert growths == pytest.approx([0.005 + 0.005 * i for i in range(9)])
    # all cells valid here (max growth 4.5% < min WACC 8%), centre = base value
    assert all(c["fair_value"] is not None for row in sens.values() for c in row)
    centre = sens["wacc_0.1000"][4]["fair_value"]
    assert centre == pytest.approx(compute_dcf(_base()).fair_value_per_share)


@pytest.mark.parametrize("wacc", [0.025, 0.02, 0.0, -1.0])
def test_rate_not_above_terminal_growth_is_rejected(wacc):
    with pytest.raises(DCFInputError):
        compute_dcf(_base(wacc=wacc))


def test_zero_shares_rejected():
    with pytest.raises(DCFInputError):
        compute_dcf(_base(shares_outstanding=0))


def test_input_error_is_a_value_error():
    assert issubclass(DCFInputError, ValueError)


def test_sensitivity_grid_blank_cells_where_rate_below_growth():
    grid = sensitivity_grid(_base(), wacc_range=(0.02, 0.06), growth_range=(0.01, 0.05), steps=5)
    assert grid[0][-1] == 0.0          # 2% rate vs 5% growth
    assert grid[-1][0] > 0             # 6% rate vs 1% growth


def test_reverse_dcf_converges_at_company_scale():
    """v14 compared absolute dollars with 1e-9 and never converged on real sizes."""
    dcf = _base()
    out = compute_dcf(dcf)
    g = reverse_dcf(out.fair_value_per_share, dcf.shares_outstanding, 0.0, dcf.wacc,
                    dcf.free_cash_flow, dcf.growth_rate_terminal, dcf.stage1_years)
    assert g == pytest.approx(0.08, abs=1e-6)


def test_reverse_dcf_none_when_price_out_of_range():
    # a price far above what +200% growth can justify
    assert reverse_dcf(1e9, 15e9, 0.0, 0.10, 100e9) is None
    # a price below what -99% growth gives
    assert reverse_dcf(1e-9, 15e9, 0.0, 0.10, 100e9) is None


def test_reverse_dcf_none_for_non_positive_fcf():
    assert reverse_dcf(100.0, 15e9, 0.0, 0.10, -5e9) is None
    assert reverse_dcf(100.0, 15e9, 0.0, 0.10, 0.0) is None


def test_reverse_dcf_none_when_not_converged():
    dcf = _base()
    out = compute_dcf(dcf)
    assert reverse_dcf(out.fair_value_per_share, dcf.shares_outstanding, 0.0, dcf.wacc,
                       dcf.free_cash_flow, max_iterations=3) is None


def test_reverse_dcf_invalid_rate_raises():
    with pytest.raises(DCFInputError):
        reverse_dcf(100.0, 15e9, 0.0, 0.02, 100e9, growth_rate_terminal=0.025)


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from dashboard.app import app
    return TestClient(app)


@pytest.mark.parametrize("body", [
    {"wacc": 0.025, "growth_rate_terminal": 0.025},
    {"wacc": 0.02},
    {"shares_outstanding": 0},
    {"stage1_years": 0},
])
def test_sensitivity_api_rejects_invalid_base_case(client, body):
    resp = client.post("/api/valuation/sensitivity", json=body, headers={"Accept-Language": "en"})
    assert resp.status_code == 400
    assert resp.json()["detail"]


def test_sensitivity_api_valid_case(client):
    resp = client.post("/api/valuation/sensitivity", json={})
    assert resp.status_code == 200
    assert len(resp.json()["grid"]) == 9
