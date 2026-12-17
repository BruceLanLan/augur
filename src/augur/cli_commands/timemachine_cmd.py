# -*- coding: utf-8 -*-
"""`augur timemachine` - today's rules applied to the data known on a past day (v15)."""

import json

import click


@click.command("timemachine")
@click.argument("ticker")
@click.option("--date", "date_str", required=True, metavar="YYYY-MM-DD",
              help="The past day to replay (last trading day on or before it)")
@click.option("--compare", default="", metavar="YYYY-MM-DD",
              help="Second day to compare with (default: today, same point-in-time basis)")
@click.option("--benchmark", default="",
              help="Benchmark ticker (default: SPY; 510300.SS for A-shares; 2800.HK for HK)")
@click.option("--json", "as_json", is_flag=True, default=False,
              help="Output the augur.timemachine/1 JSON")
@click.option("--lang", "lang", type=click.Choice(["zh", "en"], case_sensitive=False),
              default=None, help="Output language (default: --lang of augur, $AUGUR_LANG, else zh)")
@click.pass_context
def timemachine_cmd(ctx, ticker, date_str, compare, benchmark, as_json, lang):
    """Replay a past day: today's 18 rules on the data known that day.

    \b
    Shows the price actually traded that day, the masters' readings and the
    consensus (default weights, no learning record, no sentiment, no
    position sizing), the data that was not visible, and what happened in
    the 1/3/6/12 months after (or when it will be known). Not what augur
    said at the time; one example says nothing about whether the rules work.

    \b
    Examples:
      augur timemachine MSFT --date 2024-06-03
      augur timemachine AAPL --date 2023-01-03 --compare 2024-01-02 --json
      augur timemachine 600519.SS --date 2025-06-03 --lang en

    \b
    Exit codes: 0 shown; 1 bad ticker/date or a future date (v15; was 2);
    3 no price data for that day, or the data source is unavailable.
    """
    from augur.i18n import resolve_lang
    from augur.timemachine import TimeMachineError, exit_code, render_text, timemachine

    root = ctx.find_root().obj if ctx is not None else None
    lang = resolve_lang(lang or (root or {}).get("lang"))
    try:
        result = timemachine(ticker, date_str, compare or None, benchmark=benchmark, lang=lang)
    except TimeMachineError as exc:
        click.echo(exc.localized(lang), err=True)
        # Invalid input is a command failure (1), like every other command;
        # 2 stays click's own usage error (docs/NO_DATA.md).
        raise SystemExit(1)
    if as_json:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        click.echo(render_text(result, lang), nl=False)
    code = exit_code(result)
    if code:
        raise SystemExit(code)
