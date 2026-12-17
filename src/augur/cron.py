# -*- coding: utf-8 -*-
"""
augur.cron - Scheduled watchlist analysis

Reads watchlist from ~/.augur/watchlist.yaml, runs consensus analysis
on all tickers, and sends results to configured notification channels.

Configuration (~/.augur/watchlist.yaml):
  watchlist:
    - ticker: AAPL
      pe: 32
      roe: 0.55
      gross_margins: 0.46
    - ticker: NVDA
      pe: 45
      roe: 0.85

  schedule:
    cron: "0 9 * * 1-5"
    timezone: "Asia/Shanghai"

  notifications:
    telegram:
      enabled: true
      chat_id: "YOUR_CHAT_ID"
      token: "YOUR_BOT_TOKEN"
    slack:
      enabled: true
      channel: "#investment-signals"
      token: "xoxb-YOUR-BOT-TOKEN"
    wechat:
      enabled: true
      webhook_url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx"
    lark:
      enabled: true
      webhook_url: "https://open.feishu.cn/open-apis/bot/v2/hook/xxx"
    alert_threshold: 3

CLI commands:
  augur cron run        - Run watchlist analysis once
  augur cron start      - Start scheduler daemon
  augur watchlist add   - Add ticker to watchlist
  augur watchlist show  - Show current watchlist
"""

import copy
import logging
import os
import time
from typing import Dict, List, Optional, Any

import yaml
from augur.cli_format import plural

logger = logging.getLogger(__name__)

from augur.consensus_display import (
    consensus_record,
    consensus_withheld,
    display_score,
    display_signal,
)
from augur.data_dir import get_data_dir

WATCHLIST_PATH = get_data_dir() / "watchlist.yaml"

# Delay between watchlist tickers in run_watchlist_analysis(), to avoid
# tripping yfinance's rate limit on a watchlist with more than a handful of
# tickers -- confirmed real (2026-07-09): a 13-ticker watchlist run back to
# back with no delay hit "Too Many Requests" on yfinance for 9 of 13
# tickers, and the stooq fallback provider was independently down (its
# quote-CSV endpoint now 404s for every ticker, confirmed via direct curl --
# an external breakage, not an augur bug) so those 9 tickers silently fell
# back to an empty MarketContext instead of erroring loudly. Configurable via
# AUGUR_WATCHLIST_FETCH_DELAY (seconds); tests set this to 0.
_WATCHLIST_FETCH_DELAY_SECONDS = float(os.environ.get("AUGUR_WATCHLIST_FETCH_DELAY", "3.0") or "3.0")

DEFAULT_CONFIG = {
    "watchlist": [],
    "schedule": {
        "cron": "0 9 * * 1-5",
        "timezone": "Asia/Shanghai",
    },
    "notifications": {
        "telegram": {
            "enabled": False,
            "chat_id": "",
            "token": "",
        },
        "slack": {
            "enabled": False,
            "channel": "",
            "token": "",
        },
        "wechat": {
            "enabled": False,
            "webhook_url": "",
        },
        "lark": {
            "enabled": False,
            "webhook_url": "",
        },
        "alert_threshold": 3,
    },
}


def _ensure_config_dir():
    """Ensure ~/.augur/ directory exists."""
    WATCHLIST_PATH.parent.mkdir(parents=True, exist_ok=True)


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base, preserving nested defaults."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_watchlist() -> dict:
    """Load watchlist configuration from ~/.augur/watchlist.yaml."""
    # Deep-copy the defaults: _deep_merge copies one level, so the default
    # "watchlist" list was shared and add_to_watchlist appended to it, leaking
    # tickers into every later watchlist created in the same process.
    if not WATCHLIST_PATH.exists():
        return _deep_merge(copy.deepcopy(DEFAULT_CONFIG), {})

    with open(WATCHLIST_PATH, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    # Deep merge with defaults to preserve nested settings
    merged = _deep_merge(copy.deepcopy(DEFAULT_CONFIG), config)
    return merged


def save_watchlist(config: dict) -> None:
    """Save watchlist configuration to ~/.augur/watchlist.yaml."""
    _ensure_config_dir()
    with open(WATCHLIST_PATH, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)


def add_to_watchlist(ticker: str, metrics: Optional[Dict[str, float]] = None) -> dict:
    """Add a ticker to the watchlist.

    Args:
        ticker: Stock ticker symbol
        metrics: Optional dict of metrics (pe, roe, gross_margins, etc.)
    """
    config = load_watchlist()
    watchlist = config.get("watchlist", [])

    # Check if ticker already exists
    for item in watchlist:
        if item.get("ticker", "").upper() == ticker.upper():
            # Update existing entry
            if metrics:
                item.update(metrics)
            save_watchlist(config)
            return config

    # Add new entry
    entry = {"ticker": ticker.upper()}
    if metrics:
        entry.update(metrics)
    watchlist.append(entry)
    config["watchlist"] = watchlist

    save_watchlist(config)
    return config


def remove_from_watchlist(ticker: str) -> bool:
    """Remove a ticker from the watchlist."""
    config = load_watchlist()
    watchlist = config.get("watchlist", [])

    original_len = len(watchlist)
    watchlist = [w for w in watchlist if w.get("ticker", "").upper() != ticker.upper()]

    if len(watchlist) == original_len:
        return False

    config["watchlist"] = watchlist
    save_watchlist(config)
    return True


def record_last_signal(item: dict, consensus: Any, score: Optional[float] = None) -> None:
    """Store a run's result on a watchlist entry (``last_signal``,
    ``last_score``, ``last_withheld``, ``last_run``).

    Shared by ``augur cron run`` and the dashboard's watchlist run (v15:
    cron used to leave July's values in place).
    """
    from datetime import datetime, timezone

    from augur.consensus_display import consensus_withheld

    withheld = consensus_withheld(consensus)
    item["last_signal"] = consensus.signal.value
    item["last_score"] = (round(float(consensus.score), 2) if score is None else score)
    if withheld:
        item["last_withheld"] = True
        item["last_score"] = None
    else:
        item.pop("last_withheld", None)
    item["last_run"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + "Z"


def run_watchlist_analysis() -> List[Dict[str, Any]]:
    """Run consensus analysis on all watchlist tickers.

    Returns:
        List of analysis results with ticker, consensus, and individual results.
    """
    from augur.personas.base import MarketContext
    from augur.registry import AgentRegistry, DecisionCoordinator

    try:
        from augur.bots.telegram_bot import format_consensus_message
    except ImportError:
        def format_consensus_message(ticker, consensus, results):
            """Fallback formatter when telegram_bot is not available."""
            return (f"[Augur] {ticker}: {display_signal(consensus)} "
                    f"({display_score(consensus)}) - {plural(len(results), 'agent')} analyzed")

    config = load_watchlist()
    watchlist = config.get("watchlist", [])

    if not watchlist:
        print("Watchlist is empty. Add tickers with: augur watchlist add TICKER")
        return []

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)
    all_results = []
    updated = False

    for i, item in enumerate(watchlist):
        ticker = item.get("ticker", "")
        if not ticker:
            continue

        if i > 0 and _WATCHLIST_FETCH_DELAY_SECONDS > 0:
            time.sleep(_WATCHLIST_FETCH_DELAY_SECONDS)

        print(f"Analyzing {ticker}...")

        # Manual overrides from watchlist.yaml (user-pinned values win over live data)
        manual_overrides = {}
        for key in ["pe", "pb", "roe", "gross_margins", "revenue_growth",
                    "debt_ratio", "fcf", "market_cap", "price"]:
            if key in item:
                manual_overrides[key] = item[key]

        try:
            # Live-base + manual-override: fetch live data, then apply any
            # user-pinned watchlist metrics on top so analyst-entered values win.
            try:
                from augur.data import fetch_market_context
                import copy
                # Copy: the fetch cache shares this context.
                ctx = copy.copy(fetch_market_context(ticker))
                for key, val in manual_overrides.items():
                    setattr(ctx, key, val)
                if manual_overrides and getattr(ctx, "data_source", None) in ("none", "error"):
                    # The pinned metrics are the only data; analyse them
                    # rather than withholding as "no data" (v14.5).
                    ctx.data_source = "manual"
            except Exception as _fetch_err:
                logger.warning(
                    "Live data fetch failed for %s: %s; falling back to manual metrics",
                    ticker, _fetch_err,
                )
                from augur.consensus_display import canonical_ticker
                ctx_kwargs = {"ticker": canonical_ticker(ticker), **manual_overrides}
                ctx = MarketContext(**ctx_kwargs)
                if not manual_overrides:
                    # No live data AND no user-pinned metrics -- genuinely
                    # empty, same as fetch_market_context()'s own internal
                    # data_source="none" fallback. Tag it the same way so
                    # ConsensusEngine.compute() skips persisting a prediction
                    # against it (see engine.py's R6 groundwork comment).
                    setattr(ctx, "data_source", "none")

            ticker = ctx.ticker or ticker  # canonical: 600519 -> 600519.SS
            results = coordinator.analyze_with_all(ctx)
            consensus = coordinator.get_consensus(results, ticker=ticker, context=ctx)

            analysis = {
                "ticker": ticker,
                "consensus": consensus,
                "results": results,
                "message": format_consensus_message(ticker, consensus, results),
            }
            all_results.append(analysis)
            try:
                record_last_signal(item, consensus)
                updated = True
            except Exception as _last_err:
                logger.warning("Could not record last signal for %s: %s", ticker, _last_err)

            # Persist to history so Dashboard calendar/heatmap can show cron runs
            try:
                from augur.history import save_analysis
                save_analysis(ticker, {
                    "consensus": {
                        **consensus_record(consensus, score_digits=2, confidence_digits=3),
                        "key_findings": (consensus.key_findings or [])[:3],
                    },
                    "agent_count": len(results),
                    "source": "cron",
                })
            except Exception as _hist_err:
                logger.warning("Failed to save history for %s: %s", ticker, _hist_err)

            print(f"  {ticker}: {display_signal(consensus)} ({display_score(consensus)})")
        except Exception as e:
            logger.error("Error analyzing %s: %s", ticker, e)
            continue

    if updated:
        try:
            save_watchlist(config)
        except Exception as e:  # never break the run over the bookkeeping
            logger.warning("Could not save watchlist last_signal: %s", e)

    # Send notifications
    _send_notifications(config, all_results)

    # Sweep every ticker with unresolved LearningEngine predictions (not
    # just watchlist tickers) so 30+ day old outcomes get resolved even for
    # tickers analyzed one-off via the dashboard/CLI and never revisited.
    # Piggybacks on this function's existing daily schedule (see
    # start_scheduler()) and the manual "run now" trigger, rather than
    # requiring separate scheduler wiring. Never breaks the watchlist
    # analysis flow above if this fails.
    try:
        from augur.registry import _get_learning_engine, resolve_pending_outcomes
        le = _get_learning_engine()
        resolution = resolve_pending_outcomes(le)
        if resolution["resolved"] or resolution["failed"]:
            print(
                f"Outcome resolution: {resolution['resolved']} resolved, "
                f"{resolution['failed']} failed, {resolution['still_pending']} still pending"
            )
    except Exception as e:
        logger.warning("Outcome resolution sweep failed: %s", e)

    return all_results


def _send_notifications(config: dict, results: List[Dict[str, Any]]):
    """Send analysis results to configured notification channels.

    Only results whose consensus score >= alert_threshold are notified.
    If alert_threshold is 0 or not set, all results are sent.
    """
    notifications = config.get("notifications", {})
    threshold = notifications.get("alert_threshold", 0)

    # Filter results by threshold: only notify when abs(consensus score) >= threshold
    if threshold and threshold > 0:
        filtered_results = []
        for r in results:
            consensus = r.get("consensus")
            if consensus is not None:
                if consensus_withheld(consensus):
                    # No score to compare: the 5.0 is a placeholder.
                    logger.debug("Skipping notification for %s: consensus withheld",
                                 r.get("ticker", "?"))
                    continue
                score = abs(consensus.score) if hasattr(consensus, "score") else 0
                if score >= threshold:
                    filtered_results.append(r)
                else:
                    logger.debug(
                        "Skipping notification for %s: score %.1f < threshold %s",
                        r.get("ticker", "?"), score, threshold,
                    )
            else:
                filtered_results.append(r)
    else:
        filtered_results = results

    if not filtered_results:
        logger.info("No results exceed alert_threshold=%s, skipping notifications.", threshold)
        return

    # Telegram notifications
    tg_config = notifications.get("telegram", {})
    if tg_config.get("enabled") and tg_config.get("chat_id") and tg_config.get("token"):
        _send_telegram_notifications(tg_config, filtered_results, threshold)

    # Slack notifications
    slack_config = notifications.get("slack", {})
    if slack_config.get("enabled") and slack_config.get("channel") and slack_config.get("token"):
        _send_slack_notifications(slack_config, filtered_results, threshold)

    # WeChat notifications
    wechat_config = notifications.get("wechat", {})
    if wechat_config.get("enabled") and wechat_config.get("webhook_url"):
        _send_wechat_notification(wechat_config, filtered_results, threshold)

    # Lark/Feishu notifications
    lark_config = notifications.get("lark", {})
    if lark_config.get("enabled") and lark_config.get("webhook_url"):
        _send_lark_notification(lark_config, filtered_results, threshold)


def _send_telegram_notifications(
    tg_config: dict, results: List[Dict[str, Any]], threshold: float
):
    """Send results to Telegram chat."""
    try:
        import asyncio
        from telegram import Bot
    except ImportError:
        print("Warning: python-telegram-bot not installed. Skipping Telegram notifications.")
        print("Install with: pip install 'augur-agents[telegram]'")
        return

    token = tg_config["token"]
    chat_id = tg_config["chat_id"]
    bot = Bot(token=token)

    async def _send():
        for analysis in results:
            message = analysis["message"]
            try:
                await bot.send_message(chat_id=chat_id, text=message)
            except Exception as e:
                print(f"  Failed to send Telegram notification for {analysis['ticker']}: {e}")

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.ensure_future(_send())
        else:
            loop.run_until_complete(_send())
    except RuntimeError:
        asyncio.run(_send())


def _send_slack_notifications(
    slack_config: dict, results: List[Dict[str, Any]], threshold: float
):
    """Send results to Slack channel."""
    try:
        from slack_sdk import WebClient
    except ImportError:
        print("Warning: slack-bolt not installed. Skipping Slack notifications.")
        print("Install with: pip install 'augur-agents[slack]'")
        return

    token = slack_config["token"]
    channel = slack_config["channel"]
    client = WebClient(token=token)

    for analysis in results:
        ticker = analysis["ticker"]
        consensus = analysis["consensus"]
        agent_results = analysis["results"]

        try:
            from augur.bots.slack_bot import format_consensus_blocks, format_consensus_text

            blocks = format_consensus_blocks(ticker, consensus, agent_results)
            fallback_text = format_consensus_text(ticker, consensus, agent_results)

            client.chat_postMessage(
                channel=channel,
                blocks=blocks,
                text=fallback_text,
            )
        except ImportError:
            # Fallback if slack_bot module not available
            message = analysis.get("message", f"Augur analysis: {ticker}")
            try:
                client.chat_postMessage(channel=channel, text=message)
            except Exception as e:
                print(f"  Failed to send Slack notification for {ticker}: {e}")
        except Exception as e:
            print(f"  Failed to send Slack notification for {ticker}: {e}")


def _send_wechat_notification(
    wechat_config: dict, results: List[Dict[str, Any]], threshold: float
):
    """Send results to WeChat group via webhook."""
    try:
        from augur.bots.wechat_bot import WebhookBot
    except ImportError:
        print("Warning: wechat_bot module not available. Skipping WeChat notifications.")
        return

    webhook_url = wechat_config["webhook_url"]
    bot = WebhookBot(webhook_url)

    for analysis in results:
        ticker = analysis["ticker"]
        consensus = analysis["consensus"]
        agent_results = analysis["results"]

        try:
            bot.send_consensus(ticker, consensus, agent_results)
        except Exception as e:
            print(f"  Failed to send WeChat notification for {ticker}: {e}")


def _send_lark_notification(
    lark_config: dict, results: List[Dict[str, Any]], threshold: float
):
    """Send results to Lark/Feishu group via webhook."""
    try:
        from augur.bots.lark_bot import LarkWebhookBot
    except ImportError:
        print("Warning: lark_bot module not available. Skipping Lark notifications.")
        return

    webhook_url = lark_config["webhook_url"]
    bot = LarkWebhookBot(webhook_url)

    for analysis in results:
        ticker = analysis["ticker"]
        consensus = analysis["consensus"]
        agent_results = analysis["results"]

        try:
            bot.send_consensus(ticker, consensus, agent_results)
        except Exception as e:
            print(f"  Failed to send Lark notification for {ticker}: {e}")


def start_scheduler() -> None:
    """Start the APScheduler daemon for periodic watchlist analysis."""
    try:
        from apscheduler.schedulers.blocking import BlockingScheduler
        from apscheduler.triggers.cron import CronTrigger
    except ImportError:
        print("Error: apscheduler is not installed.")
        print("Install with: pip install 'augur-agents[cron]'")
        print("  or: pip install apscheduler>=3.10.0")
        raise SystemExit(1)

    import signal

    # Check for existing scheduler via pidfile
    pidfile = WATCHLIST_PATH.parent / "scheduler.pid"
    if pidfile.exists():
        try:
            pid = int(pidfile.read_text().strip())
            os.kill(pid, 0)  # Check if process exists
            print(f"Error: Another scheduler is already running (PID {pid})")
            print(f"If this is incorrect, remove {pidfile}")
            raise SystemExit(1)
        except (OSError, ValueError):
            pass  # Process not running, stale pidfile

    # Write our PID
    _ensure_config_dir()
    pidfile.write_text(str(os.getpid()))

    # Register SIGTERM handler to clean up pidfile on container stop / process manager signal
    def _cleanup(signum, frame):
        pidfile.unlink(missing_ok=True)
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _cleanup)

    config = load_watchlist()
    schedule = config.get("schedule", {})
    cron_expr = schedule.get("cron", "0 9 * * 1-5")
    timezone = schedule.get("timezone", "Asia/Shanghai")

    # Parse cron expression (minute hour day month day_of_week)
    parts = cron_expr.split()
    if len(parts) != 5:
        print(f"Error: Invalid cron expression: {cron_expr}")
        print("Expected format: 'minute hour day month day_of_week'")
        print("Example: '0 9 * * 1-5' (weekdays at 9:00 AM)")
        pidfile.unlink(missing_ok=True)
        raise SystemExit(1)

    trigger = CronTrigger(
        minute=parts[0],
        hour=parts[1],
        day=parts[2],
        month=parts[3],
        day_of_week=parts[4],
        timezone=timezone,
    )

    scheduler = BlockingScheduler(timezone=timezone)
    scheduler.add_job(
        run_watchlist_analysis, trigger, id="augur_watchlist", max_instances=1
    )

    print("\U0001f989 Augur Cron Scheduler started!")
    print(f"   Schedule: {cron_expr} ({timezone})")
    print(f"   Watchlist: {len(config.get('watchlist', []))} tickers")
    print(f"   Config: {WATCHLIST_PATH}")
    print("")
    print("Press Ctrl+C to stop.")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        pidfile.unlink(missing_ok=True)
        print("\nScheduler stopped.")
