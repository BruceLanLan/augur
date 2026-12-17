# -*- coding: utf-8 -*-
"""Create research records (theses, questions, decisions, guidance) — one code path.

The dashboard (``dashboard/routes/thesis_api.py``) and the CLI
(``augur records thesis|questions|decisions|guidance``) both write through
these functions, so the ticker rule, the action whitelist, the length limits
and the audit-log entry are the same everywhere (v15.1, ROADMAP 56: before
this the records could only be created from the dashboard, so the research
loop could not be finished from the command line).

Every validator raises :class:`ValueError` with an English message; callers
map it to HTTP 422 (pydantic) or exit code 1 (CLI, docs/NO_DATA.md).
Unknown ids raise :class:`LookupError`.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Iterable, List, Optional, Sequence

#: Same rule as ``/api/watchlist/add``. Stored values are rendered by the
#: journal page, so they are validated on input as well as escaped on output.
TICKER_RE = re.compile(r"^\^?[A-Za-z0-9.\-]{1,15}$")
DECISION_ACTIONS = ("buy", "sell", "hold", "wait")
THESIS_STATUSES = ("active", "weakened", "refuted", "confirmed")
ANSWER_CONFIDENCE = ("high", "medium", "low")
TEXT_MAX = 5000
ITEM_MAX = 500
ITEMS_MAX = 50
SHORT_MAX = 100


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------

def validate_ticker(value: Any, required: bool = True) -> str:
    """Upper-cased ticker, or "" when optional and blank."""
    value = str(value or "").strip()
    if not value and not required:
        return ""
    if not TICKER_RE.match(value):
        raise ValueError("Invalid ticker format")
    return value.upper()


def validate_text(value: Any, field: str, required: bool = True, max_len: int = TEXT_MAX) -> str:
    value = str(value or "").strip()
    if required and not value:
        raise ValueError(f"{field} must not be empty")
    if len(value) > max_len:
        raise ValueError(f"{field} must be at most {max_len} characters")
    return value


def validate_items(values: Optional[Iterable[Any]]) -> List[str]:
    items = [str(v) for v in (values or [])]
    if len(items) > ITEMS_MAX or any(len(v) > ITEM_MAX for v in items):
        raise ValueError(f"At most {ITEMS_MAX} items of {ITEM_MAX} characters")
    return items


def validate_action(value: Any) -> str:
    value = str(value or "").strip().lower()
    if value not in DECISION_ACTIONS:
        raise ValueError("action must be one of: " + ", ".join(DECISION_ACTIONS))
    return value


def validate_choice(value: Any, field: str, choices: Sequence[str]) -> str:
    value = str(value or "").strip().lower()
    if value not in choices:
        raise ValueError(f"{field} must be one of: " + ", ".join(choices))
    return value


def validate_date(value: Any, field: str) -> str:
    value = str(value or "").strip()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError(f"{field} must be a date YYYY-MM-DD") from None


def require_saved_run(run_id: str) -> None:
    """``LookupError`` unless ``run_id`` names a saved run (one rule for
    every entry point: a plain file name inside ``<data dir>/runs``)."""
    from augur.data_dir import get_data_dir

    run_id = str(run_id or "")
    if (not run_id or "/" in run_id or "\\" in run_id or run_id.startswith(".")
            or not (get_data_dir() / "runs" / f"{run_id}.json").is_file()):
        raise LookupError(f"no saved run {run_id!r}")


# ---------------------------------------------------------------------------
# Theses
# ---------------------------------------------------------------------------

def create_thesis(
    ticker: Any,
    statement: Any,
    catalysts: Optional[Iterable[Any]] = None,
    risks: Optional[Iterable[Any]] = None,
    falsification_conditions: Optional[Iterable[Any]] = None,
    run_id: str = "",
    journal: Any = None,
) -> str:
    """Validate and persist a thesis; returns its id.

    ``journal`` lets a long-lived process (the dashboard) pass its shared
    ``ThesisJournal`` so its list view sees the new thesis.
    """
    from augur.team_audit import record_action
    from augur.thesis import Thesis, ThesisJournal

    from augur.thesis import validate_thesis_statement

    t = validate_ticker(ticker, required=True)
    thesis = Thesis(
        thesis_id="", ticker=t,
        # The journal's own rule (blank -> ValueError), then the length cap.
        statement=validate_text(validate_thesis_statement(statement), "statement"),
        catalysts=validate_items(catalysts), risks=validate_items(risks),
        falsification_conditions=validate_items(falsification_conditions),
        created_at="", status="active", run_id=str(run_id or ""),
    )
    tid = (journal or ThesisJournal()).create(thesis)
    record_action("thesis_create", {"thesis_id": tid, "ticker": t})
    return tid


def set_thesis_status(thesis_id: str, status: Any, reason: Any = "", journal: Any = None):
    """Move a thesis to ``weakened`` / ``refuted`` / ``confirmed`` (or back to ``active``)."""
    from augur.team_audit import record_action
    from augur.thesis import ThesisJournal

    status = validate_choice(status, "status", THESIS_STATUSES)
    reason = validate_text(reason, "reason", required=False)
    journal = journal or ThesisJournal()
    if journal.get(thesis_id) is None:
        raise LookupError(f"no thesis {thesis_id!r}")
    updated = journal.update_status(thesis_id, status, reason)
    record_action("thesis_status", {"thesis_id": thesis_id, "status": status})
    return updated


# ---------------------------------------------------------------------------
# Research questions
# ---------------------------------------------------------------------------

def add_question(ticker: Any, question: Any, context: Any = "", queue: Any = None) -> str:
    """Validate and persist a research question; returns its id."""
    from augur.questions import QuestionQueue, ResearchQuestion
    from augur.team_audit import record_action

    rq = ResearchQuestion(
        question_id="", ticker=validate_ticker(ticker, required=False),
        question=validate_text(question, "question"),
        context=validate_text(context, "context", required=False),
        created_at="", status="open",
    )
    qid = (queue or QuestionQueue.persistent()).add(rq)
    record_action("question_add", {"question_id": qid})
    return qid


def answer_question(
    question_id: str,
    answer: Any,
    confidence: Any = "medium",
    run_id: str = "",
    queue: Any = None,
):
    """Record an answer; ``run_id`` defaults to the latest analysis run of the question's ticker."""
    from augur.questions import QuestionQueue
    from augur.team_audit import record_action

    answer = validate_text(answer, "answer")
    confidence = validate_choice(confidence, "confidence", ANSWER_CONFIDENCE)
    queue = queue or QuestionQueue.persistent()
    match = next((q for q in queue._questions if q.question_id == question_id), None)
    if match is None:
        raise LookupError(f"no question {question_id!r}")
    if run_id:
        require_saved_run(run_id)
    elif match.ticker:
        from augur.run_tracker import latest_analysis_run_id
        run_id = latest_analysis_run_id(match.ticker) or ""
    queue.answer(question_id, run_id, answer, confidence)
    record_action("question_answer", {"question_id": question_id, "run_id": run_id})
    return match


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------

def record_decision(
    ticker: Any,
    action: Any,
    reasoning: Any = "",
    evidence_run_ids: Optional[Iterable[str]] = None,
    thesis_ids: Optional[Iterable[str]] = None,
    log: Any = None,
) -> str:
    """Validate and persist a decision; returns its id."""
    from augur.team_audit import record_action
    from augur.thesis import Decision, DecisionLog

    t = validate_ticker(ticker, required=False)
    action = validate_action(action)
    decision = Decision(
        decision_id="", ticker=t, action=action,
        reasoning=validate_text(reasoning, "reasoning", required=False),
        evidence_run_ids=list(evidence_run_ids or []), thesis_ids=list(thesis_ids or []),
        created_at="", outcome=None,
    )
    did = (log or DecisionLog()).record(decision)
    record_action("decision_record", {"decision_id": did, "ticker": t, "action": action})
    return did


# ---------------------------------------------------------------------------
# Prior guidance (read by `augur cycle` / dossier readiness)
# ---------------------------------------------------------------------------

def add_guidance(
    ticker: Any,
    metric: Any,
    fiscal_period: Any,
    low: float,
    high: float,
    source_filing: Any = "",
    published_date: Any = "",
):
    """Validate and persist one management guidance range (``GuidanceTracker``)."""
    import math

    from augur.guidance_tracker import GuidanceRecord, GuidanceTracker
    from augur.team_audit import record_action

    t = validate_ticker(ticker, required=True)
    low, high = float(low), float(high)
    if not (math.isfinite(low) and math.isfinite(high)):
        raise ValueError("low and high must be finite numbers")
    if low > high:
        raise ValueError("low must not be greater than high")
    published = (validate_date(published_date, "published date") if str(published_date or "").strip()
                 else date.today().isoformat())
    record = GuidanceRecord(
        ticker=t,
        metric=validate_text(metric, "metric", max_len=SHORT_MAX),
        fiscal_period=validate_text(fiscal_period, "fiscal period", max_len=SHORT_MAX),
        low=low, high=high,
        source_filing=validate_text(source_filing, "source", required=False, max_len=ITEM_MAX),
        published_date=published,
    )
    GuidanceTracker().add(record)
    record_action("guidance_add", {"ticker": t, "metric": record.metric, "fiscal_period": record.fiscal_period})
    return record
