# -*- coding: utf-8 -*-
"""augur.cli_commands.workflow - workflow / chat / committee"""

import click


@click.command("workflow")
@click.argument("ticker")
@click.option(
    "--steps",
    default="",
    help=(
        "Comma-separated steps: fetch, analyze, consensus, committee, debate, sentiment. "
        "Default: follows your active terminal layout preset (analyst=fetch,analyze,consensus; "
        "trader/minimal=fetch,consensus; committee=fetch,analyze,consensus,committee)."
    ),
)
@click.option("--agents", "-a", default="", help="Comma-separated agent IDs (default: all personas)")
@click.option("--question", "-q", default="", help="Question for the committee step")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output raw JSON")
def workflow_cmd(ticker, steps, agents, question, as_json):
    """Run a multi-step agentic analysis pipeline.

    \b
    Examples:
      augur workflow AAPL
      augur workflow NVDA --steps fetch,analyze,consensus,committee
      augur workflow TSLA --agents buffett,munger,dalio --steps fetch,analyze,committee
      augur workflow AAPL --json
    """
    from augur.workflow import run_workflow, VALID_STEPS

    if not as_json:
        steps_label = steps or "workspace default"
        click.echo(f"Running workflow for {ticker.upper()} ({steps_label})...\n")

    try:
        result = run_workflow(ticker, steps=steps, agents=agents, question=question)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        click.echo(f"  Valid steps: {', '.join(VALID_STEPS)}", err=True)
        raise SystemExit(1)
    except Exception as e:
        click.echo(f"Workflow failed: {e}", err=True)
        raise SystemExit(1)

    # v14.5.2: same exit code as analyze/consensus when there is no data
    # (the summary / JSON still go out first, with the withheld code).
    fetch = (result.get("results") or {}).get("fetch") or {}
    no_data = fetch.get("data_available") is False or any(
        isinstance(v, dict) and v.get("withheld_code") == "no_data"
        for v in (result.get("results") or {}).values())

    if as_json:
        import json as _json
        payload = {k: v for k, v in result.items() if k != "summary"}
        click.echo(_json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        click.echo(result.get("summary", ""))
        run_id = result.get("run_id")
        if run_id:
            click.echo(f"\nRun ID: {run_id}")
            click.echo(f"Export: augur export {(result.get('ticker') or ticker).upper()} --format md")
    if no_data:
        from augur.cli_helpers import NO_DATA_EXIT_CODE
        raise SystemExit(NO_DATA_EXIT_CODE)


@click.command("chat")
@click.argument("ticker")
@click.option("--persona", "-p", default=None, help="Persona to chat as (e.g. buffett, serenity)")
def chat_cmd(ticker, persona):
    """Get a quick persona response about a ticker"""
    from augur.chat import ChatEngine
    engine = ChatEngine()
    message = f"What do you think about {ticker.upper()}?"
    resp = engine.get_response(message, agent_id=persona)
    click.echo(f"\n{resp['agent_name']} on {ticker.upper()}:\n")
    click.echo(resp["response"])
    click.echo(f"\n[Topic: {resp.get('topic', 'general')}]")


@click.command("committee")
@click.argument("ticker")
@click.option("--question", "-q", default="", help="Specific question for the committee")
@click.option("--agents", "-a", default="", help="Comma-separated agent IDs (default: all 18)")
@click.option("--preset", type=click.Choice(["value", "china", "macro", "growth", "all"]),
              default=None, help="Use a preset committee")
@click.option("--pe", type=float, default=None)
@click.option("--roe", type=float, default=None)
@click.option("--debt-ratio", type=float, default=None)
@click.option("--market-cap", type=float, default=None)
@click.option("--sector", default="", help="Sector name")
def committee_cmd(ticker, question, agents, preset, pe, roe, debt_ratio, market_cap, sector):
    """Convene an investment committee on a ticker.

    \b
    Examples:
      augur committee AAPL -q "Is the moat widening or narrowing?"
      augur committee NVDA --agents buffett,munger,dalio
      augur committee 0700.HK --preset china
      augur committee TSLA --preset growth -q "Is this a 10x from here?"
    """
    from augur.data import fetch_market_context
    from augur.registry import AgentRegistry, DecisionCoordinator

    PRESETS = {
        "value":  ["buffett", "graham", "munger", "fisher"],
        "china":  ["duan_yongping", "zhang_lei", "li_lu", "dan_bin"],
        "macro":  ["dalio", "soros", "marks", "arps"],
        "growth": ["cathie_wood", "thiel", "aschenbrenner", "lynch"],
        "all":    [],
    }

    ticker = ticker.upper()
    if not question:
        question = f"Should we invest in {ticker} at the current valuation?"

    # Resolve agent list
    agent_ids = []
    if preset:
        agent_ids = PRESETS.get(preset, [])
        click.echo(f"🏛️  Committee preset: {preset} ({len(agent_ids) or 18} masters)")
    elif agents:
        agent_ids = [a.strip() for a in agents.split(",") if a.strip()]
        click.echo(f"🏛️  Committee: {', '.join(agent_ids)}")
    else:
        click.echo("🏛️  Full committee: all 18 masters")

    # Live context first; explicit flags override individual fields.
    click.echo(f"   Fetching data for {ticker}…")
    import copy
    from augur.cli_helpers import exit_no_data
    from augur.consensus_display import context_has_no_data, context_lacks_analysis_data
    # Copy: the fetch cache shares this context; overrides must not leak into it.
    ctx = copy.copy(fetch_market_context(ticker))
    ticker = ctx.ticker  # canonical form, e.g. 600519 -> 600519.SS
    overrides = {"pe": pe, "roe": roe, "debt_ratio": debt_ratio,
                 "market_cap": market_cap, "sector": sector or None}
    applied = False
    for field_name, value in overrides.items():
        if value is not None:
            setattr(ctx, field_name, value)
            applied = True
    if context_lacks_analysis_data(ctx):
        if not applied:
            # No verdict from 18 masters scoring all-zero metrics (or a bare
            # price quote: v14.5.2 uses the same rule as every surface).
            exit_no_data(ctx)
        if context_has_no_data(ctx):
            ctx.data_source = "manual"  # the flags are the only data
    from augur.etf import is_fund
    if ctx.price and is_fund(ctx):
        click.echo(
            f"   {ticker}: ${ctx.price:.2f} | {str(ctx.asset_type).upper()} | "
            f"source={getattr(ctx, 'data_source', 'unknown')}"
        )
    elif ctx.price:
        click.echo(
            f"   {ticker}: ${ctx.price:.2f} | PE={ctx.pe:.1f} | ROE={ctx.roe:.0%} | "
            f"Sector={ctx.sector or 'n/a'} | source={getattr(ctx, 'data_source', 'unknown')}"
        )
    else:
        click.echo("   ⚠  No live market data; opinions rely on the flags you passed.")

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)

    if agent_ids:
        known = {a.agent_id for a in registry.get_all()}
        selected = [aid for aid in agent_ids if aid in known]
        if not selected:
            click.echo(f"⚠  No valid agents in: {', '.join(agent_ids)}", err=True)
            raise SystemExit(1)
        responses = coordinator.analyze_selected(ctx, selected)
    else:
        responses = coordinator.analyze_with_all(ctx)

    consensus = coordinator.get_consensus(responses, ticker=ticker, context=ctx)

    def _abstained(r):
        return bool((r.metadata or {}).get("not_applicable"))

    withheld = bool((consensus.metadata or {}).get("consensus_withheld"))
    voting = {aid: r for aid, r in responses.items() if not _abstained(r)}
    bullish = [(aid, r) for aid, r in voting.items() if r.signal.value == "bullish"]
    bearish = [(aid, r) for aid, r in voting.items() if r.signal.value == "bearish"]
    neutral = [(aid, r) for aid, r in voting.items() if r.signal.value == "neutral"]

    click.echo(f"\n{'═'*58}")
    click.echo(f"  Investment Committee: {ticker}")
    click.echo(f"  Q: {question}")
    click.echo(f"{'═'*58}")
    click.echo("  Independent Opinions")
    click.echo(f"  {'─'*54}")
    for aid, r in sorted(responses.items(), key=lambda x: (_abstained(x[1]), -x[1].score)):
        if _abstained(r):
            why = ("fund data missing" if (r.metadata or {}).get("reason") == "fund_data_missing"
                   else "rules not applicable")
            click.echo(f"  {r.agent_name:24s} │ {'ABSTAIN':8s} │ n/a ({why})")
            continue
        stance = r.signal.value.upper()
        line = f"  {r.agent_name:24s} │ {stance:8s} │ {r.score:.1f}/10"
        click.echo(line)
        if r.key_findings:
            click.echo(f"    → {r.key_findings[0]}")

    click.echo("\n  Dissents")
    click.echo(f"  {'─'*54}")
    if bearish:
        for aid, r in bearish:
            risk = r.risks[0] if r.risks else "No moat / valuation concern"
            click.echo(f"  ⚠  {r.agent_name}: {risk}")
    else:
        click.echo("  No bearish dissents.")

    kelly = consensus.metadata.get("position_sizing", {}).get("position_pct", 0)
    click.echo("\n  Verdict")
    click.echo(f"  {'─'*54}")
    if withheld:
        from augur.consensus_display import display_signal, withheld_kelly_text
        click.echo(f"  Signal:      {display_signal(consensus)}")
        reason = (consensus.metadata or {}).get("withheld_reason", "")
        if reason:
            click.echo(f"  Reason:      {reason}")
        click.echo(f"  Kelly Size:  {withheld_kelly_text(consensus)}")
    else:
        click.echo(f"  Signal:      {consensus.signal.value.upper()}")
        click.echo(f"  Score:       {consensus.score:.1f}/10")
        click.echo(f"  Confidence:  {consensus.confidence:.0%}")
        if (consensus.metadata or {}).get("fund_basis"):
            click.echo(f"  Basis:       fund consensus of {len(voting)} personas' technical/market readings")
            click.echo("  Kelly Size:  n/a (fund)")
    if kelly and not withheld:
        # position_pct is already a percentage (same as `augur analyze`).
        click.echo(f"  Kelly Size:  {kelly:.1f}%")
    vote = f"  Vote:        Bullish {len(bullish)} / Neutral {len(neutral)} / Bearish {len(bearish)}"
    if len(voting) < len(responses):
        vote += f" / Abstain {len(responses) - len(voting)}"
    click.echo(vote)
    click.echo(f"{'═'*58}\n")
