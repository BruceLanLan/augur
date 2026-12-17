# -*- coding: utf-8 -*-
"""Risk-factor review CLI — compare Item 1A across the two latest 10-K filings."""
from __future__ import annotations

import click


@click.command("risk-review")
@click.argument("ticker")
@click.option("--limit", default=8, show_default=True, help="Items to show per section.")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable output.")
def risk_review_cmd(ticker, limit, as_json):
    """New, escalated and removed risk factors between the two latest 10-Ks.

    Reads Item 1A from SEC EDGAR (set AUGUR_EDGAR_CONTACT_EMAIL). Matching and
    classification are rule-based, not an LLM: each risk factor (heading +
    body) is paired one-to-one with its most similar prior risk; a reworded
    risk shows up once under "Modified" with its text similarity, not as one
    "new" plus one "removed" item. Severity and category are keyword-based:
    "critical" only when the filing says the company itself is at stake
    (going concern, substantial doubt, existential, loss of the investment),
    "high" for material / significant adverse-effect wording (v15).
    When the two years' risk headings are styled differently (or one year has
    no styled headings), both years are split with the paragraph rule so the
    comparison is like for like; the output says which split was used.
    """
    import dataclasses
    import json

    from augur.i18n import t
    from augur.risk_review import RiskReviewer, describe_mode, fetch_10k_risk_sections, segmentation_note

    try:
        src = fetch_10k_risk_sections(ticker)
    except LookupError as e:
        click.echo(t("risk_review.error", None, message=e), err=True)
        raise SystemExit(1)

    report = RiskReviewer(ticker).review(
        src["new_text"], src["prev_text"], filing_accession=src["new_accession"],
    )
    if as_json:
        payload = dataclasses.asdict(report)
        payload["compared_with"] = {"accession": src["prev_accession"], "filed": src["prev_filed"]}
        payload["segmentation_mode"] = src.get("segmentation_mode")
        payload["segmentation_modes"] = src.get("segmentation_modes")
        payload["segmentation_note"] = segmentation_note(src)
        for key in ("new_entity", "prev_entity", "new_source", "prev_source"):
            if src.get(key):
                payload["sec_" + key] = src[key]
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    def _filing(key, accession, filed, entity, source):
        line = t(key, None, accession=accession, filed=filed)
        if entity:
            line += t("risk_review.by_entity", None, entity=entity)
        if source:
            line += t("risk_review.from_exhibit", None, document=source)
        return line

    click.echo(t("risk_review.title", None, ticker=ticker.upper()))
    click.echo(_filing("risk_review.filing", src["new_accession"], src["new_filed"], src.get("new_entity"),
                       src.get("new_source")))
    if src["prev_accession"]:
        click.echo(_filing("risk_review.compared", src["prev_accession"], src["prev_filed"],
                           src.get("prev_entity"), src.get("prev_source")))
    else:
        click.echo(t("risk_review.only_one"))
    if src.get("segmentation_mode"):
        click.echo("  " + t("risk_review.mode_label", mode=describe_mode(src["segmentation_mode"])))
        note = segmentation_note(src)
        if note:
            click.echo(f"  {note}")
    click.echo(f"  {report.summary}")
    click.echo(t("risk_review.source_language"))
    for key, items in (("new", report.new_risks), ("escalated", report.escalated_risks),
                       ("modified", report.modified_risks),
                       ("removed", report.removed_risks), ("critical", report.critical_risks)):
        if not items:
            continue
        click.echo(f"\n── {t('risk_review.sec_' + key)} ({len(items)}) ──")
        for item in items[:limit]:
            sim = t("risk_review.similarity", pct=item.similarity * 100) if item.is_modified else ""
            label = t("risk_review.item_label", severity=t("risk_review.sev_" + item.severity),
                      category=t("risk_review.cat_" + item.category), similarity=sim)
            click.echo(f"  {label} {_shorten(item.description, 160)}")


def _shorten(text: str, limit: int) -> str:
    """Collapse whitespace and cut at a word boundary with an ellipsis."""
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    cut = flat[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"
