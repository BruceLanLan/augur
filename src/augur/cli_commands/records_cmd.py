# -*- coding: utf-8 -*-
"""Research-record CLI: citation corrections, review comments, audit log, decision outcomes."""
from __future__ import annotations

import click


def _echo_table(rows, headers):
    if not rows:
        return
    widths = [max(len(str(h)), *(len(str(r[i])) for r in rows)) for i, h in enumerate(headers)]
    click.echo("  ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    click.echo("  ".join("-" * w for w in widths))
    for r in rows:
        click.echo("  ".join(str(c).ljust(w) for c, w in zip(r, widths)))


# ---------------------------------------------------------------------------
# augur citations
# ---------------------------------------------------------------------------

@click.group("citations")
def citations_cmd():
    """Report and triage wrong citations (accepted ones become regression cases)."""


@citations_cmd.command("report")
@click.argument("ticker")
@click.option("--claim-id", required=True, help="Claim whose citation is wrong.")
@click.option("--issue", "issue_type", required=True,
              type=click.Choice(["wrong_source", "fabricated", "misattributed", "outdated"]))
@click.option("--wrong", "incorrect_refs", multiple=True, help="Evidence id cited incorrectly (repeatable).")
@click.option("--correct", "correct_refs", multiple=True, help="Evidence id that should be cited (repeatable).")
@click.option("--note", default="", help="Free-text description.")
def citations_report_cmd(ticker, claim_id, issue_type, incorrect_refs, correct_refs, note):
    """Report a citation error on a claim."""
    from augur.citation_queue import CitationCorrectionQueue
    from augur.consensus_display import canonical_ticker
    from augur.team_audit import record_action

    from augur.run_tracker import list_run_ids

    ticker = canonical_ticker(ticker)
    if not list_run_ids(ticker):
        click.echo(f"Error: no saved runs for {ticker}; a citation report needs the run "
                   "that made the claim.", err=True)
        raise SystemExit(1)
    known = _ids_in_runs("claim", ticker)
    if known and claim_id not in known:
        click.echo(f"Error: no claim {claim_id!r} in the saved runs for {ticker}.", err=True)
        raise SystemExit(1)
    if not known:
        # Runs saved before v15.1 carry no claim ids (augur.run_claims), so
        # there is nothing to check the id against.
        click.echo(f"note: the saved runs for {ticker} carry no claim ids; "
                   f"{claim_id!r} was not checked.", err=True)
    cc = CitationCorrectionQueue().report(
        claim_id=claim_id, ticker=ticker, issue_type=issue_type,
        incorrect_refs=list(incorrect_refs), correct_refs=list(correct_refs), description=note,
    )
    record_action("citation_report", {"correction_id": cc.correction_id, "ticker": cc.ticker})
    click.echo(f"Reported {cc.correction_id} ({cc.issue_type}) on {cc.claim_id} — status: {cc.status}")


@citations_cmd.command("list")
@click.option("--status", type=click.Choice(["open", "accepted", "rejected", "fixed", "all"]), default="open")
def citations_list_cmd(status):
    """List citation corrections."""
    from augur.citation_queue import CitationCorrectionQueue

    queue = CitationCorrectionQueue()
    items = queue.get_corpus().corrections
    if status != "all":
        items = [c for c in items if c.status == status]
    if not items:
        click.echo(f"No {status if status != 'all' else ''} citation corrections.".replace("  ", " "))
        return
    _echo_table(
        [(c.correction_id, c.ticker, c.claim_id, c.issue_type, c.status, c.created_at[:10]) for c in items],
        ["ID", "TICKER", "CLAIM", "ISSUE", "STATUS", "REPORTED"],
    )


def _transition(action: str, correction_id: str, reason: str = ""):
    from augur.citation_queue import CitationCorrectionQueue
    from augur.team_audit import record_action

    queue = CitationCorrectionQueue()
    if action == "accept":
        cc = queue.accept(correction_id)
    elif action == "reject":
        cc = queue.reject(correction_id, reason)
    else:
        cc = queue.mark_fixed(correction_id)
    if cc is None:
        click.echo(f"Error: no citation correction {correction_id}", err=True)
        raise SystemExit(1)
    record_action(f"citation_{action}", {"correction_id": correction_id})
    click.echo(f"{correction_id} → {cc.status}")


@citations_cmd.command("accept")
@click.argument("correction_id")
def citations_accept_cmd(correction_id):
    """Accept a reported correction (adds it to the regression corpus)."""
    _transition("accept", correction_id)


@citations_cmd.command("reject")
@click.argument("correction_id")
@click.option("--reason", default="")
def citations_reject_cmd(correction_id, reason):
    """Reject a reported correction."""
    _transition("reject", correction_id, reason)


@citations_cmd.command("fixed")
@click.argument("correction_id")
def citations_fixed_cmd(correction_id):
    """Mark an accepted correction as fixed."""
    _transition("fixed", correction_id)


# ---------------------------------------------------------------------------
# Target validation (v15: comments / citation reports on ids that do not
# exist were accepted with exit 0)
# ---------------------------------------------------------------------------

_CLAIM_KEYS = ("claims", "all_claims")
_EVIDENCE_KEYS = ("evidence", "all_evidence", "evidence_items")


def _ids_in_runs(kind: str, ticker: str = "") -> set:
    """Claim or evidence ids recorded in saved run bundles (of ``ticker``)."""
    import json

    from augur.data_dir import get_data_dir
    from augur.run_tracker import list_run_ids

    runs_dir = get_data_dir() / "runs"
    if ticker:
        paths = [runs_dir / f"{rid}.json" for rid in list_run_ids(ticker)]
    else:
        paths = sorted(runs_dir.glob("*.json")) if runs_dir.is_dir() else []
    keys, field = (_CLAIM_KEYS, "claim_id") if kind == "claim" else (_EVIDENCE_KEYS, "evidence_id")
    found: set = set()
    for path in paths:
        try:
            bundle = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for step in bundle.get("step_results", []) if isinstance(bundle, dict) else []:
            result = step.get("result") if isinstance(step, dict) else None
            if not isinstance(result, dict):
                continue
            for key in keys:
                for item in result.get(key) or []:
                    if isinstance(item, dict) and item.get(field):
                        found.add(str(item[field]))
    return found


def _target_exists(target_type: str, target_id: str) -> bool:
    from augur.data_dir import get_data_dir

    if not target_id or "/" in target_id or "\\" in target_id or target_id.startswith("."):
        return False
    if target_type == "run":
        return (get_data_dir() / "runs" / f"{target_id}.json").is_file()
    if target_type == "thesis":
        from augur.thesis import ThesisJournal
        return ThesisJournal().get(target_id) is not None
    if target_type == "decision":
        from augur.thesis import DecisionLog
        return DecisionLog().get(target_id) is not None
    known = _ids_in_runs(target_type)
    # Runs saved before v15.1 carry no claim ids: when none exist at all
    # there is nothing to check against, so accept (the caller warns).
    return target_id in known or (target_type == "claim" and not known)


# ---------------------------------------------------------------------------
# augur comments
# ---------------------------------------------------------------------------

@click.group("comments")
def comments_cmd():
    """Review comments on runs, theses, decisions, claims and evidence."""


@comments_cmd.command("add")
@click.argument("target_type", type=click.Choice(["run", "thesis", "decision", "claim", "evidence"]))
@click.argument("target_id")
@click.argument("text")
@click.option("--author", default="local")
def comments_add_cmd(target_type, target_id, text, author):
    """Add a comment, e.g. `augur records comments add run run_AAPL_... "check FCF source"`."""
    from augur.review_comment import ReviewSystem
    from augur.team_audit import record_action

    if not _target_exists(target_type, target_id):
        click.echo(f"Error: no {target_type} {target_id!r} to comment on.", err=True)
        raise SystemExit(1)
    comment = ReviewSystem.persistent().add_comment(target_type, target_id, author, text)
    record_action("comment_add", {"comment_id": comment.comment_id, "target": f"{target_type}:{target_id}"})
    click.echo(f"Added comment {comment.comment_id} on {target_type} {target_id}")


@comments_cmd.command("list")
@click.option("--target", default="", help="Filter as TYPE:ID, e.g. run:run_AAPL_...")
@click.option("--all", "show_all", is_flag=True, help="Include resolved comments.")
def comments_list_cmd(target, show_all):
    """List comments (unresolved by default)."""
    from augur.review_comment import ReviewSystem

    rs = ReviewSystem.persistent()
    resolved = None if show_all else False
    if target:
        if ":" not in target:
            click.echo("Error: --target must look like TYPE:ID", err=True)
            raise SystemExit(1)
        ttype, tid = target.split(":", 1)
        items = rs.list_by_target(ttype, tid, resolved=resolved)
    else:
        items = rs.list_all(resolved=resolved)
    if not items:
        click.echo("No comments.")
        return
    for c in items:
        state = "resolved" if c.resolved else "open"
        click.echo(f"[{c.comment_id[:8]}] {c.target_type}:{c.target_id} ({state}, {c.author}, {c.created_at[:10]})")
        click.echo(f"    {c.text}")


@comments_cmd.command("resolve")
@click.argument("comment_id")
def comments_resolve_cmd(comment_id):
    """Resolve a comment (full id or unique prefix)."""
    from augur.review_comment import ReviewSystem
    from augur.team_audit import record_action

    rs = ReviewSystem.persistent()
    matches = [c.comment_id for c in rs.list_all() if c.comment_id.startswith(comment_id)]
    if len(matches) != 1:
        click.echo(f"Error: {'no' if not matches else 'ambiguous'} comment id {comment_id}", err=True)
        raise SystemExit(1)
    if not rs.resolve(matches[0]):
        click.echo(f"{matches[0]} is already resolved.")
        return
    record_action("comment_resolve", {"comment_id": matches[0]})
    click.echo(f"Resolved {matches[0]}")


# ---------------------------------------------------------------------------
# augur audit
# ---------------------------------------------------------------------------

@click.command("audit")
@click.option("--limit", default=20, show_default=True)
@click.option("--action", default="", help="Only this action, e.g. decision_record.")
@click.option("--user", default="", help="Only this user.")
def audit_cmd(limit, action, user):
    """Show the audit log of research-record changes."""
    from augur.team_audit import AuditLog

    log = AuditLog()
    if action:
        entries = list(reversed(log.list_by_action(action)))[:limit]
    elif user:
        entries = list(reversed(log.list_by_user(user)))[:limit]
    else:
        entries = log.recent(limit)
    if user and action:
        entries = [e for e in entries if e.user == user]
    if not entries:
        click.echo("Audit log is empty.")
        return
    for e in entries:
        details = ", ".join(f"{k}={v}" for k, v in (e.details or {}).items())
        click.echo(f"{e.timestamp[:19]}  {e.user:<10} {e.action:<18} {details}")


# ---------------------------------------------------------------------------
# augur decisions
# ---------------------------------------------------------------------------

@click.group("decisions")
def decisions_cmd():
    """Record decision outcomes and score decision quality over time."""


@decisions_cmd.command("list")
@click.option("--ticker", default="")
def decisions_list_cmd(ticker):
    """List recorded decisions and their outcomes."""
    from augur.thesis import DecisionLog

    log = DecisionLog()
    items = log.list_by_ticker(ticker) if ticker else log.list_all()
    if not items:
        click.echo("No decisions recorded yet (record one with `augur records decisions record TICKER ACTION`).")
        return
    _echo_table(
        [(d.decision_id, d.ticker, d.action, d.outcome or "pending",
          "" if d.pnl_pct is None else f"{d.pnl_pct:+.1f}%", d.created_at[:10]) for d in items],
        ["ID", "TICKER", "ACTION", "OUTCOME", "PNL", "CREATED"],
    )


@decisions_cmd.command("record")
@click.argument("ticker")
@click.argument("action")
@click.option("--reasoning", default="", help="Why.")
@click.option("--run-id", "run_ids", multiple=True,
              help="Saved run the decision rests on (repeatable; default: latest analysis run).")
@click.option("--thesis-id", "thesis_ids", multiple=True, help="Thesis it follows from (repeatable).")
def decisions_record_cmd(ticker, action, reasoning, run_ids, thesis_ids):
    """Record a decision: ACTION is buy | sell | hold | wait."""
    from augur import research_records as rr
    from augur.cli_commands.research_cmd import _require_run, fail
    from augur.i18n import t
    from augur.run_tracker import latest_analysis_run_id
    from augur.thesis import ThesisJournal

    try:
        t_upper = rr.validate_ticker(ticker)
        rr.validate_action(action)
        for rid in run_ids:
            _require_run(rid)
        journal = ThesisJournal()
        for tid in thesis_ids:
            if journal.get(tid) is None:
                raise LookupError(f"no thesis {tid!r}")
        runs = list(run_ids) or [r for r in [latest_analysis_run_id(t_upper)] if r]
        did = rr.record_decision(t_upper, action, reasoning, evidence_run_ids=runs, thesis_ids=thesis_ids)
    except (ValueError, LookupError) as exc:
        fail(exc)
    click.echo(t("records.decision_recorded", None, decision_id=did, ticker=t_upper, action=action.strip().lower()))
    click.echo(t("records.decision_evidence", None, run_ids=", ".join(runs) or t("records.no_run")))


@decisions_cmd.command("resolve")
@click.argument("decision_id")
@click.argument("outcome", type=click.Choice(["correct", "incorrect", "neutral"]))
@click.option("--pnl", "pnl_pct", type=float, default=None, help="Realised return in percent, e.g. 12.5")
def decisions_resolve_cmd(decision_id, outcome, pnl_pct):
    """Record how a decision turned out."""
    from augur.team_audit import record_action
    from augur.thesis import DecisionLog

    decision = DecisionLog().resolve(decision_id, outcome, pnl_pct)
    if decision is None:
        click.echo(f"Error: no decision {decision_id}", err=True)
        raise SystemExit(1)
    record_action("decision_resolve", {"decision_id": decision_id, "outcome": outcome, "pnl_pct": pnl_pct})
    click.echo(f"{decision_id} → {outcome}" + ("" if pnl_pct is None else f" ({pnl_pct:+.1f}%)"))


@decisions_cmd.command("report")
@click.option("--ticker", default="")
def decisions_report_cmd(ticker):
    """Win rate and average return of resolved decisions."""
    from augur.outcome_tracker import DecisionScore, OutcomeTracker
    from augur.thesis import DecisionLog

    log = DecisionLog()
    items = log.list_by_ticker(ticker) if ticker else log.list_all()
    tracker = OutcomeTracker()
    for d in items:
        tracker.record(DecisionScore(
            decision_id=d.decision_id, action=d.action,
            outcome=d.outcome or "pending", pnl_pct=d.pnl_pct or 0.0,
        ))
    report = tracker.report()
    click.echo(f"Decisions: {report.total_decisions}  resolved: {report.resolved}  pending: {report.pending}")
    if report.resolved == 0:
        click.echo("No resolved decisions yet — use `augur records decisions resolve ID correct|incorrect|neutral`.")
        return
    click.echo(f"Win rate: {report.win_rate:.0%}   average PnL: {report.avg_pnl_pct:+.2f}%")
    for action, counts in sorted(report.by_action.items()):
        click.echo(f"  {action:<5} correct {counts['correct']}  incorrect {counts['incorrect']}  neutral {counts['neutral']}")


# ---------------------------------------------------------------------------
# augur records prune-funds
# ---------------------------------------------------------------------------

def _quote_type_lookup(ticker: str):
    """yfinance quoteType for ``ticker`` ("" when it cannot be fetched)."""
    from augur.data import _get_yfinance

    info = _get_yfinance().Ticker(ticker).info or {}
    return str(info.get("quoteType") or "")


def classify_fund_tickers(tickers, lookup=None):
    """Split ``tickers`` into (funds, non_funds, unknown).

    A-share ETF codes are recognised offline; everything else needs the
    quoteType from yfinance (``lookup``). A failed or empty lookup is
    "unknown", never "not a fund", so the caller can keep those records.
    """
    from augur.datasources.fund_profile import FUND_QUOTE_TYPES, cn_etf_code

    lookup = lookup or _quote_type_lookup
    funds, others, unknown = [], [], []
    for t in sorted({str(t).upper() for t in tickers if t}):
        if cn_etf_code(t):
            funds.append(t)
            continue
        try:
            qt = str(lookup(t) or "").upper()
        except Exception:
            qt = ""
        if not qt:
            unknown.append(t)
        elif qt in FUND_QUOTE_TYPES:
            funds.append(t)
        else:
            others.append(t)
    return funds, others, unknown


@click.command("prune-funds")
@click.option("--tickers", "ticker_list", default="",
              help="Comma-separated fund tickers to prune (skips detection for these).")
@click.option("--detect/--no-detect", default=True, show_default=True,
              help="Detect funds among the recorded tickers (needs network for non A-share codes).")
@click.option("--dry-run/--apply", "dry_run", default=True, show_default=True,
              help="Only show what would be removed (default), or back up and remove it.")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable report on stdout.")
def prune_funds_cmd(ticker_list, detect, dry_run, as_json):
    """Remove pre-v14 fund (ETF) predictions from the learning records.

    Before v14 funds were scored with company rules and their outcomes went
    into persona accuracy. v14+ never records fund predictions, so every fund
    ticker in the learning file is a pre-v14 record. This removes them from
    learned_weights.json and prediction_outcomes.jsonl and takes their
    resolved outcomes back out of the accuracy counters and weights.

    Dry run by default; --apply first copies both files to *.bak-<timestamp>.
    Stop the dashboard / cron first: a running process writes its in-memory
    copy back on its next save.

    \b
    Examples:
      augur records prune-funds                   # detect funds, show what would go
      augur records prune-funds --tickers SPY,QQQ --no-detect
      augur records prune-funds --apply
    """
    import json as _json
    from augur.learning import _get_weights_path, prune_tickers

    path = _get_weights_path()
    recorded = set()
    if path.exists():
        try:
            data = _json.loads(path.read_text(encoding="utf-8"))
            recorded |= {str(p.get("ticker") or "").upper()
                         for p in data.get("predictions", []) if isinstance(p, dict)}
        except (ValueError, OSError):
            pass
    log_path = path.with_name("prediction_outcomes.jsonl")
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            try:
                rec = _json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict):
                recorded.add(str(rec.get("ticker") or "").upper())
    recorded.discard("")

    explicit = {t.strip().upper() for t in ticker_list.split(",") if t.strip()}
    funds, unknown = set(), set()
    if detect:
        f, _others, u = classify_fund_tickers(recorded - explicit)
        funds, unknown = set(f), set(u)
    targets = sorted(funds | (explicit & recorded))
    report = prune_tickers(targets, apply=not dry_run)
    report.update({
        "dry_run": dry_run,
        "recorded_tickers": sorted(recorded),
        "detected_funds": sorted(funds),
        "explicit_not_recorded": sorted(explicit - recorded),
        "unknown_kept": sorted(unknown),
    })

    if as_json:
        click.echo(_json.dumps(report, ensure_ascii=False, indent=2))
        return

    click.echo(f"Learning file: {report['weights_path']}")
    click.echo(f"Recorded tickers: {len(recorded)}; funds to prune: "
               f"{', '.join(targets) if targets else 'none'}")
    if unknown:
        click.echo(f"Could not classify (kept): {', '.join(sorted(unknown))}  "
                   f"-- pass them with --tickers if they are funds")
    if report["explicit_not_recorded"]:
        click.echo(f"Not in the learning records: {', '.join(report['explicit_not_recorded'])}")
    if not targets:
        return
    rows = [(t, n) for t, n in sorted(report["by_ticker"].items())]
    _echo_table(rows, ["ticker", "predictions"])
    click.echo(f"Predictions: {report['predictions_removed']} "
               f"({report['pending_removed']} pending); outcome log lines: "
               f"{report['log_lines_removed']}; outcomes taken out of accuracy: "
               f"{report['outcomes_subtracted']}")
    if report["accuracy_changes"]:
        acc_rows = [(aid, c["before"], c["after"]) for aid, c in report["accuracy_changes"].items()]
        _echo_table(acc_rows, ["persona", "correct/total before", "after"])
    if not report["reconciled"]:
        more = sorted(a for a, d in report["mismatched_counters"].items() if d == "more")
        fewer = sorted(a for a, d in report["mismatched_counters"].items() if d == "fewer")
        if more:
            click.echo("Note: accuracy counts of " + ", ".join(more) + " include outcomes "
                       "no longer on file; fund outcomes among those cannot be removed.")
        if fewer:
            click.echo("Note: accuracy counts of " + ", ".join(fewer) + " miss outcomes that "
                       "are on file (counted by another process); affected counters are "
                       "rebuilt from the file.")
    if dry_run:
        click.echo("Dry run: nothing changed. Re-run with --apply to remove them.")
    elif report["applied"]:
        click.echo("Removed. Backups: " + ", ".join(report["backups"]))
        click.echo("Restart a running dashboard / cron so it does not write the old records back.")
