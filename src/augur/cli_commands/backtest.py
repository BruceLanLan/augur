# -*- coding: utf-8 -*-
"""augur.cli_commands.backtest - backtest / ic-report"""

import click

from augur.backtest_pnl import RULES


@click.command("backtest")
@click.argument("ticker", required=False, default="AAPL")
@click.option("--days", type=int, default=30, show_default=True,
              help="Trading days (bars) in each window: the IC window (signals with complete "
                   "60-day forward returns) and the P&L window (the latest signals, run to "
                   "the latest bar)")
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
    from augur.backtest_pnl import PnLConfig, periods_per_year_for

    try:
        pnl_config = PnLConfig(cost_bps=cost_bps, bearish=bearish, risk_free=risk_free, rule=rule,
                               periods_per_year=periods_per_year_for(ticker))
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    from augur.i18n import Translator

    _ = Translator(None, "backtest")
    if not as_json:
        click.echo(_("running", ticker=ticker.upper(), days=days) + "\n")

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
        click.echo("\n" + _("total_records", n=len(result.records)))
        _echo_pnl(result.pnl, show_agents)
        click.echo("\n" + _wrap(_("source_demo")))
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
    click.echo("\n" + _("total_records", n=len(result.records)))
    _echo_pnl(result.pnl, show_agents)
    click.echo("\n" + _("source_live"))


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
        "ic_window": result.ic_window(),
        "pnl": result.pnl,
    }, ensure_ascii=False, indent=2))


#: Terminal width the plain-text output is wrapped to.
CLI_WIDTH = 80


def format_pnl(pnl, show_agents: bool = False, lang=None) -> str:
    """Plain-text metrics table (strategy vs buy-and-hold) for a P&L dict,
    wrapped to ``CLI_WIDTH`` display columns (CJK counts as 2)."""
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
    notes = []
    if pnl.get("synthetic"):
        notes.append(_("synthetic"))
    cfg = pnl.get("config") or {}
    if pnl.get("status") != "ok":
        notes.append(_("no_signals", reason=_("reason_" + (pnl.get("reason_code") or pnl.get("status") or "no_signals"))))
        b = pnl.get("benchmark")
        if b:
            notes.append(_("benchmark_only", total=b["total_return"], mdd=b["max_drawdown"], n=b["n_bars"]))
            if b.get("start_date") and b.get("end_date"):
                notes.append(_("pnl_window_bench", start=b["start_date"], end=b["end_date"]))
        return "\n".join(lines + [_wrap(t) for t in notes])

    rule = pnl.get("rule") or cfg.get("rule") or "majority"
    rule_kw = dict(bearish=_("bearish_" + cfg.get("bearish", "flat")),
                   fill=_("fill_" + pnl.get("fill", "next_close")),
                   cost_bps=cfg.get("cost_bps", 0.0), rf=cfg.get("risk_free", 0.0))
    if rule == "majority":
        notes.append(_("pnl_rule", **rule_kw))
    else:
        notes.append(_("pnl_rule_scored", rule=_("rule_" + rule), **rule_kw))
    icw = pnl.get("ic_window")
    notes.append(_("pnl_window_live" if icw else "pnl_window", start=pnl["start_date"], end=pnl["end_date"], n=pnl["n_bars"],
                   signal_days=pnl.get("signal_days", 0), carried=pnl.get("carried_days", 0)))
    if icw:
        notes.append(_("ic_window", start=icw["start_date"], end=icw["end_date"], n=icw["n_days"]))
    ppy = cfg.get("periods_per_year")
    if ppy and ppy != 252:
        notes.append(_("annualization", ppy=ppy))
    if pnl.get("asset_type") in ("etf", "fund"):
        notes.append(_("fund_replay", withheld=pnl.get("withheld_days", 0)))
    elif pnl.get("asset_type") in ("index", "crypto"):
        notes.append(_("technical_replay", kind=_("kind_" + pnl["asset_type"]),
                       withheld=pnl.get("withheld_days", 0)))
    if pnl.get("sec_entity"):
        notes.append(_("sec_entity", label=pnl["sec_entity"]))
    cls = pnl.get("classification") or {}
    if cls.get("sector") or cls.get("industry"):
        notes.append(_("classification", label=" / ".join(
            v for v in (cls.get("sector"), cls.get("industry")) if v)))
    elif "classification" in pnl:
        notes.append(_("classification_missing"))
    if pnl.get("low_sample"):
        notes.append(_("low_sample", n=pnl["n_bars"], min_bars=pnl.get("min_bars", 60)))
    lines += [_wrap(t) for t in notes]

    s, b = pnl["strategy"], pnl["benchmark"]

    rows = [
        (_("m_total"), pct(s["total_return"]), pct(b["total_return"])),
        (_("m_annual"), pct(s["annualized_return"]), pct(b["annualized_return"])),
        (_("m_vol"), pct(s["volatility"], False), pct(b["volatility"], False)),
        (_("m_sharpe"), num(s["sharpe_ratio"]), num(b["sharpe_ratio"])),
        (_("m_mdd"), pct(s["max_drawdown"], False), pct(b["max_drawdown"], False)),
        (_("m_exposure"), pct(s["exposure"], False), pct(b["exposure"], False)),
        (_("m_trades"), str(s.get("trades", 0)), "1"),
    ]
    if rule != "majority" and s.get("avg_position") is not None:
        rows.insert(-1, (_("m_avg_position"), pct(s["avg_position"], False),
                         pct(b.get("avg_position"), False)))
    lines += _table([(_("col_metric"), _("col_strategy"), _("col_benchmark"))] + rows)

    # Drawdown periods (peak -> trough -> recovery) are too wide for a table
    # column at 80 columns: one line each under the table.
    def dd_dates(m):
        if not m.get("max_drawdown_trough_date"):
            return na
        rec = m.get("max_drawdown_recovery_date") or _("recovered_none")
        return f"{m['max_drawdown_peak_date']} → {m['max_drawdown_trough_date']} → {rec}"

    lines.append(_("m_mdd_dates"))
    lines.append(_wrap(_("m_mdd_dates_strategy", period=dd_dates(s))))
    lines.append(_wrap(_("m_mdd_dates_benchmark", period=dd_dates(b))))
    lines.append(_wrap(f"{_('m_excess')}: {pct(pnl.get('excess_return'))}"))

    if show_agents and pnl.get("agents"):
        lines += ["", _("agents_title")]
        header = (_("col_agent"), _("m_total"), _("m_mdd"), _("m_sharpe_short"),
                  _("m_exposure_short"), _("m_trades"))
        lines += _table([header] + [
            (a["agent_id"], pct(a["total_return"]), pct(a["max_drawdown"], False),
             num(a["sharpe_ratio"]), pct(a["exposure"], False), str(a["trades"]))
            for a in pnl["agents"]])
    return "\n".join(lines)


def _table(rows, gap: int = 2):
    """Rows of cells left-aligned in columns as wide as their widest cell."""
    widths = [max(_width(r[i]) for r in rows) for i in range(len(rows[0]))]
    out = []
    for r in rows:
        cells = [_pad(c, w + gap) for c, w in zip(r[:-1], widths)] + [str(r[-1])]
        out.append("".join(cells).rstrip())
    return out


def _wrap(text: str, width: int = CLI_WIDTH, indent: str = "  ") -> str:
    """Wrap ``text`` to ``width`` display columns (CJK = 2), line by line.
    Breaks at the last space when there is one, else between characters
    (CJK text has no spaces); continuation lines get ``indent``."""
    out = []
    for line in str(text).split("\n"):
        lead = line[:len(line) - len(line.lstrip(" "))]
        cont = lead if lead else indent
        while _width(line) > width:
            cols, cut, space = 0, len(line), -1
            for k, ch in enumerate(line):
                cols += _width(ch)
                if cols > width:
                    cut = k
                    break
                if ch == " " and k > len(lead):
                    space = k
            if space > len(cont):
                head, line = line[:space], line[space + 1:]
            else:
                head, line = line[:cut], line[cut:]
            out.append(head.rstrip())
            line = cont + line.lstrip(" ")
        out.append(line)
    return "\n".join(out)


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

    from augur.ic_info import NO_INFORMATION, constant_score_agents

    backtester = Backtester()

    if agent:
        ics = backtester.get_ic_report(agent_id=agent)
    else:
        ics = backtester.get_leaderboard()
    # v15: a constant score has no ranking, so its IC is not 0, it is
    # undefined (same wording as `augur eval personas`).
    constant = constant_score_agents(
        r for r in backtester.load_records(agent_id=agent) if r.data_source == "live")

    from augur.cli_commands.eval_cmd import excluded_note

    note = excluded_note(agent_id=agent)
    if not ics:
        click.echo(
            "No live backtest records found (demo-mode records don't count — "
            "see docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md debt 2)."
            + note + "\nRun 'augur backtest TICKER' first."
        )
        from augur.cli_helpers import NO_DATA_EXIT_CODE
        raise SystemExit(NO_DATA_EXIT_CODE)  # v15: no data is 3 (was 0)

    # <= 80 columns (ROADMAP 39: the header was 85 wide)
    click.echo(f"{'Rank':<5}{'Agent':<20}{'IC 5d':>9}{'IC 20d':>9}{'IC 60d':>9}{'Hit Rate':>10}{'Preds':>8}")
    click.echo("-" * 70)

    for i, ic in enumerate(ics, 1):
        if ic.agent_id in constant:
            click.echo(
                f"{i:<5}{ic.agent_id[:19]:<20}{NO_INFORMATION:>27}"
                f"{ic.hit_rate:>10.1%}{ic.total_predictions:>8}"
            )
            continue
        click.echo(
            f"{i:<5}{ic.agent_id[:19]:<20}{ic.ic_5d:>9.4f}{ic.ic_20d:>9.4f}"
            f"{ic.ic_60d:>9.4f}{ic.hit_rate:>10.1%}{ic.total_predictions:>8}"
        )
    if constant & {ic.agent_id for ic in ics}:
        click.echo(f"\n{NO_INFORMATION}: constant score over these records, so no ranking to "
                   f"correlate (shown as IC 0.0000 before v15).")
    if note:
        click.echo(note)
