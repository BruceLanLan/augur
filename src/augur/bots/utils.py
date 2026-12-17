# -*- coding: utf-8 -*-
"""
Shared utilities for Augur bot integrations.

Common helpers for ticker extraction, metric parsing, and validation
used across Telegram, Slack, WeChat, and Lark bots.
"""

import re
from typing import Optional, Dict


# Common stop words that match [A-Z]{1,5} but are not tickers
STOP_WORDS = frozenset({
    'I', 'A', 'IT', 'AT', 'AM', 'AN', 'AS', 'BE', 'BY', 'DO', 'GO',
    'IF', 'IN', 'IS', 'ME', 'MY', 'NO', 'OF', 'ON', 'OR', 'SO', 'TO',
    'UP', 'US', 'WE', 'HE', 'OK', 'THE', 'AND', 'BUT', 'FOR', 'NOT',
    'YOU', 'CAN', 'HER', 'WAS', 'ONE', 'OUR', 'OUT',
})


def extract_ticker(text: str) -> Optional[str]:
    """Extract ticker symbol from text, filtering out common stop words.

    Finds the first 2-5 character uppercase word that is not a common
    English stop word. Single-character matches are skipped entirely.

    Args:
        text: Input text to search for ticker symbols.

    Returns:
        Extracted ticker symbol or None if not found.
    """
    # Find all potential ticker matches (2-5 uppercase letters)
    candidates = re.findall(r'\b([A-Z]{2,5})\b', text.upper())
    for candidate in candidates:
        if candidate not in STOP_WORDS:
            return candidate
    return None


def parse_metrics(text: str) -> Dict[str, float]:
    """Parse key=value metric pairs from text.

    Shared across all bots for consistent metric extraction.

    Args:
        text: Input text containing key=value pairs.

    Returns:
        Dictionary mapping metric names to float values.
    """
    metrics = {}
    for match in re.finditer(r"(\w+)=([\d.]+)", text):
        key = match.group(1).strip().lower()
        try:
            metrics[key] = float(match.group(2))
        except ValueError:
            pass
    return metrics


# ---------------------------------------------------------------- v14.3 i18n

def bot_lang(bot: str, explicit: Optional[str] = None) -> str:
    """Language of a bot's replies and of the analysis it runs.

    explicit > ``AUGUR_<BOT>_LANG`` (e.g. ``AUGUR_TELEGRAM_LANG``) >
    ``AUGUR_LANG`` > zh. Every bot, WeChat included, stays Chinese unless
    one of these is set.
    """
    import os

    from augur.i18n import normalize_lang, resolve_lang
    return (normalize_lang(explicit)
            or normalize_lang(os.environ.get(f"AUGUR_{bot.upper()}_LANG"))
            or resolve_lang())


def signal_labels(lang: str) -> Dict[str, str]:
    """bullish / neutral / bearish / error labels for ``lang`` (bots.signal_*)."""
    from augur.i18n import t
    return {s: t(f"bots.signal_{s}", lang) for s in ("bullish", "neutral", "bearish", "error")}


def persona_signal_label(result, labels: Dict[str, str], lang: Optional[str] = None) -> str:
    """Signal label of one persona: "abstain" when it abstained (its 5.0 /
    neutral is a placeholder, not a vote), else ``labels[signal]``."""
    from augur.consensus_display import persona_abstained
    if persona_abstained(result):
        from augur.i18n import t
        return t("bots.signal_abstain", lang)
    value = result.signal.value
    return labels.get(value, value)


def split_bot_results(results: dict):
    """``(voting, abstained)`` for a bot's persona breakdown.

    ``voting`` is ``[(agent_id, result)]`` of personas that gave a reading
    (errors dropped); ``abstained`` is the abstainers' result objects. Bots
    list the voting personas one per row and the abstainers on one line, so
    a fund never shows a column of "Neutral | N/A" rows.
    """
    from augur.consensus_display import persona_abstained
    voting, abstained = [], []
    for aid, r in (results or {}).items():
        if r.signal.value == "error":
            continue
        (abstained if persona_abstained(r) else voting).append((aid, r))
    return voting, [r for _aid, r in abstained]


def abstained_line(abstained: list, lang: Optional[str] = None, width: int = 12) -> str:
    """One line naming the abstaining personas (not counted in the vote);
    empty when there are none."""
    if not abstained:
        return ""
    from augur.i18n import t
    from augur.persona_names import name_of
    names = ", ".join(str(name_of(r, lang) or getattr(r, "agent_id", ""))[:width]
                      for r in abstained)
    return t("bots.abstained_line", lang, n=len(abstained), names=names)


def localize_context(ctx, lang: str):
    """Copy of ``ctx`` in ``lang`` (the fetch cache may share the object)."""
    from augur.i18n import with_lang
    return with_lang(ctx, lang)


def persona_name(agent, lang: str) -> str:
    """Persona name for a bot listing: ``agent.name`` in zh, else the
    catalog name (Chinese-named masters have an English one)."""
    if lang != "zh" and hasattr(agent, "display_name"):
        return agent.display_name(lang)
    return agent.name


def persona_philosophy(agent, lang: str) -> list:
    if lang != "zh" and hasattr(agent, "philosophy_text"):
        return agent.philosophy_text(lang)
    return list(agent.philosophy or [])


# ---------------------------------------------------------------- v14.5.2 analysis

#: Short metric names the bots accept (``gm=0.4 mc=300``).
METRIC_ALIASES = {
    "gm": "gross_margins",
    "rg": "revenue_growth",
    "dr": "debt_ratio",
    "mc": "market_cap",
}


def build_bot_context(bot: str, ticker: str, metrics: Optional[Dict[str, float]],
                      lang: Optional[str] = None):
    """Context for a bot request: fetched like the CLI when no metrics are
    given (tagged "none" when the fetch fails), manual otherwise. Never an
    untagged empty context."""
    from augur.context_builder import build_context
    return build_context(ticker, metrics, bot_lang(bot, lang), field_map=METRIC_ALIASES)


def run_bot_consensus(bot: str, ticker: str, metrics: Optional[Dict[str, float]],
                      lang: Optional[str] = None):
    """``(ctx, results, consensus)`` for a bot's consensus command.

    Goes through the coordinator, so a context without data runs no persona
    and the consensus comes back withheld (``withheld_code="no_data"``).
    """
    from augur.registry import AgentRegistry, DecisionCoordinator

    ctx = build_bot_context(bot, ticker, metrics, lang)
    coordinator = DecisionCoordinator(AgentRegistry())
    results = coordinator.analyze_with_all(ctx)
    consensus = coordinator.get_consensus(results, ticker=ctx.ticker, context=ctx)
    return ctx, results, consensus


def run_bot_persona(bot: str, agent_id: str, ticker: str,
                    metrics: Optional[Dict[str, float]], lang: Optional[str] = None):
    """``(ctx, result_or_None, withheld_consensus_or_None)`` for one persona.

    ``result`` is None when the context has no data; the second value then
    is the withheld consensus whose reason the bot shows instead.
    """
    from augur.registry import AgentRegistry, DecisionCoordinator

    ctx = build_bot_context(bot, ticker, metrics, lang)
    coordinator = DecisionCoordinator(AgentRegistry())
    results = coordinator.analyze_selected(ctx, [agent_id])
    if agent_id in results:
        return ctx, results[agent_id], None
    return ctx, None, coordinator.get_consensus(results, ticker=ctx.ticker, context=ctx)


def withheld_text(ticker: str, consensus) -> str:
    """One-line bot reply for a withheld consensus: signal label + reason."""
    from augur.consensus_display import display_signal, withheld_reason
    return f"{ticker.upper()}: {display_signal(consensus)}\n{withheld_reason(consensus)}"
