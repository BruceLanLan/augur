# -*- coding: utf-8 -*-
"""
augur.cli - Click-based command line interface

Commands:
  augur analyze TICKER [--persona ID] [--pe X] [--roe X] ...
  augur consensus TICKER [--pe X] [--roe X] ...
  augur list-personas
  augur mcp-server
  augur api [--port 8900]
  augur inject-soul
  augur telegram          - Start Telegram bot
  augur slack             - Start Slack bot
  augur wechat            - Start WeChat/WeCom bot
  augur lark              - Start Lark/Feishu bot
  augur workflow TICKER     - Multi-step agentic pipeline
  augur filing-delta TICKER --new X --prev Y  - Compare two SEC filing snapshots
  augur insider TICKER      - Insider trading summary (90-day)
  augur doctor [--offline]  - Diagnose local environment (SSL/TLS, API keys, data sources)
  augur timemachine TICKER --date YYYY-MM-DD  - Today's rules on the data known that day (v15)

Grouped tree (v14; see ``augur.cli_commands.groups``). The old flat names
still work and print a one-line note to stderr:
  augur watchlist add|show|watch    (was watchlist-add, watchlist-show, watch)
  augur cron run|start              (was cron-run, cron-start)
  augur report TICKER | run TICKER  - Live deep report (unchanged)
  augur report from-run TICKER      (was research-report)
  augur eval personas|factors|ic    (ic was ic-report)
  augur records citations|comments|audit|decisions|ledger|verify-pack|prune-funds
  augur skill list|show|run|compat|profiles  (profiles was skills)

This file only defines the ``main`` group and wires up every command from
``augur.cli_commands`` (R7 -- was previously a single 1476-line file;
mirrors how ``dashboard/routes/*.py`` each define their own ``APIRouter``
and ``dashboard/app.py`` includes them all). Shared helpers used by more
than one command module live in ``augur.cli_helpers``.
"""

import click

from augur import __version__


@click.group()
@click.version_option(version=__version__, prog_name="augur")
@click.option("--no-color", is_flag=True, default=False, help="Disable color output and emojis")
@click.option("--lang", "lang", type=click.Choice(["zh", "en"], case_sensitive=False), default=None,
              help="Language of the masters' analysis text (default: $AUGUR_LANG, else zh)")
@click.pass_context
def main(ctx, no_color, lang):
    """Augur - Multi-agent investment analysis system.

    \b
    18 virtual investor personas analyze stocks from different perspectives
    and form consensus recommendations with a score-based position size.

    \b
    Quick start:
      augur analyze AAPL          # Full analysis with all 18 agents
      augur consensus NVDA        # Consensus recommendation
      augur list-personas         # Show all personas
      augur fetch TSLA            # Fetch real-time data
      augur workflow AAPL --steps fetch,analyze,consensus,committee
      augur --lang en consensus AAPL   # English analysis text (or AUGUR_LANG=en)
    """
    import os
    ctx.ensure_object(dict)
    # --lang is exported as AUGUR_LANG for the lifetime of this command so
    # every MarketContext built below (CLI, workflow, cron, report) picks it
    # up without threading the option through each call site.
    if lang:
        _prev_lang = os.environ.get("AUGUR_LANG")
        os.environ["AUGUR_LANG"] = lang.lower()

        def _restore_lang():
            if _prev_lang is None:
                os.environ.pop("AUGUR_LANG", None)
            else:
                os.environ["AUGUR_LANG"] = _prev_lang

        ctx.call_on_close(_restore_lang)
    from augur.i18n import resolve_lang
    ctx.obj["lang"] = resolve_lang()
    # Respect --no-color flag or NO_COLOR env variable
    if no_color or os.environ.get("NO_COLOR", "") != "":
        _prev_no_color = os.environ.get("NO_COLOR")
        os.environ["NO_COLOR"] = "1"
        ctx.obj["no_color"] = True

        # Restore original env state when CLI context closes
        def _restore_env():
            if _prev_no_color is None:
                os.environ.pop("NO_COLOR", None)
            else:
                os.environ["NO_COLOR"] = _prev_no_color

        ctx.call_on_close(_restore_env)
    else:
        ctx.obj["no_color"] = False


from augur.cli_commands.analysis import analyze_cmd, consensus_cmd, report_cmd, list_personas_cmd
from augur.cli_commands.data import fetch_cmd, sentiment_cmd, guidance_cmd
from augur.cli_commands.workflow import workflow_cmd, chat_cmd, committee_cmd
from augur.cli_commands.export_cmd import export_cmd, verify_pack_cmd
from augur.cli_commands.backtest import backtest_cmd, ic_report_cmd
from augur.cli_commands.watchlist import (
    watchlist_add_cmd, watchlist_show_cmd, cron_run_cmd, cron_start_cmd,
)
from augur.cli_commands.integrations import (
    inject_soul_cmd, telegram_cmd, slack_cmd, wechat_cmd, lark_cmd,
)
from augur.cli_commands.server import mcp_server_cmd, api_cmd, serve_cmd
from augur.cli_commands.monitor import watch_cmd, portfolio_cmd
from augur.cli_commands.meta import skills_cmd, update_cmd, doctor_cmd
from augur.cli_commands.filing_delta_cmd import filing_delta_cmd
from augur.cli_commands.insider_cmd import insider_cmd
from augur.cli_commands.batch_cmd import batch_cmd
from augur.cli_commands.valuation_cmd import valuation_cmd
from augur.cli_commands.compat_cmd import compat_cmd
from augur.cli_commands.dossier_cmd import dossier_cmd
from augur.cli_commands.ledger_cmd import ledger_cmd
from augur.cli_commands.cycle_cmd import cycle_cmd
from augur.cli_commands.scorecard_cmd import scorecard_cmd
from augur.cli_commands.thesis_delta_cmd import thesis_delta_cmd
from augur.cli_commands.research_report_cmd import research_report_cmd
from augur.cli_commands.earnings_cmd import earnings_cmd
from augur.cli_commands.risk_review_cmd import risk_review_cmd
from augur.cli_commands.eval_cmd import eval_cmd
from augur.cli_commands.skill_cmd import skill_cmd
from augur.cli_commands.records_cmd import citations_cmd, comments_cmd, audit_cmd, decisions_cmd
from augur.cli_commands.timemachine_cmd import timemachine_cmd

for _cmd in (
    analyze_cmd, consensus_cmd, report_cmd, list_personas_cmd,
    fetch_cmd, sentiment_cmd, guidance_cmd,
    workflow_cmd, chat_cmd, committee_cmd, export_cmd,
    backtest_cmd, ic_report_cmd,
    watchlist_add_cmd, watchlist_show_cmd, cron_run_cmd, cron_start_cmd,
    inject_soul_cmd, telegram_cmd, slack_cmd, wechat_cmd, lark_cmd,
    mcp_server_cmd, api_cmd, serve_cmd,
    watch_cmd, portfolio_cmd,
    skills_cmd, update_cmd, doctor_cmd,
    filing_delta_cmd, insider_cmd,
    batch_cmd, valuation_cmd, compat_cmd, dossier_cmd, ledger_cmd, research_report_cmd, earnings_cmd,
    cycle_cmd, scorecard_cmd, thesis_delta_cmd,
    citations_cmd, comments_cmd, audit_cmd, decisions_cmd, verify_pack_cmd,
    risk_review_cmd, eval_cmd, skill_cmd, timemachine_cmd,
):
    main.add_command(_cmd)
del _cmd

from augur.cli_commands.groups import register_groups  # noqa: E402  v14 grouped tree
register_groups(main)


if __name__ == "__main__":
    main()
