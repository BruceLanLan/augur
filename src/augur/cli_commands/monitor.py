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
      augur watchlist watch AAPL NVDA TSLA            # Watch 3 tickers, refresh every 60s
      augur watchlist watch AAPL --interval 30        # Refresh every 30s
      augur watchlist watch NVDA --persona buffett    # Use Buffett persona
      augur watchlist watch AAPL --alert-above 7.5   # Alert when score > 7.5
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

                    from augur.consensus_display import score_text as _score_text
                    score_text = ("--" if no_reading
                                  else f"{_score_text(score, signal.lower())}/10")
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


def _parse_current_weights(spec):
    """Parse ``--weights`` (current holdings) into ``{TICKER: fraction}``.

    Accepts a JSON object (``'{"AAPL": 0.5}'``) or ``'AAPL:0.5,NVDA:0.3'``.
    Weights are fractions of the portfolio in [0, 1] summing to at most 1
    (the remainder is cash). Raises ``click.BadParameter`` otherwise.
    """
    import json as _json

    if spec is None:
        return {}
    text = spec.strip()
    if not text:
        raise click.BadParameter("empty weights", param_hint="--weights")
    pairs = []
    if text.startswith("{"):
        try:
            obj = _json.loads(text)
        except ValueError as exc:
            raise click.BadParameter(f"invalid JSON: {exc}", param_hint="--weights")
        if not isinstance(obj, dict):
            raise click.BadParameter("JSON weights must be an object", param_hint="--weights")
        pairs = list(obj.items())
    else:
        for item in text.split(","):
            if not item.strip():
                continue
            if ":" not in item:
                raise click.BadParameter(
                    f"expected TICKER:WEIGHT, got {item.strip()!r}", param_hint="--weights")
            tk, _, val = item.rpartition(":")
            pairs.append((tk, val))

    from augur.consensus_display import canonical_ticker

    weights = {}
    for tk, val in pairs:
        tk = str(tk).strip().upper()
        if not tk:
            raise click.BadParameter("empty ticker", param_hint="--weights")
        # v15: same key as the analysed row (700.HK -> 0700.HK, 600519 ->
        # 600519.SS), or the holding is never matched and gets analysed twice.
        tk = canonical_ticker(tk)
        try:
            w = float(val)
        except (TypeError, ValueError):
            raise click.BadParameter(f"weight for {tk} is not a number: {val!r}",
                                     param_hint="--weights")
        if not 0.0 <= w <= 1.0:
            raise click.BadParameter(
                f"weight for {tk} must be a fraction between 0 and 1 (got {w})",
                param_hint="--weights")
        weights[tk] = weights.get(tk, 0.0) + w
    total = sum(weights.values())
    if total > 1.0 + 1e-6:
        raise click.BadParameter(
            f"weights sum to {total:.4g} > 1; give fractions of the whole portfolio",
            param_hint="--weights")
    return weights


@click.command("portfolio")
@click.argument("tickers", nargs=-1, required=False)
@click.option("--weights", default=None,
              help="Your current holdings as fractions, to compare with the suggestion: "
                   "'AAPL:0.5,NVDA:0.3' or JSON. Tickers not listed are added to the analysis.")
@click.option("--format", "fmt", type=click.Choice(["text", "json"]), default="text", help="Output format")
@click.option("--capital", type=click.FloatRange(min=0, min_open=True), default=100_000, show_default=True,
              help="Portfolio size the dollar amounts are computed for.")
def portfolio_cmd(tickers, weights, fmt, capital):
    """Portfolio allocation suggestion from the consensus position size.

    Funds (ETFs) get no position size: their consensus reads technicals only,
    so the row shows n/a and the fund stays in cash.

    \b
    Examples:
      augur portfolio AAPL NVDA TSLA         # Analyze 3 tickers
      augur portfolio                         # Use watchlist
      augur portfolio AAPL NVDA --format json # JSON output
      augur portfolio AAPL --capital 25000    # Dollar amounts for $25,000
      augur portfolio --weights 'AAPL:0.5,NVDA:0.3'  # Compare with current holdings
    """
    import json as _json
    from augur.consensus_display import score_text, shown_score, withheld_code
    from augur.etf import is_fund
    from augur.registry import AgentRegistry, DecisionCoordinator

    DEFAULT_CAPITAL = int(capital) if float(capital).is_integer() else capital
    current = _parse_current_weights(weights)

    # Resolve tickers: argument list (plus any held ticker) or watchlist
    from augur.consensus_display import canonical_ticker

    ticker_list = list(tickers)
    listed = {canonical_ticker(tk) for tk in ticker_list}
    ticker_list += [tk for tk in current if tk not in listed]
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

    # v15: one row per security. "600519 600519.SS" (or a watchlist that
    # holds both) used to size the same stock twice.
    ticker_list, duplicates = _dedupe_tickers(ticker_list)
    if duplicates and fmt == "text":
        for canon, inputs in duplicates.items():
            click.echo(f"Note: {', '.join(inputs)} are the same security ({canon}); "
                       f"analysed and sized once.", err=True)

    registry = AgentRegistry()
    coordinator = DecisionCoordinator(registry)

    rows = []  # list of dicts with ticker, signal, score, position_pct
    errors = []
    seen = set()

    for ticker in ticker_list:
        t = ticker.upper()
        if fmt == "text":
            click.echo(f"Analyzing {t}...")
        try:
            ctx = _auto_fetch_context(t)
            t = ctx.ticker or t  # canonical: 600519 -> 600519.SS
            if t in seen:
                # The provider resolved two different inputs to one security.
                duplicates.setdefault(t, [t]).append(ticker)
                if fmt == "text":
                    click.echo(f"Note: {ticker} resolves to {t}, already analysed; skipped.",
                               err=True)
                continue
            seen.add(t)
            results = coordinator.analyze_with_all(ctx)
            consensus = coordinator.get_consensus(results, ticker=t, context=ctx)

            pos = consensus.metadata.get("position_sizing", {})
            position_pct = pos.get("position_pct", 0.0) if pos else 0.0

            # NEUTRAL/BEARISH: 0% allocation. The consensus engine already
            # sizes these at 0; kept as a guard for risk-manager adjustments.
            from augur.personas.base import SignalType
            if consensus.signal != SignalType.BULLISH:
                position_pct = 0.0

            row = {
                "ticker": t,
                "signal": consensus.signal.value.upper(),
                # v15: agrees with the signal (6.9909 NEUTRAL -> 6.99, not 7.0)
                "score": shown_score(consensus.score, consensus.signal)[0],
                "position_pct": round(position_pct, 1),
            }
            if is_fund(ctx) or consensus.metadata.get("fund_basis"):
                # No position sizing for funds (consensus shows "n/a (fund)").
                from augur.consensus_display import _non_company_kind
                row["fund"] = True
                row["non_company_kind"] = _non_company_kind(consensus)  # fund / index / crypto
                row["position_pct"] = 0.0
            if consensus.metadata.get("consensus_withheld"):
                # Funds (too few applicable personas), no data or no personas:
                # no signal, no score, no position. The portfolio keeps going
                # (no exit code 3 for one ticker); the row says why.
                row["signal"] = "WITHHELD"
                row["score"] = None
                row["position_pct"] = 0.0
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
    total_invested_pct = sum(r["position_pct"] for r in rows)
    if total_invested_pct > 100.0:
        # Normalize proportionally
        factor = 100.0 / total_invested_pct
        for r in rows:
            r["position_pct"] = round(r["position_pct"] * factor, 1)
        total_invested_pct = 100.0

    cash_pct = round(100.0 - total_invested_pct, 1)

    comparison = _compare_with_current(rows, current, cash_pct) if current else None

    if fmt == "json":
        # v15: "position_pct"; "kelly_pct" kept one version as a deprecated alias.
        payload = {
            "tickers": [{**r, "kelly_pct": r["position_pct"]} for r in rows],
            "cash_pct": cash_pct,
            "total_invested_pct": round(total_invested_pct, 1),
            "capital": DEFAULT_CAPITAL,
            "errors": [{"ticker": t, "error": e} for t, e in errors],
        }
        if duplicates:
            payload["duplicates"] = [{"ticker": canon, "inputs": inputs,
                                      "note": "same security, analysed and sized once"}
                                     for canon, inputs in duplicates.items()]
        if comparison is not None:
            payload["current_vs_suggested"] = comparison
        click.echo(_json.dumps(payload, ensure_ascii=False, indent=2))
        return

    # Text output — portfolio table
    separator = "─" * 62
    click.echo("")
    click.echo("PORTFOLIO ANALYSIS")
    click.echo(separator)
    click.echo(f"{'Ticker':<10s} {'Signal':<10s} {'Score':<8s} {'Position%':<10s} {'Suggested Alloc'}")
    click.echo(separator)

    for r in rows:
        alloc_pct = r["position_pct"]
        alloc_dollars = int(alloc_pct / 100 * DEFAULT_CAPITAL)
        ticker_str = r["ticker"]
        signal_str = r["signal"]
        score_str = "--" if r.get("score") is None else score_text(r["score"], r["signal"].lower())
        position_str = f"{alloc_pct:.1f}%"
        if r.get("withheld_code") in ("no_data", "no_personas", "no_usable_weight"):
            position_str, alloc_str = f"n/a ({r['withheld_code'].replace('_', ' ')})", "n/a"
        elif r.get("fund"):
            position_str, alloc_str = f"n/a ({r.get('non_company_kind', 'fund')})", "n/a"
        elif alloc_pct > 0:
            alloc_str = f"{alloc_pct:.1f}% (${alloc_dollars:,})"
        else:
            alloc_str = "0.0%"
        click.echo(f"{ticker_str:<10s} {signal_str:<10s} {score_str:<8s} {position_str:<10s} {alloc_str}")

    # Cash row
    cash_dollars = int(cash_pct / 100 * DEFAULT_CAPITAL)
    cash_alloc_str = f"{cash_pct:.1f}% (${cash_dollars:,})"
    click.echo(f"{'CASH':<10s} {'':<10s} {'':<8s} {'':<10s} {cash_alloc_str}")
    click.echo(separator)
    click.echo(f"Total invested: {total_invested_pct:.1f}% | Cash: {cash_pct:.1f}%")
    click.echo(f"Dollar amounts assume a portfolio of ${DEFAULT_CAPITAL:,.0f} (change with --capital).")
    if comparison is not None:
        _echo_comparison(comparison, DEFAULT_CAPITAL)


def _dedupe_tickers(tickers):
    """``(unique canonical tickers in input order, {canonical: [inputs]})``.

    The second value lists only securities given more than once (e.g.
    ``600519`` and ``600519.SS``)."""
    from augur.consensus_display import canonical_ticker

    order, inputs = [], {}
    for tk in tickers:
        canon = canonical_ticker(tk)
        if not canon:
            continue
        if canon not in inputs:
            order.append(canon)
            inputs[canon] = []
        inputs[canon].append(str(tk).strip())
    return order, {c: v for c, v in inputs.items() if len(v) > 1}


def _compare_with_current(rows, current, cash_pct):
    """Current holding vs suggested allocation, in percent of the portfolio."""
    by_ticker = {r["ticker"]: r for r in rows}
    out = []
    for tk in list(dict.fromkeys(list(by_ticker) + list(current))):
        cur = round(current.get(tk, 0.0) * 100, 1)
        row = {"ticker": tk, "current_pct": cur, "suggested_pct": None, "change_pct": None}
        r = by_ticker.get(tk)
        # No position size means no suggestion -- never shown as "sell to 0%".
        if r is None:
            row["note"] = "analysis failed"
        elif r.get("fund"):
            row["note"] = f"{r.get('non_company_kind', 'fund')}: no position sizing"
        elif r.get("consensus_withheld"):
            row["note"] = "consensus withheld"
        else:
            row["suggested_pct"] = r["position_pct"]
            row["change_pct"] = round(r["position_pct"] - cur, 1)
        out.append(row)
    cur_cash = round(100.0 - sum(current.values()) * 100, 1)
    cash_row = {"ticker": "CASH", "current_pct": cur_cash, "suggested_pct": cash_pct,
                "change_pct": round(cash_pct - cur_cash, 1)}
    if any(r["suggested_pct"] is None for r in out):
        # Unsized holdings would otherwise read as "move them to cash".
        cash_row.update(suggested_pct=None, change_pct=None,
                        note="not comparable: some holdings have no suggestion")
    out.append(cash_row)
    return out


def _echo_comparison(comparison, capital):
    separator = "─" * 62
    click.echo("")
    click.echo("CURRENT vs SUGGESTED")
    click.echo(separator)
    click.echo(f"{'Ticker':<10s} {'Current':<10s} {'Suggested':<11s} {'Change':<10s} {'Change $'}")
    click.echo(separator)
    for r in comparison:
        cur = f"{r['current_pct']:.1f}%"
        if r["suggested_pct"] is None:
            click.echo(f"{r['ticker']:<10s} {cur:<10s} {'n/a':<11s} {'n/a':<10s} {r.get('note', '')}")
            continue
        sug = f"{r['suggested_pct']:.1f}%"
        chg = f"{r['change_pct']:+.1f}%"
        dollars = int(r["change_pct"] / 100 * capital)
        click.echo(f"{r['ticker']:<10s} {cur:<10s} {sug:<11s} {chg:<10s} {dollars:+,}")
    click.echo(separator)
