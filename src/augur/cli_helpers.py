# -*- coding: utf-8 -*-
"""
augur.cli_helpers - Shared helpers used across multiple augur.cli_commands modules

Split out of cli.py (R7) so each command module can import these without
depending on cli.py itself.
"""

import click

#: Exit status of analyze / consensus / report / fetch when no market data
#: could be fetched (every provider failed). A ticker the fetch layer
#: rejects as malformed (``data_source="error"``, e.g. ``AA;PL``) is an
#: invalid argument: exit ``INVALID_TICKER_EXIT_CODE`` (1). 2 is click's
#: usage error. See docs/NO_DATA.md.
NO_DATA_EXIT_CODE = 3
INVALID_TICKER_EXIT_CODE = 1


def _no_data_context(ticker: str, error: str):
    """Empty context tagged the way the fetch layer tags a failed fetch."""
    from augur.consensus_display import no_data_context
    return no_data_context(ticker, error)


def _auto_fetch_context(ticker: str):
    """Auto-fetch MarketContext from yfinance.

    Never raises and never exits (``monitor`` calls it in a loop). When no
    data can be had the context is tagged ``data_source="none"`` with a
    ``data_error``; the consensus engine then withholds, and single-ticker
    commands exit via ``exit_no_data``.
    """
    from augur.optional_deps import is_available

    if not is_available("augur.data"):
        click.echo(
            "Warning: yfinance not installed. Install with: pip install 'augur-agents[data]'\n"
            "  Without it there is no market data; pass metrics by hand (--pe, --roe, ...).\n",
            err=True,
        )
        return _no_data_context(ticker, "yfinance not installed")

    try:
        from augur.data import fetch_market_context
        # Progress goes to stderr so `--json` stdout stays pure JSON.
        click.echo(f"Auto-fetching live data for {ticker.upper()}...\n", err=True)
        ctx = fetch_market_context(ticker)
        # The fetch cache may hand back a context built under another language.
        from augur.i18n import with_lang
        ctx = with_lang(ctx)
        from augur.consensus_display import context_lacks_analysis_data
        if not context_lacks_analysis_data(ctx):
            # An empty context would print placeholder zeros as a summary.
            click.echo(f"  {fetch_summary_line(ctx)}", err=True)
        click.echo(f"  [{describe_data_source(ctx)}]\n", err=True)
        return ctx
    except Exception as e:
        click.echo(
            f"Warning: Failed to fetch data for {ticker.upper()}: {e}\n"
            f"  Suggestion: Check your network connection or try again later.\n",
            err=True,
        )
        return _no_data_context(ticker, f"fetch failed: {e}")


def no_data_lines(ctx) -> list:
    """Localized explanation for a context the fetch layer could not fill."""
    from augur.i18n import lang_of, t

    from augur.consensus_display import context_is_price_only

    lang = lang_of(ctx)
    ticker = str(getattr(ctx, "ticker", "") or "")
    price_only = context_is_price_only(ctx)
    error = str(getattr(ctx, "data_error", "") or "") or (
        t("consensus.price_only_error", lang) if price_only else "-")
    return [
        t("consensus.price_only_title" if price_only else "consensus.no_data_title",
          lang, ticker=ticker),
        "  " + t("consensus.no_data_detail", lang,
                 source=str(getattr(ctx, "data_source", "") or "none"), error=error),
        "  " + t("consensus.no_data_hint", lang),
    ]


def analyze_envelope(ctx, agents: dict) -> dict:
    """``augur analyze --json`` envelope (v15), success and no-data alike.

    ``agents`` maps agent_id -> persona dict (one entry with ``--persona``).
    Until v15 a success printed the bare agent-keyed dict (or the bare
    persona dict) while a no-data answer printed ``{ticker, data_source...}``.
    """
    return {
        "ticker": str(getattr(ctx, "ticker", "") or ""),
        "lang": getattr(ctx, "lang", None),
        "asset_type": str(getattr(ctx, "asset_type", "") or "equity"),
        "data_source": str(getattr(ctx, "data_source", "") or "manual"),
        "consensus_withheld": False,
        "agents": agents,
    }


def no_data_payload(ctx, agents=None) -> dict:
    """``--json`` answer for a ticker with no market data.

    ``agents={}`` makes it the ``analyze --json`` envelope.
    """
    from augur.consensus_display import WITHHELD_CODE_NO_DATA
    from augur.i18n import lang_of, t

    from augur.consensus_display import context_is_price_only

    lang = lang_of(ctx)
    ticker = str(getattr(ctx, "ticker", "") or "")
    key = ("consensus.withheld_price_only" if context_is_price_only(ctx)
           else "consensus.withheld_no_data")
    return {
        "ticker": ticker,
        "lang": lang,
        "data_source": str(getattr(ctx, "data_source", "") or "none"),
        "data_error": str(getattr(ctx, "data_error", "") or ""),
        "consensus_withheld": True,
        "withheld_code": WITHHELD_CODE_NO_DATA,
        "withheld_reason": t(key, lang, ticker=ticker),
        **({"asset_type": str(getattr(ctx, "asset_type", "") or "equity"), "agents": agents}
           if agents is not None else {}),
    }


def exit_no_data(ctx, json_payload=None):
    """Explain the missing data and exit with ``NO_DATA_EXIT_CODE``.

    With ``json_payload`` the payload still goes to stdout (scripts get a
    parseable answer) and the explanation goes to stderr.
    """
    if json_payload is not None:
        import json as _json
        click.echo(_json.dumps(json_payload, ensure_ascii=False, indent=2, default=str))
        for line in no_data_lines(ctx):
            click.echo(line, err=True)
    else:
        for line in no_data_lines(ctx):
            click.echo(line)
    # v15: a malformed ticker is an invalid argument (1), not missing data.
    if getattr(ctx, "data_source", None) == "error":
        raise SystemExit(INVALID_TICKER_EXIT_CODE)
    raise SystemExit(NO_DATA_EXIT_CODE)


def exit_if_withheld_no_verdict(ctx, consensus, json_payload=None) -> None:
    """Exit when the engine gave no verdict for a non-fund reason (v14.5.2).

    ``no_data`` -> ``exit_no_data`` (exit 3). ``no_personas`` (every id in
    the profile's ``enabled_personas`` is unknown) -> reason on stderr,
    exit 1 (a configuration error). ``no_usable_weight`` (v15: personas
    ran but no reading carries weight, e.g. every coverage is 0) -> reason
    on stderr, exit 3 like missing data. A fund withhold returns: the fund
    output explains it.
    """
    from augur.consensus_display import (
        WITHHELD_CODE_NO_DATA, WITHHELD_CODE_NO_PERSONAS, WITHHELD_CODE_NO_USABLE_WEIGHT,
        withheld_code, withheld_reason,
    )
    code = withheld_code(consensus)
    if code == WITHHELD_CODE_NO_DATA:
        exit_no_data(ctx, json_payload)
    if code == WITHHELD_CODE_NO_USABLE_WEIGHT:
        if json_payload is not None:
            import json as _json
            click.echo(_json.dumps(json_payload, ensure_ascii=False, indent=2, default=str))
        click.echo(f"WITHHELD (no usable weight): {withheld_reason(consensus)}", err=True)
        raise SystemExit(NO_DATA_EXIT_CODE)
    if code == WITHHELD_CODE_NO_PERSONAS:
        if json_payload is not None:
            import json as _json
            click.echo(_json.dumps(json_payload, ensure_ascii=False, indent=2, default=str))
        click.echo(f"WITHHELD (no personas): {withheld_reason(consensus)}", err=True)
        click.echo("  Check enabled_personas in the active workspace profile "
                   "(augur list-personas shows the valid ids).", err=True)
        raise SystemExit(1)


def fetch_summary_line(ctx) -> str:
    """One-line summary printed after an auto-fetch (fund-aware)."""
    from augur.etf import is_fund

    ccy = trading_currency(ctx)
    price = f"Price: {ctx.price:.2f}" + (f" {ccy}" if ccy else "")
    if str(getattr(ctx, "asset_type", "") or "").lower() == "index":
        return f"{price} | INDEX"
    if is_fund(ctx):
        etf = getattr(ctx, "etf", None) or {}
        aum = etf.get("aum_usd_bn")
        aum_s = f"${aum:,.1f}B" if isinstance(aum, (int, float)) and aum > 0 else "unknown"
        return f"{price} | ETF | AUM: {aum_s}"
    from augur.consensus_display import fmt_field

    return (f"{price} | PE: {fmt_field(ctx, 'pe', '{:.1f}')} | ROE: {fmt_field(ctx, 'roe', '{:.2%}')}"
            f" | GM: {fmt_field(ctx, 'gross_margins', '{:.2%}')}")


def trading_currency(ctx) -> str:
    """Trading currency code of the quote (price is always in this currency)."""
    return str(getattr(ctx, "currency", "") or "").upper()


def amount_currency(ctx, kind: str = "market") -> str:
    """Currency of a billions-denominated amount on ``ctx``.

    The data layer converts amounts to USD when it knows the FX rate
    (``fx_rate_usd > 0``). When the rate is unknown it leaves them unconverted:
    market-side amounts (market cap, EV) in the trading currency, statement
    amounts (FCF, revenue, cash, debt) in the financial-statement currency.
    """
    fx = getattr(ctx, "fx_rate_usd", 0) or 0
    ccy = trading_currency(ctx)
    try:
        fx = float(fx)
    except (TypeError, ValueError):
        fx = 0.0
    if fx > 0 or ccy in ("", "USD"):
        return "USD"
    if kind == "financial":
        return str(getattr(ctx, "financial_currency", "") or ccy).upper()
    return ccy


def format_amount_bn(value, ccy: str, decimals: int = 1) -> str:
    """Billions amount: ``$12.3B`` for USD, ``12.3B HKD`` otherwise."""
    if ccy == "USD":
        return f"${value:,.{decimals}f}B"
    return f"{value:,.{decimals}f}B {ccy}"


def _print_result(result, lang=None):
    """Pretty print a single analysis result"""
    from augur.cli_format import signal_icon, clean_output

    from augur.persona_names import name_of

    icon = signal_icon(result.signal.value)
    if (result.metadata or {}).get("not_applicable"):
        click.echo(f"Agent:      {name_of(result, lang)}")
        from augur.consensus_display import not_applicable_text
        click.echo(f"Signal:     N/A ({not_applicable_text(result)})")
        click.echo(f"Reason:     {clean_output(result.reasoning)}")
        return
    click.echo(f"Agent:      {name_of(result, lang)}")
    click.echo(f"Signal:     {icon} {result.signal.value}")
    from augur.consensus_display import score_fixed
    click.echo(f"Score:      {score_fixed(result.score)}/10")
    click.echo(f"Confidence: {result.confidence:.0%}")

    if result.key_findings:
        click.echo("\nKey Findings:")
        for f in result.key_findings:
            click.echo(f"  - {clean_output(f)}")

    if result.risks:
        click.echo("\nRisks:")
        for r in result.risks:
            click.echo(f"  - {clean_output(r)}")


def describe_data_source(ctx) -> str:
    """Human-readable data source line for a fetched MarketContext.

    The CLI used to print "yfinance" whatever provider (or none) actually
    served the data. English, like the rest of the CLI frame.
    """
    source = getattr(ctx, "data_source", None) or "unknown"
    label = {"none": "none available (metrics empty)", "error": "fetch failed"}.get(source, f"{source} (live)")
    if getattr(ctx, "fundamentals_source", None) == "edgar":
        label += " + SEC EDGAR fundamentals"
        entity = getattr(ctx, "fundamentals_sec_entity", None)
        if entity:
            label += f" (filed by {entity})"
        ccy = getattr(ctx, "fundamentals_reporting_currency", None)
        if ccy:
            label += f" (10-K in {ccy}: amounts and per-share figures from the provider)"
    return f"Data source: {label}"
