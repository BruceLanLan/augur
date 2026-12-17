# -*- coding: utf-8 -*-
"""ConsensusEngine — standalone consensus computation extracted from DecisionCoordinator."""

import logging
import math
import time
from typing import Dict, Optional

from augur.consensus_display import (
    WITHHELD_CODE_FUND, WITHHELD_CODE_NO_DATA, WITHHELD_CODE_NO_PERSONAS, canonical_ticker,
    context_is_price_only, context_lacks_analysis_data,
)
from augur.i18n import has as _has, lang_of, t as _t
from augur.etf import FUND_READING_BASIS, MIN_APPLICABLE_FOR_CONSENSUS, assess_etf, is_fund
from augur.personas.base import AgentResponse, MarketContext, SignalType

logger = logging.getLogger(__name__)

# Engine-only industry keywords kept from v13 so nothing that used to count
# as tech for weighting stops counting. The sector rule itself (incl.
# Communication Services / internet) is Thiel's ``is_tech_business``, the one
# shared predicate.
_LEGACY_TECH_INDUSTRY_KEYWORDS = (
    "artificial intelligence", "machine learning", "semiconductor",
)


def is_tech_sector(sector: str = "", industry: str = "") -> bool:
    """True for technology / communication-services / internet businesses."""
    from augur.personas.thiel import is_tech_business

    if is_tech_business(sector, industry):
        return True
    industry_lower = (industry or "").lower()
    return any(kw in industry_lower for kw in _LEGACY_TECH_INDUSTRY_KEYWORDS)


def _is_not_applicable(resp: AgentResponse) -> bool:
    meta = getattr(resp, "metadata", None) or {}
    return bool(meta.get("not_applicable"))


class ConsensusEngine:
    """Stateless consensus aggregator.

    Extracted from DecisionCoordinator.get_consensus so it can be tested
    independently and reused outside the registry.
    """

    def compute(
        self,
        results: Dict[str, AgentResponse],
        ticker: str = "",
        date_str: str = None,
        context: Optional[MarketContext] = None,
        analysis_ms: float = 0.0,
    ) -> AgentResponse:
        """Compute consensus signal with industry weighting."""
        t0_consensus = time.perf_counter()
        lang = lang_of(context)
        # v14.5.2: one canonical key per security. Surfaces pass whatever the
        # user typed ("600519"); industry weights, learning records and
        # outcome sweeps must see the same symbol the data layer fetched
        # ("600519.SS"), or one stock gets two weightings and two histories.
        # An empty ticker keeps meaning "no learning record, no sentiment".
        ticker = canonical_ticker(ticker)
        results = results or {}

        # Deterministic order (v14.5): ``analyze_with_all`` fills ``results``
        # in thread-completion order. The weighted float sums, the diversity
        # penalty (which looks at agents processed earlier) and the
        # findings[:5] cut all depend on iteration order, so the same
        # per-agent scores could give 6.3 on one run and 6.4 on the next.
        results = {aid: results[aid] for aid in sorted(results)}

        # --- No market data (v14.5) ---
        # The fetch layer tags a context it could not fill (every provider
        # failed, or the ticker was rejected), a bare price quote, or a
        # blank untagged context. Personas scored on all-zero metrics are not
        # a reading, so no verdict is given. Checked before the empty-results
        # branch: the coordinator runs no persona on such a context.
        if context_lacks_analysis_data(context):
            return self._withheld_no_data(results, context, t0_consensus, analysis_ms,
                                          ticker=ticker)

        # --- No participants (v14.5.2) ---
        # Unknown ids in ``enabled_personas`` (or an empty selection) used to
        # give "No results" with score 0.0, which every surface printed as a
        # 0.0/10 reading.
        if not results:
            return self._withheld_no_personas(context, t0_consensus, analysis_ms, ticker=ticker)

        # --- Fund abstention (v14) ---
        # Personas that do not apply to funds return not_applicable results
        # (BaseAgent guard). Drop them before any weighting; the context may be
        # None here, so a dropped abstention alone also marks a fund run.
        abstained = sorted(aid for aid, r in results.items() if _is_not_applicable(r))
        missing_data = sorted(
            aid for aid in abstained
            if (results[aid].metadata or {}).get("reason") == "fund_data_missing"
        )
        # A fund reading (stamped by the guard) also marks a fund run, so a
        # caller passing context=None never takes the equity path for it.
        fund_mode = (is_fund(context) or bool(abstained)
                     or any((r.metadata or {}).get("fund_reading") for r in results.values()))
        if abstained:
            results = {aid: r for aid, r in results.items() if not _is_not_applicable(r)}
        if fund_mode:
            applicable = sorted(
                aid for aid, r in results.items() if r.signal != SignalType.ERROR
            )
            if len(applicable) < MIN_APPLICABLE_FOR_CONSENSUS:
                return self._withheld(results, applicable, abstained, context,
                                      t0_consensus, analysis_ms, missing_data=missing_data)

        # --- Industry-aware weights ---
        from augur.consensus import (
            build_consensus_weights,
            load_global_consensus_weights,
            restrict_weights_to_agents,
        )
        from augur.consensus.paths import load_feedback_json
        from augur.consensus.probability_calibrator import calibrate_confidence
        from augur.consensus.meta_model import MetaModel
        from augur.consensus.risk_manager import RiskManager
        from augur.consensus.rolling_ic import load_rolling_ic_weights

        weight_ctx = build_consensus_weights(ticker, date_str, context)
        weights = weight_ctx.weights
        valid_agent_ids = [
            aid for aid, resp in results.items() if resp.signal != SignalType.ERROR
        ]
        if weights and valid_agent_ids:
            weights = restrict_weights_to_agents(weights, valid_agent_ids)
        regime = weight_ctx.regime
        regime_features = weight_ctx.regime_features

        # --- Correlation diversity penalty ---
        corr_matrix = {}
        try:
            corr_data = load_feedback_json("agent_correlation.json")
            corr_matrix = corr_data.get("correlation_matrix", {})
        except Exception as exc:
            logger.warning("Failed to load agent correlation matrix: %s", exc)

        # --- Signal counting and scoring ---
        signal_counts = {SignalType.BULLISH: 0.0, SignalType.NEUTRAL: 0.0, SignalType.BEARISH: 0.0}
        total_score = 0.0
        total_weight = 0.0
        total_confidence = 0.0
        all_findings = []
        all_risks = []
        adjusted_weights = {}

        # Global optimized weights as default base
        global_weights = load_global_consensus_weights()

        # Rolling IC dynamic weight override
        rolling_ic_weights = load_rolling_ic_weights() or {}

        # --- Calibration safety gate (C1.2) ---
        # Only auto-apply rolling-IC blend weights when the calibration
        # status is VALIDATED_CALIBRATED.  Otherwise the blend is an
        # experimental signal that should not shift consensus by default.
        _calibration_status = _check_calibration_status()
        if rolling_ic_weights and _calibration_status != "validated-calibrated":
            logger.info(
                "Rolling IC weights present but calibration status is %s — "
                "skipping 50/50 blend; override with AUGUR_FORCE_RIC=1",
                _calibration_status,
            )
            import os
            if not os.environ.get("AUGUR_FORCE_RIC"):
                rolling_ic_weights = {}

        # v8: Learned weights from LearningEngine (60% base + 40% learned)
        #
        # Gate (2026-09-03 review): the R6 engine flips ``has_learned_weights``
        # after just 3 resolved outcomes per agent, with no check on how many
        # distinct tickers or independent windows those outcomes span. The
        # first real production data (one watchlist ticker, 16 overlapping
        # 30-day windows) produced a 3.6x weight spread between personas that
        # is indistinguishable from noise. ROADMAP principle 2 says no dynamic
        # weight ships without a pre-registered OOS gate; rolling-IC already
        # honours that above, so the learned blend is now opt-in the same way.
        # Set ``AUGUR_FORCE_LEARNED=1`` to restore the pre-review behaviour.
        learned_weights = {}
        try:
            # Lazy import to avoid circular: registry imports ConsensusEngine; we import back lazily
            from augur.registry import _get_learning_engine
            le = _get_learning_engine()
            if le.has_learned_weights:
                import os
                if os.environ.get("AUGUR_FORCE_LEARNED"):
                    learned_weights = le.get_weights()
                else:
                    logger.info(
                        "Learned weights available but not validated — "
                        "skipping 60/40 blend; override with AUGUR_FORCE_LEARNED=1"
                    )
        except Exception:
            pass

        # Normalize rolling IC weights before blending
        if rolling_ic_weights:
            total_ric = sum(rolling_ic_weights.values())
            if total_ric > 0:
                rolling_ic_weights = {k: v / total_ric for k, v in rolling_ic_weights.items()}

        valid_count = sum(
            1 for r in results.values() if r.signal != SignalType.ERROR
        )
        default_weight = 1.0 / valid_count if valid_count else 1.0

        for agent_id, response in results.items():
            if response.signal == SignalType.ERROR:
                continue
            if fund_mode:
                # v14.1: industry, regime-router, global, rolling-IC, learned
                # and correlation weights are all fitted on equities. A fund
                # consensus weights its applicable readings equally, scaled
                # only by each persona's own coverage; no sector boosts.
                adjusted_w = default_weight * self._normalize_coverage_confidence(
                    response.coverage_confidence)
                adjusted_weights[agent_id] = adjusted_w
                if response.signal in signal_counts:
                    signal_counts[response.signal] += adjusted_w
                total_score += response.score * adjusted_w
                total_confidence += response.confidence * adjusted_w
                total_weight += adjusted_w
                all_findings.extend(response.key_findings)
                all_risks.extend(response.risks)
                continue
            if weights and agent_id in weights:
                w = weights[agent_id]
            else:
                w = global_weights.get(agent_id, default_weight)

            if rolling_ic_weights and agent_id in rolling_ic_weights:
                w = 0.5 * w + 0.5 * rolling_ic_weights[agent_id]

            # v8: Blend learned weights when available
            if learned_weights and agent_id in learned_weights:
                w = 0.6 * w + 0.4 * learned_weights[agent_id]

            w *= self._normalize_coverage_confidence(response.coverage_confidence)

            # Sector-aware weight boosting
            if context and hasattr(context, "sector") and context.sector:
                sector_lower = (context.sector or "").lower()
                is_tech = is_tech_sector(context.sector, getattr(context, "industry", "") or "")
                is_financial = "financial" in sector_lower
                is_healthcare = "health" in sector_lower or "medical" in sector_lower

                if is_tech and agent_id in ("cathie_wood", "aschenbrenner", "thiel"):
                    w *= 1.3
                elif is_financial and agent_id in ("buffett", "graham", "marks"):
                    w *= 1.2
                elif is_healthcare and agent_id == "fisher":
                    w *= 1.2

            # Diversity penalty
            penalty = 1.0
            if corr_matrix:
                for processed_agent in adjusted_weights.keys():
                    corr = corr_matrix.get(agent_id, {}).get(processed_agent, 0)
                    if corr > 0.7:
                        penalty *= max(0.3, 1.0 - (corr - 0.7))

            adjusted_w = w * penalty
            adjusted_weights[agent_id] = adjusted_w

            if response.signal in signal_counts:
                signal_counts[response.signal] += adjusted_w
            total_score += response.score * adjusted_w
            total_confidence += response.confidence * adjusted_w
            total_weight += adjusted_w
            all_findings.extend(response.key_findings)
            all_risks.extend(response.risks)

        # Normalize
        if total_weight > 0:
            total_score /= total_weight
            total_confidence /= total_weight
        else:
            total_score = 0.0
            total_confidence = 0.0
            consensus_signal = SignalType.NEUTRAL

        # v8: Apply sentiment factor (±0.5 max, clamped to [0,10]).
        # Not for funds: the fund basis is technical/market/ETF-profile only.
        if ticker and not fund_mode:
            try:
                from augur.registry import _get_sentiment_analyzer
                sentiment_factor = _get_sentiment_analyzer().get_sentiment_factor(ticker)
                total_score = max(0.0, min(10.0, total_score + sentiment_factor))
            except Exception:
                pass

        # Weighted majority vote — directional ties resolve to NEUTRAL
        if sum(signal_counts.values()) <= 0:
            consensus_signal = SignalType.NEUTRAL
        else:
            max_weight = max(signal_counts.values())
            tied = [sig for sig, w in signal_counts.items() if w == max_weight]
            if len(tied) == 1:
                consensus_signal = tied[0]
            elif SignalType.NEUTRAL in tied:
                consensus_signal = SignalType.NEUTRAL
            elif SignalType.BULLISH in tied and SignalType.BEARISH in tied:
                consensus_signal = SignalType.NEUTRAL
            else:
                consensus_signal = tied[0]

        # Regime note
        regime_note = ""
        if regime:
            regime_key = f"consensus.regime_{regime}"
            regime_label = _t(regime_key, lang) if _has(regime_key, lang) else regime
            industry_note = ""
            if weight_ctx.industry != "general":
                # en keeps the provider's sector string; zh maps the stable
                # industry key to a Chinese label (raw label when unknown).
                industry_label = weight_ctx.industry_label
                industry_key = f"consensus.industry_{weight_ctx.industry}"
                if lang == "zh" and _has(industry_key, lang):
                    industry_label = _t(industry_key, lang)
                industry_note = _t("consensus.industry_note", lang, industry=industry_label)
            regime_note = _t("consensus.regime_note", lang, regime=regime_label,
                             industry_note=industry_note)

        # --- Probability calibration ---
        calibrated_confidence = min(0.95, total_confidence)
        calibrated_confidence = calibrate_confidence(total_score, calibrated_confidence, "consensus")

        # --- Meta-model blending ---
        # NOTE: MetaModel.load() always returns an active instance in this stub
        # implementation (never None outside of tests that explicitly patch it),
        # and predict() is just the cross-agent median — it has never been
        # validated to improve anything. Default weight is 0 so this stub is
        # inert out of the box; the blend/config path stays intact so a real
        # meta model can be dropped in later, and a user can still opt in via
        # consensus.meta_model_weight if they want the median blend today.
        mm = MetaModel.load()
        if mm is not None:
            from augur.config import get_config
            meta_weight = get_config().get("consensus", {}).get("meta_model_weight", 0.0)
            try:
                meta_weight = max(0.0, min(1.0, float(meta_weight)))
            except (TypeError, ValueError):
                meta_weight = 0.0
            if meta_weight > 0:
                agent_scores_dict = {aid: resp.score for aid, resp in results.items()}
                mm_score = mm.predict(agent_scores_dict)
                total_score = (1 - meta_weight) * total_score + meta_weight * mm_score

        result = AgentResponse(
            agent_id="consensus",
            agent_name="Multi-Agent Consensus",
            signal=consensus_signal,
            confidence=calibrated_confidence,
            score=total_score,
            reasoning=(
                _t("consensus.fund_reasoning", lang, n=len(results),
                   agents=', '.join(sorted(results)), n_abstained=len(abstained),
                   regime_note=regime_note)
                if fund_mode else
                _t("consensus.equity_reasoning", lang, n=len(results), regime_note=regime_note)
            ),
            key_findings=all_findings[:5],
            risks=all_risks[:3],
        )

        # --- Risk Manager veto ---
        ctx_for_risk = context
        try:
            if ctx_for_risk is None:
                for r in results.values():
                    meta_ctx = r.metadata.get("context")
                    if meta_ctx and hasattr(meta_ctx, "ticker"):
                        ctx_for_risk = meta_ctx
                        break
            if ctx_for_risk is None:
                beta = 1.0
                for r in results.values():
                    if r.beta and r.beta != 1.0:
                        beta = r.beta
                    break
                ctx_for_risk = MarketContext(ticker=ticker or "UNKNOWN", beta_1y=beta)
            vix = regime_features.get("vix") if regime_features else None
            rm = RiskManager()
            verdict = rm.evaluate(ctx_for_risk, result, results, regime=regime, vix=vix)
            result = rm.apply_veto(result, verdict)
        except Exception as exc:
            logger.warning("Risk manager evaluation failed: %s", exc)

        # --- Kelly position sizing (simplified half-Kelly) ---
        try:
            sig = result.signal.value
            score = result.score
            conf = result.confidence
            # Half-Kelly: f = 0.5 * (p - (1-p)/b) clamped to 0-20%
            if sig == "bullish" and score >= 5:
                # edge = (score - 5) / 5  maps [5,10] → [0,1]
                edge = max(0, (score - 5) / 5)
                full_kelly = edge * conf
                pct = min(20.0, round(full_kelly * 0.5 * 100, 1))
                # Minimum 1% token position for bullish signal with sufficient confidence
                if pct < 1.0 and conf >= 0.5:
                    pct = 1.0
            else:
                # Neutral / bearish: no position (same rule as `augur portfolio`).
                pct = 0.0
            if fund_mode:
                # v14: funds get no position sizing from company-rule personas.
                pct = 0.0

            position = {
                "position_pct": pct,
                "signal": sig,
                "score": round(score, 2),
                "confidence": round(conf, 3),
                "rationale": f"half-Kelly: {pct:.1f}% (score={score:.1f}, conf={conf:.0%})",
            }
            result.metadata["position_sizing"] = position
            result.metadata["position_pct"] = pct
        except Exception:
            pass

        if fund_mode:
            result.metadata["asset_type"] = str(getattr(context, "asset_type", "") or "fund")
            result.metadata["abstained_agents"] = abstained
            result.metadata["applicable_agents"] = sorted(
                aid for aid, r in results.items() if r.signal != SignalType.ERROR
            )
            if missing_data:
                result.metadata["fund_data_missing_agents"] = missing_data
            result.metadata["fund_basis"] = {
                "applicable_agents": result.metadata["applicable_agents"],
                "abstained_agents": abstained,
                "fields": FUND_READING_BASIS,
                "weighting": "equal, scaled by coverage (equity-fitted weights not used)",
                "adjustments": "no sector boost, no news-sentiment shift, no 10x overlay; "
                               "confidence passes the shared calibrator",
                "position_sizing": "none",
                "learning_record": False,
            }
            result.metadata["etf_findings"] = assess_etf(
                dict(getattr(context, "etf", None) or {}), lang)

        if regime_features:
            result.metadata["regime_features"] = regime_features

        if adjusted_weights:
            result.metadata["weighting"] = {
                "industry": weight_ctx.industry,
                "industry_label": weight_ctx.industry_label,
                "regime": regime,
                "participating_agents": len(adjusted_weights),
                "agent_weights": {
                    aid: round(w, 4) for aid, w in sorted(adjusted_weights.items())
                },
            }

        # 10x multi-factor overlay (company screen; not for funds)
        if not fund_mode:
            try:
                from scanner.ten_x_screener import attach_ten_x_to_consensus
                attach_ten_x_to_consensus(result, context, results)
            except Exception:
                pass

        # When all agents return neutral, the consensus is neutral with score reflecting
        # the weighted average (~5.0). This is expected behavior - it indicates the
        # committee genuinely has no strong conviction in either direction.

        # --- Low participation check ---
        # If fewer than 3 agents returned valid (non-ERROR) responses, flag
        # low confidence since the consensus is based on insufficient diversity.
        valid_results = {k: v for k, v in results.items() if v.signal != SignalType.ERROR}
        if len(valid_results) < 3:
            result.metadata["low_participation"] = True
            result.confidence = max(0.2, result.confidence)
            calibrated_confidence = result.confidence
        if valid_results and sum(
            1 for r in valid_results.values() if r.signal == SignalType.BULLISH
        ) == len(valid_results):
            result.risks.append("All agents bullish - historically this consensus often means overvaluation")
            if ctx_for_risk and hasattr(ctx_for_risk, "pe") and ctx_for_risk.pe > 30:
                result.risks.append(f"PE={ctx_for_risk.pe:.1f}, valuation elevated - consider stop-loss")

        # --- Divergence score (raw non-weighted head-counts) ---
        # Measures bull/bear disagreement independent of agent weights.
        # score=0.0 means all active agents agree; score=1.0 means 50/50 split.
        _bull_raw = sum(1 for r in valid_results.values() if r.signal == SignalType.BULLISH)
        _bear_raw = sum(1 for r in valid_results.values() if r.signal == SignalType.BEARISH)
        _neu_raw = sum(1 for r in valid_results.values() if r.signal == SignalType.NEUTRAL)
        _active_raw = _bull_raw + _bear_raw
        _div_score = round(2.0 * min(_bull_raw, _bear_raw) / _active_raw, 3) if _active_raw > 0 else 0.0
        result.metadata["divergence"] = {
            "score": _div_score,
            "bullish_count": _bull_raw,
            "bearish_count": _bear_raw,
            "neutral_count": _neu_raw,
            "total_valid": len(valid_results),
            # Requires at least 2 agents on each side to avoid 1v1 false alarms
            "is_divergent": min(_bull_raw, _bear_raw) >= 2 and _div_score >= 0.4,
        }

        # Clamp final score to valid range [0, 10]
        if not math.isfinite(result.score):
            result.score = 0.0
        else:
            result.score = max(0.0, min(10.0, result.score))
        if not math.isfinite(result.confidence):
            result.confidence = 0.2
        else:
            result.confidence = max(0.0, min(1.0, result.confidence))

        # --- Timing metadata ---
        consensus_ms = (time.perf_counter() - t0_consensus) * 1000
        logger.debug("get_consensus completed in %.1fms", consensus_ms)
        result.metadata["timing_ms"] = {
            "analysis_ms": analysis_ms,
            "consensus_ms": consensus_ms,
        }
        result.metadata["ticker"] = ticker

        # --- Calibration status annotation (C1.2) ---
        result.metadata["calibration_status"] = _calibration_status
        result.metadata["calibration"] = {
            "status": _calibration_status,
            "rolling_ic_active": bool(rolling_ic_weights),
            "sufficient_data": _calibration_status != "insufficient-data",
        }

        # v8 Phase A: auto-record predictions + check past outcomes
        # R6 groundwork (2026-07-09): fetch_market_context() never raises --
        # it tags a context data_source="none" when every provider fails
        # (_build_context_from_providers) or data_source="error" when the
        # ticker itself fails input validation before any provider is even
        # tried (confirmed both happen in practice: "none" from real
        # yfinance rate-limiting during watchlist testing, "error" from a
        # too-long/malformed ticker string). Predictions made against either
        # kind of empty context aren't real signal-conditioned judgments and
        # would quietly pollute R6's future calibration sample, so they're
        # skipped here rather than recorded. Still returned normally to the
        # caller -- only the *learning* record is suppressed, not the
        # analysis itself.
        context_is_empty = getattr(context, "data_source", None) in ("none", "error")
        if ticker:
            try:
                from augur.registry import _get_learning_engine, _check_and_record_outcomes
                le = _get_learning_engine()
                # Check if old predictions (>30d) for this ticker need outcomes
                # recorded -- unrelated to *today's* context quality, so this
                # always runs regardless of context_is_empty.
                _check_and_record_outcomes(le, ticker)
                # Record each agent's current prediction for future accuracy
                # tracking -- skipped when today's context is empty.
                # Funds never feed the learning sample (v14): the company-rule
                # personas abstain and the rest are not calibrated for funds.
                if not context_is_empty and not fund_mode:
                    with le.batch():
                        for agent_id, resp in results.items():
                            if resp.signal != SignalType.ERROR:
                                le.record_prediction(
                                    ticker, agent_id,
                                    resp.signal.value, resp.score, resp.confidence,
                                    dedupe_day=True,
                                )
            except Exception:
                pass

        return result

    @staticmethod
    def _withheld(results, applicable, abstained, context, t0_consensus, analysis_ms,
                  missing_data=()) -> AgentResponse:
        """Neutral, zero-confidence result when too few personas apply to a fund.

        No weighting, sentiment, risk veto, position sizing or learning record
        runs: there is no consensus to act on. ``score=5.0`` is only a
        placeholder; ``metadata["consensus_withheld"]`` is the source of truth,
        and every surface (CLI, dashboard, cron, bots, skills, MCP) checks it
        via ``augur.consensus_display`` instead of reading the score.
        """
        n = len(applicable)
        etf_profile = dict(getattr(context, "etf", None) or {})
        findings = []
        for aid in applicable:
            findings.extend(results[aid].key_findings)
        risks = []
        for aid in applicable:
            risks.extend(results[aid].risks)
        missing_data = list(missing_data or [])
        n_rules = len(abstained) - len(missing_data)
        lang = lang_of(context)
        reason = _t("consensus.withheld_reason", lang, n=n,
                    min_n=MIN_APPLICABLE_FOR_CONSENSUS, n_rules=n_rules)
        if missing_data:
            reason += _t("consensus.withheld_missing_data", lang, n_missing=len(missing_data))
        result = AgentResponse(
            agent_id="consensus",
            agent_name="Multi-Agent Consensus",
            signal=SignalType.NEUTRAL,
            confidence=0.0,
            score=5.0,
            reasoning=reason,
            key_findings=findings[:5],
            risks=risks[:3],
        )
        result.metadata.update({
            "consensus_withheld": True,
            "withheld_code": WITHHELD_CODE_FUND,
            "withheld_reason": reason,
            "asset_type": str(getattr(context, "asset_type", "") or "fund"),
            "applicable_agents": list(applicable),
            "abstained_agents": list(abstained),
            **({"fund_data_missing_agents": missing_data} if missing_data else {}),
            "etf_findings": assess_etf(etf_profile, lang),
            "position_pct": 0.0,
            "position_sizing": {
                "position_pct": 0.0,
                "signal": "neutral",
                "score": 5.0,
                "confidence": 0.0,
                "rationale": "consensus withheld for fund: no position sizing",
            },
            "timing_ms": {
                "analysis_ms": analysis_ms,
                "consensus_ms": (time.perf_counter() - t0_consensus) * 1000,
            },
        })
        return result

    @staticmethod
    def _withheld_no_personas(context, t0_consensus, analysis_ms,
                              ticker: str = "") -> AgentResponse:
        """No verdict when no persona took part (``withheld_code="no_personas"``)."""
        lang = lang_of(context)
        reason = _t("consensus.withheld_no_personas", lang,
                    ticker=ticker or str(getattr(context, "ticker", "") or ""))
        result = AgentResponse(
            agent_id="consensus",
            agent_name="Multi-Agent Consensus",
            signal=SignalType.NEUTRAL,
            confidence=0.0,
            score=5.0,
            reasoning=reason,
            key_findings=[],
            risks=[],
        )
        result.metadata.update({
            "consensus_withheld": True,
            "withheld_code": WITHHELD_CODE_NO_PERSONAS,
            "withheld_reason": reason,
            "ticker": ticker,
            "agent_count": 0,
            "position_pct": 0.0,
            "position_sizing": {
                "position_pct": 0.0,
                "signal": "neutral",
                "score": 5.0,
                "confidence": 0.0,
                "rationale": "consensus withheld: no persona took part",
            },
            "learning_record": False,
            "timing_ms": {
                "analysis_ms": analysis_ms,
                "consensus_ms": (time.perf_counter() - t0_consensus) * 1000,
            },
        })
        return result

    @staticmethod
    def _withheld_no_data(results, context, t0_consensus, analysis_ms,
                          ticker: str = "") -> AgentResponse:
        """No verdict when the market data could not be fetched (or only a
        bare price quote came back: the stooq fallback).

        Same contract as ``_withheld`` (placeholder ``score=5.0``, confidence
        0, ``metadata["consensus_withheld"]``) with ``withheld_code="no_data"``.
        No findings are copied from the personas (they scored all-zero
        metrics), and no weighting, risk veto, sizing or learning record runs.
        """
        if ticker:
            # Resolving >30-day-old predictions does not depend on today's
            # data; only today's (empty) reading is kept out of the record.
            try:
                from augur.registry import _check_and_record_outcomes, _get_learning_engine
                _check_and_record_outcomes(_get_learning_engine(), ticker)
            except Exception:
                pass
        lang = lang_of(context)
        source = str(getattr(context, "data_source", "") or "none")
        detail = str(getattr(context, "data_error", "") or "")
        price_only = context_is_price_only(context)
        reason = _t("consensus.withheld_price_only" if price_only else "consensus.withheld_no_data",
                    lang, ticker=str(getattr(context, "ticker", "") or ""))
        result = AgentResponse(
            agent_id="consensus",
            agent_name="Multi-Agent Consensus",
            signal=SignalType.NEUTRAL,
            confidence=0.0,
            score=5.0,
            reasoning=reason,
            key_findings=[],
            risks=[],
        )
        result.metadata.update({
            "consensus_withheld": True,
            "withheld_code": WITHHELD_CODE_NO_DATA,
            "withheld_reason": reason,
            "ticker": ticker,
            "data_source": source,
            **({"data_error": detail} if detail else {}),
            "data_quality": "price_only" if price_only else "none",
            "asset_type": str(getattr(context, "asset_type", "") or "equity"),
            "position_pct": 0.0,
            "position_sizing": {
                "position_pct": 0.0,
                "signal": "neutral",
                "score": 5.0,
                "confidence": 0.0,
                "rationale": "consensus withheld: no market data",
            },
            "learning_record": False,
            "timing_ms": {
                "analysis_ms": analysis_ms,
                "consensus_ms": (time.perf_counter() - t0_consensus) * 1000,
            },
        })
        return result

    @staticmethod
    def _normalize_coverage_confidence(coverage: float) -> float:
        """Clamp model applicability weight to a finite [0, 1] range."""
        if isinstance(coverage, bool) or not isinstance(coverage, (int, float)):
            return 1.0
        if not math.isfinite(coverage):
            return 1.0
        return max(0.0, min(1.0, float(coverage)))


def _check_calibration_status() -> str:
    """Check the persisted calibration status for the rolling-IC blend.

    Looks for an OOS evaluation result saved by the harness.  Returns one
    of the CalibrationStatus values as a string: "raw", "experimental",
    "validated-calibrated", or "insufficient-data".

    This is deliberately lightweight — it reads a small JSON file rather
    than running the full OOS harness on every consensus call.
    """
    try:
        from augur.consensus.paths import load_feedback_json
        oos_data = load_feedback_json("oos_evaluation.json")
        if not oos_data:
            return "raw"
        return oos_data.get("calibration_status", "raw")
    except Exception:
        return "raw"
