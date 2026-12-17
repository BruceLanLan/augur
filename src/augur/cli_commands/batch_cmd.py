# -*- coding: utf-8 -*-
"""Batch analysis CLI — fetch and analyse several tickers in parallel."""
from __future__ import annotations

from typing import List, Tuple

from augur.consensus_display import score_text


def _analyse_batch(tickers: List[str], max_workers: int = 5) -> Tuple[str, int, int]:
    """(table text, tickers with data, tickers asked).

    v15: the command analyses (consensus per ticker) as its help always said;
    it used to only fetch, counted failed fetches as fetched ("5/5") and
    printed a fund's missing P/E as 0.0.
    """
    from augur.consensus_display import (
        consensus_withheld, context_lacks_analysis_data,
    )
    from augur.data import fetch_market_context_batch
    from augur.etf import is_fund
    from augur.registry import AgentRegistry, DecisionCoordinator

    tickers = [t.strip().upper() for t in tickers if t and t.strip()]
    if not tickers:
        return "Error: no tickers provided", 0, 0
    if len(tickers) > 50:
        return "Error: max 50 tickers per batch", 0, len(tickers)

    contexts = fetch_market_context_batch(tickers, max_workers=max_workers)
    coordinator = DecisionCoordinator(AgentRegistry())

    lines = ["═══ Batch Analysis ═══", ""]
    lines.append(f"{'Ticker':<11} {'Price':>14} {'PE':>7}  {'Signal':<18} {'Score':>6}  {'Source':<9}")
    lines.append("-" * 72)
    with_data = 0
    for t in tickers:
        ctx = contexts.get(t)
        if ctx is None or context_lacks_analysis_data(ctx):
            src = str(getattr(ctx, "data_source", "") or "none") if ctx is not None else "none"
            lines.append(f"{t:<11} {'—':>14} {'—':>7}  {'WITHHELD (no data)':<18} {'—':>6}  {src:<9}")
            continue
        with_data += 1
        ccy = str(getattr(ctx, "currency", "") or "").upper()
        price = f"{ctx.price:,.2f}" + (f" {ccy}" if ccy and ccy != "USD" else "")
        pe = str(ctx.asset_type).lower() if is_fund(ctx) else (f"{ctx.pe:.1f}" if (ctx.pe or 0) > 0 else "n/a")
        try:
            results = coordinator.analyze_with_all(ctx)
            cons = coordinator.get_consensus(results, ticker=ctx.ticker, context=ctx)
            if consensus_withheld(cons):
                signal, score = "WITHHELD", "—"
            else:
                signal, score = cons.signal.value.upper(), score_text(cons.score, cons.signal)
        except Exception as exc:  # one bad ticker must not sink the batch
            signal, score = f"error: {exc}"[:18], "—"
        src = str(getattr(ctx, "data_source", "") or "unknown")
        lines.append(f"{ctx.ticker:<11} {price:>14} {pe:>7}  {signal:<18} {score:>6}  {src:<9}")

    lines.append("")
    lines.append(f"{with_data}/{len(tickers)} tickers with market data")
    return "\n".join(lines), with_data, len(tickers)


def run_batch_analyze(tickers: List[str], max_workers: int = 5) -> str:
    """Formatted batch table (kept for callers of the pre-v15 helper)."""
    return _analyse_batch(tickers, max_workers=max_workers)[0]


import click  # noqa: E402


@click.command("batch")
@click.argument("tickers", nargs=-1, required=True)
@click.option("--workers", default=5, help="Max concurrent fetches")
def batch_cmd(tickers, workers):
    """Fetch and analyse multiple tickers in parallel (consensus per ticker).

    Exit code 3 when no ticker had market data (docs/NO_DATA.md).
    """
    text, with_data, asked = _analyse_batch(list(tickers), max_workers=workers)
    click.echo(text)
    if asked and with_data == 0 and not text.startswith("Error"):
        from augur.cli_helpers import INVALID_TICKER_EXIT_CODE, NO_DATA_EXIT_CODE
        from augur.data import _normalize_ticker

        def _malformed(t):
            try:
                _normalize_ticker(t)
                return False
            except ValueError:
                return True
        # v15: every ticker malformed (e.g. 'AA;PL') is an invalid argument (1).
        if all(_malformed(t) for t in tickers):
            raise SystemExit(INVALID_TICKER_EXIT_CODE)
        raise SystemExit(NO_DATA_EXIT_CODE)
    if text.startswith("Error"):
        raise SystemExit(1)
