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
