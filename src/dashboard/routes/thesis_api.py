"""Thesis Journal + Questions + Decisions REST API (E01/E03/E04 UI wiring)."""
from __future__ import annotations
from typing import Any, Dict, List

import re

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

router = APIRouter()

# Module-level singletons so POST/GET share state (in-memory stores)
_thesis_journal = None
_question_queue = None
_decision_log = None


def _journal():
    global _thesis_journal
    if _thesis_journal is None:
        from augur.thesis import ThesisJournal
        _thesis_journal = ThesisJournal()
    return _thesis_journal


def _questions():
    global _question_queue
    if _question_queue is None:
        from augur.questions import QuestionQueue
        _question_queue = QuestionQueue.persistent()
    return _question_queue


def _decisions():
    global _decision_log
    if _decision_log is None:
        from augur.thesis import DecisionLog
        _decision_log = DecisionLog()
    return _decision_log


# Same ticker rule as /api/watchlist/add. Stored values are rendered by the
# journal page, so they are validated here as well as escaped there (v15.0.1).
_TICKER_RE = re.compile(r"^\^?[A-Za-z0-9.\-]{1,15}$")
DECISION_ACTIONS = ("buy", "sell", "hold", "wait")
_TEXT_MAX = 5000
_ITEM_MAX = 500


def _ticker(value: str, required: bool) -> str:
    value = (value or "").strip()
    if not value and not required:
        return ""
    if not _TICKER_RE.match(value):
        raise ValueError("Invalid ticker format")
    return value.upper()


def _items(values: List[str]) -> List[str]:
    if len(values) > 50 or any(len(v) > _ITEM_MAX for v in values):
        raise ValueError(f"At most 50 items of {_ITEM_MAX} characters")
    return values


class ThesisCreate(BaseModel):
    ticker: str
    statement: str = Field(min_length=1, max_length=_TEXT_MAX)
    catalysts: List[str] = []
    risks: List[str] = []
    falsification_conditions: List[str] = []

    @field_validator("ticker")
    @classmethod
    def _v_ticker(cls, v: str) -> str:
        return _ticker(v, required=True)

    @field_validator("catalysts", "risks", "falsification_conditions")
    @classmethod
    def _v_items(cls, v: List[str]) -> List[str]:
        return _items(v)


class QuestionAdd(BaseModel):
    ticker: str = ""
    question: str = Field(min_length=1, max_length=_TEXT_MAX)
    context: str = Field("", max_length=_TEXT_MAX)

    @field_validator("ticker")
    @classmethod
    def _v_ticker(cls, v: str) -> str:
        return _ticker(v, required=False)


class DecisionRecord(BaseModel):
    ticker: str = ""
    action: str
    reasoning: str = Field("", max_length=_TEXT_MAX)

    @field_validator("ticker")
    @classmethod
    def _v_ticker(cls, v: str) -> str:
        return _ticker(v, required=False)

    @field_validator("action")
    @classmethod
    def _v_action(cls, v: str) -> str:
        v = (v or "").strip().lower()
        if v not in DECISION_ACTIONS:
            raise ValueError("action must be one of: " + ", ".join(DECISION_ACTIONS))
        return v


@router.get("/api/thesis/list")
async def thesis_list(ticker: str = "") -> Dict[str, Any]:
    """List theses, optionally filtered by ticker."""
    journal = _journal()
    theses = journal.list_by_ticker(ticker) if ticker else journal.list_all()
    items = []
    for t in theses:
        items.append({
            "thesis_id": t.thesis_id, "ticker": t.ticker, "statement": t.statement,
            "catalysts": t.catalysts, "risks": t.risks,
            "falsification_conditions": t.falsification_conditions,
            "created_at": t.created_at, "status": t.status, "run_id": t.run_id,
        })
    return {"theses": items}


@router.post("/api/thesis/create")
async def thesis_create(body: ThesisCreate) -> Dict[str, Any]:
    """Create a new thesis."""
    from augur.thesis import Thesis
    journal = _journal()
    thesis = Thesis(
        thesis_id="", ticker=body.ticker.upper(), statement=body.statement,
        catalysts=body.catalysts, risks=body.risks,
        falsification_conditions=body.falsification_conditions,
        created_at="", status="active", run_id="",
    )
    tid = journal.create(thesis)
    from augur.team_audit import record_action
    record_action("thesis_create", {"thesis_id": tid, "ticker": body.ticker.upper()})
    return {"thesis_id": tid, "status": "created"}


@router.get("/api/questions/list")
async def questions_list(ticker: str = "", status: str = "open") -> Dict[str, Any]:
    """List research questions."""
    q = _questions()
    questions = q.list(ticker, status)
    return {"questions": [
        {"question_id": x.question_id, "ticker": x.ticker, "question": x.question,
         "context": x.context, "created_at": x.created_at, "status": x.status,
         "answer": x.answer, "answer_confidence": x.answer_confidence}
        for x in questions
    ]}


@router.post("/api/questions/add")
async def questions_add(body: QuestionAdd) -> Dict[str, Any]:
    """Add a research question."""
    from augur.questions import ResearchQuestion
    q = _questions()
    rq = ResearchQuestion(
        question_id="", ticker=body.ticker.upper(), question=body.question,
        context=body.context, created_at="", status="open",
    )
    qid = q.add(rq)
    from augur.team_audit import record_action
    record_action("question_add", {"question_id": qid})
    return {"question_id": qid, "status": "added"}


@router.get("/api/decisions/list")
async def decisions_list(ticker: str = "") -> Dict[str, Any]:
    """List decisions."""
    log = _decisions()
    # Without a ticker the journal page (which requests /api/decisions/list)
    # used to get an empty list back, so recorded decisions never showed.
    decisions = log.list_by_ticker(ticker) if ticker else log.list_all()
    return {"decisions": [
        {"decision_id": d.decision_id, "ticker": d.ticker, "action": d.action,
         "reasoning": d.reasoning, "created_at": d.created_at, "outcome": d.outcome,
         "pnl_pct": d.pnl_pct, "resolved_at": d.resolved_at}
        for d in decisions
    ]}


@router.post("/api/decisions/record")
async def decisions_record(body: DecisionRecord) -> Dict[str, Any]:
    """Record a decision."""
    from augur.thesis import Decision
    log = _decisions()
    decision = Decision(
        decision_id="", ticker=body.ticker.upper(), action=body.action,
        reasoning=body.reasoning, evidence_run_ids=[], thesis_ids=[],
        created_at="", outcome=None,
    )
    did = log.record(decision)
    from augur.team_audit import record_action
    record_action("decision_record", {"decision_id": did, "ticker": body.ticker.upper(), "action": body.action})
    return {"decision_id": did, "status": "recorded"}
