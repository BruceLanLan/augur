# -*- coding: utf-8 -*-
"""augur.cli_commands.filing_delta_cmd — ``augur filing-delta`` command."""

from __future__ import annotations

import json

import click

from augur.filing_delta import FilingDeltaCLI

# Keys FilingDeltaBuilder / ChangeLedgerBuilder compare. A file with none of
# them yields an empty "no_material_changes" report, so it is rejected.
CONTENT_KEYS = (
    "metrics", "financials", "fundamentals", "sections", "guidance",
    "risks", "risk_factors", "disagreement",
)


def _check_snapshot(data, flag: str, path: str) -> str | None:
    """Return an error message when ``data`` is not a filing snapshot."""
    if not isinstance(data, dict):
        return (f"Error: --{flag} file '{path}' must contain a JSON object, "
                f"got {type(data).__name__}.")
    if "export_schema_version" in data or "run_bundle" in data:
        return (f"Error: --{flag} file '{path}' is an `augur export` bundle (claims and "
                "evidence of one run), not a filing snapshot; it has no per-filing figures "
                "to compare. Use `augur skill run filing-delta TICKER` to compare the two "
                "latest 10-Ks from SEC data, or pass snapshot files (see --help).")
    if not any(k in data for k in CONTENT_KEYS):
        keys = ", ".join(sorted(map(str, data))[:8]) or "none"
        return (f"Error: --{flag} file '{path}' has none of the keys this command compares "
                f"({', '.join(CONTENT_KEYS)}); found: {keys}.")
    return None


@click.command("filing-delta")
@click.argument("ticker")
@click.option(
    "--new", "-n",
    "new_path",
    required=True,
    help="Path to the newer filing snapshot (JSON object, see below).",
)
@click.option(
    "--prev", "-p",
    "prev_path",
    required=True,
    help="Path to the previous filing snapshot (JSON object, see below).",
)
@click.option(
    "--format", "-f",
    "fmt",
    type=click.Choice(["md", "json"], case_sensitive=False),
    default="md",
    help="Output format: md (Markdown table) or json.",
)
@click.option(
    "--run-id",
    default=None,
    help="Optional RunBundle ID for provenance.",
)
def filing_delta_cmd(
    ticker: str,
    new_path: str,
    prev_path: str,
    fmt: str,
    run_id: str | None,
) -> None:
    """Compare two filing snapshots and report material deltas.

    \b
    Each file is a JSON object describing one filing, with any of:
      filing_date, filing_type, accession_number
      metrics       {"revenue": 391.0e9, "net_income": ..., ...}
      sections      {"Risk Factors": "...text...", ...}
      guidance      {"revenue": {"low": ..., "high": ...}, ...}
      risks         ["...", ...]
    (financials / fundamentals are accepted for metrics). Files with none
    of these keys, and `augur export` bundles, are rejected (exit 1).
    To compare the two latest 10-Ks straight from SEC data, use
    `augur skill run filing-delta TICKER`.

    \b
    Examples:
      augur filing-delta AAPL --new filing_new.json --prev filing_prev.json
      augur filing-delta NVDA --new q3.json --prev q2.json --format json
    """
    # Load filing data from JSON files
    try:
        with open(new_path, "r", encoding="utf-8") as f:
            new_data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        click.echo(f"Error reading --new file '{new_path}': {e}", err=True)
        raise SystemExit(1)

    try:
        with open(prev_path, "r", encoding="utf-8") as f:
            prev_data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        click.echo(f"Error reading --prev file '{prev_path}': {e}", err=True)
        raise SystemExit(1)

    for flag, path, data in (("new", new_path, new_data), ("prev", prev_path, prev_data)):
        problem = _check_snapshot(data, flag, path)
        if problem:
            click.echo(problem, err=True)
            raise SystemExit(1)

    # Build and format the report
    try:
        report = FilingDeltaCLI.run(
            ticker=ticker,
            new_data=new_data,
            prev_data=prev_data,
            run_id=run_id,
        )
    except Exception as e:
        click.echo(f"Error building delta report: {e}", err=True)
        raise SystemExit(1)

    output = FilingDeltaCLI.format_output(report, fmt=fmt)
    click.echo(output)
