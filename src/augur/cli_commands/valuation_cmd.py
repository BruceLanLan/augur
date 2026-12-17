# -*- coding: utf-8 -*-
"""Valuation CLI — DCF fair value vs market price comparison."""
from __future__ import annotations

TERMINAL_GROWTH = 0.025

METHODS = ("fcfe", "fcff")


def run_valuation(ticker: str, fcf: float = 0, growth: float = 0.08, wacc: float = 0.10,
                  shares: float = 0, net_debt: float | None = None,
                  method: str = "fcfe") -> str:
    """Compute DCF fair value and compare to current market price.

    ``method`` (v15) fixes the cash-flow basis, see docs/VALUATION.md:

    - ``"fcfe"`` (default): ``fcf`` is used as free cash flow to equity,
      discounted at ``wacc`` read as the *cost of equity*; the present value
      is the equity value, no net debt is subtracted. Passing ``net_debt`` is
      an error here. The auto-filled figure is an approximation of FCFE:
      for US-GAAP filers with SEC data it is the latest 10-K's operating cash
      flow minus capex (interest already paid, net borrowing not added);
      otherwise the provider's free cash flow (Yahoo: its own TTM estimate).
      The output line says which one was used (v15.1).
    - ``"fcff"``: ``fcf`` is unlevered free cash flow and must be passed
      explicitly (providers don't report it), discounted at WACC; net debt
      (auto: debt − cash) is subtracted to get to equity.

    Before v15 the provider's levered FCF was discounted at WACC *and* net
    debt was subtracted, counting debt twice.

    Explicit ``fcf``/``shares``/``net_debt`` are in plain USD / share counts.
    Anything left unset is filled from the live MarketContext, whose
    ``fcf``/``market_cap``/``total_cash``/``total_debt`` are in *billions* of
    USD. Missing inputs are reported as an error rather than guessed.

    The quoted price stays in the trading currency (``ctx.currency``); it is
    turned into USD with ``ctx.fx_rate_usd`` before deriving shares and
    comparing against the USD fair value. When the context could not be
    converted (``fx_rate_usd == 0`` with a known non-USD currency) nothing is
    auto-filled from it and no price comparison is printed, instead of mixing
    currencies; explicit ``--fcf``/``--shares`` still produce a DCF.
    """
    from augur.valuation import DCFInputError, DCFInputs, compute_dcf

    method = (method or "fcfe").lower()
    if method not in METHODS:
        return f"Error: unknown method {method!r} (use fcfe or fcff)"
    if method == "fcfe" and net_debt is not None:
        return ("Error: --net-debt applies only to --method fcff. FCFE (the default) "
                "values equity directly from free cash flow after interest, so debt is not subtracted again.")
    if wacc <= TERMINAL_GROWTH:
        return (f"Error: discount rate {wacc:.2%} must be greater than the "
                f"{TERMINAL_GROWTH:.1%} terminal growth rate (the terminal value is "
                "undefined or negative otherwise)")
    if method == "fcff" and fcf <= 0:
        return ("Error: --method fcff needs --fcf as unlevered free cash flow (in USD); "
                "the auto-filled free cash flow is after interest, so it is not used for FCFF.")

    market_price = 0.0          # trading currency, as quoted
    price_usd = 0.0             # same price in USD (0 = cannot convert)
    fx_rate = 1.0               # USD per quoted price unit
    currency = ""
    fx_note = ""
    fcf_origin = "given" if fcf > 0 else ""
    sources: list[str] = []
    need_net_debt = method == "fcff" and net_debt is None
    if fcf <= 0 or shares <= 0 or need_net_debt:
        try:
            from augur.data import fetch_market_context
            ctx = fetch_market_context(ticker)
        except Exception as e:  # network/provider failure
            ctx = None
            sources.append(f"auto-fetch failed: {e}")
        if ctx is not None:
            market_price = float(getattr(ctx, "price", 0) or 0)
            currency = str(getattr(ctx, "currency", "") or "")
            ctx_rate = float(getattr(ctx, "fx_rate_usd", 0) or 0)
            if ctx_rate > 0:
                fx_rate = ctx_rate
            elif currency and currency.upper() != "USD":
                fx_rate = 0.0
                fx_note = (f"FX rate for {currency} unavailable: amounts are in local "
                           "currency, price comparison skipped")
            price_usd = market_price * fx_rate
            if fx_rate > 0:
                if fcf <= 0 and (getattr(ctx, "fcf", 0) or 0) > 0:
                    fcf = ctx.fcf * 1e9
                    sources.append("FCF")
                    edgar_fields = getattr(ctx, "fundamentals_edgar_fields", None) or ()
                    fcf_origin = "edgar" if "fcf" in edgar_fields else "provider"
                market_cap = float(getattr(ctx, "market_cap", 0) or 0)
                if shares <= 0 and market_cap > 0 and price_usd > 0:
                    shares = market_cap * 1e9 / price_usd
                    sources.append("shares (market cap / price)")
            if need_net_debt and fx_rate > 0:
                debt = float(getattr(ctx, "total_debt", 0) or 0)
                cash = float(getattr(ctx, "total_cash", 0) or 0)
                if debt or cash:
                    net_debt = (debt - cash) * 1e9
                    sources.append("net debt (debt - cash)")

    missing = []
    if fcf <= 0:
        missing.append("free cash flow (pass --fcf, in USD)")
    if shares <= 0:
        missing.append("shares outstanding (pass --shares)")
    if method == "fcff" and net_debt is None:
        missing.append("net debt (pass --net-debt, in USD)")
    if missing:
        msg = f"Error: insufficient data for {ticker.upper()} valuation: " + "; ".join(missing)
        if fx_note:
            msg += f" ({fx_note})"
        return msg
    bridge = net_debt if method == "fcff" else 0.0

    try:
        result = compute_dcf(DCFInputs(
            free_cash_flow=fcf, growth_rate_stage1=growth,
            stage1_years=5, growth_rate_terminal=TERMINAL_GROWTH,
            wacc=wacc, shares_outstanding=shares, net_debt=bridge,
        ))
    except DCFInputError as exc:
        return f"Error: invalid DCF inputs for {ticker.upper()}: {exc}"

    rate_label = "Cost of Equity:" if method == "fcfe" else "WACC:"
    lines = [f"═══ DCF Valuation: {ticker.upper()} ═══", ""]
    if method == "fcfe":
        basis_label = {
            "edgar": "operating cash flow - capex, latest 10-K",
            "provider": "provider free cash flow",
        }.get(fcf_origin, "as given")
        lines.append(f"  Free Cash Flow:      ${fcf/1e9:.1f}B ({basis_label}, used as FCFE)")
    else:
        lines.append(f"  Free Cash Flow:      ${fcf/1e9:.1f}B (unlevered, FCFF)")
    lines.append(f"  Shares Outstanding:  {shares/1e9:.2f}B")
    if method == "fcff":
        lines.append(f"  Net Debt:            ${net_debt/1e9:.1f}B")
    lines.append(f"  Stage 1 Growth:      {growth:.1%}")
    lines.append(f"  {rate_label:<21s}{wacc:.1%}")
    lines.append(f"  Fair Value/Share:    ${result.fair_value_per_share:.2f}")
    if method == "fcff":
        lines.append(f"  Enterprise Value:    ${result.enterprise_value/1e9:.1f}B")
    lines.append(f"  Equity Value:        ${result.equity_value/1e9:.1f}B")
    lines.append("")

    if price_usd > 0:
        upside = (result.fair_value_per_share / price_usd - 1) * 100
        if currency and currency.upper() != "USD":
            fair_local = result.fair_value_per_share / fx_rate
            lines.append(f"  Fair Value ({currency}):".ljust(23) + f"{fair_local:.2f} per share")
            lines.append(f"  Market Price:        {currency} {market_price:.2f} (${price_usd:.2f})")
        else:
            lines.append(f"  Market Price:        ${market_price:.2f}")
        lines.append(f"  Upside/Downside:     {upside:+.1f}%")
        lines.append("")
        if upside > 20:
            lines.append("  Verdict: undervalued — potential margin of safety")
        elif upside < -20:
            lines.append("  Verdict: overvalued relative to DCF")
        else:
            lines.append("  Verdict: fairly valued within ±20% band")
        lines.append("")
    elif fx_note:
        lines.append(f"  Note: {fx_note}")
        lines.append("")
    if sources:
        lines.append(f"  Auto-filled: {', '.join(sources)}")
    if method == "fcfe":
        basis = "FCFE: free cash flow discounted at cost of equity, no net-debt bridge"
    else:
        basis = "FCFF: unlevered FCF discounted at WACC, minus net debt"
    lines.append(f"  Model: 2-stage DCF ({basis}), 5y stage 1, "
                 f"{TERMINAL_GROWTH:.1%} terminal growth. Not investment advice.")

    return "\n".join(lines)


import click


@click.command("valuation")
@click.argument("ticker")
@click.option("--fcf", type=float, default=0.0, help="Free cash flow in USD, e.g. 100e9 (auto-fetched if 0)")
@click.option("--growth", type=float, default=0.08, help="Stage-1 growth rate")
@click.option("--discount-rate", "--wacc", "wacc", type=float, default=0.10, show_default=True,
              help="Discount rate: cost of equity for fcfe (default), WACC for fcff. "
                   "Must exceed the 2.5% terminal growth.")
@click.option("--shares", type=float, default=0.0, help="Shares outstanding (derived from market cap / price if 0)")
@click.option("--method", type=click.Choice(METHODS), default="fcfe", show_default=True,
              help="fcfe: free cash flow (after interest) at cost of equity, no debt bridge. "
                   "fcff: unlevered --fcf (required) at WACC minus net debt.")
@click.option("--net-debt", type=float, default=None,
              help="Net debt in USD, --method fcff only (auto: total debt - cash)")
def valuation_cmd(ticker, fcf, growth, wacc, shares, method, net_debt):
    """DCF valuation with fair-value vs market comparison.

    \b
    The default basis is FCFE: the auto-filled free cash flow (10-K operating
    cash flow - capex, or the provider's figure) is after interest, so it is
    discounted at the cost of equity and gives equity value directly. The
    output says which figure was used. See docs/VALUATION.md.
    """
    out = run_valuation(ticker, fcf=fcf, growth=growth, wacc=wacc, shares=shares,
                        net_debt=net_debt, method=method)
    click.echo(out)
    if out.startswith("Error:"):
        raise SystemExit(1)
