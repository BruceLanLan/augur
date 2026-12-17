# -*- coding: utf-8 -*-
"""v15 time machine surfaces: CLI ``augur timemachine``, MCP
``augur_timemachine``, REST ``/api/timemachine/{ticker}``. Hermetic."""

import json
import re

import pytest
from click.testing import CliRunner

from augur import timemachine as tm
from tests.test_timemachine_core import (  # noqa: F401  (fixtures)
    _clean, _patch_downloads, _use_facts, make_facts, make_rows,
)

CJK = re.compile(r"[\u4e00-\u9fff]")


@pytest.fixture
def world(monkeypatch):
    _use_facts(monkeypatch, make_facts())
    rows, _ = make_rows()
    spy_rows, _ = make_rows(base=400.0)
    hk_rows, _ = make_rows(base=300.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy_rows, "0700.HK": hk_rows,
                                   "2800.HK": hk_rows},
                     {"XYZ": {"instrumentType": "EQUITY", "currency": "USD"},
                      "SPY": {"instrumentType": "ETF", "currency": "USD"},
                      "0700.HK": {"instrumentType": "EQUITY", "currency": "HKD"},
                      "2800.HK": {"instrumentType": "ETF", "currency": "HKD"}})


def _cli(args):
    from augur.cli import main
    return CliRunner().invoke(main, args)


def test_cli_text_en(world):
    res = _cli(["timemachine", "XYZ", "--date", "2023-06-03", "--lang", "en"])
    assert res.exit_code == 0, res.output
    out = res.output
    assert out.startswith("XYZ @ 2023-06-02  close ")
    assert "price actually traded that day" in out
    assert "Requested 2023-06-03 is not a trading day" in out
    assert "Full panel (SEC annual filings)" in out
    assert "Consensus: " in out and "Masters (" in out
    assert "Data not visible on D:" in out and "institutional_ownership" in out
    assert "What happened next" in out and "benchmark SPY" in out
    assert "Compared with today" in out and "augur analyze XYZ" in out
    assert "Today's rules applied to the data known on D" in out
    assert "Kelly" not in out
    assert not CJK.search(out)


def test_cli_group_lang_and_zh_default(world, monkeypatch):
    monkeypatch.delenv("AUGUR_LANG", raising=False)
    res = _cli(["--lang", "en", "timemachine", "XYZ", "--date", "2023-06-02"])
    assert res.exit_code == 0 and not CJK.search(res.output)
    res = _cli(["timemachine", "XYZ", "--date", "2023-06-02"])
    assert res.exit_code == 0
    assert "当日实际成交价" in res.output and "这是今天的规则" in res.output


def test_cli_json(world):
    res = _cli(["timemachine", "XYZ", "--date", "2023-06-02", "--compare", "2024-06-03",
                "--json", "--lang", "en"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    assert data["schema"] == "augur.timemachine/1"
    assert data["compare"]["as_of"] == "2024-06-03"
    assert data["coverage_label"] == "Full panel (SEC annual filings)"


def test_cli_exit_codes(world):
    res = _cli(["timemachine", "XYZ", "--date", "2999-01-01", "--lang", "en"])
    assert res.exit_code == 1 and "in the future" in res.output
    res = _cli(["timemachine", "XYZ", "--date", "2023/06/02", "--lang", "en"])
    assert res.exit_code == 1 and "Invalid date" in res.output
    res = _cli(["timemachine", "NOPE", "--date", "2023-06-02", "--lang", "en"])
    assert res.exit_code == 3
    assert "Withheld: no price data for D" in res.output


def test_cli_non_sec_shows_technical_half_panel(world):
    # v15.1 (was: price only). Details in tests/test_timemachine_cn_hk.py.
    res = _cli(["timemachine", "0700.HK", "--date", "2023-06-02", "--lang", "en"])
    assert res.exit_code == 0, res.output
    assert "Technical half panel (no point-in-time filings)" in res.output
    assert "abstains: no point-in-time filings" in res.output
    assert "Masters (4 applicable)" in res.output
    assert "benchmark 2800.HK" in res.output


def test_mcp_tool(world):
    from augur.mcp_server import _timemachine_tool
    text = _timemachine_tool("XYZ", "2023-06-02", lang="en")
    assert "Full panel" in text and "Today's rules applied" in text
    data = json.loads(_timemachine_tool("XYZ", "2023-06-02", lang="en", structured=True))
    assert data["schema"] == "augur.timemachine/1"
    assert _timemachine_tool("XYZ", "06/02/2023").startswith("Error: Invalid date")
    assert _timemachine_tool("bad ticker!", "2023-06-02").startswith("Error: Invalid ticker")
    assert "in the future" in _timemachine_tool("XYZ", "2999-01-01", lang="en")


def test_mcp_tool_registered(world):
    import asyncio
    pytest.importorskip("mcp")
    from augur.mcp_server import create_server
    tools = asyncio.run(create_server().list_tools())
    assert "augur_timemachine" in {t.name for t in tools}


def test_rest_endpoint(world):
    from fastapi.testclient import TestClient
    from dashboard.app import app
    client = TestClient(app)
    r = client.get("/api/timemachine/XYZ", params={"date": "2023-06-02", "lang": "en"})
    assert r.status_code == 200, r.text
    assert r.json()["schema"] == "augur.timemachine/1"
    assert client.get("/api/timemachine/XYZ", params={"date": "x"}).status_code == 400
    r = client.get("/api/timemachine/XYZ", params={"date": "2999-01-01"})
    assert r.status_code == 400 and r.json()["error"] == "future_date"


def test_catalog_has_every_coverage_label():
    from augur.i18n import has
    for code in (tm.COVERAGE_FULL, tm.COVERAGE_PARTIAL, tm.COVERAGE_FUND, tm.COVERAGE_NO_PIT,
                 tm.COVERAGE_FETCH_FAILED, tm.COVERAGE_NO_DATA, tm.COVERAGE_TECH_HALF):
        for lang in ("zh", "en"):
            assert has(f"timemachine.coverage_{code}", lang), (code, lang)
    for code in ("invalid_date", "future_date", "invalid_ticker"):
        assert has(f"timemachine.error_{code}", "en") and has(f"timemachine.error_{code}", "zh")
