# -*- coding: utf-8 -*-
"""augur.cli_commands.analysis - analyze / consensus / report / list-personas"""

import click

from augur.cli_helpers import (
    _auto_fetch_context, _print_result, analyze_envelope, exit_if_withheld_no_verdict, exit_no_data, no_data_payload,
)
from augur.consensus_display import (
    WITHHELD_CODE_NO_DATA, context_lacks_analysis_data, persona_dict, score_fixed, score_text, withheld_code,
)
from augur.cli_format import plural
from augur.persona_names import name_of


def fund_consensus_lines(ticker, ctx, results, consensus):
    """Text block for a fund (ETF) consensus: profile, health check, and
    the applicable personas' readings instead of an 18-master vote."""
    from augur.cli_format import clean_output, format_box, format_table, signal_icon
    from augur.etf import MIN_APPLICABLE_FOR_CONSENSUS, etf_overview_lines, is_crypto, is_index

    meta = consensus.metadata or {}
    abstained = sorted(aid for aid, r in results.items()
                       if (r.metadata or {}).get("not_applicable"))
    applicable = {aid: results[aid] for aid in sorted(results) if aid not in abstained}
    asset = str(getattr(ctx, "asset_type", "") or "fund").upper()
    # v15: crypto takes the fund path (company rules abstain) but is not a fund.
    kind = "crypto" if (is_crypto(ctx) or (meta.get("fund_basis") or {}).get("asset_class") == "crypto") \
        else ("index" if is_index(ctx) else "fund")
    out = []
    if meta.get("consensus_withheld"):
        box = [
            "Signal:     WITHHELD (no consensus signal)",
            f"Applicable: {len(applicable)} of {len(results)} personas",
            f"Position Size: n/a ({kind})",
        ]
    else:
        box = [
            f"Signal:     {signal_icon(consensus.signal.value)} {consensus.signal.value.upper()}",
            f"Score:      {score_text(consensus.score, consensus.signal)}/10",
            f"Confidence: {consensus.confidence:.0%}",
            f"Applicable: {len(applicable)} of {len(results)} personas",
            f"Position Size: n/a ({kind})",
        ]
    out.append(format_box(box, title=f"{ticker} Consensus ({asset})"))
    if meta.get("consensus_withheld"):
        n_data = len(meta.get("fund_data_missing_agents") or [])
        why = f" ({n_data} abstained because {kind} technicals are missing)" if n_data else ""
        out.append(f"\nNo consensus: only {len(applicable)} of {len(results)} personas gave a {kind} "
                   f"reading (at least {MIN_APPLICABLE_FOR_CONSENSUS} are needed){why}.")
    else:
        out.append(f"\n{kind.capitalize()} consensus: technical/market readings of {len(applicable)} personas "
                   f"({', '.join(sorted(applicable))}); no company fundamentals, "
                   "equal weights, no position sizing, not recorded for learning.")
    out.append("")
    if kind == "fund":
        out.extend(etf_overview_lines(ctx))

    out.append(f"\n--- Applicable personas ({len(applicable)}) ---")
    if applicable:
        rows = [[name_of(r, ctx.lang), f"{signal_icon(r.signal.value)} {r.signal.value}",
                 f"{score_fixed(r.score)}/10"] for r in applicable.values()]
        out.append(format_table(["Agent", "Signal", "Score"], rows))
        for r in applicable.values():
            for f in r.key_findings[:3]:
                out.append(f"  - {name_of(r, ctx.lang)}: {clean_output(f)}")
    else:
        out.append("  (none)")
    no_data = [aid for aid in abstained
               if (results[aid].metadata or {}).get("reason") == "fund_data_missing"]
    no_rules = [aid for aid in abstained if aid not in no_data]
    if no_rules:
        out.append(f"\nAbstained ({len(no_rules)}, rules not applicable to {kind}{'s' if kind == 'fund' else ''}): "
                   + ", ".join(no_rules))
    if no_data:
        out.append(f"Abstained ({len(no_data)}, {kind} technicals missing): " + ", ".join(no_data))
    return out


def _exit_on_bad_metrics(user_metrics) -> None:
    """Exit 1 on NaN / inf / negative price, P/E ... (the REST API's rule)."""
    from augur.context_builder import manual_metrics_error
    bad = manual_metrics_error(user_metrics)
    if bad:
        click.echo(f"Error: Invalid metric: {bad}", err=True)
        raise SystemExit(1)


@click.command("analyze")
@click.argument("ticker")
@click.option("--persona", "-p", default=None, help="Specific persona ID to use")
@click.option("--pe", type=float, default=None, help="PE ratio")
@click.option("--pb", type=float, default=None, help="PB ratio")
@click.option("--roe", type=float, default=None, help="Return on equity (decimal, e.g. 0.55 for 55%)")
@click.option("--gross-margins", type=float, default=None, help="Gross margins (decimal, e.g. 0.46 for 46%)")
@click.option("--revenue-growth", type=float, default=None, help="Revenue growth (decimal)")
@click.option("--debt-ratio", type=float, default=None, help="Debt/assets ratio (decimal, e.g. 0.35 for 35%)")
@click.option("--fcf", type=float, default=None, help="Free cash flow (billions USD)")
@click.option("--market-cap", type=float, default=None, help="Market cap (billions USD)")
@click.option("--price", type=float, default=None, help="Current stock price")
@click.option("--sector", default="", help="Sector name (e.g. Technology)")
@click.option("--industry", default="", help="Industry name (e.g. Semiconductor)")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output raw JSON")
def analyze_cmd(ticker, persona, pe, pb, roe, gross_margins, revenue_growth, debt_ratio, fcf, market_cap, price, sector, industry, as_json):
    """Analyze a ticker with one or all agents (auto-fetches data if no metrics specified).

    \b
    Examples:
      augur analyze AAPL                     # Auto-fetch & analyze
      augur analyze NVDA --pe 60 --roe 0.45  # Manual metrics
      augur analyze TSLA --persona buffett   # Single persona
      augur analyze MSFT --json              # JSON output
    """
    from augur.personas.base import MarketContext
    from augur.registry import AgentRegistry

    # Check if user provided any metrics
    user_metrics = {k: v for k, v in {
        "pe": pe, "pb": pb, "roe": roe, "gross_margins": gross_margins,
        "revenue_growth": revenue_growth, "debt_ratio": debt_ratio,
        "fcf": fcf, "market_cap": market_cap, "price": price,
    }.items() if v is not None}
    _exit_on_bad_metrics(user_metrics)

    if not user_metrics:
        # Auto-fetch from yfinance
        ctx = _auto_fetch_context(ticker)
        if context_lacks_analysis_data(ctx):
            exit_no_data(ctx, no_data_payload(ctx, agents={}) if as_json else None)
        ticker = ctx.ticker  # canonical form, e.g. 600519 -> 600519.SS
    else:
        ctx = MarketContext(
            ticker=ticker.upper(),
            pe=pe or 0,
            pb=pb or 0,
            roe=roe or 0,
            gross_margins=gross_margins or 0,
            revenue_growth=revenue_growth or 0,
            debt_ratio=debt_ratio or 0,
            fcf=fcf or 0,
            market_cap=market_cap or 0,
            price=price or 0,
            sector=sector or "",
            industry=industry or "",
        )

    registry = AgentRegistry()

    if persona:
        agent = registry.get(persona)
        if not agent:
            click.echo(f"Error: Persona '{persona}' not found.", err=True)
            click.echo("  Suggestion: Run 'augur list-personas' to see available IDs.", err=True)
            click.echo(f"  Available: {', '.join(a.agent_id for a in registry.get_all())}", err=True)
            raise SystemExit(1)
        from augur.registry import DecisionCoordinator
        result = DecisionCoordinator(registry).analyze_selected(ctx, [persona]).get(persona)
        if result is None:
            if context_lacks_analysis_data(ctx):
                exit_no_data(ctx, no_data_payload(ctx, agents={}) if as_json else None)
            click.echo(f"Analysis failed for {persona}.", err=True)
            raise SystemExit(1)
        if as_json:
            import json as _json
            click.echo(_json.dumps(analyze_envelope(ctx, {persona: persona_dict(result)}),
                                   ensure_ascii=False, indent=2, default=str))
        else:
            _print_result(result, ctx.lang)
    else:
        if as_json:
            import json as _json
            from augur.registry import DecisionCoordinator
            if context_lacks_analysis_data(ctx):
                exit_no_data(ctx, no_data_payload(ctx, agents={}))
            all_results = {aid: persona_dict(r) for aid, r in sorted(
                DecisionCoordinator(registry).analyze_with_all(ctx).items())}
            click.echo(_json.dumps(analyze_envelope(ctx, all_results),
                                   ensure_ascii=False, indent=2, default=str))
        else:
            from augur.registry import DecisionCoordinator
            from augur.cli_format import signal_icon, clean_output

            coordinator = DecisionCoordinator(registry)
            try:
                results = coordinator.analyze_with_all(ctx)
                consensus = coordinator.get_consensus(results, ticker=ticker.upper(), context=ctx)
            except Exception as e:
                click.echo(f"Analysis failed: {e}", err=True)
                raise SystemExit(1)
            exit_if_withheld_no_verdict(ctx, consensus)

            from augur.etf import is_fund
            if is_fund(ctx) or consensus.metadata.get("abstained_agents"):
                for line in fund_consensus_lines(ticker.upper(), ctx, results, consensus):
                    click.echo(line)
                return

            # Build the README-style consensus summary box
            separator = "━" * 46  # heavy horizontal line

            num_agents = len(results)
            click.echo(separator)
            click.echo(f"  {ticker.upper()} — {num_agents} Masters Consensus")
            click.echo(separator)

            icon = signal_icon(consensus.signal.value)
            click.echo(f"  Signal:     {icon} {consensus.signal.value.upper()}")
            click.echo(f"  Score:      {score_text(consensus.score, consensus.signal)} / 10")
            click.echo(f"  Confidence: {consensus.confidence:.0%}")

            pos = consensus.metadata.get("position_sizing", {})
            if pos:
                click.echo(f"  Position Size: {pos.get('position_pct', 0):.1f}%")

            # Key Findings
            if consensus.key_findings:
                click.echo("")
                click.echo("  Key Findings:")
                # Use emoji bullets matching README style
                finding_emojis = ["\U0001f6e1️", "⚡", "\U0001f680", "\U0001f4a1", "\U0001f4ca"]
                for i, finding in enumerate(consensus.key_findings):
                    emoji = finding_emojis[i % len(finding_emojis)]
                    click.echo(f"    • {emoji} {clean_output(finding)}")

            # Signal distribution breakdown
            click.echo("")
            from augur.personas.base import SignalType
            # Sorted: ``results`` arrives in thread-completion order.
            ordered = sorted(results.items())
            bullish_agents = [aid for aid, r in ordered if r.signal == SignalType.BULLISH]
            neutral_agents = [aid for aid, r in ordered if r.signal == SignalType.NEUTRAL]
            bearish_agents = [aid for aid, r in ordered if r.signal == SignalType.BEARISH]

            if bullish_agents:
                names = ", ".join(bullish_agents[:5])
                suffix = "..." if len(bullish_agents) > 5 else ""
                click.echo(f"  BULLISH ({len(bullish_agents)}): {names}{suffix}")
            if neutral_agents:
                names = ", ".join(neutral_agents[:5])
                suffix = "..." if len(neutral_agents) > 5 else ""
                click.echo(f"  NEUTRAL  ({len(neutral_agents)}): {names}{suffix}")
            if bearish_agents:
                names = ", ".join(bearish_agents[:5])
                suffix = "..." if len(bearish_agents) > 5 else ""
                click.echo(f"  BEARISH ({len(bearish_agents)}): {names}{suffix}")

            click.echo(separator)


@click.command("consensus")
@click.argument("ticker")
@click.option("--pe", type=float, default=None, help="PE ratio")
@click.option("--pb", type=float, default=None, help="PB ratio")
@click.option("--roe", type=float, default=None, help="Return on equity (decimal)")
@click.option("--gross-margins", type=float, default=None, help="Gross margins (decimal)")
@click.option("--revenue-growth", type=float, default=None, help="Revenue growth (decimal)")
@click.option("--debt-ratio", type=float, default=None, help="Debt/assets ratio (decimal)")
@click.option("--fcf", type=float, default=None, help="Free cash flow (billions USD)")
@click.option("--market-cap", type=float, default=None, help="Market cap (billions USD)")
@click.option("--price", type=float, default=None, help="Current stock price")
@click.option("--sector", default="", help="Sector name (e.g. Technology)")
@click.option("--industry", default="", help="Industry name")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output raw JSON")
def consensus_cmd(ticker, pe, pb, roe, gross_margins, revenue_growth, debt_ratio, fcf, market_cap, price, sector, industry, as_json):
    """Get multi-agent consensus on a ticker (auto-fetches data if no metrics specified).

    \b
    Examples:
      augur consensus AAPL                        # Auto-fetch consensus
      augur consensus NVDA --pe 60 --roe 0.45     # Manual metrics
      augur consensus TSLA --json                 # JSON output
    """
    from augur.personas.base import MarketContext
    from augur.registry import AgentRegistry, DecisionCoordinator

    # Check if user provided any metrics
    user_metrics = {k: v for k, v in {
        "pe": pe, "pb": pb, "roe": roe, "gross_margins": gross_margins,
        "revenue_growth": revenue_growth, "debt_ratio": debt_ratio,
        "fcf": fcf, "market_cap": market_cap, "price": price,
    }.items() if v is not None}
    _exit_on_bad_metrics(user_metrics)

    if not user_metrics:
        # Auto-fetch from yfinance
        ctx = _auto_fetch_context(ticker)
        ticker = ctx.ticker  # canonical form, e.g. 600519 -> 600519.SS
    else:
        ctx = MarketContext(
            ticker=ticker.upper(),
            pe=pe or 0,
            pb=pb or 0,
            roe=roe or 0,
            gross_margins=gross_margins or 0,
            revenue_growth=revenue_growth or 0,
            debt_ratio=debt_ratio or 0,
            fcf=fcf or 0,
            market_cap=market_cap or 0,
            price=price or 0,
            sector=sector or "",
            industry=industry or "",
        )

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)

    if not as_json:
        click.echo(f"Computing consensus for {ticker.upper()}...\n", err=True)
    results = coordinator.analyze_with_all(ctx)
    consensus = coordinator.get_consensus(results, ticker=ticker.upper(), context=ctx)

    from augur.etf import assess_etf, is_fund
    fund = is_fund(ctx) or bool(consensus.metadata.get("abstained_agents"))
    no_data = withheld_code(consensus) == WITHHELD_CODE_NO_DATA

    if as_json:
        import json as _json
        from augur.consensus_display import consensus_withheld, withheld_reason
        payload = {
            "ticker": ticker.upper(),
            "lang": ctx.lang,
            "asset_type": getattr(ctx, "asset_type", "equity") or "equity",
            # v15: always present (was only set on the no-data path)
            "consensus_withheld": consensus_withheld(consensus),
            "consensus": consensus.to_dict(),
            "individual": {aid: persona_dict(r) for aid, r in sorted(results.items())},
        }
        if payload["consensus_withheld"]:
            payload["withheld_code"] = withheld_code(consensus)
            payload["withheld_reason"] = withheld_reason(consensus)
        if fund:
            payload["etf"] = dict(getattr(ctx, "etf", None) or {})
            payload["etf_findings"] = assess_etf(payload["etf"], ctx.lang)
        if no_data:
            payload.update({k: v for k, v in no_data_payload(ctx).items()
                            if k not in payload})
            exit_no_data(ctx, payload)
        exit_if_withheld_no_verdict(ctx, consensus, payload)  # no_personas -> exit 1
        click.echo(_json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        return

    if no_data:
        from augur.cli_format import format_box
        from augur.consensus_display import display_score, display_signal
        click.echo(format_box([
            f"Signal:     {display_signal(consensus)}",
            f"Score:      {display_score(consensus)}",
            "Position Size: n/a",
        ], title=f"{ticker.upper()} Consensus"))
        exit_no_data(ctx)
    exit_if_withheld_no_verdict(ctx, consensus)  # no_personas -> exit 1

    if fund:
        for line in fund_consensus_lines(ticker.upper(), ctx, results, consensus):
            click.echo(line)
        return

    from augur.cli_format import format_box, format_table, signal_icon, clean_output

    # Summary box
    icon = signal_icon(consensus.signal.value)
    box_lines = [
        f"Signal:     {icon} {consensus.signal.value.upper()}",
        f"Score:      {score_text(consensus.score, consensus.signal)}/10",
        f"Confidence: {consensus.confidence:.0%}",
    ]
    pos = consensus.metadata.get("position_sizing", {})
    if pos:
        box_lines.append(f"Position Size: {pos.get('position_pct', 0):.1f}%")
    box_lines.append(f"Reasoning:  {clean_output(consensus.reasoning)}")
    click.echo(format_box(box_lines, title=f"{ticker.upper()} Consensus"))

    if consensus.key_findings:
        click.echo("\nKey Findings:")
        for f in consensus.key_findings:
            click.echo(f"  - {clean_output(f)}")

    if consensus.risks:
        click.echo("\nRisks:")
        for r in consensus.risks:
            click.echo(f"  - {clean_output(r)}")

    # Show individual agent breakdown as aligned table
    click.echo(f"\n--- Agent Breakdown ({plural(len(results), 'agent')}) ---")
    headers = ["Agent", "Signal", "Score"]
    rows = []
    for agent_id, result in sorted(results.items()):
        rows.append([
            name_of(result, ctx.lang),
            f"{signal_icon(result.signal.value)} {result.signal.value}",
            f"{score_fixed(result.score)}/10",
        ])
    click.echo(format_table(headers, rows))


@click.command("report")
@click.argument("ticker")
@click.option("--output", "-o", default=None, help="Save report to file")
@click.option("--pe", type=float, default=None, help="PE ratio")
@click.option("--pb", type=float, default=None, help="PB ratio")
@click.option("--roe", type=float, default=None, help="Return on equity (decimal)")
@click.option("--gross-margins", type=float, default=None, help="Gross margins (decimal)")
@click.option("--revenue-growth", type=float, default=None, help="Revenue growth (decimal)")
@click.option("--debt-ratio", type=float, default=None, help="Debt/assets ratio (decimal)")
@click.option("--fcf", type=float, default=None, help="Free cash flow (billions USD)")
@click.option("--market-cap", type=float, default=None, help="Market cap (billions USD)")
@click.option("--price", type=float, default=None, help="Current stock price")
@click.option("--sector", default="", help="Sector name")
@click.option("--industry", default="", help="Industry name")
def report_cmd(ticker, output, pe, pb, roe, gross_margins, revenue_growth, debt_ratio, fcf, market_cap, price, sector, industry):
    """Generate a deep analysis report for a ticker.

    \b
    Examples:
      augur report AAPL                     # Auto-fetch & generate report
      augur report NVDA --pe 60 --roe 0.45  # Manual metrics
      augur report TSLA -o tsla_report.md   # Save to file
    """
    from augur.personas.base import MarketContext
    from augur.registry import AgentRegistry, DecisionCoordinator
    from augur.report import generate_report

    # Check if user provided any metrics
    user_metrics = {k: v for k, v in {
        "pe": pe, "pb": pb, "roe": roe, "gross_margins": gross_margins,
        "revenue_growth": revenue_growth, "debt_ratio": debt_ratio,
        "fcf": fcf, "market_cap": market_cap, "price": price,
    }.items() if v is not None}
    _exit_on_bad_metrics(user_metrics)

    if not user_metrics:
        # Auto-fetch from yfinance
        ctx = _auto_fetch_context(ticker)
        if context_lacks_analysis_data(ctx):
            # No 18-master report on all-zero metrics.
            exit_no_data(ctx)
        ticker = ctx.ticker  # canonical form, e.g. 600519 -> 600519.SS
    else:
        ctx = MarketContext(
            ticker=ticker.upper(),
            pe=pe or 0,
            pb=pb or 0,
            roe=roe or 0,
            gross_margins=gross_margins or 0,
            revenue_growth=revenue_growth or 0,
            debt_ratio=debt_ratio or 0,
            fcf=fcf or 0,
            market_cap=market_cap or 0,
            price=price or 0,
            sector=sector or "",
            industry=industry or "",
        )

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)

    click.echo(f"Generating deep report for {ticker.upper()}...\n", err=True)
    results = coordinator.analyze_with_all(ctx)
    consensus = coordinator.get_consensus(results, ticker=ticker.upper(), context=ctx)
    exit_if_withheld_no_verdict(ctx, consensus)

    report = generate_report(ticker.upper(), ctx, results, consensus)

    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(report)
        click.echo(f"Report saved to: {output}" if ctx.lang == "en" else f"报告已保存至: {output}")
    else:
        click.echo(report)


@click.command("list-personas")
def list_personas_cmd():
    """List all available personas.

    \b
    Examples:
      augur list-personas
    """
    from augur.registry import AgentRegistry

    registry = AgentRegistry()
    agents = registry.get_all()

    click.echo(f"Available Personas ({len(agents)} total):\n")
    click.echo(f"{'ID':<20s} {'Name':<25s} {'Philosophy'}")
    click.echo("-" * 70)
    for agent in agents:
        # --lang / AUGUR_LANG: English name and keywords for Chinese entries (v14.3).
        from augur.bots.utils import persona_name, persona_philosophy
        from augur.i18n import resolve_lang
        lang = resolve_lang()
        philosophy = ", ".join(persona_philosophy(agent, lang)[:2]) if agent.philosophy else ""
        click.echo(f"{agent.agent_id:<20s} {persona_name(agent, lang):<25s} {philosophy}")
    if registry.shadowed_yaml:
        click.echo("\nNot loaded (a built-in persona has the same id): "
                   + ", ".join(f"{aid} ({name})" for aid, name in registry.shadowed_yaml)
                   + ". Rename agent_id in the YAML file to use it.")
