# -*- coding: utf-8 -*-
"""CLI entry points for citation corrections, review comments, audit log and decision outcomes.

These modules (citation_queue, review_comment, team_audit, outcome_tracker)
had tests but no user entry point before 2026-09-17.
"""
from click.testing import CliRunner


def _run(*args):
    from augur.cli import main

    # Use the grouped names (`augur records ...`); the old flat names print a
    # deprecation note that older click mixes into stdout.
    return CliRunner().invoke(main, ["records", *args])


def _saved_run(ticker="AAPL", claims=()):
    """A saved run (v15: comments / citation reports need an existing target)."""
    from augur.run_tracker import RunTracker, StepStatus

    tr = RunTracker(ticker)
    tr.start_run(input_snapshot_hash="rec")
    sid = tr.start_step("analyze")
    tr.finish_step(sid, StepStatus.SUCCESS,
                   result={"claims": [{"claim_id": c} for c in claims]})
    tr.finish_run()
    return tr.run_id


def test_citation_report_list_accept_roundtrip():
    _saved_run("AAPL", claims=["claim_rec_cli_1"])
    r = _run("citations", "report", "AAPL", "--claim-id", "claim_rec_cli_1",
             "--issue", "wrong_source", "--wrong", "ev_bad", "--correct", "ev_good")
    assert r.exit_code == 0, r.output
    cid = r.output.split()[1]
    assert cid.startswith("cc_")
    assert cid in _run("citations", "list").output
    assert _run("citations", "accept", cid).exit_code == 0
    assert cid in _run("citations", "list", "--status", "accepted").output
    assert _run("citations", "accept", "cc_missing").exit_code == 1


def test_comments_persist_across_processes_and_resolve():
    run_id = _saved_run("RECC")
    r = _run("comments", "add", "run", run_id, "check the FCF source", "--author", "reviewer")
    assert r.exit_code == 0, r.output
    comment_id = r.output.split()[2]

    # A fresh ReviewSystem (new process equivalent) must still see it.
    listed = _run("comments", "list", "--target", f"run:{run_id}")
    assert "check the FCF source" in listed.output

    assert _run("comments", "resolve", comment_id[:10]).exit_code == 0
    assert "check the FCF source" not in _run("comments", "list", "--target", f"run:{run_id}").output
    assert "resolved" in _run("comments", "list", "--target", f"run:{run_id}", "--all").output


def test_records_reject_missing_targets():
    """v15: these used to be accepted with exit 0."""
    r = _run("comments", "add", "run", "run_DOESNOTEXIST", "x")
    assert r.exit_code == 1 and "no run" in r.output
    # No saved runs for the ticker at all.
    r = _run("citations", "report", "NORUNSQ", "--claim-id", "c1", "--issue", "fabricated")
    assert r.exit_code == 1 and "no saved runs" in r.output
    # Claim ids recorded for the ticker: an unknown one is rejected.
    _saved_run("RECV", claims=["claim_known"])
    r = _run("citations", "report", "RECV", "--claim-id", "nosuchclaim", "--issue", "fabricated")
    assert r.exit_code == 1 and "no claim" in r.output
    r = _run("comments", "add", "evidence", "ev_nosuch_000000000000", "x")
    assert r.exit_code == 1 and "no evidence" in r.output


def test_citation_report_unverifiable_claim_is_accepted_with_note(monkeypatch):
    """Run bundles from the current pipeline carry no claim ids; the report is
    accepted (the id cannot be checked) and says so."""
    import augur.cli_commands.records_cmd as rc
    _saved_run("RECN")
    monkeypatch.setattr(rc, "_ids_in_runs", lambda kind, ticker="": set())
    r = _run("citations", "report", "RECN", "--claim-id", "c_any", "--issue", "fabricated")
    assert r.exit_code == 0 and "was not checked" in r.output


def test_audit_log_records_cli_actions():
    from augur import thesis as thesis_mod

    th_id = thesis_mod.ThesisJournal().create(thesis_mod.Thesis(
        thesis_id="", ticker="RECA", statement="s", catalysts=[], risks=[],
        falsification_conditions=[], created_at=""))
    assert _run("comments", "add", "thesis", th_id, "audited comment").exit_code == 0
    out = _run("audit", "--action", "comment_add").output
    assert "comment_add" in out and f"thesis:{th_id}" in out


def test_decisions_resolve_and_report():
    from augur.thesis import Decision, DecisionLog

    log = DecisionLog()
    win = log.record(Decision(decision_id="", ticker="RECQ", action="buy", reasoning="r",
                              evidence_run_ids=[], thesis_ids=[], created_at=""))
    loss = log.record(Decision(decision_id="", ticker="RECQ", action="sell", reasoning="r",
                               evidence_run_ids=[], thesis_ids=[], created_at=""))
    assert win and loss and win != loss, "blank ids must be generated, not collide"

    assert _run("decisions", "resolve", win, "correct", "--pnl", "12.5").exit_code == 0
    assert _run("decisions", "resolve", loss, "incorrect", "--pnl", "-4").exit_code == 0

    report = _run("decisions", "report", "--ticker", "RECQ")
    assert report.exit_code == 0, report.output
    assert "Win rate: 50%" in report.output
    assert "+4.25%" in report.output
    assert "RECQ" in _run("decisions", "list", "--ticker", "RECQ").output


def test_dashboard_decision_api_no_longer_overwrites_previous_decision():
    from fastapi.testclient import TestClient

    from dashboard.app import app

    client = TestClient(app)
    ids = {
        client.post("/api/decisions/record", json={"ticker": "RECAPI", "action": a, "reasoning": "x"}).json()["decision_id"]
        for a in ("buy", "hold")
    }
    assert "" not in ids and len(ids) == 2


def test_dashboard_thesis_api_generates_ids_and_keeps_every_thesis():
    """POST /api/thesis/create passed a blank thesis_id, so every thesis was
    stored under "" and replaced the previous one (found while taking README
    screenshots: the Thesis Journal page stayed empty after creating one)."""
    from fastapi.testclient import TestClient

    from dashboard.app import app

    client = TestClient(app)
    body = {"ticker": "THAPI", "statement": "s", "catalysts": [], "risks": [], "falsification_conditions": []}
    first = client.post("/api/thesis/create", json={**body, "statement": "first"}).json()["thesis_id"]
    second = client.post("/api/thesis/create", json={**body, "statement": "second"}).json()["thesis_id"]
    assert first.startswith("th_THAPI_") and second.startswith("th_THAPI_") and first != second
    listed = {t["thesis_id"] for t in client.get("/api/thesis/list", params={"ticker": "THAPI"}).json()["theses"]}
    assert {first, second} <= listed
