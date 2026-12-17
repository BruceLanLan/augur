# -*- coding: utf-8 -*-
"""Research-record CLI (v15.1): theses, research questions, prior guidance.

    augur records thesis add|list|status
    augur records questions add|answer|list
    augur records guidance add|list
    augur records decisions record        (in records_cmd.py, next to list/resolve/report)

Storage and validation are shared with the dashboard through
``augur.research_records``. Bad input or an unknown id exits 1
(docs/NO_DATA.md); messages follow ``--lang`` via the ``records`` catalog.
"""
from __future__ import annotations

import click

from augur.i18n import t


def fail(exc: Exception) -> None:
    """Print a localized error for a validation / lookup failure and exit 1."""
    message = exc.args[0] if isinstance(exc, LookupError) and exc.args else str(exc)
    click.echo(t("records.error", None, message=message), err=True)
    raise SystemExit(1)


def _echo_table(rows, headers):
    from augur.cli_commands.records_cmd import _echo_table as echo

    echo(rows, headers)


def _short(text: str, n: int = 60) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


# ---------------------------------------------------------------------------
# augur records thesis
# ---------------------------------------------------------------------------

@click.group("thesis")
def thesis_group():
    """Investment theses: add, list, change status (read by `augur thesis-delta`)."""


@thesis_group.command("add")
@click.argument("ticker")
@click.argument("statement")
@click.option("--catalyst", "catalysts", multiple=True, help="Expected driver (repeatable).")
@click.option("--risk", "risks", multiple=True, help="What could undermine it (repeatable).")
@click.option("--falsify", "falsification", multiple=True,
              help="Observable condition that would refute it (repeatable).")
@click.option("--run-id", default="", help="Saved run the thesis is based on (default: latest analysis run).")
def thesis_add_cmd(ticker, statement, catalysts, risks, falsification, run_id):
    """Create a thesis, e.g. `augur records thesis add AAPL "Services margin keeps expanding" --risk regulation`."""
    from augur import research_records as rr
    from augur.run_tracker import latest_analysis_run_id

    try:
        t_upper = rr.validate_ticker(ticker)
        if run_id:
            _require_run(run_id)
        else:
            run_id = latest_analysis_run_id(t_upper) or ""
        tid = rr.create_thesis(t_upper, statement, catalysts, risks, falsification, run_id=run_id)
    except (ValueError, LookupError) as exc:
        fail(exc)
    click.echo(t("records.thesis_created", None, thesis_id=tid, ticker=t_upper))


@thesis_group.command("list")
@click.option("--ticker", default="")
@click.option("--status", default="all", help="active | weakened | refuted | confirmed | all")
def thesis_list_cmd(ticker, status):
    """List theses."""
    from augur import research_records as rr
    from augur.thesis import ThesisJournal

    try:
        status = "all" if status == "all" else rr.validate_choice(status, "status", rr.THESIS_STATUSES)
        ticker = rr.validate_ticker(ticker, required=False)
    except ValueError as exc:
        fail(exc)
    journal = ThesisJournal()
    items = journal.list_by_ticker(ticker) if ticker else journal.list_all()
    if status != "all":
        items = [th for th in items if th.status == status]
    if not items:
        click.echo(t("records.thesis_none") if status == "all"
                   else t("records.thesis_none_status", None, status=status))
        return
    _echo_table(
        [(th.thesis_id, th.ticker, th.status, th.created_at[:10], _short(th.statement)) for th in items],
        [t("records.col_id"), t("records.col_ticker"), t("records.col_status"),
         t("records.col_created"), t("records.col_statement")],
    )


@thesis_group.command("status")
@click.argument("thesis_id")
@click.argument("status")
@click.option("--reason", default="", help="Why the status changed.")
def thesis_status_cmd(thesis_id, status, reason):
    """Set a thesis to active | weakened | refuted | confirmed (refuted/confirmed close it)."""
    from augur import research_records as rr

    try:
        updated = rr.set_thesis_status(thesis_id, status, reason)
    except (ValueError, LookupError) as exc:
        fail(exc)
    click.echo(t("records.thesis_status_set", None, thesis_id=updated.thesis_id, status=updated.status))


# ---------------------------------------------------------------------------
# augur records questions
# ---------------------------------------------------------------------------

@click.group("questions")
def questions_group():
    """Research questions: add, answer, list (read by `augur scorecard`)."""


@questions_group.command("add")
@click.argument("ticker")
@click.argument("question")
@click.option("--context", default="", help="Why the question matters.")
def questions_add_cmd(ticker, question, context):
    """Add a question, e.g. `augur records questions add AAPL "Is services growth above 15%?"`."""
    from augur import research_records as rr

    try:
        qid = rr.add_question(ticker, question, context)
    except ValueError as exc:
        fail(exc)
    click.echo(t("records.question_added", None, question_id=qid))


@questions_group.command("answer")
@click.argument("question_id")
@click.argument("answer")
@click.option("--confidence", default="medium", show_default=True, help="high | medium | low")
@click.option("--run-id", default="", help="Run that answered it (default: latest analysis run of the ticker).")
def questions_answer_cmd(question_id, answer, confidence, run_id):
    """Answer an open question."""
    from augur import research_records as rr

    try:
        q = rr.answer_question(question_id, answer, confidence, run_id=run_id)
    except (ValueError, LookupError) as exc:
        fail(exc)
    click.echo(t("records.question_answered", None, question_id=q.question_id,
                 confidence=q.answer_confidence, run_id=q.answered_by_run_id or t("records.no_run")))


@questions_group.command("list")
@click.option("--ticker", default="")
@click.option("--status", default="open", show_default=True, help="open | answered | stale | all")
def questions_list_cmd(ticker, status):
    """List research questions."""
    from augur import research_records as rr
    from augur.questions import QuestionQueue

    try:
        status = "all" if status == "all" else rr.validate_choice(status, "status", ("open", "answered", "stale"))
        ticker = rr.validate_ticker(ticker, required=False)
    except ValueError as exc:
        fail(exc)
    queue = QuestionQueue.persistent()
    statuses = ("open", "answered", "stale") if status == "all" else (status,)
    items = [q for s in statuses for q in queue.list(ticker, s)]
    if not items:
        click.echo(t("records.question_none", None, status=status))
        return
    _echo_table(
        [(q.question_id, q.ticker or "-", q.status, q.created_at[:10], _short(q.question, 50),
          _short(q.answer, 40)) for q in items],
        [t("records.col_id"), t("records.col_ticker"), t("records.col_status"), t("records.col_created"),
         t("records.col_question"), t("records.col_answer")],
    )


# ---------------------------------------------------------------------------
# augur records guidance
# ---------------------------------------------------------------------------

@click.group("guidance")
def guidance_group():
    """Prior management guidance ranges (needed for `augur cycle` readiness)."""


@guidance_group.command("add")
@click.argument("ticker")
@click.option("--metric", required=True, help="e.g. revenue, eps, gross_margin")
@click.option("--period", "fiscal_period", required=True, help='Fiscal period, e.g. "Q1 FY2027"')
@click.option("--low", type=float, required=True)
@click.option("--high", type=float, required=True)
@click.option("--source", "source_filing", default="", help="Filing / call it came from (accession, URL).")
@click.option("--date", "published_date", default="", help="Date it was given, YYYY-MM-DD (default: today).")
def guidance_add_cmd(ticker, metric, fiscal_period, low, high, source_filing, published_date):
    """Record a guidance range, e.g. `augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9`."""
    from augur import research_records as rr

    try:
        rec = rr.add_guidance(ticker, metric, fiscal_period, low, high, source_filing, published_date)
    except ValueError as exc:
        fail(exc)
    click.echo(t("records.guidance_added", None, ticker=rec.ticker, metric=rec.metric,
                 fiscal_period=rec.fiscal_period, low=f"{rec.low:g}", high=f"{rec.high:g}"))


@guidance_group.command("list")
@click.argument("ticker")
def guidance_list_cmd(ticker):
    """List recorded guidance for a ticker."""
    from augur import research_records as rr
    from augur.guidance_tracker import GuidanceTracker

    try:
        ticker = rr.validate_ticker(ticker)
    except ValueError as exc:
        fail(exc)
    tracker = GuidanceTracker()
    rows = [tracker._dict_to_record(d) for d in tracker._load(ticker)]
    if not rows:
        click.echo(t("records.guidance_none", None, ticker=ticker))
        return
    _echo_table(
        [(r.metric, r.fiscal_period, f"{r.low:g} ~ {r.high:g}",
          "" if r.actual_result is None else f"{r.actual_result:g}", r.published_date, _short(r.source_filing, 30))
         for r in rows],
        [t("records.col_metric"), t("records.col_period"), t("records.col_range"),
         t("records.col_actual"), t("records.col_published"), t("records.col_source")],
    )


def _require_run(run_id: str) -> None:
    from augur.research_records import require_saved_run

    require_saved_run(run_id)
