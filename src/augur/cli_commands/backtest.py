# -*- coding: utf-8 -*-
"""augur.cli_commands.backtest - backtest / ic-report"""

import click

from augur.backtest_pnl import RULES


@click.command("backtest")
@click.argument("ticker", required=False, default="AAPL")
@click.option("--days", type=int, default=30, help="Number of days to backtest")
@click.option("--demo", is_flag=True, help="Use generated sample data (offline, deterministic, never real)")
@click.option("--live", is_flag=True, help="[default behavior] Use real historical data from yfinance — kept for backward compatibility with existing scripts")
@click.option("--cost-bps", type=float, default=5.0, show_default=True,
              help="Transaction cost in basis points per unit of turnover (0 = none)")
@click.option("--bearish", type=click.Choice(["flat", "short"]), default="flat", show_default=True,
              help="Position on a bearish consensus: flat (default) or short")
@click.option("--risk-free", type=float, default=0.0, show_default=True,
              help="Annual risk-free rate for the Sharpe ratio, as a fraction (0.04 = 4%)")
@click.option("--rule", type=click.Choice(list(RULES)),
              default="majority", show_default=True,
              help="How the masters' readings become a position: majority vote (long/flat), "
                   "or a fractional exposure from the mean score, the net vote or the "
                   "agreement-damped mean score (docs/research/SIGNAL_STUDY_2026-12.md)")
@click.option("--agents", "show_agents", is_flag=True, help="Also print each master's own P&L")
@click.option("--json", "as_json", is_flag=True, help="Print the P&L result as JSON (fractions)")
def backtest_cmd(ticker, days, demo, live, cost_bps, bearish, risk_free, rule, show_agents, as_json):
    """Run historical backtest on a ticker.

    Real historical data (yfinance) is now the default — no --live flag
    needed. Pass --demo for offline/no-network synthetic data; it is never
    silently substituted if a live fetch fails, since a fake "backtest
    result" that looks real is worse than a clear error.

    \b
    Besides IC / hit rate, the replayed consensus signal is traded (long when
    bullish, flat when neutral, flat or short when bearish, filled at the next
    bar) and compared with buy-and-hold; see docs/BACKTEST_METRICS.md.

    \b
    Examples:
      augur backtest AAPL --days 30          # Real data (default)
      augur backtest AAPL --days 250 --cost-bps 10 --bearish short
      augur backtest MSFT --days 250 --rule mean_score
      augur backtest NVDA --days 60 --demo   # Offline synthetic data
    """
    if live and demo:
        click.echo("Error: --live and --demo are mutually exclusive.", err=True)
        raise SystemExit(1)

    from augur.backtest import Backtester
    from augur.backtest_pnl import PnLConfig

    try:
        pnl_config = PnLConfig(cost_bps=cost_bps, bearish=bearish, risk_free=risk_free, rule=rule)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    if not as_json:
        click.echo(f"Running backtest for {ticker.upper()} ({days} days)...\n")

    if demo:
        from augur.backtest import generate_sample_data
        historical_data, forward_returns = generate_sample_data(ticker, days)
        backtester = Backtester()
        result = backtester.run_backtest(ticker, historical_data, forward_returns, data_source="demo",
                                         pnl_config=pnl_config)
        if as_json:
            _echo_json(result)
            return
        click.echo(_summary_text(result))
        click.echo(f"\nTotal records: {len(result.records)}")
        _echo_pnl(result.pnl, show_agents)
        click.echo("\n[Data source: demo data (--demo; not real history, not counted in the leaderboard)]")
        return

    # Default (and --live, now a no-op alias): real data. No silent fallback
    # to demo on failure — a wrong-looking-real number is worse than an
    # honest error (docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md debt 2).
    from augur.optional_deps import is_available
    if not is_available("augur.data"):
        click.echo(
            "Error: Package 'augur.data' is required for real-time market data fetching but is not installed.\n"
            "  Install with: pip install 'augur-agents[data]'\n"
            "  Or pass --demo to use offline synthetic data instead.",
            err=True,
        )
        raise SystemExit(1)

    try:
        backtester = Backtester()
        result = backtester.run_live_backtest(ticker, days=days, pnl_config=pnl_config)
    except ImportError as e:
        click.echo(
            f"Error: {e}\n"
            f"  Install with: pip install 'augur-agents[data]'\n"
            f"  Or pass --demo to use offline synthetic data instead.",
            err=True,
        )
        raise SystemExit(1)
    except Exception as e:
        click.echo(
            f"Error fetching live data for {ticker.upper()}: {e}\n"
            f"  Suggestion: Check network connection or try a different ticker.\n"
            f"  Or pass --demo to use offline synthetic data instead.",
            err=True,
        )
        raise SystemExit(1)

    if as_json:
        _echo_json(result)
        return
    click.echo(_summary_text(result))
    click.echo(f"\nTotal records: {len(result.records)}")
    _echo_pnl(result.pnl, show_agents)
    click.echo("\n[Data source: yfinance price history (live)]")


def _summary_text(result, lang=None) -> str:
    """IC summary in the CLI language; zh prints ``result.summary`` unchanged."""
    from augur.i18n import resolve_lang

    lang = resolve_lang(lang)
    if lang == "zh" or not (result.agent_ics or result.records):
        return result.summary
    from augur.backtest import format_ic_summary

    return format_ic_summary(result.agent_ics, result.consensus_ic, result.ticker, lang)


def _echo_json(result) -> None:
    import json

    click.echo(json.dumps({
        "ticker": result.ticker,
        "data_source": result.data_source,
        "consensus_ic": result.consensus_ic,
        "total_records": len(result.records),
        "pnl": result.pnl,
    }, ensure_ascii=False, indent=2))


def format_pnl(pnl, show_agents: bool = False, lang=None) -> str:
    """Plain-text metrics table (strategy vs buy-and-hold) for a P&L dict."""
    from augur.i18n import Translator

    _ = Translator(lang, "backtest")
    if not pnl:
        return ""
    na = _("na")

    def pct(v, signed=True):
        if v is None:
            return na
        return f"{v * 100:+.2f}%" if signed else f"{v * 100:.2f}%"

    def num(v):
        return na if v is None else f"{v:.2f}"

    lines = ["", _("pnl_title")]
    if pnl.get("synthetic"):
        lines.append(_("synthetic"))
    cfg = pnl.get("config") or {}
    if pnl.get("status") != "ok":
        lines.append(_("no_signals", reason=_("reason_" + (pnl.get("reason_code") or pnl.get("status") or "no_signals"))))
        b = pnl.get("benchmark")
        if b:
            lines.append(_("benchmark_only", total=b["total_return"], mdd=b["max_drawdown"], n=b["n_bars"]))
        return "\n".join(lines)

    rule = pnl.get("rule") or cfg.get("rule") or "majority"
    rule_kw = dict(bearish=_("bearish_" + cfg.get("bearish", "flat")),
                   fill=_("fill_" + pnl.get("fill", "next_close")),
                   cost_bps=cfg.get("cost_bps", 0.0), rf=cfg.get("risk_free", 0.0))
    if rule == "majority":
        lines.append(_("pnl_rule", **rule_kw))
    else:
        lines.append(_("pnl_rule_scored", rule=_("rule_" + rule), **rule_kw))
    lines.append(_("pnl_window", start=pnl["start_date"], end=pnl["end_date"], n=pnl["n_bars"],
                   signal_days=pnl.get("signal_days", 0), carried=pnl.get("carried_days", 0)))
    if pnl.get("asset_type") == "etf":
        lines.append(_("fund_replay", withheld=pnl.get("withheld_days", 0)))
    if pnl.get("sec_entity"):
        lines.append(_("sec_entity", label=pnl["sec_entity"]))
    if pnl.get("low_sample"):
        lines.append(_("low_sample", n=pnl["n_bars"], min_bars=pnl.get("min_bars", 60)))

    s, b = pnl["strategy"], pnl["benchmark"]

    def dd_dates(m):
        if not m.get("max_drawdown_trough_date"):
            return na
        rec = m.get("max_drawdown_recovery_date") or _("recovered_none")
        return f"{m['max_drawdown_peak_date']} → {m['max_drawdown_trough_date']} → {rec}"

    rows = [
        (_("m_total"), pct(s["total_return"]), pct(b["total_return"])),
        (_("m_annual"), pct(s["annualized_return"]), pct(b["annualized_return"])),
        (_("m_vol"), pct(s["volatility"], False), pct(b["volatility"], False)),
        (_("m_sharpe"), num(s["sharpe_ratio"]), num(b["sharpe_ratio"])),
        (_("m_mdd"), pct(s["max_drawdown"], False), pct(b["max_drawdown"], False)),
        (_("m_mdd_dates"), dd_dates(s), dd_dates(b)),
        (_("m_exposure"), pct(s["exposure"], False), pct(b["exposure"], False)),
        (_("m_trades"), str(s.get("trades", 0)), "1"),
    ]
    if rule != "majority" and s.get("avg_position") is not None:
        rows.insert(-1, (_("m_avg_position"), pct(s["avg_position"], False),
                         pct(b.get("avg_position"), False)))
    w0 = max(_width(r[0]) for r in rows + [(_("col_metric"),)]) + 2
    w1 = max(max(_width(r[1]) for r in rows), _width(_("col_strategy"))) + 2
    lines.append(_pad(_("col_metric"), w0) + _pad(_("col_strategy"), w1) + _("col_benchmark"))
    for name, sv, bv in rows:
        lines.append(_pad(name, w0) + _pad(sv, w1) + bv)
    lines.append(f"{_('m_excess')}: {pct(pnl.get('excess_return'))}")

    if show_agents and pnl.get("agents"):
        lines += ["", _("agents_title")]
        lines.append(_pad(_("col_agent"), 22) + _pad(_("m_total"), 14) + _pad(_("m_mdd"), 14)
                     + _pad(_("m_sharpe"), 14) + _pad(_("m_exposure"), 16) + _("m_trades"))
        for a in pnl["agents"]:
            lines.append(_pad(a["agent_id"], 22) + _pad(pct(a["total_return"]), 14)
                         + _pad(pct(a["max_drawdown"], False), 14) + _pad(num(a["sharpe_ratio"]), 14)
                         + _pad(pct(a["exposure"], False), 16) + str(a["trades"]))
    return "\n".join(lines)


def _width(text: str) -> int:
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in str(text))


def _pad(text: str, width: int) -> str:
    return str(text) + " " * max(1, width - _width(text))


def _echo_pnl(pnl, show_agents: bool) -> None:
    text = format_pnl(pnl, show_agents)
    if text:
        click.echo(text)


@click.command("ic-report")
@click.option("--agent", "-a", default=None, help="Filter by agent ID")
def ic_report_cmd(agent):
    """Show Agent IC leaderboard"""
    from augur.backtest import Backtester

    backtester = Backtester()

    if agent:
        ics = backtester.get_ic_report(agent_id=agent)
    else:
        ics = backtester.get_leaderboard()

    if not ics:
        click.echo(
            "No live backtest records found (demo-mode records don't count — "
            "see docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md debt 2).\n"
            "Run 'augur backtest TICKER' first."
        )
        return

    click.echo(f"{'Rank':<5} {'Agent':<22} {'IC 5d':<10} {'IC 20d':<10} {'IC 60d':<10} {'Hit Rate':<10} {'Predictions'}")
    click.echo("-" * 85)

    for i, ic in enumerate(ics, 1):
        click.echo(
            f"{i:<5} {ic.agent_id:<22} {ic.ic_5d:<10.4f} {ic.ic_20d:<10.4f} "
            f"{ic.ic_60d:<10.4f} {ic.hit_rate:<10.1%} {ic.total_predictions}"
        )
