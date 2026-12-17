# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 49): backtest records are matched on the canonical
ticker, and readers that use live records only say what they left out."""

import json

from click.testing import CliRunner

from augur.backtest import Backtester


def _write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _row(ticker, date, agent, source="live", score=6.0, ret=0.01):
    return {"date": date, "ticker": ticker, "agent_id": agent, "signal": "neutral",
            "score": score, "confidence": 0.5, "actual_return_5d": ret,
            "actual_return_20d": ret, "actual_return_60d": ret, "hit": True,
            "data_source": source}


def test_bare_a_share_records_found_by_canonical_ticker(tmp_path, monkeypatch):
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    _write(tmp_path / "records.jsonl", [_row("600519", "2024-01-02", "buffett"),
                                        _row("600519.SS", "2024-01-03", "buffett"),
                                        _row("AAPL", "2024-01-02", "buffett")])
    bt = Backtester()
    got = bt.load_records(ticker="600519.SS")
    assert [r.date for r in got] == ["2024-01-02", "2024-01-03"]
    assert {r.ticker for r in got} == {"600519.SS"}
    assert len(bt.load_records(ticker="600519")) == 2
    assert len(bt.load_records(ticker="aapl")) == 1


def test_excluded_counts_and_cli_notes(tmp_path, monkeypatch):
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    rows = [_row("XYZ", f"2024-01-{d:02d}", "buffett", source="demo") for d in range(1, 4)]
    rows.append(_row("XYZ", "2024-01-05", "buffett", source="unknown"))
    _write(tmp_path / "records.jsonl", rows)
    assert Backtester().excluded_record_counts(ticker="XYZ") == {"demo": 3, "untagged": 1}

    from augur.cli_commands.backtest import ic_report_cmd
    from augur.cli_commands.eval_cmd import eval_cmd

    res = CliRunner().invoke(ic_report_cmd, [])
    assert res.exit_code == 3
    assert "3 demo record(s) and 1 untagged legacy record(s) ignored" in res.output

    res = CliRunner().invoke(eval_cmd, ["personas", "XYZ"])
    assert res.exit_code in (1, 3)  # 1 only when numpy is missing
    if res.exit_code == 3:
        assert "3 demo record(s)" in res.output and "--include-demo" in res.output


def test_leaderboard_api_reports_excluded(tmp_path, monkeypatch):
    monkeypatch.setattr(Backtester, "RECORDS_FILE", tmp_path / "records.jsonl")
    _write(tmp_path / "records.jsonl", [_row("XYZ", "2024-01-02", "buffett", source="demo")])
    import asyncio

    from starlette.requests import Request

    from dashboard.routes.backtest import api_ic_leaderboard

    req = Request({"type": "http", "method": "GET", "path": "/api/backtest/leaderboard",
                   "headers": [], "query_string": b""})
    out = asyncio.run(api_ic_leaderboard(req))
    assert out["excluded_records"] == {"demo": 1, "untagged": 0}
