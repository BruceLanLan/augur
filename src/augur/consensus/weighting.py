# -*- coding: utf-8 -*-
"""Industry weighting inputs for consensus (regime is detected, not weighted)."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from augur.consensus.industry_matrix import detect_industry, get_industry_multipliers
from augur.consensus.macro_features import fetch_macro_features
from augur.consensus.paths import load_feedback_json


@dataclass
class ConsensusWeightContext:
    """Resolved weighting inputs for ``get_consensus``.

    ``weights`` holds industry *multipliers* relative to 1.0 (v15; agents not
    listed get 1.0), not normalised weights. See docs/CONSENSUS_SCORING.md.
    """

    weights: Dict[str, float] = field(default_factory=dict)
    industry: str = "general"
    industry_label: str = "General"
    regime: Optional[str] = None
    regime_features: Dict[str, Any] = field(default_factory=dict)


def build_consensus_weights(
    ticker: str = "",
    date_str: Optional[str] = None,
    context: Any = None,
    *,
    as_of: bool = False,
    regime_features: Optional[Dict[str, Any]] = None,
) -> ConsensusWeightContext:
    """Industry multipliers plus the detected market regime for consensus scoring.

    The regime is detected for display (the reasoning note) and the risk
    manager only. v15 removed the regime *router*: its multiplier tables were
    empty for every regime since v10.6 (no validated tilt, see
    ``regime_weights``), so the 65/35 blend it fed was a no-op.

    ``as_of=True`` (time machine replays): the industry comes from the
    context alone (no live sector lookup) and the shipped default industry
    matrix is used, not a trained ``industry_matrix.json``.
    ``regime_features`` short-circuits the macro fetch when the caller
    already has ``fetch_macro_features(date_str)``.
    """
    out = ConsensusWeightContext()

    if ticker or context is not None:
        industry, label = detect_industry(ticker, context=context, live_lookup=not as_of)
        out.industry = industry
        out.industry_label = label
        trained = {} if as_of else load_feedback_json("industry_matrix.json")
        out.weights = get_industry_multipliers(industry, trained)

    out.regime_features = (dict(regime_features) if regime_features is not None
                           else fetch_macro_features(date_str))
    out.regime = out.regime_features.get("regime") or "SIDEWAYS"
    return out


def restrict_weights_to_agents(
    weights: Dict[str, float],
    agent_ids: List[str],
) -> Dict[str, float]:
    """Keep weights for participating agents only and renormalize to sum 1."""
    if not agent_ids:
        return {}
    if not weights:
        n = len(agent_ids)
        return {aid: 1.0 / n for aid in agent_ids}
    restricted = {aid: weights[aid] for aid in agent_ids if aid in weights}
    if not restricted:
        n = len(agent_ids)
        return {aid: 1.0 / n for aid in agent_ids}
    total = sum(restricted.values())
    if total <= 0:
        n = len(agent_ids)
        return {aid: 1.0 / n for aid in agent_ids}
    return {aid: v / total for aid, v in restricted.items()}


def load_global_consensus_weights() -> Dict[str, float]:
    """Load optional global per-agent weights from ``feedback/weights.json``."""
    data = load_feedback_json("weights.json")
    weights = data.get("consensus_weights", data)
    if not isinstance(weights, dict):
        return {}
    return {str(k): float(v) for k, v in weights.items() if isinstance(v, (int, float))}
