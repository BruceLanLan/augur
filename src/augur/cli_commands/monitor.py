# -*- coding: utf-8 -*-
"""augur.cli_commands.monitor - watch / portfolio"""

import click

from augur.cli_helpers import _auto_fetch_context


@click.command("watch")
@click.argument("tickers", nargs=-1, required=True)
@click.option("--interval", default=60, show_default=True, help="Refresh interval in seconds")
@click.option("--persona", default=None, help="Use specific persona (default: consensus)")
@click.option("--alert-above", default=None, type=float, help="Alert when score above threshold")
@click.option("--alert-below", default=None, type=float, help="Alert when score below threshold")
def watch_cmd(tickers, interval, persona, alert_above, alert_below):
    """Watch tickers and refresh analysis at a set interval.

    \b
    Examples:
      augur watch AAPL NVDA TSLA            # Watch 3 tickers, refresh every 60s
      augur watch AAPL --interval 30        # Refresh every 30s
      augur watch NVDA --persona buffett    # Use Buffett persona
      augur watch AAPL --alert-above 7.5   # Alert when score > 7.5
    """
    import time

    from augur.consensus_display import consensus_withheld, display_signal, persona_abstained
    from augur.registry import AgentRegistry, DecisionCoordinator

    registry = AgentRegistry()

    if persona:
        agent = registry.get(persona)
        if not agent:
            click.echo(f"Error: Persona '{persona}' not found.", err=True)
            click.echo(f"  Available: {', '.join(a.agent_id for a in registry.get_all())}", err=True)
            raise SystemExit(1)
    else:
        agent = None

    click.echo(f"Watching {len(tickers)} ticker(s) — refresh every {interval}s. Press Ctrl+C to stop.\n")

    try:
        while True:
            from datetime import datetime
            timestamp = datetime.now().strftime("%H:%M:%S")
            click.echo(f"[{timestamp}]")

            for ticker in tickers:
                try:
                    ctx = _auto_fetch_context(ticker)

                    coordinator = DecisionCoordinator(registry)
                    if agent:
                        result = coordinator.analyze_selected(ctx, [agent.agent_id]).get(agent.agent_id)
                        if result is None:
                            # No market data: no persona reading (v14.5.2).
                            score, signal, no_reading = 0.0, "WITHHELD (no data)", True
                        else:
                            score = result.score
                            signal = result.signal.value.upper()
                            # An abstaining persona's 5.0 is not a reading.
                            no_reading = persona_abstained(result)
                            if no_reading:
                                signal = "N/A"
                    else:
                        results = coordinator.analyze_with_all(ctx)
                        consensus = coordinator.get_consensus(results, ticker=ctx.ticker, context=ctx)
                        score = consensus.score
                        signal = consensus.signal.value.upper()
                        # A withheld consensus's 5.0 is a placeholder.
                        no_reading = consensus_withheld(consensus)
                        if no_reading:
                            signal = display_signal(consensus)

                    change_pct = ctx.change_pct
                    if change_pct >= 0:
                        change_str = f"↑ +{change_pct:.2%}"
                    else:
                        change_str = f"↓ {change_pct:.2%}"

                    score_text = "--" if no_reading else f"{score:.1f}/10"
                    line = f"  {ticker.upper():<8s} {signal:<10s} {score_text}  {change_str}"

                    alerts = []
                    if not no_reading and alert_above is not None and score > alert_above:
                        alerts.append(f"ALERT: score {score:.1f} > {alert_above}")
                    if not no_reading and alert_below is not None and score < alert_below:
                        alerts.append(f"ALERT: score {score:.1f} < {alert_below}")

                    if alerts:
                        line += "  *** " + " | ".join(alerts) + " ***"

                    click.echo(line)

                except Exception as e:
                    click.echo(f"  {ticker.upper():<8s} ERROR: {e}")

            click.echo("")
            time.sleep(interval)

    except KeyboardInterrupt:
        click.echo("\nStopped.")


@click.command("portfolio")
@click.argument("tickers", nargs=-1, required=False)
@click.option("--weights", default=None, help="Manual weight overrides as JSON or 'AAPL:0.5,NVDA:0.3'")
@click.option("--days", type=int, default=None, help="Lookback days for fetch context (reserved)")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text", help="Output format")
@click.option("--capital", type=click.FloatRange(min=0, min_open=True), default=100_000, show_default=True,
              help="Portfolio size the dollar amounts are computed for.")
def portfolio_cmd(tickers, weights, days, fmt, capital):
    """Portfolio allocation suggestion using Kelly fractions.

    Funds (ETFs) get no Kelly size: their consensus reads technicals only,
    so the row shows n/a and the fund stays in cash.

    \b
    Examples:
      augur portfolio AAPL NVDA TSLA         # Analyze 3 tickers
      augur portfolio                         # Use watchlist
      augur portfolio AAPL NVDA --format json # JSON output
      augur portfolio AAPL --capital 25000    # Dollar amounts for $25,000
    """
    import json as _json
    from augur.consensus_display import withheld_code
    from augur.etf import is_fund
    from augur.registry import AgentRegistry, DecisionCoordinator

    DEFAULT_CAPITAL = int(capital) if float(capital).is_integer() else capital

    # Resolve tickers: argument list or watchlist
    ticker_list = list(tickers)
    if not ticker_list:
        from augur.cron import load_watchlist
        config = load_watchlist()
        watchlist = config.get("watchlist", [])
        ticker_list = [item.get("ticker", "") for item in watchlist if item.get("ticker")]
        if not ticker_list:
            click.echo("No tickers provided and watchlist is empty.", err=True)
            click.echo("  Add tickers: augur watchlist add TICKER", err=True)
            raise SystemExit(1)
        if fmt == "text":
            click.echo(f"Using watchlist: {', '.join(ticker_list)}\n")

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)

    rows = []  # list of dicts with ticker, signal, score, kelly_pct
    errors = []

    for ticker in ticker_list:
        t = ticker.upper()
        if fmt == "text":
            click.echo(f"Analyzing {t}...")
        try:
            ctx = _auto_fetch_context(t)
            t = ctx.ticker or t  # canonical: 600519 -> 600519.SS
            results = coordinator.analyze_with_all(ctx)
            consensus = coordinator.get_consensus(results, ticker=t, context=ctx)

            pos = consensus.metadata.get("position_sizing", {})
            kelly_pct = pos.get("position_pct", 0.0) if pos else 0.0

            # NEUTRAL/BEARISH: 0% allocation. The consensus engine already
            # sizes these at 0; kept as a guard for risk-manager adjustments.
            from augur.personas.base import SignalType
            if consensus.signal != SignalType.BULLISH:
                kelly_pct = 0.0

            row = {
                "ticker": t,
                "signal": consensus.signal.value.upper(),
                "score": round(consensus.score, 1),
                "kelly_pct": round(kelly_pct, 1),
            }
            if is_fund(ctx) or consensus.metadata.get("fund_basis"):
                # No position sizing for funds (consensus shows "n/a (fund)").
                row["fund"] = True
                row["kelly_pct"] = 0.0
            if consensus.metadata.get("consensus_withheld"):
                # Funds (too few applicable personas), no data or no personas:
                # no signal, no score, no position. The portfolio keeps going
                # (no exit code 3 for one ticker); the row says why.
                row["signal"] = "WITHHELD"
                row["score"] = None
                row["kelly_pct"] = 0.0
                row["consensus_withheld"] = True
                row["withheld_code"] = withheld_code(consensus)
            rows.append(row)
        except Exception as e:
            errors.append((t, str(e)))
            if fmt == "text":
                click.echo(f"  Warning: {t} failed: {e}", err=True)

    if not rows and not errors:
        click.echo("No results.", err=True)
        raise SystemExit(1)

    # Compute allocations — cap total at 100%
    total_invested_pct = sum(r["kelly_pct"] for r in rows)
    if total_invested_pct > 100.0:
        # Normalize proportionally
        factor = 100.0 / total_invested_pct
        for r in rows:
            r["kelly_pct"] = round(r["kelly_pct"] * factor, 1)
        total_invested_pct = 100.0

    cash_pct = round(100.0 - total_invested_pct, 1)

    if fmt == "json":
        payload = {
            "tickers": rows,
            "cash_pct": cash_pct,
            "total_invested_pct": round(total_invested_pct, 1),
            "capital": DEFAULT_CAPITAL,
            "errors": [{"ticker": t, "error": e} for t, e in errors],
        }
        click.echo(_json.dumps(payload, ensure_ascii=False, indent=2))
        return

    # Text output — portfolio table
    separator = "─" * 62
    click.echo("")
    click.echo("PORTFOLIO ANALYSIS")
    click.echo(separator)
    click.echo(f"{'Ticker':<10s} {'Signal':<10s} {'Score':<8s} {'Kelly%':<10s} {'Suggested Alloc'}")
    click.echo(separator)

    for r in rows:
        alloc_pct = r["kelly_pct"]
        alloc_dollars = int(alloc_pct / 100 * DEFAULT_CAPITAL)
        ticker_str = r["ticker"]
        signal_str = r["signal"]
        score_str = "--" if r.get("score") is None else f"{r['score']:.1f}"
        kelly_str = f"{alloc_pct:.1f}%"
        if r.get("withheld_code") in ("no_data", "no_personas"):
            kelly_str, alloc_str = f"n/a ({r['withheld_code'].replace('_', ' ')})", "n/a"
        elif r.get("fund"):
            kelly_str, alloc_str = "n/a (fund)", "n/a"
        elif alloc_pct > 0:
            alloc_str = f"{alloc_pct:.1f}% (${alloc_dollars:,})"
        else:
            alloc_str = "0.0%"
        click.echo(f"{ticker_str:<10s} {signal_str:<10s} {score_str:<8s} {kelly_str:<10s} {alloc_str}")

    # Cash row
    cash_dollars = int(cash_pct / 100 * DEFAULT_CAPITAL)
    cash_alloc_str = f"{cash_pct:.1f}% (${cash_dollars:,})"
    click.echo(f"{'CASH':<10s} {'':<10s} {'':<8s} {'':<10s} {cash_alloc_str}")
    click.echo(separator)
    click.echo(f"Total invested: {total_invested_pct:.1f}% | Cash: {cash_pct:.1f}%")
    click.echo(f"Dollar amounts assume a portfolio of ${DEFAULT_CAPITAL:,.0f} (change with --capital).")
