# -*- coding: utf-8 -*-
"""augur.cli_commands.insider_cmd — ``augur insider`` command.

Displays a 90-day insider trading summary with cluster detection.
"""

from __future__ import annotations

import click

from augur import ownership
from augur.cli_format import format_table
from augur.ownership import InsiderAnalyzer, InsiderCluster, InsiderTrade


def _fetch_insider_trades(ticker: str) -> list[InsiderTrade]:
    """Backward-compatible alias for :func:`augur.ownership.fetch_insider_trades`."""
    return ownership.fetch_insider_trades(ticker)


def _format_trades_table(trades: list[InsiderTrade]) -> str:
    """Render a list of InsiderTrade objects as a formatted table."""
    if not trades:
        return "  (no trades in the trailing 90-day window)"

    headers = ["Date", "Insider", "Type", "Shares", "Price", "Value"]
    rows = []
    for t in trades:
        type_label = "BUY " if t.type == "buy" else "SELL"
        rows.append([
            t.transaction_date,
            (t.person or "")[:28],
            type_label,
            f"{t.shares:,.0f}",
            f"${t.price:,.2f}",
            f"${t.value:,.0f}",
        ])
    return format_table(headers, rows)


def _format_cluster_summary(cluster: InsiderCluster) -> str:
    """Render an InsiderCluster as a one-line summary."""
    assessment_labels = {
        "cluster_buying": "🟢 CLUSTER BUYING",
        "cluster_selling": "🔴 CLUSTER SELLING",
        "mixed": "🟡 MIXED",
        "no_activity": "⚪ NO ACTIVITY",
    }
    label = assessment_labels.get(cluster.assessment, cluster.assessment)
    net_sign = "+" if cluster.net_value >= 0 else ""
    import textwrap

    people = ", ".join(cluster.participants) if cluster.participants else "(none)"
    # Wrapped at 80 columns (one long line before v15).
    wrapped = textwrap.fill(people, width=80, initial_indent="  Participants: ",
                            subsequent_indent=" " * 16)
    return (
        f"  Assessment:  {label}\n"
        f"  Total Buys:  {cluster.total_buys}\n"
        f"  Total Sells: {cluster.total_sells}\n"
        f"  Net Value:   {net_sign}${cluster.net_value:,.0f}\n"
        f"{wrapped}"
    )


@click.command("insider")
@click.argument("ticker")
@click.option(
    "--days", "-d",
    default=90,
    type=int,
    help="Lookback window in days (default: 90).",
)
def insider_cmd(ticker: str, days: int) -> None:
    """Show recent insider trading activity and cluster detection.

    \b
    Fetches open-market (P/S) Form 4 transactions from SEC EDGAR for the
    trailing 90 days, runs cluster detection, and prints a summary table.

    \b
    Only SEC-registered operating companies are covered: other symbols
    (600519.SS, 0700.HK, ETFs such as SPY) exit 3 with "not covered".

    \b
    Examples:
      augur insider AAPL
      augur insider NVDA --days 60
    """
    ticker = ticker.upper()

    click.echo(f"\nInsider Trading Summary: {ticker}")
    click.echo(f"  Period: last {days} days")
    click.echo("  Source: SEC EDGAR Form 4 (open-market P/S only)\n")

    # v15: 600519 / SPY used to read "no insiders traded".
    status, why = ownership.edgar_insider_coverage(ticker)
    if status != "covered":
        from augur.cli_helpers import NO_DATA_EXIT_CODE
        click.echo(f"  {why}.")
        if status == "unavailable":
            click.echo("  Try again later; nothing was concluded.\n")
        else:
            click.echo("  No insider data exists here; nothing was concluded.\n")
        raise SystemExit(NO_DATA_EXIT_CODE)

    # Fetch trades
    trades = _fetch_insider_trades(ticker)

    if not trades:
        click.echo("  No open-market (P/S) insider transactions filed in this window.")
        click.echo("  (Form 4 fetch failures are not distinguished from an empty window.)\n")
        return

    # Run cluster detection
    analyzer = InsiderAnalyzer()
    cluster = analyzer.detect_clusters(trades, window_days=days)

    # Print cluster summary
    click.echo(_format_cluster_summary(cluster))
    click.echo("")

    # Print trade details table
    click.echo("Transaction Details:")
    click.echo(_format_trades_table(trades))
    click.echo("")
