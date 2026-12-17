# -*- coding: utf-8 -*-
"""
augur.workflow - Agentic multi-step analysis pipeline.

Runs configurable step chains: fetch → analyze → consensus → committee → debate → sentiment.

E1.2: Every phase is wrapped with RunTracker StepResult tracking.  When
``track=True`` (the default) a RunBundle is generated and persisted on
completion, and a checkpoint is saved after every phase.
"""

import dataclasses
import time
from typing import Any, Dict, List, Optional
from augur.cli_format import plural
from augur.consensus_display import score_fixed, score_text

VALID_STEPS = ("fetch", "analyze", "consensus", "committee", "debate", "sentiment")
DEFAULT_STEPS = "fetch,analyze,consensus"


def parse_steps(steps: str) -> List[str]:
    """Parse and validate a comma-separated workflow step list.

    An empty/falsy ``steps`` falls back to the active workspace layout
    preset's default steps (see ``workspace.get_default_workflow_steps``),
    then to ``DEFAULT_STEPS`` if no workspace is available.
    """
    if not steps or not steps.strip():
        try:
            from augur.workspace import get_default_workflow_steps

            steps = get_default_workflow_steps()
        except Exception:
            steps = DEFAULT_STEPS
    step_list = [s.strip().lower() for s in steps.split(",") if s.strip()]
    if not step_list:
        step_list = [s for s in DEFAULT_STEPS.split(",")]
    for s in step_list:
        if s not in VALID_STEPS:
            raise ValueError(f"Unknown step '{s}'. Valid: {', '.join(VALID_STEPS)}")
    return step_list


def _record_step_status(output: Dict[str, Any], step_list: List[str]) -> None:
    """Attach per-step status envelope (ok / skipped / error / empty)."""
    results = output.get("results", {})
    status: Dict[str, str] = {}
    for step in VALID_STEPS:
        if step not in step_list:
            status[step] = "skipped"
        elif step not in results:
            status[step] = "empty"
        elif isinstance(results[step], dict) and "error" in results[step]:
            status[step] = "error"
        else:
            status[step] = "ok"
    output["step_status"] = status


def run_workflow(
    ticker: str,
    steps: str = "",
    agents: str = "",
    question: str = "",
    resume_from: str = "",
    track: bool = True,
    lang: str = "",
) -> Dict[str, Any]:
    """Execute an agentic workflow and return structured results.

    Args:
        ticker: Stock ticker symbol.
        steps: Comma-separated step list
            (fetch,analyze,consensus,committee,debate,sentiment).
        agents: Comma-separated agent IDs to restrict analysis.
        question: Optional question for committee/debate.
        resume_from: Path to a checkpoint JSON file to resume from.
        track: When True (default), wrap execution with RunTracker for
            StepResult tracking, checkpointing, and RunBundle generation.
        lang: Language of the persona text, "zh" or "en" (empty =
            AUGUR_LANG, else zh).

    Returns:
        Dict with ``ticker``, ``steps``, ``results``, ``summary``, plus
        ``run_id`` and ``run_bundle_path`` when tracking is enabled.
    """
    from augur.registry import AgentRegistry, DecisionCoordinator

    # ------------------------------------------------------------------
    # Parse steps early (needed for tracker setup)
    # ------------------------------------------------------------------
    step_list = parse_steps(steps)
    ticker = ticker.upper()

    # ------------------------------------------------------------------
    # RunTracker setup (E1.2)
    # ------------------------------------------------------------------
    tracker: Any = None

    if track:
        from augur.run_tracker import RunTracker, _compute_input_snapshot_hash
        from augur.schemas.step_result import StepStatus

        input_hash = _compute_input_snapshot_hash(
            ticker, steps, agents, question
        )

        if resume_from:
            tracker = RunTracker.resume_from_checkpoint(
                resume_from,
                ticker=ticker,
                steps=steps,
                agents=agents,
                question=question,
            )
            # start_run on a resumed tracker re-uses the stored run_id
            # but creates a fresh manifest; we override with stored hash.
            tracker.start_run(input_snapshot_hash=input_hash)
        else:
            tracker = RunTracker(ticker=ticker)
            tracker.start_run(input_snapshot_hash=input_hash)

    output: Dict[str, Any] = {
        "ticker": ticker,
        "steps": step_list,
        "results": {},
        "degradation": [],
    }
    if tracker is not None:
        output["run_id"] = tracker.run_id

    step_timings: Dict[str, float] = {}

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)

    # ------------------------------------------------------------------
    # PHASE 1: fetch
    # ------------------------------------------------------------------
    ctx: Any = None
    _should_fetch = any(
        s in step_list for s in ("fetch", "analyze", "consensus", "committee", "debate")
    )
    if _should_fetch:
        # Checkpoint resume: restore ctx from checkpoint_state if fetch
        # was already completed.
        if tracker is not None and tracker.is_step_completed("fetch"):
            ctx_dict = tracker.get_checkpoint_state("ctx", None)
            if ctx_dict is not None:
                from augur.personas.base import MarketContext
                # Output language follows this run, not the checkpoint.
                ctx = MarketContext(**{k: v for k, v in ctx_dict.items() if k != "lang"})
                if lang:
                    from augur.i18n import with_lang
                    ctx = with_lang(ctx, lang)
                # The data-layer tags are instance attributes, not dataclass
                # fields: asdict() drops them, so they are checkpointed apart
                # (v14.5.2). Without them a resumed price-only run is scored.
                for key, val in (tracker.get_checkpoint_state("ctx_tags", None) or {}).items():
                    setattr(ctx, key, val)
        else:
            sid = tracker.start_step("fetch") if tracker else None
            t0 = time.perf_counter()
            try:
                from augur.context_builder import fetch_or_no_data

                # Never raises: a failed fetch is tagged data_source="none".
                ctx = fetch_or_no_data(ticker, lang or None)
                output["ticker"] = ctx.ticker or ticker  # canonical: 600519 -> 600519.SS
                from augur.consensus_display import context_lacks_analysis_data, field_value
                if context_lacks_analysis_data(ctx):
                    # v14.5: the consensus step withholds (withheld_code "no_data").
                    # No price / PE placeholders shown as data (v14.5.2).
                    fetch_result = {
                        "data_available": False,
                        "data_source": str(getattr(ctx, "data_source", "") or "none"),
                        "data_error": str(getattr(ctx, "data_error", "") or ""),
                    }
                else:
                    fetch_result = {
                        "price": ctx.price,
                        # v15: the summary printed "$" for CNY/HKD quotes
                        "currency": str(getattr(ctx, "currency", "") or "").upper(),
                        # v15: null when the source did not report it
                        "pe": field_value(ctx, "pe"),
                        "sector": ctx.sector,
                        "industry": ctx.industry,
                    }
                from augur.etf import FUND_ASSET_TYPES
                if str(getattr(ctx, "asset_type", "") or "").lower() in FUND_ASSET_TYPES:
                    fetch_result["asset_type"] = str(ctx.asset_type).lower()
                if "fetch" in step_list:
                    output["results"]["fetch"] = fetch_result
                if tracker and sid:
                    # The bundle keeps the evidence itself (not just the CLI
                    # summary) so exports, evidence packs and the
                    # disagreement map can cite real evidence ids.
                    evidence_items = [
                        e for e in (getattr(ctx, "evidence_items", None) or [])
                        if isinstance(e, dict) and e.get("evidence_id")
                    ]
                    tracker.finish_step(
                        sid, StepStatus.SUCCESS,
                        result={
                            **fetch_result,
                            "evidence_items": evidence_items,
                            "field_availability": dict(getattr(ctx, "field_availability", None) or {}),
                        },
                        output_refs=[e["evidence_id"] for e in evidence_items],
                    )
                    if evidence_items:
                        tracker.record_evidence_coverage(evidence_items)
                    # Persist intermediate state for downstream resume
                    tracker.set_checkpoint_state(
                        "ctx", dataclasses.asdict(ctx)
                    )
                    tracker.set_checkpoint_state("ctx_tags", {
                        k: getattr(ctx, k) for k in ("data_source", "data_error")
                        if getattr(ctx, k, None) is not None
                    })
            except Exception as e:
                if "fetch" in step_list:
                    output["results"]["fetch"] = {"error": str(e)}
                output.setdefault("warnings", []).append(f"fetch_failed: {e}")
                output["degradation"].append({
                    "type": "error",
                    "error_type": type(e).__name__,
                    "message": str(e),
                    "step_name": "fetch",
                })
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.FAILURE, diagnostics=str(e)
                    )
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                step_timings["fetch"] = elapsed
            if tracker:
                tracker.save_checkpoint()

    # ------------------------------------------------------------------
    # Agent selection
    # ------------------------------------------------------------------
    selected_agents: Any = None
    persona_filter: Optional[List[str]] = None
    if agents.strip():
        selected_ids = [a.strip() for a in agents.split(",") if a.strip()]
        all_agents = {a.agent_id: a for a in registry.get_all()}
        selected_agents = {
            aid: all_agents[aid] for aid in selected_ids if aid in all_agents
        }
        skipped = [aid for aid in selected_ids if aid not in all_agents]
        if skipped:
            output["agents_skipped"] = skipped
        if not selected_agents:
            output.setdefault("warnings", []).append(
                "all_requested_agents_invalid: falling back to workspace/default agent set"
            )
    else:
        from augur.workspace import get_enabled_personas

        persona_filter = get_enabled_personas() or None
        if persona_filter:
            output["agents_filter"] = persona_filter

    debate_personas: Optional[List[str]] = None
    if selected_agents:
        debate_personas = list(selected_agents.keys())
    elif persona_filter:
        debate_personas = persona_filter

    # ------------------------------------------------------------------
    # PHASE 2: analyze
    # ------------------------------------------------------------------
    responses: Any = None
    needs_responses = any(
        s in step_list for s in ("analyze", "consensus", "committee", "debate")
    )
    if needs_responses and ctx is None:
        output.setdefault("warnings", []).append(
            "context_unavailable: market data fetch failed; "
            "analyze/consensus/committee/debate skipped"
        )
    elif needs_responses:
        if tracker is not None and tracker.is_step_completed("analyze"):
            # Restore responses from checkpoint_state
            responses_raw = tracker.get_checkpoint_state("responses", None)
            if responses_raw is not None:
                # responses_raw is {aid: {agent_name, signal, score, ...}}
                # We reconstruct lightweight AgentResponse-like objects
                # enough for downstream steps.
                from augur.personas.base import AgentResponse, SignalType

                responses = {}
                for aid, rdict in responses_raw.items():
                    responses[aid] = AgentResponse(
                        agent_id=aid,
                        agent_name=rdict.get("agent_name", ""),
                        signal=SignalType(rdict.get("signal", "neutral")),
                        confidence=rdict.get("confidence", 0.0),
                        score=rdict.get("score", 0.0),
                        reasoning=rdict.get("reasoning", ""),
                        metadata=dict(rdict.get("metadata") or {}),
                    )
        else:
            sid = tracker.start_step("analyze") if tracker else None
            t0 = time.perf_counter()
            try:
                if selected_agents:
                    responses = coordinator.analyze_selected(ctx, list(selected_agents))
                else:
                    responses = coordinator.analyze_with_all(
                        ctx, enabled_personas=persona_filter
                    )
                # Built (and saved in the run bundle) even when only
                # consensus/committee was asked for: the personas did run,
                # so the run counts as an analysis run (v15,
                # run_tracker.list_analysis_run_ids).
                analyze_result = {
                    aid: {
                        "agent_name": r.agent_name,
                        # An abstainer's neutral 5.0 is a placeholder, not a
                        # vote: signal "abstain", no score, no confidence.
                        "signal": ("abstain" if (r.metadata or {}).get("not_applicable")
                                   else r.signal.value),
                        "score": None if (r.metadata or {}).get("not_applicable") else r.score,
                        "confidence": (None if (r.metadata or {}).get("not_applicable")
                                       else r.confidence),
                        # Per-dimension scores drive the evidence-derived
                        # disagreement map (augur.disagreement).
                        "factors": dict((r.metadata or {}).get("factors") or {}),
                        "key_findings": list(r.key_findings[:3]),
                        "risks": list(r.risks[:3]),
                        # Fund abstention: the persona's rules do not apply.
                        **({"abstained": True,
                            "abstain_reason": (r.metadata or {}).get("reason", "fund")}
                           if (r.metadata or {}).get("not_applicable") else {}),
                    }
                    for aid, r in responses.items()
                }
                if "analyze" in step_list:
                    output["results"]["analyze"] = analyze_result
                if tracker and sid:
                    tracker.finish_step(
                        sid,
                        StepStatus.SUCCESS,
                        result=analyze_result,
                    )
                    # v15.1: one claim record per persona key finding, in
                    # its own step so the analyze result stays keyed by
                    # persona id (extract_persona_results reads it whole).
                    from augur.run_claims import persona_claims

                    claims = persona_claims(analyze_result)
                    if claims:
                        cid = tracker.start_step("claims")
                        tracker.finish_step(
                            cid, StepStatus.SUCCESS, result={"claims": claims},
                            output_refs=[c["claim_id"] for c in claims],
                        )
                    # Persist serializable responses for resume
                    tracker.set_checkpoint_state(
                        "responses",
                        {
                            aid: r.to_dict()
                            for aid, r in (responses or {}).items()
                        },
                    )
            except Exception as e:
                if "analyze" in step_list:
                    output["results"]["analyze"] = {"error": str(e)}
                output.setdefault("warnings", []).append(f"analyze_failed: {e}")
                output["degradation"].append({
                    "type": "error",
                    "error_type": type(e).__name__,
                    "message": str(e),
                    "step_name": "analyze",
                })
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.FAILURE, diagnostics=str(e)
                    )
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                step_timings["analyze"] = elapsed
            if tracker:
                tracker.save_checkpoint()

    # ------------------------------------------------------------------
    # PHASE 3: consensus
    # ------------------------------------------------------------------
    consensus_result: Any = None
    if any(s in step_list for s in ("consensus", "committee")) and responses is not None:
        if tracker is not None and tracker.is_step_completed("consensus"):
            # Restore consensus_result from checkpoint_state
            cons_raw = tracker.get_checkpoint_state("consensus_result", None)
            if cons_raw is not None:
                from augur.personas.base import SignalType
                # Reconstruct a lightweight consensus-like namespace
                _ConsensusProxy = type(
                    "ConsensusProxy", (),
                    {
                        "signal": SignalType(cons_raw.get("signal", "neutral")),
                        "score": cons_raw.get("score", 0.0),
                        "confidence": cons_raw.get("confidence", 0.0),
                        "reasoning": cons_raw.get("reasoning", ""),
                        "metadata": cons_raw.get("metadata", {}),
                    },
                )
                consensus_result = _ConsensusProxy()
        else:
            sid = tracker.start_step("consensus") if tracker else None
            t0 = time.perf_counter()
            try:
                consensus_result = coordinator.get_consensus(
                    responses, ticker=ticker, context=ctx
                )
                meta = consensus_result.metadata or {}
                if meta.get("low_participation"):
                    output.setdefault("warnings", []).append(
                        "low_participation: fewer than 3 agents responded; "
                        "confidence capped"
                    )
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.SUCCESS,
                        result={
                            "signal": consensus_result.signal.value,
                            "score": consensus_result.score,
                            "confidence": consensus_result.confidence,
                            **({"withheld": True,
                                "withheld_reason": meta.get("withheld_reason", ""),
                                "withheld_code": meta.get("withheld_code",
                                                          "fund_too_few_applicable")}
                               if meta.get("consensus_withheld") else {}),
                        },
                    )
                    # Persist consensus metadata for resume
                    tracker.set_checkpoint_state("consensus_result", {
                        "signal": consensus_result.signal.value,
                        "score": consensus_result.score,
                        "confidence": getattr(consensus_result, "confidence", 0.0),
                        "reasoning": getattr(consensus_result, "reasoning", ""),
                        "metadata": meta,
                    })
            except Exception as e:
                if "consensus" in step_list:
                    output["results"]["consensus"] = {"error": str(e)}
                output.setdefault("warnings", []).append(
                    f"consensus_failed: {e}"
                )
                output["degradation"].append({
                    "type": "error",
                    "error_type": type(e).__name__,
                    "message": str(e),
                    "step_name": "consensus",
                })
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.FAILURE, diagnostics=str(e)
                    )
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                step_timings["consensus"] = elapsed
            if tracker:
                tracker.save_checkpoint()

    if "consensus" in step_list and consensus_result is not None:
        meta = consensus_result.metadata or {}
        output["results"]["consensus"] = {
            "signal": consensus_result.signal.value,
            "score": consensus_result.score,
            "confidence": consensus_result.confidence,
            "reasoning": consensus_result.reasoning,
            "position_pct": meta.get("position_sizing", {}).get("position_pct"),
            # Deprecated alias (v15), same value; removed in v16.
            "kelly_pct": meta.get("position_sizing", {}).get("position_pct"),
            "low_participation": bool(meta.get("low_participation")),
            "regime": meta.get("regime_features", {}).get("regime"),
        }
        if meta.get("fund_basis"):
            output["results"]["consensus"]["fund_basis"] = meta["fund_basis"]
        if meta.get("consensus_withheld"):
            # Funds with too few applicable personas: no signal, no size.
            output["results"]["consensus"].update({
                "withheld": True,
                "withheld_reason": meta.get("withheld_reason", ""),
                "withheld_code": meta.get("withheld_code", "fund_too_few_applicable"),
                "position_pct": 0.0,
                "kelly_pct": 0.0,
            })

    # ------------------------------------------------------------------
    # PHASE 4: committee
    # ------------------------------------------------------------------
    if "committee" in step_list and responses is not None:
        if tracker is not None and tracker.is_step_completed("committee"):
            pass  # already completed — nothing to re-execute
        else:
            sid = tracker.start_step("committee") if tracker else None
            t0 = time.perf_counter()
            try:
                consensus = consensus_result or coordinator.get_consensus(
                    responses, ticker=ticker, context=ctx
                )
                from augur.consensus_display import count_votes, withheld_code

                voting = [
                    r for r in responses.values()
                    if not (r.metadata or {}).get("not_applicable")
                ]
                votes = count_votes(responses)
                bullish, neutral, bearish = votes["bullish"], votes["neutral"], votes["bearish"]
                withheld = bool(
                    (getattr(consensus, "metadata", None) or {}).get("consensus_withheld")
                )
                committee_result = {
                    "question": question or f"Should we invest in {ticker}?",
                    "verdict": "withheld" if withheld else consensus.signal.value,
                    "score": None if withheld else consensus.score,
                    **({"withheld_code": withheld_code(consensus)} if withheld else {}),
                    "abstained": votes["abstain"],
                    "vote": {
                        "bullish": bullish,
                        "neutral": neutral,
                        "bearish": bearish,
                    },
                    "opinions": [
                        {
                            "agent": r.agent_name,
                            "signal": r.signal.value,
                            "score": r.score,
                        }
                        for r in sorted(voting, key=lambda x: -x.score)
                    ],
                }
                output["results"]["committee"] = committee_result
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.SUCCESS, result=committee_result
                    )
            except Exception as e:
                output["results"]["committee"] = {"error": str(e)}
                output.setdefault("warnings", []).append(
                    f"committee_failed: {e}"
                )
                output["degradation"].append({
                    "type": "error",
                    "error_type": type(e).__name__,
                    "message": str(e),
                    "step_name": "committee",
                })
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.FAILURE, diagnostics=str(e)
                    )
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                step_timings["committee"] = elapsed
            if tracker:
                tracker.save_checkpoint()

    # ------------------------------------------------------------------
    # PHASE 5: debate
    # ------------------------------------------------------------------
    if "debate" in step_list:
        if tracker is not None and tracker.is_step_completed("debate"):
            pass
        else:
            sid = tracker.start_step("debate") if tracker else None
            t0 = time.perf_counter()
            try:
                if responses is not None:
                    debate_results = coordinator.run_debate(
                        ctx, rounds=2, initial_results=responses
                    )
                else:
                    debate_results = coordinator.run_debate(
                        ctx, rounds=2, enabled_personas=debate_personas
                    )
                debate_consensus = coordinator.get_consensus(
                    debate_results, ticker=ticker, context=ctx
                )
                debate_result = {
                    "signal": debate_consensus.signal.value,
                    "score": debate_consensus.score,
                    "rounds": 2,
                }
                if (getattr(debate_consensus, "metadata", None) or {}).get("consensus_withheld"):
                    # Same shape as the committee step: no placeholder 5.0.
                    debate_result.update({"signal": "withheld", "score": None, "withheld": True})
                output["results"]["debate"] = debate_result
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.SUCCESS, result=debate_result
                    )
            except Exception as e:
                output["results"]["debate"] = {"error": str(e)}
                output["degradation"].append({
                    "type": "error",
                    "error_type": type(e).__name__,
                    "message": str(e),
                    "step_name": "debate",
                })
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.FAILURE, diagnostics=str(e)
                    )
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                step_timings["debate"] = elapsed
            if tracker:
                tracker.save_checkpoint()

    # ------------------------------------------------------------------
    # PHASE 6: sentiment
    # ------------------------------------------------------------------
    if "sentiment" in step_list:
        if tracker is not None and tracker.is_step_completed("sentiment"):
            pass
        else:
            sid = tracker.start_step("sentiment") if tracker else None
            t0 = time.perf_counter()
            try:
                from augur.sentiment import SentimentAnalyzer

                sent = SentimentAnalyzer().get_sentiment(ticker)
                # v15: data_source / available are kept, and no score when
                # nothing was fetched (it used to print the hash mock).
                sentiment_result = {
                    "available": sent.available,
                    "data_source": sent.data_source,
                    "score": sent.overall_score if (sent.available or sent.demo) else None,
                    "real_sources": list(sent.real_sources),
                    "volume": sent.volume,
                    "trending": sent.trending,
                }
                output["results"]["sentiment"] = sentiment_result
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.SUCCESS, result=sentiment_result
                    )
            except Exception as e:
                output["results"]["sentiment"] = {"error": str(e)}
                output["degradation"].append({
                    "type": "error",
                    "error_type": type(e).__name__,
                    "message": str(e),
                    "step_name": "sentiment",
                })
                if tracker and sid:
                    tracker.finish_step(
                        sid, StepStatus.FAILURE, diagnostics=str(e)
                    )
            finally:
                elapsed = round(time.perf_counter() - t0, 3)
                step_timings["sentiment"] = elapsed
            if tracker:
                tracker.save_checkpoint()

    # ------------------------------------------------------------------
    # Finalise
    # ------------------------------------------------------------------
    if step_timings:
        output["step_timings_ms"] = {
            k: round(v * 1000, 1) for k, v in step_timings.items()
        }
        # Latency budget per step (augur.cost_budget). Token usage is not
        # instrumented in the workflow path (no LLM calls by default), so
        # cost stays 0 and the record says so instead of implying precision.
        from dataclasses import asdict as _asdict

        from augur.cost_budget import CostTracker

        cost_tracker = CostTracker()
        for step_name, seconds in step_timings.items():
            cost_tracker.track_step(step_name, latency_ms=round(seconds * 1000, 1))
        output["cost"] = {**_asdict(cost_tracker.get_run_cost()), "tokens_instrumented": False}
        if tracker is not None:
            tracker.set_run_metadata("cost", output["cost"])

    _record_step_status(output, step_list)

    # Build and attach provenance block
    try:
        from augur.provenance import build_provenance, provenance_to_dict

        prov = build_provenance(output, tracker=tracker)
        output["provenance"] = provenance_to_dict(prov)
    except Exception:
        output["provenance"] = None

    output["summary"] = format_workflow_summary(output, lang=lang)

    if tracker is not None:
        bundle = tracker.finish_run()
        output["run_bundle_path"] = str(
            getattr(tracker, "_data_dir", None) or ""
        )
        # Provide a stable, re-computable path hint
        from augur.data_dir import get_data_dir
        output["run_bundle_path"] = str(
            get_data_dir() / "runs" / f"{bundle.run_id}.json"
        )

    return output


def _price_text(fetch: Dict[str, Any]) -> str:
    """``$212.50`` for USD (or unknown) quotes, ``1500.00 CNY`` otherwise."""
    price = float(fetch.get("price") or 0)
    ccy = str(fetch.get("currency") or "").upper()
    if ccy in ("", "USD"):
        return f"${price:.2f}"
    return f"{price:.2f} {ccy}"


def format_workflow_summary(data: Dict[str, Any], lang: Optional[str] = None) -> str:
    """Format workflow output as human-readable text. ``lang`` is the
    requested language (persona display names); empty = AUGUR_LANG."""
    from augur.cli_format import ljust_display
    from augur.etf import FUND_ASSET_TYPES
    from augur.i18n import resolve_lang
    from augur.persona_names import localized_agent_name

    lines = [
        f"═══ Augur Workflow: {data['ticker']} ═══",
        f"Steps: {', '.join(data['steps'])}",
        "",
    ]
    results = data.get("results", {})

    if "fetch" in results and "error" not in results["fetch"]:
        f = results["fetch"]
        if f.get("data_available") is False:
            lines += [
                "── Fetch ──",
                f"  No market data (source: {f.get('data_source') or 'none'})"
                + (f": {f['data_error']}" if f.get("data_error") else ""),
                "",
            ]
        elif f.get("asset_type") in FUND_ASSET_TYPES:
            lines += [
                "── Fetch ──",
                f"  Price: {_price_text(f)}  Type: {f['asset_type'].upper()}",
                "",
            ]
        else:
            pe = f.get("pe") or 0
            lines += [
                "── Fetch ──",
                f"  Price: {_price_text(f)}  PE: " + (f"{pe:.1f}" if pe > 0 else "n/a"),
                f"  Sector: {f.get('sector', 'N/A')}",
                "",
            ]

    if "analyze" in results and "error" not in results["analyze"]:
        agents = results["analyze"]
        abstained = sorted(aid for aid, a in agents.items() if a.get("abstained"))
        voting = {aid: a for aid, a in agents.items() if not a.get("abstained")}
        lines += [f"── Analyze ({plural(len(agents), 'agent')}) ──", ""]
        for aid, a in sorted(voting.items(), key=lambda x: -(x[1]["score"] or 0.0))[:5]:
            name = localized_agent_name(aid, resolve_lang(lang or None), a["agent_name"])
            lines.append(
                f"  {ljust_display(name, 22)} {a['signal'].upper():<8s} {score_fixed(a['score'])}/10"
            )
        if len(voting) > 5:
            lines.append(f"  … and {len(voting) - 5} more")
        no_data = [aid for aid in abstained
                   if agents[aid].get("abstain_reason") == "fund_data_missing"]
        no_rules = [aid for aid in abstained if aid not in no_data]
        if no_rules:
            lines.append(
                f"  Abstained ({len(no_rules)}, rules not applicable to funds): "
                + ", ".join(no_rules)
            )
        if no_data:
            lines.append(
                f"  Abstained ({len(no_data)}, fund technicals missing): "
                + ", ".join(no_data)
            )
        lines.append("")

    if "consensus" in results and "error" not in results["consensus"]:
        c = results["consensus"]
        if c.get("withheld"):
            from augur.consensus_display import display_signal
            lines += [
                "── Consensus ──",
                f"  Signal: {display_signal(c)}",
                f"  {c.get('withheld_reason', '')}".rstrip(),
                "",
            ]
        else:
            lines += [
                "── Consensus ──",
                f"  Signal: {c['signal'].upper()}  Score: {score_text(c['score'], c['signal'])}/10  "
                f"Conf: {c['confidence']:.0%}",
            ]
            basis = c.get("fund_basis") or {}
            if basis:
                lines.append(
                    f"  Basis: fund consensus of {len(basis.get('applicable_agents', []))} "
                    "personas' technical/market readings; no position, no learning record"
                )
            lines.append("")

    if "committee" in results and "error" not in results["committee"]:
        cm = results["committee"]
        v = cm["vote"]
        if cm.get("withheld_code") in ("no_data", "no_personas", "no_usable_weight"):
            # Nobody voted: no 0B / 0N / 0Be tally (v14.5.2).
            lines += ["── Committee ──", f"  Verdict: WITHHELD ({cm['withheld_code'].replace('_', ' ')})", ""]
        else:
            lines += [
                "── Committee ──",
                f"  Verdict: {cm['verdict'].upper()}  "
                f"Vote: {v['bullish']}B / {v['neutral']}N / {v['bearish']}Be"
                + (f" / {cm['abstained']} abstained" if cm.get("abstained") else ""),
                "",
            ]

    if "sentiment" in results and "error" not in results["sentiment"]:
        s = results["sentiment"]
        if s.get("score") is None:
            lines += ["── Sentiment ──  No sentiment data", ""]
        else:
            lines += [f"── Sentiment ──  Score: {s['score']:+.2f} "
                      f"(source: {s.get('data_source') or 'unknown'})", ""]

    failed_steps = [
        step
        for step, val in results.items()
        if isinstance(val, dict) and "error" in val
    ]
    if failed_steps:
        lines += ["── Step Errors ──"]
        for step in failed_steps:
            lines.append(f"  ✗ {step}: {results[step]['error']}")
        lines.append("")

    warnings = data.get("warnings", [])
    if warnings:
        lines += ["── Warnings ──"]
        for w in warnings:
            lines.append(f"  ! {w}")
        lines.append("")

    # Append provenance section when available
    provenance = data.get("provenance")
    if provenance and isinstance(provenance, dict):
        from augur.provenance import ProvenanceBlock, format_provenance_cli

        block = ProvenanceBlock(**provenance)
        lines.append(format_provenance_cli(block))

    # Show degradation entries
    degradation = data.get("degradation", [])
    if degradation:
        lines += ["── Degradation ──"]
        for d in degradation:
            if isinstance(d, dict):
                lines.append(
                    f"  [{d.get('step_name', '?')}] {d.get('error_type', 'Error')}: "
                    f"{d.get('message', '')}"
                )
        lines.append("")

    return "\n".join(lines)
