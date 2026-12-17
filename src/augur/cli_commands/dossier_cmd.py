# -*- coding: utf-8 -*-
"""Earnings dossier CLI — pre-event research dossier generation (B02)."""
from __future__ import annotations

def _build_dossier(ticker: str) -> "tuple[str, list, bool]":
    """(canonical ticker, [(title, lines)], has_data) for the dossier.

    ``has_data`` is False when there is no guidance, no upcoming event, no
    saved analysis run and no open question: the dossier then has nothing to
    say (exit 3 in the CLI, ``status="unavailable"`` in the dashboard).
    """
    from augur.consensus_display import canonical_ticker

    t = canonical_ticker(ticker)
    blocks: list = []
    has_data = False

    # Prior guidance
    try:
        from augur.guidance_tracker import GuidanceTracker
        g = GuidanceTracker()
        history = g.get_history(t, "revenue")
        if history:
            latest = history[-1]
            blocks.append(("Prior Guidance", [f"Revenue: {latest.low} - {latest.high} ({latest.fiscal_period})"]))
            has_data = True
    except Exception:
        pass

    # Earnings event readiness
    try:
        from augur.earnings import get_earnings_service
        svc = get_earnings_service()
        events = svc.detect_events([t], lookahead_days=30)
        if events:
            ev = events[0]
            lines = [f"Date: {ev.event_date} ({ev.confidence})"]
            statuses = svc.check_dossier_readiness([ev])
            if statuses and statuses[0].missing_items:
                lines.append(f"Missing: {', '.join(statuses[0].missing_items)}")
            else:
                lines.append("Readiness: ready")
            blocks.append(("Event", lines))
            has_data = True
    except Exception:
        pass

    # Persona disagreement (latest analysis run)
    lines = []
    try:
        from augur.disagreement import build_disagreement_from_bundle
        from augur.run_tracker import latest_analysis_run_id, load_run_bundle_dict

        run_id = latest_analysis_run_id(t)
        dm = build_disagreement_from_bundle(load_run_bundle_dict(run_id), t, run_id) if run_id else None
        if dm is not None:
            has_data = True
            lines.append(f"From run {run_id}: consensus strength {dm.consensus_strength} ({dm.derivation})")
            for cp in dm.conflict_points[:3]:
                lines.append(("bullet", f"{cp.claim} — high: {', '.join(cp.bullish_personas)}; "
                                        f"low: {', '.join(cp.bearish_personas)}"))
            if not dm.conflict_points:
                lines.append(f"{dm.summary}")
        else:
            lines.append(f"No saved analysis run yet — run `augur workflow {t}` first.")
    except Exception as e:  # keep the dossier usable even if a run is unreadable
        lines.append(f"(disagreement unavailable: {e})")
    blocks.append(("Disagreement", lines))

    # Open questions
    try:
        from augur.questions import QuestionQueue
        q = QuestionQueue.persistent()
        questions = q.list(t, status="open")
        if questions:
            blocks.append(("Open Questions", [("question", qq.question) for qq in questions[:5]]))
            has_data = True
    except Exception:
        pass
    return t, blocks, has_data


def _render(t: str, blocks: list, output_format: str) -> str:
    md = output_format == "markdown"
    if md:
        out = [f"# Pre-Earnings Dossier: {t}"]
    else:
        out = [f"═══ Pre-Earnings Dossier: {t} ═══"]
    for title, lines in blocks:
        out.append(f"## {title}" if md else f"── {title} ──")
        for line in lines:
            kind, text = line if isinstance(line, tuple) else ("text", line)
            if md:
                # v15: plain Markdown lists (was "## ── Disagreement ──" and "•")
                out.append(f"- {text}" if kind in ("bullet", "question") else text)
            else:
                mark = {"bullet": "• ", "question": "? "}.get(kind, "")
                out.append(f"  {mark}{text}")
    return _join_md(out) if md else "\n".join(out)


def _join_md(lines: list) -> str:
    """Blank line around headings; list items stay together."""
    chunks: list = []
    for line in lines:
        if line.startswith("#") and chunks and chunks[-1] != "":
            chunks.append("")
        chunks.append(line)
        if line.startswith("#"):
            chunks.append("")
    return "\n".join(chunks).rstrip() + "\n"


def run_earnings_dossier(ticker: str, event_id: str = "", as_of: str = "", output_format: str = "text") -> str:
    """Generate a pre-earnings research dossier for a ticker.

    Combines: prior guidance, key KPI changes, persona disagreement,
    and unanswered questions into a structured dossier.
    """
    t, blocks, _has_data = _build_dossier(ticker)
    return _render(t, blocks, output_format)


import click


@click.command("dossier")
@click.argument("ticker")
@click.option("--event-id", default="", help="Earnings event ID")
@click.option("--format", "fmt", default="text", type=click.Choice(["text", "markdown"]))
def dossier_cmd(ticker, event_id, fmt):
    """Generate a pre-earnings research dossier.

    Exit code 3 when there is nothing to put in it (no guidance, no upcoming
    event, no saved analysis run, no open question; docs/NO_DATA.md).
    """
    t, blocks, has_data = _build_dossier(ticker)
    click.echo(_render(t, blocks, fmt))
    if not has_data:
        from augur.cli_helpers import NO_DATA_EXIT_CODE
        raise SystemExit(NO_DATA_EXIT_CODE)
