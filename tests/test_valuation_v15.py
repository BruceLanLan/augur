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


# ---------------------------------------------------------------------------
# v15.0.1: Valuation Lab API follows the v15 DCF (FCFE default, fcff method)
# ---------------------------------------------------------------------------

def test_sensitivity_api_defaults_to_fcfe_and_matches_cli_core(client):
    from augur.valuation import DCFInputs, compute_dcf

    body = {"free_cash_flow": 100e9, "growth_rate_stage1": 0.08, "discount_rate": 0.10,
            "shares_outstanding": 15e9}
    data = client.post("/api/valuation/sensitivity", json=body).json()
    assert data["method"] == "fcfe"
    assert data["params"]["discount_rate"] == pytest.approx(0.10)
    assert data["params"]["net_debt"] == 0
    ref = compute_dcf(DCFInputs(free_cash_flow=100e9, growth_rate_stage1=0.08, stage1_years=5,
                                growth_rate_terminal=0.025, wacc=0.10,
                                shares_outstanding=15e9, net_debt=0.0))
    assert data["base"]["fair_value_per_share"] == pytest.approx(ref.fair_value_per_share)
    assert data["base"]["equity_value"] == pytest.approx(ref.equity_value)
    assert "enterprise_value" not in data["base"]
    mid = len(data["grid"]) // 2
    assert data["grid"][mid][mid] == pytest.approx(ref.fair_value_per_share, rel=1e-6)
    assert data["rate_labels"] == data["wacc_labels"]  # deprecated alias
    assert data["labeled_rows"][0]["rate"] == data["labeled_rows"][0]["wacc"]


def test_sensitivity_api_fcfe_rejects_net_debt(client):
    resp = client.post("/api/valuation/sensitivity", json={"method": "fcfe", "net_debt": 5e9},
                       headers={"Accept-Language": "en"})
    assert resp.status_code == 400
    assert "fcff" in resp.json()["detail"]


def test_sensitivity_api_fcff_subtracts_net_debt(client):
    from augur.valuation import DCFInputs, compute_dcf

    body = {"method": "fcff", "free_cash_flow": 100e9, "discount_rate": 0.09,
            "shares_outstanding": 15e9, "net_debt": 20e9}
    data = client.post("/api/valuation/sensitivity", json=body).json()
    ref = compute_dcf(DCFInputs(free_cash_flow=100e9, growth_rate_stage1=0.12, stage1_years=5,
                                growth_rate_terminal=0.025, wacc=0.09,
                                shares_outstanding=15e9, net_debt=20e9))
    assert data["method"] == "fcff"
    assert data["base"]["enterprise_value"] == pytest.approx(ref.enterprise_value)
    assert data["base"]["fair_value_per_share"] == pytest.approx(ref.fair_value_per_share)


def test_sensitivity_api_wacc_is_deprecated_alias(client):
    a = client.post("/api/valuation/sensitivity", json={"wacc": 0.11}).json()
    b = client.post("/api/valuation/sensitivity", json={"discount_rate": 0.11}).json()
    assert a["grid"] == b["grid"] and a["params"]["discount_rate"] == pytest.approx(0.11)


def test_sensitivity_api_rejects_unknown_method(client):
    resp = client.post("/api/valuation/sensitivity", json={"method": "ev"})
    assert resp.status_code in (400, 422)


def test_valuation_page_uses_v15_framing():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates"
            / "valuation.html").read_text(encoding="utf-8")
    assert 'id="val-method"' in html and 'value="fcfe" selected' in html
    assert ">WACC (%)<" not in html and "WACC ↓" not in html
    assert 'data-i18n="val-discount-rate"' in html


def test_valuation_i18n_keys_in_zh_and_en():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "src" / "dashboard"
    html = (root / "templates" / "valuation.html").read_text(encoding="utf-8")
    js = (root / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    zh = js[js.index("zh: {"):js.index("en: {")]
    en = js[js.index("en: {"):js.index("ja: {")]
    keys = set(re.findall(r'data-i18n="(val-[a-z0-9-]+)"', html)) | set(
        re.findall(r"vt\('(val-[a-z0-9-]+)'", html)) | set(
        re.findall(r"'(val-[a-z0-9-]+-(?:fcfe|fcff))'", html))
    assert len(keys) >= 10
    for k in keys:
        assert f'"{k}"' in zh, k
        assert f'"{k}"' in en, k


def test_sensitivity_v1500_request_with_net_debt_still_works(tmp_path, monkeypatch):
    """A v15.0.0 client (wacc + net_debt, no method) gets the FCFF basis, not a 400."""
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    from fastapi.testclient import TestClient
    from dashboard.app import app
    c = TestClient(app)
    old = c.post("/api/valuation/sensitivity", json={"wacc": 0.1, "net_debt": 5e9})
    assert old.status_code == 200, old.text
    new = c.post("/api/valuation/sensitivity", json={"method": "fcff", "discount_rate": 0.1, "net_debt": 5e9})
    assert old.json()["method"] == "fcff"
    assert old.json()["base"] == new.json()["base"]
    assert c.post("/api/valuation/sensitivity", json={"method": "fcfe", "net_debt": 5e9}).status_code == 400
    assert c.post("/api/valuation/sensitivity", json={}).json()["method"] == "fcfe"
