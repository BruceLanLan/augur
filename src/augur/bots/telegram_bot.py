# -*- coding: utf-8 -*-
"""
augur.bots.telegram_bot - Telegram Bot for Augur multi-agent analysis

Commands:
  /analyze TICKER [pe=X roe=X ...] - Run full consensus analysis
  /ask PERSONA_ID question - Ask a specific investor persona
  /consensus TICKER - 18-agent consensus report
  /personas - List all available personas
  /help - Show help

Also responds to natural language messages with @persona mentions.

Environment variables:
  TELEGRAM_TOKEN - Bot token from BotFather
  AUGUR_DEFAULT_MODEL - Optional, override default model
"""

import os
import re
from typing import Optional, Dict
from augur.bots.utils import (
    bot_lang,
    localize_context,
    persona_name,
    persona_philosophy,
    signal_labels,
)
from augur.consensus_display import (
    consensus_withheld,
    display_confidence,
    display_persona_score,
    display_score,
    display_signal,
)
from augur.i18n import Translator

#: ``AUGUR_TELEGRAM_LANG`` > ``AUGUR_LANG`` > zh (augur.bots.utils.bot_lang)
_BOT = "telegram"

# Signal emoji mapping
SIGNAL_EMOJI = {
    "bullish": "\U0001f7e2",   # green circle
    "neutral": "\U0001f7e1",   # yellow circle
    "bearish": "\U0001f534",   # red circle
    "error": "\u26a0\ufe0f",   # warning
}

# zh labels; other languages come from augur/locales/bots.py (signal_labels).
SIGNAL_CN = {
    "bullish": "看多",
    "neutral": "中性",
    "bearish": "看空",
    "error": "错误",
}

# Agent emoji mapping
AGENT_EMOJI = {
    "buffett": "\U0001f3e6",
    "graham": "\U0001f4d0",
    "lynch": "\U0001f680",
    "dalio": "\U0001f310",
    "munger": "\U0001f9e0",
    "soros": "\U0001f504",
    "marks": "\U0001f4c9",
    "cathie_wood": "\U0001f4a1",
    "fisher": "\U0001f52c",
    "arps": "\U0001f947",
    "aschenbrenner": "\U0001f916",
    "dayu": "\u20bf",
    "thiel": "\U0001f3e2",
    "duan_yongping": "\U0001f3af",
    "zhang_lei": "\U0001f30f",
    "li_lu": "\U0001f3d4\ufe0f",
    "dan_bin": "\U0001fad6",
    "serenity": "\U0001f52d",  # telescope
}

# Persona name mapping for @mention detection
PERSONA_MENTIONS = {
    "巴菲特": "buffett",
    "buffett": "buffett",
    "格雷厄姆": "graham",
    "graham": "graham",
    "林奇": "lynch",
    "lynch": "lynch",
    "达利欧": "dalio",
    "dalio": "dalio",
    "芒格": "munger",
    "munger": "munger",
    "索罗斯": "soros",
    "soros": "soros",
    "马克斯": "marks",
    "marks": "marks",
    "伍德": "cathie_wood",
    "cathie_wood": "cathie_wood",
    "费雪": "fisher",
    "fisher": "fisher",
    "段永平": "duan_yongping",
    "duan_yongping": "duan_yongping",
    "张磊": "zhang_lei",
    "zhang_lei": "zhang_lei",
    "李录": "li_lu",
    "li_lu": "li_lu",
    "但斌": "dan_bin",
    "dan_bin": "dan_bin",
    "大宇": "dayu",
    "dayu": "dayu",
    "蒂尔": "thiel",
    "thiel": "thiel",
    "aschenbrenner": "aschenbrenner",
    "serenity": "serenity",
    "arps": "arps",
}


def _parse_metrics(args: list) -> Dict[str, float]:
    """Parse key=value metric pairs from command arguments."""
    metrics = {}
    for arg in args:
        if "=" in arg:
            key, val = arg.split("=", 1)
            try:
                metrics[key.strip().lower()] = float(val.strip())
            except ValueError:
                pass
    return metrics


def _extract_ticker(text: str) -> Optional[str]:
    """Extract ticker symbol from text, filtering out common stop words."""
    from augur.bots.utils import extract_ticker
    return extract_ticker(text)


def _build_market_context(ticker: str, metrics: Dict[str, float], lang: Optional[str] = None):
    """Build MarketContext from ticker and parsed metrics.

    If no metrics provided, auto-fetches from yfinance. The context carries
    the bot language so persona text matches the bot's labels.
    """
    from augur.personas.base import MarketContext

    lang = bot_lang(_BOT, lang)
    # Auto-fetch when no metrics given
    if not metrics:
        try:
            from augur.data import fetch_market_context
            return localize_context(fetch_market_context(ticker), lang)
        except Exception:
            pass  # fallback to empty context

    field_map = {
        "pe": "pe",
        "pb": "pb",
        "ps": "ps",
        "roe": "roe",
        "roa": "roa",
        "gross_margins": "gross_margins",
        "gm": "gross_margins",
        "revenue_growth": "revenue_growth",
        "rg": "revenue_growth",
        "debt_ratio": "debt_ratio",
        "dr": "debt_ratio",
        "fcf": "fcf",
        "market_cap": "market_cap",
        "mc": "market_cap",
        "price": "price",
        "sector": "sector",
        "industry": "industry",
    }

    kwargs = {"ticker": ticker.upper()}
    for key, val in metrics.items():
        field_name = field_map.get(key, key)
        kwargs[field_name] = val
    kwargs["lang"] = lang

    return MarketContext(**kwargs)


def format_consensus_message(ticker: str, consensus, results: dict, lang: Optional[str] = None) -> str:
    """Format consensus results as a Telegram message with emoji."""
    lang = bot_lang(_BOT, lang)
    _ = Translator(lang, "bots")
    labels = signal_labels(lang)
    signal_emoji = ("" if consensus_withheld(consensus) else SIGNAL_EMOJI.get(consensus.signal.value, ""))
    signal_cn = display_signal(consensus, labels)

    lines = [
        f"\U0001f989 Augur {_('consensus_analysis')} \u2014 {ticker.upper()}",
        "",
        f"\U0001f4ca {_('signal')}: {signal_emoji} {signal_cn.upper()}",
        f"\u2b50 {_('score')}: {display_score(consensus)}",
        f"\U0001f3af {_('confidence')}: {display_confidence(consensus)}",
        "",
        f"\u2501\u2501\u2501 {_('agent_breakdown')} \u2501\u2501\u2501",
    ]

    for agent_id, result in results.items():
        if result.signal.value == "error":
            continue
        emoji = AGENT_EMOJI.get(agent_id, "\U0001f464")
        signal_cn_agent = labels.get(result.signal.value, result.signal.value)
        name = result.agent_name[:12]
        lines.append(
            f"{emoji} {name:<12s} | {signal_cn_agent} | {display_persona_score(result)}"
        )

    if consensus.key_findings:
        lines.append("")
        lines.append(f"\U0001f4cb {_('key_findings')}:")
        for finding in consensus.key_findings[:5]:
            lines.append(f"\u2022 {finding}")

    if consensus.risks:
        lines.append("")
        lines.append(f"\u26a0\ufe0f {_('risks')}:")
        for risk in consensus.risks[:3]:
            lines.append(f"\u2022 {risk}")

    return "\n".join(lines)


def format_single_agent_message(ticker: str, result, lang: Optional[str] = None) -> str:
    """Format a single agent response as a Telegram message."""
    lang = bot_lang(_BOT, lang)
    _ = Translator(lang, "bots")
    signal_emoji = SIGNAL_EMOJI.get(result.signal.value, "")
    signal_cn = signal_labels(lang).get(result.signal.value, result.signal.value)
    emoji = AGENT_EMOJI.get(result.agent_id, "\U0001f464")

    lines = [
        f"{emoji} {result.agent_name} {_('analysis')} \u2014 {ticker.upper()}",
        "",
        f"\U0001f4ca {_('signal')}: {signal_emoji} {signal_cn.upper()}",
        f"\u2b50 {_('score')}: {display_persona_score(result)}",
        f"\U0001f3af {_('confidence')}: {result.confidence:.0%}",
        "",
        f"\U0001f4dd {_('reasoning')}:",
        result.reasoning[:500],
    ]

    if result.key_findings:
        lines.append("")
        lines.append(f"\U0001f4cb {_('key_findings')}:")
        for finding in result.key_findings[:5]:
            lines.append(f"\u2022 {finding}")

    if result.risks:
        lines.append("")
        lines.append(f"\u26a0\ufe0f {_('risks')}:")
        for risk in result.risks[:3]:
            lines.append(f"\u2022 {risk}")

    return "\n".join(lines)


def help_text(lang: Optional[str] = None) -> str:
    """/help reply (Markdown)."""
    return Translator(bot_lang(_BOT, lang), "bots")("tg_help")


def personas_text(lang: Optional[str] = None) -> str:
    """/personas reply (Markdown)."""
    from augur.registry import AgentRegistry

    lang = bot_lang(_BOT, lang)
    agents = AgentRegistry().get_all()
    _ = Translator(lang, "bots")
    lines = [f"\U0001f989 *{_('available_masters', n=len(agents))}*\n"]
    for agent in agents:
        emoji = AGENT_EMOJI.get(agent.agent_id, "\U0001f464")
        philosophy = ", ".join(persona_philosophy(agent, lang)[:2]) if agent.philosophy else ""
        lines.append(f"{emoji} `{agent.agent_id}` - {persona_name(agent, lang)}")
        if philosophy:
            lines.append(f"   _{philosophy}_")
    return "\n".join(lines)


def run_telegram_bot(token: Optional[str] = None):
    """Start the Telegram bot.

    Args:
        token: Telegram bot token. If not provided, reads from TELEGRAM_TOKEN env var.
    """
    token = token or os.environ.get("TELEGRAM_TOKEN")
    if not token:
        print("Error: TELEGRAM_TOKEN environment variable is not set.")
        print("")
        print("To get a token:")
        print("  1. Open Telegram and search for @BotFather")
        print("  2. Send /newbot and follow the instructions")
        print("  3. Copy the token and set it:")
        print("     export TELEGRAM_TOKEN='your-token-here'")
        print("")
        print("Then run: augur telegram")
        raise SystemExit(1)

    try:
        from telegram import Update
        from telegram.ext import (
            Application,
            CommandHandler,
            MessageHandler,
            filters,
            ContextTypes,
        )
    except ImportError:
        print("Error: python-telegram-bot is not installed.")
        print("Install it with: pip install 'augur-agents[telegram]'")
        print("  or: pip install python-telegram-bot>=20.0")
        raise SystemExit(1)

    # --- Handler functions ---

    lang = bot_lang(_BOT)
    _ = Translator(lang, "bots")

    async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command."""
        await update.message.reply_text(help_text(lang), parse_mode="Markdown")

    async def personas_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /personas command."""
        await update.message.reply_text(personas_text(lang), parse_mode="Markdown")

    async def analyze_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /analyze TICKER [pe=X roe=X ...] command."""
        if not context.args:
            await update.message.reply_text(_("tg_analyze_usage"), parse_mode="Markdown")
            return

        ticker = context.args[0].upper()
        metrics = _parse_metrics(context.args[1:])

        await update.message.reply_text(_("tg_analyzing", ticker=ticker))

        try:
            from augur.registry import AgentRegistry, DecisionCoordinator

            market_ctx = _build_market_context(ticker, metrics, lang)
            registry = AgentRegistry()
            coordinator = DecisionCoordinator(registry)

            results = coordinator.analyze_with_all(market_ctx)
            consensus = coordinator.get_consensus(results, ticker=ticker, context=market_ctx)

            message = format_consensus_message(ticker, consensus, results, lang)
            await update.message.reply_text(message)
        except Exception as e:
            await update.message.reply_text(_("analysis_failed", error=e))

    async def consensus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /consensus TICKER command (alias for /analyze)."""
        await analyze_command(update, context)

    async def ask_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /ask PERSONA_ID question command."""
        if len(context.args) < 2:
            await update.message.reply_text(_("tg_ask_usage"), parse_mode="Markdown")
            return

        persona_id = context.args[0].lower()
        question = " ".join(context.args[1:])

        # Try to extract ticker from question
        ticker = _extract_ticker(question) or "UNKNOWN"

        # Parse any metrics from question
        metrics = _parse_metrics(context.args[1:])

        from augur.registry import AgentRegistry

        registry = AgentRegistry()
        agent = registry.get(persona_id)

        if not agent:
            # Check PERSONA_MENTIONS mapping
            persona_id = PERSONA_MENTIONS.get(persona_id, persona_id)
            agent = registry.get(persona_id)

        if not agent:
            available = ", ".join(f"`{a.agent_id}`" for a in registry.get_all()[:10])
            await update.message.reply_text(
                _("tg_persona_not_found", name=context.args[0], available=available),
                parse_mode="Markdown",
            )
            return

        await update.message.reply_text(_("tg_asking", name=persona_name(agent, lang)))

        try:
            market_ctx = _build_market_context(ticker, metrics, lang)
            result = agent.analyze(market_ctx)
            message = format_single_agent_message(ticker, result, lang)
            await update.message.reply_text(message)
        except Exception as e:
            await update.message.reply_text(_("analysis_failed", error=e))

    async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle natural language messages with @persona mentions."""
        text = update.message.text or ""

        # Detect @persona mention pattern
        mention_match = re.search(r"@(\S+)", text)
        if not mention_match:
            return

        mention = mention_match.group(1).lower()
        persona_id = PERSONA_MENTIONS.get(mention)

        if not persona_id:
            return

        # Extract the rest as question
        question = re.sub(r"@\S+", "", text).strip()
        ticker = _extract_ticker(question) or "UNKNOWN"

        metrics = _parse_metrics(question.split())

        try:
            from augur.registry import AgentRegistry

            registry = AgentRegistry()
            agent = registry.get(persona_id)

            if not agent:
                return

            await update.message.reply_text(_("tg_asking", name=persona_name(agent, lang)))

            market_ctx = _build_market_context(ticker, metrics, lang)
            result = agent.analyze(market_ctx)
            message = format_single_agent_message(ticker, result, lang)
            await update.message.reply_text(message)
        except Exception as e:
            err_msg = str(e).split('\n', 1)[0][:100]
            await update.message.reply_text(_("analysis_failed", error=err_msg))

    # --- Build application ---
    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("start", help_command))
    app.add_handler(CommandHandler("personas", personas_command))
    app.add_handler(CommandHandler("analyze", analyze_command))
    app.add_handler(CommandHandler("consensus", consensus_command))
    app.add_handler(CommandHandler("ask", ask_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("\U0001f989 Augur Telegram Bot started!")
    print("Send /help to the bot to see available commands.")
    app.run_polling()
