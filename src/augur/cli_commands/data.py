# -*- coding: utf-8 -*-
"""augur.cli_commands.data - fetch / sentiment"""

import click


@click.command("fetch")
@click.argument("ticker")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON")
def fetch_cmd(ticker, as_json):
    """Fetch real-time market data for a ticker (via yfinance).

    \b
    Examples:
      augur fetch AAPL           # Formatted output
      augur fetch NVDA --json    # JSON output
      augur fetch 0700.HK        # Hong Kong stock
    """
    from augur.optional_deps import require_optional
    try:
        require_optional("augur.data", "real-time market data fetching", "pip install 'augur-agents[data]'")
        from augur.data import fetch_market_context
    except ImportError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    # Progress goes to stderr so `--json` stdout stays pure JSON.
    click.echo(f"Fetching data for {ticker.upper()}...\n", err=True)

    try:
        ctx = fetch_market_context(ticker)
    except ImportError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)
    except Exception as e:
        click.echo(f"Error fetching data: {e}", err=True)
        raise SystemExit(1)

    from augur.cli_helpers import exit_no_data
    from augur.consensus_display import context_has_no_data
    no_data = context_has_no_data(ctx)

    if as_json:
        import json
        if no_data:
            exit_no_data(ctx, ctx.to_dict())
        click.echo(json.dumps(ctx.to_dict(), indent=2, ensure_ascii=False, default=str))
        return

    for line in fetch_text_lines(ctx):
        click.echo(line)
    if no_data:
        click.echo("")
        exit_no_data(ctx)


def fetch_text_lines(ctx):
    """Human-readable `augur fetch` output.

    Amounts (market cap, FCF) are billions of USD once the data layer has
    converted them; when the FX rate is unknown the label names the native
    currency instead (e.g. "Market Cap (HKD)"). Price stays in the trading
    currency. Funds show the ETF profile + health check instead of company
    fundamentals.
    """
    from augur.cli_helpers import (
        amount_currency, describe_data_source, format_amount_bn, trading_currency,
    )
    from augur.etf import etf_overview_lines, is_fund

    from augur.consensus_display import context_lacks_analysis_data

    lines = []
    ccy = trading_currency(ctx)
    lines.append(f"{'Ticker':<18s} {ctx.ticker}")
    if context_lacks_analysis_data(ctx):
        # No data, or a bare quote (stooq fallback): every other field is a
        # MarketContext default (RSI 50, MACD 0, PE 0 ...), not data.
        price = (f"{ctx.price:.2f}" + (f" {ccy}" if ccy else "")
                 if ctx.price and ctx.price > 0 else "n/a")
        lines.append(f"{'Price':<18s} {price}")
        for label in ("Market Cap", "PE", "PB", "ROE", "RSI", "MACD", "SMA20", "SMA50"):
            lines.append(f"{label:<18s} n/a")
        lines.append(f"\n[{describe_data_source(ctx)}]")
        return lines
    if is_fund(ctx):
        lines.append(f"{'Type':<18s} {str(ctx.asset_type).upper()}")
    lines.append(f"{'Price':<18s} " + (f"{ctx.price:.2f}" + (f" {ccy}" if ccy else "")
                                         if ctx.price and ctx.price > 0 else "n/a"))

    if is_fund(ctx):
        lines.append("")
        lines.extend(etf_overview_lines(ctx))
        lines.append("")
    else:
        mcap_ccy = amount_currency(ctx, "market")
        fin_ccy = amount_currency(ctx, "financial")
        mcap_label = "Market Cap" if mcap_ccy == "USD" else f"Market Cap ({mcap_ccy})"
        fcf_label = "FCF" if fin_ccy == "USD" else f"FCF ({fin_ccy})"
        lines.append(f"{mcap_label:<18s} {format_amount_bn(ctx.market_cap, mcap_ccy)}")
        lines.append(f"{'PE':<18s} {ctx.pe:.2f}")
        lines.append(f"{'PB':<18s} {ctx.pb:.2f}")
        lines.append(f"{'PS':<18s} {ctx.ps:.2f}")
        lines.append(f"{'ROE':<18s} {ctx.roe:.2%}")
        lines.append(f"{'Gross Margins':<18s} {ctx.gross_margins:.2%}")
        lines.append(f"{'Operating Margins':<18s} {ctx.operating_margins:.2%}")
        lines.append(f"{'Revenue Growth':<18s} {ctx.revenue_growth:.2%}")
        lines.append(f"{'Earnings Growth':<18s} {ctx.earnings_growth:.2%}")
        lines.append(f"{'Debt Ratio':<18s} {ctx.debt_ratio:.1%}")  # a fraction; personas print it as %
        lines.append(f"{fcf_label:<18s} {format_amount_bn(ctx.fcf, fin_ccy, 2)}")
        lines.append(f"{'Current Ratio':<18s} {ctx.current_ratio:.2f}")
        lines.append(f"{'Sector':<18s} {ctx.sector}")
        lines.append(f"{'Industry':<18s} {ctx.industry}")
    # RSI defaults to 50 and MACD to 0, so they cannot signal their own
    # absence: without a moving average there was no price history and both
    # are placeholders.
    has_history = (ctx.sma20 or 0) > 0 or (ctx.sma50 or 0) > 0
    lines.append(f"{'RSI':<18s} " + (f"{ctx.rsi:.1f}" if has_history else "n/a"))
    lines.append(f"{'MACD':<18s} " + (f"{ctx.macd:.4f}" if has_history else "n/a"))
    lines.append(f"{'SMA20':<18s} " + (f"{ctx.sma20:.2f}" if (ctx.sma20 or 0) > 0 else "n/a"))
    lines.append(f"{'SMA50':<18s} " + (f"{ctx.sma50:.2f}" if (ctx.sma50 or 0) > 0 else "n/a"))
    lines.append(f"\n[{describe_data_source(ctx)}]")
    return lines


@click.command("sentiment")
@click.argument("ticker")
def sentiment_cmd(ticker):
    """Print social sentiment scores for a ticker"""
    from augur.sentiment import SentimentAnalyzer
    sa = SentimentAnalyzer()
    result = sa.get_sentiment(ticker.upper())
    click.echo(f"\nSentiment Analysis: {result.ticker}\n")
    click.echo(f"{'Overall Score':<20s} {result.overall_score:+.4f}  (source: {result.data_source})")
    click.echo(f"{'StockTwits (62.5%)':<20s} {result.sources.get('stocktwits_score', 0):+.4f}")
    click.echo(f"{'Reddit (37.5%)':<20s} {result.sources.get('reddit_score', 0):+.4f}")
    click.echo(f"{'X (Twitter)':<20s} excluded (R4: no free real-data source, see CHANGELOG)")
    click.echo(f"{'Volume':<20s} {result.volume:,}")
    click.echo(f"{'Trending':<20s} {'Yes' if result.trending else 'No'}")
    click.echo(f"{'Consensus Factor':<20s} {sa.get_sentiment_factor(ticker.upper()):+.4f}")
    if result.data_source == "mock":
        click.echo("\n[Note: StockTwits/Reddit unavailable this call -- scores are hash-mock fallback]")


@click.command("guidance")
@click.argument("ticker")
@click.option("--as-of", "as_of_date", default=None, help="As-of date (YYYY-MM-DD), default: latest filing")
def guidance_cmd(ticker, as_of_date):
    """Extract management outlook from the latest 10-K/10-Q MD&A via LLM (EDGAR Phase 4, opt-in).

    \b
    Disabled by default -- this makes a paid LLM API call. Enable with:
      export AUGUR_EDGAR_GUIDANCE_EXTRACTION=1
      export OPENAI_API_KEY=...          # or OPENAI_BASE_URL for a compatible endpoint

    \b
    Examples:
      augur guidance AAPL
      augur guidance NVDA --as-of 2025-06-01
    """
    from augur.consensus.edgar_guidance import fetch_management_guidance

    result = fetch_management_guidance(ticker, as_of_date=as_of_date)

    if not result.get("available"):
        click.echo(f"Not available: {result.get('reason', 'unknown')}", err=True)
        raise SystemExit(1)

    click.echo(f"\nManagement Guidance: {ticker.upper()}")
    click.echo(f"{'Filing':<20s} {result['form']} filed {result['filing_date']} (accession {result['accession_number']})")
    click.echo(f"{'Cache hit':<20s} {result['cache_hit']}")
    click.echo(f"{'Outlook sentiment':<20s} {result['outlook_sentiment']}")
    click.echo(f"{'Outlook summary':<20s} {result['outlook_summary']}")
    if result["guidance_numbers"]:
        click.echo("Guidance numbers:")
        for g in result["guidance_numbers"]:
            click.echo(f"  - {g}")
    else:
        click.echo(f"{'Guidance numbers':<20s} (none stated)")
    if result["risk_notes"]:
        click.echo(f"{'Risk notes':<20s} {result['risk_notes']}")
