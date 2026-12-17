# -*- coding: utf-8 -*-
"""v15.0.1 audit fixes (LOW): run ids for index tickers, workflow persona
names in the requested language, MCP workspace messages, MCP server version,
augur-mcp / timemachine without their extras."""

from datetime import datetime
from unittest.mock import patch

import pytest


# ---- run_id ----

def test_run_id_for_index_ticker_is_valid():
    from augur.schemas.run_bundle import RunBundle, generate_run_id, run_id_ticker
    rid = generate_run_id("^GSPC", datetime(2026, 12, 1, 9, 30), "abcdef0123456789")
    assert rid == "run__GSPC_20261201T093000_abcdef01"
    field = RunBundle.model_fields["run_id"]
    import re
    pattern = next(m.pattern for m in field.metadata if hasattr(m, "pattern"))
    assert re.match(pattern, rid)
    assert run_id_ticker("brk.b") == "BRK.B"
    assert run_id_ticker("000001.SZ") == "000001.SZ"
    assert run_id_ticker("") == "_"


def test_run_bundle_validates_for_an_index(tmp_path, monkeypatch):
    """The audit's MCP augur_run_skill on ^GSPC failed on this validation."""
    from augur.run_tracker import _disambiguated_run_id
    from augur.schemas.run_bundle import RunBundle
    rid = _disambiguated_run_id("^GSPC", datetime(2026, 12, 1), "0" * 64, 2)
    pattern = next(m.pattern for m in RunBundle.model_fields["run_id"].metadata
                   if hasattr(m, "pattern"))
    import re
    assert re.match(pattern, rid), rid


# ---- workflow summary language ----

def test_workflow_summary_uses_requested_lang(monkeypatch):
    from augur.workflow import format_workflow_summary
    monkeypatch.setenv("AUGUR_LANG", "zh")
    data = {"ticker": "AAPL", "steps": ["analyze"], "results": {"analyze": {
        "buffett": {"agent_name": "Warren Buffett", "signal": "bullish", "score": 7.5}}}}
    assert "Warren Buffett" in format_workflow_summary(data, lang="en")
    assert "巴菲特" in format_workflow_summary(data, lang="zh")


# ---- MCP workspace messages ----

@pytest.fixture
def isolated_workspace(tmp_path):
    import augur.workspace as ws_mod
    with patch.object(ws_mod, "_workspace_path", return_value=tmp_path / "workspace.yaml"):
        ws_mod.reset_workspace_cache()
        yield ws_mod
        ws_mod.reset_workspace_cache()


def test_workspace_set_reports_rejected_values(isolated_workspace):
    from augur.mcp_server import _run_workspace_set_tool
    out = _run_workspace_set_tool(default_page="/nope", default_ticker="NVDA")
    first = out.splitlines()[0]
    assert "rejected" in first and "default_page: /nope" in first
    assert "default_ticker" not in first
    out = _run_workspace_set_tool(default_ticker="MSFT")
    assert out.splitlines()[0] == "Saved."


def test_workspace_profiles_bogus_action(isolated_workspace):
    from augur.mcp_server import _run_workspace_profiles_tool
    assert _run_workspace_profiles_tool(action="explode") == \
        "Error: action must be one of: list, create, delete, switch"
    assert "'name' is required" in _run_workspace_profiles_tool(action="create")


# ---- MCP server / extras ----

def test_mcp_server_info_has_package_version():
    pytest.importorskip("mcp")
    from augur import __version__
    from augur.mcp_server import create_server
    server = create_server()
    low = getattr(server, "_mcp_server", None) or getattr(server, "_lowlevel_server", None)
    version = getattr(server, "version", None) or getattr(low, "version", None)
    if version is None:  # look the server info up the way a client sees it
        opts = low.create_initialization_options()
        version = opts.server_version
    assert version == __version__


def test_augur_mcp_without_extra_exits_1(monkeypatch, capsys):
    import augur.mcp_server as ms

    def boom():
        raise ImportError("The 'mcp' package is required for the MCP server. "
                          "Install it with: pip install 'augur-agents[mcp]'")
    monkeypatch.setattr(ms, "create_server", boom)
    with pytest.raises(SystemExit) as exc:
        ms.run_server()
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "augur-agents[mcp]" in err and "Traceback" not in err


def test_timemachine_without_data_extra_names_the_extra(monkeypatch):
    import importlib.util
    from click.testing import CliRunner
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda name, *a, **k: None if name == "yfinance" else real(name, *a, **k))
    from augur.cli import main
    res = CliRunner().invoke(main, ["--lang", "en", "timemachine", "AAPL", "--date", "2021-03-01"])
    assert res.exit_code == 1
    assert "augur-agents[data]" in res.output
    from augur.mcp_server import _timemachine_tool
    out = _timemachine_tool("AAPL", "2021-03-01", lang="en")
    assert out.startswith("Error:") and "augur-agents[data]" in out


def test_timemachine_strip_without_data_extra_names_the_extra(monkeypatch):
    import importlib.util
    from click.testing import CliRunner
    import augur.timemachine as tm
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda name, *a, **k: None if name == "yfinance" else real(name, *a, **k))
    monkeypatch.setattr(tm, "timemachine_strip",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not fetch")))
    from augur.cli import main
    res = CliRunner().invoke(main, ["--lang", "en", "timemachine", "AAPL", "--date", "2024-01-02", "--strip"])
    assert res.exit_code == 1
    assert "augur-agents[data]" in res.output


def test_mcp_run_skill_on_index_ticker_runs(tmp_path, monkeypatch):
    """Audit repro: augur_run_skill insider-cluster-review on ^GSPC returned
    a raw RunBundle validation error before any step ran."""
    import json
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path))
    import augur.ownership as own
    monkeypatch.setattr(own, "fetch_insider_trades", lambda ticker, *a, **k: [])
    from augur.mcp_server import _run_skill_tool
    out = json.loads(_run_skill_tool("insider-cluster-review", "^GSPC"))
    assert "validation error" not in json.dumps(out)
    assert out.get("run_id", "").startswith("run__GSPC_"), out
    # lookups by ticker go through the bundle's own ticker, not the id slot
    from augur.run_tracker import list_run_ids
    assert out["run_id"] in list_run_ids("^GSPC")
