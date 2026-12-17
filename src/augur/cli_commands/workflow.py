# -*- coding: utf-8 -*-
"""augur.cli_commands.workflow - workflow / chat / committee"""

import click

from augur.consensus_display import score_fixed, score_text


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
        # The message already lists the valid steps (printed twice before v15).
        click.echo(f"Error: {e}", err=True)
        if "Valid" not in str(e):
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
@click.option("--persona", "-p", default="buffett", show_default=True,
              help="Persona to chat as (augur list-personas shows the ids)")
def chat_cmd(ticker, persona):
    """Get a quick persona response about a ticker.

    Without a chat model (OPENAI_API_KEY) the reply is the persona's canned
    template, labelled as such: it is not an analysis of the ticker.
    """
    from augur.chat import ChatEngine
    from augur.i18n import resolve_lang, t
    from augur.registry import AgentRegistry

    lang = resolve_lang(None)
    persona = (persona or "").strip().lower()
    ids = sorted(a.agent_id for a in AgentRegistry().get_all())
    if persona not in ids:
        # v15: an unknown persona used to get a generic reply under its name.
        click.echo(t("chat.cli_unknown_persona", lang, persona=persona), err=True)
        click.echo("  " + t("chat.cli_available", lang, ids=", ".join(ids)), err=True)
        raise SystemExit(1)
    shown = ticker.strip().upper()
    engine = ChatEngine()
    resp = engine.get_response(t("chat.cli_question", lang, ticker=shown), agent_id=persona, lang=lang)
    from augur.persona_names import localized_agent_name
    name = localized_agent_name(resp.get("agent_id", ""), lang, resp["agent_name"])
    click.echo("\n" + t("chat.cli_header", lang, name=name, ticker=shown) + "\n")
    click.echo(resp["response"])
    click.echo("\n" + t("chat.cli_topic", lang, topic=resp.get("topic", "general")))
    if resp.get("source") == "llm":
        click.echo(t("chat.cli_llm_note", lang))
    else:
        click.echo(t("chat.cli_template_note", lang, ticker=shown))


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

    from augur.cli_format import ljust_display
    from augur.persona_names import name_of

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
            click.echo(f"  {ljust_display(name_of(r, ctx.lang), 24)} │ {'ABSTAIN':8s} │ n/a ({why})")
            continue
        stance = r.signal.value.upper()
        line = f"  {ljust_display(name_of(r, ctx.lang), 24)} │ {stance:8s} │ {score_fixed(r.score)}/10"
        click.echo(line)
        if r.key_findings:
            click.echo(f"    → {r.key_findings[0]}")

    click.echo("\n  Dissents")
    click.echo(f"  {'─'*54}")
    if bearish:
        for aid, r in bearish:
            risk = r.risks[0] if r.risks else "No moat / valuation concern"
            click.echo(f"  ⚠  {name_of(r, ctx.lang)}: {risk}")
    else:
        click.echo("  No bearish dissents.")

    position = consensus.metadata.get("position_sizing", {}).get("position_pct", 0)
    click.echo("\n  Verdict")
    click.echo(f"  {'─'*54}")
    if withheld:
        from augur.consensus_display import display_signal, withheld_position_text
        click.echo(f"  Signal:      {display_signal(consensus)}")
        reason = (consensus.metadata or {}).get("withheld_reason", "")
        if reason:
            click.echo(f"  Reason:      {reason}")
        click.echo(f"  Position Size: {withheld_position_text(consensus)}")
    else:
        click.echo(f"  Signal:      {consensus.signal.value.upper()}")
        click.echo(f"  Score:       {score_text(consensus.score, consensus.signal)}/10")
        click.echo(f"  Confidence:  {consensus.confidence:.0%}")
        if (consensus.metadata or {}).get("fund_basis"):
            from augur.consensus_display import _non_company_kind
            kind = _non_company_kind(consensus)
            click.echo(f"  Basis:       {kind} consensus of {len(voting)} personas' technical/market readings")
            click.echo(f"  Position Size: n/a ({kind})")
    if position and not withheld:
        # position_pct is already a percentage (same as `augur analyze`).
        click.echo(f"  Position Size: {position:.1f}%")
    vote = f"  Vote:        Bullish {len(bullish)} / Neutral {len(neutral)} / Bearish {len(bearish)}"
    if len(voting) < len(responses):
        vote += f" / Abstain {len(responses) - len(voting)}"
    click.echo(vote)
    click.echo(f"{'═'*58}\n")
