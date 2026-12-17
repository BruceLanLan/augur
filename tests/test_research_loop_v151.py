# -*- coding: utf-8 -*-
"""v15.1 (ROADMAP 56): the research loop can be finished from the CLI.

Theses, research questions, decisions and prior guidance used to be
creatable only in the dashboard, so `augur cycle` never reached "ready" from
the command line; run bundles carried no claim ids, so citation reports and
claim comments could not be checked.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from click.testing import CliRunner

from augur.datasources.base import DataProvider


class _EdgarFixtureProvider(DataProvider):
    """Offline provider whose evidence counts as SEC/EDGAR (cycle readiness)."""

    name = "edgar_fixture"

    def fetch(self, ticker):
        return {"data_source": "edgar_fixture", "price": 150.0, "pe": 20.0, "roe": 0.18,
                "revenue_growth": 0.08, "gross_margin": 0.46, "debt_to_equity": 1.2}


def _submissions(today: date) -> dict:
    """8-K Item 2.02 filings 91 days apart; the last is 84 days ago, so the
    cadence estimate lands 7 days from today."""
    last = today - timedelta(days=84)
    dates = [last - timedelta(days=91 * k) for k in range(4)]
    return {"filings": {"recent": {
        "form": ["8-K"] * 4,
        "filingDate": [d.isoformat() for d in dates],
        "items": ["2.02,9.01"] * 4,
        "accessionNumber": [f"0000320193-26-00000{k}" for k in range(4)],
    }}}


@pytest.fixture
def empty_root(tmp_path, monkeypatch):
    import augur.data as data_module
    from augur import cron, earnings_calendar
    from augur import thesis as thesis_mod

    root = tmp_path / "augur_data"
    monkeypatch.setenv("AUGUR_DATA_DIR", str(root))
    monkeypatch.setattr(cron, "WATCHLIST_PATH", root / "watchlist.yaml")
    monkeypatch.setattr(thesis_mod, "THESIS_DIR", root / "thesis")
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    monkeypatch.delenv("AUGUR_LANG", raising=False)
    data_module.clear_cache()
    monkeypatch.setattr(data_module, "_get_providers", lambda: [_EdgarFixtureProvider()])
    monkeypatch.setattr(earnings_calendar, "fetch_submissions",
                        lambda ticker: _submissions(date.today()))
    yield root
    data_module.clear_cache()


def _cli(*args, code=0):
    from augur.cli import main

    result = CliRunner().invoke(main, list(args))
    assert result.exit_code == code, result.output + repr(result.exception)
    return result.output


def _latest_bundle(root):
    paths = sorted((root / "runs").glob("run_AAPL_*.json"))
    assert paths
    return json.loads(paths[-1].read_text(encoding="utf-8"))


def _claims(bundle):
    return [c for s in bundle["step_results"] if s["step_name"] == "claims"
            for c in s["result"]["claims"]]


def test_cli_only_loop_reaches_cycle_ready(empty_root):
    assert not (empty_root / "runs").exists()
    _cli("watchlist", "add", "AAPL")
    out = _cli("cycle")
    assert "ready 0/0" in out and "augur earnings --backfill" in out

    _cli("earnings", "--backfill")
    out = _cli("--lang", "en", "workflow", "AAPL")
    run_id = out.split("Run ID: ")[1].split()[0]

    out = _cli("--lang", "en", "records", "thesis", "add", "AAPL", "Services margin keeps expanding",
               "--catalyst", "services growth", "--risk", "regulation", "--falsify", "services decline")
    thesis_id = out.split("Created thesis ")[1].split()[0]
    out = _cli("--lang", "en", "records", "questions", "add", "AAPL", "Is services growth above 15%?")
    qid = out.split("Added research question ")[1].split()[0]
    out = _cli("--lang", "en", "records", "questions", "answer", qid, "Yes, 16% last quarter",
               "--confidence", "high")
    assert f"run {run_id}" in out
    out = _cli("--lang", "en", "records", "decisions", "record", "AAPL", "hold",
               "--reasoning", "wait for the call", "--thesis-id", thesis_id)
    assert run_id in out

    # Guidance is the last missing item.
    out = _cli("cycle")
    assert "ready 0/1" in out and "missing: prior_guidance" in out
    assert "augur records guidance add AAPL" in out
    _cli("records", "guidance", "add", "AAPL", "--metric", "revenue", "--period", "Q1 FY2027",
         "--low", "136e9", "--high", "140e9", "--source", "0000320193-26-000001")

    out = _cli("cycle")
    assert "ready 1/1" in out
    assert "Readiness: ready" in out
    assert "AAPL: ready" in out

    # The records are where the other commands read them.
    from augur.questions import QuestionQueue
    from augur.thesis import DecisionLog, ThesisJournal

    th = ThesisJournal().get(thesis_id)
    assert th.run_id == run_id and th.risks == ["regulation"]
    q = [x for x in QuestionQueue.persistent().list("AAPL", "answered") if x.question_id == qid][0]
    assert q.answered_by_run_id == run_id and q.answer_confidence == "high"
    d = DecisionLog().list_by_ticker("AAPL")[0]
    assert d.action == "hold" and d.evidence_run_ids == [run_id] and d.thesis_ids == [thesis_id]


def test_workflow_writes_claim_ids_and_records_check_them(empty_root):
    from augur.schemas.claim import Claim
    from augur.run_tracker import extract_persona_results
    from augur.export import ReportExporter, _load_run_bundle

    _cli("workflow", "AAPL")
    bundle = _latest_bundle(empty_root)
    claims = _claims(bundle)
    assert claims, "workflow should record one claim per persona key finding"
    for c in claims:
        Claim.model_validate(c)
        assert c["status"] == "unknown" and c["supports"] == []
    ids = [c["claim_id"] for c in claims]
    assert len(ids) == len(set(ids))
    # The analyze step is still keyed by persona id only.
    personas, _ = extract_persona_results(bundle)
    assert "claims" not in personas and personas
    persona_ids = {c["persona_id"] for c in claims}
    assert persona_ids <= set(personas)
    # Each claim is one of its persona's key findings.
    for c in claims:
        assert c["text"] in personas[c["persona_id"]]["key_findings"]

    known = ids[0]
    out = _cli("records", "citations", "report", "AAPL", "--claim-id", known,
               "--issue", "wrong_source")
    assert "Reported" in out
    out = _cli("records", "citations", "report", "AAPL", "--claim-id", "cl_000000000000",
               "--issue", "wrong_source", code=1)
    assert "no claim" in out
    _cli("records", "comments", "add", "claim", known, "check the source")
    out = _cli("records", "comments", "add", "claim", "cl_000000000000", "x", code=1)
    assert "no claim" in out

    # Export renders the claims.
    md = ReportExporter().to_markdown(_load_run_bundle(bundle["run_id"]))
    assert known in md


def test_old_bundle_without_claims_still_loads_and_is_not_checked(empty_root):
    from augur.run_tracker import RunTracker, StepStatus

    tr = RunTracker("OLDT")
    tr.start_run(input_snapshot_hash="old")
    sid = tr.start_step("analyze")
    tr.finish_step(sid, StepStatus.SUCCESS, result={"buffett": {"signal": "neutral", "score": 5.0}})
    tr.finish_run()
    from augur.cli import main
    r = CliRunner().invoke(main, ["records", "citations", "report", "OLDT", "--claim-id", "c_any",
                                  "--issue", "fabricated"])
    assert r.exit_code == 0 and "was not checked" in r.output


@pytest.mark.parametrize("args", [
    ["records", "thesis", "add", "AA;PL", "x"],
    ["records", "thesis", "add", "AAPL", "   "],
    ["records", "thesis", "add", "AAPL", "x" * 5001],
    ["records", "thesis", "status", "th_nope", "confirmed"],
    ["records", "thesis", "list", "--status", "closed"],
    ["records", "questions", "add", "AAPL", ""],
    ["records", "questions", "answer", "q_nope", "x"],
    ["records", "decisions", "record", "AAPL", "yolo"],
    ["records", "decisions", "record", "AAPL", "buy", "--run-id", "run_AAPL_nope"],
    ["records", "decisions", "record", "AAPL", "buy", "--thesis-id", "th_nope"],
    ["records", "guidance", "add", "AAPL", "--metric", "revenue", "--period", "Q1",
     "--low", "3", "--high", "2"],
    ["records", "guidance", "add", "AAPL", "--metric", "revenue", "--period", "Q1",
     "--low", "1", "--high", "2", "--date", "yesterday"],
])
def test_bad_input_and_unknown_targets_exit_1(empty_root, args):
    out = _cli(*args, code=1)
    assert "错误" in out


def test_thesis_status_and_lists_follow_lang(empty_root):
    out = _cli("records", "thesis", "add", "msft", "Azure keeps gaining share")
    assert "已创建论点" in out
    tid = out.split("已创建论点 ")[1].split("（")[0]
    out = _cli("--lang", "en", "records", "thesis", "status", tid, "Refuted", "--reason", "share fell")
    assert out.strip() == f"{tid} → refuted"
    out = _cli("--lang", "en", "records", "thesis", "list", "--status", "refuted")
    assert tid in out and "STATUS" in out
    out = _cli("--lang", "en", "records", "thesis", "list", "--status", "active")
    assert "No theses with status active" in out
    out = _cli("--lang", "en", "records", "questions", "list")
    assert "No research questions with status open" in out
    out = _cli("--lang", "en", "records", "guidance", "list", "MSFT")
    assert "No guidance recorded for MSFT" in out


def test_dashboard_and_cli_share_validation(empty_root):
    """One validator: the dashboard rejects what the CLI rejects, and both write the same stores."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    import dashboard.routes.thesis_api as api
    from augur import research_records as rr
    from dashboard.app import app

    for name in ("_thesis_journal", "_question_queue", "_decision_log"):
        setattr(api, name, None)
    client = TestClient(app)
    assert api.DECISION_ACTIONS == rr.DECISION_ACTIONS
    bad = client.post("/api/decisions/record", json={"ticker": "AAPL", "action": "yolo"})
    assert bad.status_code == 422
    bad = client.post("/api/thesis/create", json={"ticker": "AAPL", "statement": "   "})
    assert bad.status_code == 422
    ok = client.post("/api/thesis/create", json={"ticker": "aapl", "statement": "From the dashboard"})
    assert ok.status_code == 200
    tid = ok.json()["thesis_id"]
    out = _cli("--lang", "en", "records", "thesis", "list")
    assert tid in out
    _cli("records", "thesis", "add", "AAPL", "From the CLI")
    # v15.1 review: the dashboard reads the store per request, so a CLI write
    # shows at once and the next dashboard write does not save a stale copy
    # over it (it used to cache the journal for the life of the server).
    listed = client.get("/api/thesis/list").json()["theses"]
    assert {"From the dashboard", "From the CLI"} <= {t["statement"] for t in listed}
    assert client.post("/api/thesis/create",
                       json={"ticker": "MSFT", "statement": "Second dashboard"}).status_code == 200
    _cli("records", "questions", "add", "AAPL", "From the CLI?")
    assert client.post("/api/questions/add",
                       json={"ticker": "AAPL", "question": "From the dashboard?"}).status_code == 200
    _cli("records", "decisions", "record", "AAPL", "hold")
    assert client.post("/api/decisions/record",
                       json={"ticker": "AAPL", "action": "wait"}).status_code == 200
    out = _cli("--lang", "en", "records", "thesis", "list")
    assert "From the CLI" in out and "Second dashboard" in out and "From the dashboard" in out
    out = _cli("--lang", "en", "records", "questions", "list")
    assert "From the CLI?" in out and "From the dashboard?" in out
    from augur.thesis import DecisionLog
    assert {d.action for d in DecisionLog().list_all()} == {"hold", "wait"}


def test_persona_claims_skip_abstainers_and_dedupe():
    from augur.run_claims import claim_id_for, persona_claims

    claims = persona_claims({
        "buffett": {"signal": "bullish", "key_findings": ["Strong moat", "Strong moat", " "]},
        "munger": {"signal": "bullish", "key_findings": ["Strong moat"]},
        "graham": {"abstained": True, "key_findings": ["n/a"]},
        "broken": "not a dict",
    })
    assert [(c["persona_id"], c["text"]) for c in claims] == [("buffett", "Strong moat"),
                                                             ("munger", "Strong moat")]
    assert claims[0]["claim_id"] == claim_id_for("buffett", "Strong moat") != claims[1]["claim_id"]
    assert persona_claims({}) == []


def test_skill_personas_analyze_outputs_claims(empty_root):
    from augur.data import fetch_market_context
    from augur.skills.handlers import analyze_personas

    ctx = fetch_market_context("AAPL")
    out = analyze_personas({"ticker": "AAPL"}, {"collect": {"_ctx": ctx}})
    assert out["claims"]
    assert {c["persona_id"] for c in out["claims"]} <= set(out["personas"])
