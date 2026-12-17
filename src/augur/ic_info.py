# -*- coding: utf-8 -*-
"""augur.ic_info - when a persona's IC carries no information (v15).

A persona whose score never changes over the records has no ranking, so its
rank IC is undefined; ``Backtester._rank_correlation`` returns 0.0 for it,
which used to be printed as a measured "IC 0.0000". Surfaces use
``constant_score_agents`` to show "no information" (CLI) or ``null`` (API)
instead, like ``augur eval personas``.
"""

from typing import Any, Dict, Iterable, List, Set

#: Text shown in place of an IC that could not be measured.
NO_INFORMATION = "no information"


def constant_score_agents(records: Iterable[Any], tol: float = 1e-9) -> Set[str]:
    """Agent ids whose score is the same on every record (or with < 3
    records, too few to rank)."""
    by_agent: Dict[str, List[float]] = {}
    for r in records:
        aid = getattr(r, "agent_id", None)
        if aid is None and isinstance(r, dict):
            aid = r.get("agent_id")
        score = getattr(r, "score", None)
        if score is None and isinstance(r, dict):
            score = r.get("score")
        try:
            by_agent.setdefault(str(aid), []).append(float(score))
        except (TypeError, ValueError):
            continue
    return {aid for aid, scores in by_agent.items()
            if len(scores) < 3 or max(scores) - min(scores) < tol}
