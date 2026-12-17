"""Thesis Journal + Questions + Decisions REST API (E01/E03/E04 UI wiring)."""
from __future__ import annotations
from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator

from augur import research_records as rr

router = APIRouter()

# v15.1 release review: the stores are read from disk on every request. The
# records CLI (`augur records thesis|questions|decisions`) writes the same
# files from another process; a journal cached for the life of the server
# never saw those records and, on its next write, saved its stale copy over
# them. Setting one of these module variables (tests) pins an instance.
_thesis_journal = None
_question_queue = None
_decision_log = None


def _journal():
    if _thesis_journal is not None:
        return _thesis_journal
    from augur.thesis import ThesisJournal
    return ThesisJournal()


def _questions():
    if _question_queue is not None:
        return _question_queue
    from augur.questions import QuestionQueue
    return QuestionQueue.persistent()


def _decisions():
    if _decision_log is not None:
        return _decision_log
    from augur.thesis import DecisionLog
    return DecisionLog()


# Validation and storage are shared with the CLI (`augur records thesis|
# questions|decisions`, v15.1): augur.research_records is the one code path.

DECISION_ACTIONS = rr.DECISION_ACTIONS
_TEXT_MAX = rr.TEXT_MAX


class ThesisCreate(BaseModel):
    ticker: str
    statement: str = Field(min_length=1, max_length=_TEXT_MAX)
    catalysts: List[str] = []
    risks: List[str] = []
    falsification_conditions: List[str] = []

    @field_validator("ticker")
    @classmethod
    def _v_ticker(cls, v: str) -> str:
        return rr.validate_ticker(v, required=True)

    @field_validator("statement")
    @classmethod
    def _v_statement(cls, v: str) -> str:
        from augur.thesis import validate_thesis_statement
        return validate_thesis_statement(v)

    @field_validator("catalysts", "risks", "falsification_conditions")
    @classmethod
    def _v_items(cls, v: List[str]) -> List[str]:
        return rr.validate_items(v)


class QuestionAdd(BaseModel):
    ticker: str = ""
    question: str = Field(min_length=1, max_length=_TEXT_MAX)
    context: str = Field("", max_length=_TEXT_MAX)

    @field_validator("ticker")
    @classmethod
    def _v_ticker(cls, v: str) -> str:
        return rr.validate_ticker(v, required=False)

    @field_validator("question")
    @classmethod
    def _v_question(cls, v: str) -> str:
        return rr.validate_text(v, "question")


class DecisionRecord(BaseModel):
    ticker: str = ""
    action: str
    reasoning: str = Field("", max_length=_TEXT_MAX)

    @field_validator("ticker")
    @classmethod
    def _v_ticker(cls, v: str) -> str:
        return rr.validate_ticker(v, required=False)

    @field_validator("action")
    @classmethod
    def _v_action(cls, v: str) -> str:
        return rr.validate_action(v)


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
    tid = rr.create_thesis(
        body.ticker, body.statement, catalysts=body.catalysts, risks=body.risks,
        falsification_conditions=body.falsification_conditions, journal=_journal(),
    )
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
    qid = rr.add_question(body.ticker, body.question, body.context, queue=_questions())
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
    did = rr.record_decision(body.ticker, body.action, body.reasoning, log=_decisions())
    return {"decision_id": did, "status": "recorded"}
