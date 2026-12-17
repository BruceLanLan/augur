"""Valuation API routes: DCF sensitivity grid and export endpoints."""

import html as _html
from io import BytesIO
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from augur.valuation import DCFInputs, compute_dcf, sensitivity_grid

router = APIRouter()


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class SensitivityRequest(BaseModel):
    """v15.0.1: same DCF bases as ``augur valuation`` (docs/VALUATION.md).

    ``method="fcfe"`` (default): ``free_cash_flow`` is levered FCF discounted
    at the cost of equity; the present value is the equity value and no net
    debt is subtracted (a non-zero ``net_debt`` is a 400). ``method="fcff"``:
    unlevered FCF discounted at WACC, minus ``net_debt``.
    ``wacc`` / ``wacc_min`` / ``wacc_max`` are deprecated aliases of
    ``discount_rate`` / ``rate_min`` / ``rate_max`` (removed in v16).
    Without ``method``, a non-zero ``net_debt`` means ``fcff`` (a v15.0.0
    request, which always subtracted net debt, gives the same numbers).
    """
    free_cash_flow: float = 10_000_000_000.0
    growth_rate_stage1: float = 0.12
    stage1_years: int = 5
    growth_rate_terminal: float = 0.025
    method: Optional[Literal["fcfe", "fcff"]] = None  # None: fcff if net_debt else fcfe
    discount_rate: Optional[float] = None
    wacc: Optional[float] = None       # deprecated alias of discount_rate
    shares_outstanding: float = 1_000_000_000.0
    net_debt: float = 0.0              # fcff only
    rate_min: Optional[float] = None   # auto-derived from the rate ± 2 pp if not set
    rate_max: Optional[float] = None
    wacc_min: Optional[float] = None   # deprecated aliases of rate_min / rate_max
    wacc_max: Optional[float] = None
    growth_min: Optional[float] = None
    growth_max: Optional[float] = None
    steps: int = 9


class ExportRequest(BaseModel):
    format: str = "json"  # "json" | "markdown" | "pdf"
    title: str = "Augur DCF Sensitivity Analysis"
    headers: List[str] = []
    rows: List[List[Any]] = []
    params: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# POST /api/valuation/sensitivity
# ---------------------------------------------------------------------------

@router.post("/api/valuation/sensitivity", summary="Compute DCF sensitivity grid")
async def api_valuation_sensitivity(body: SensitivityRequest, request: Request):
    """Compute a discount rate × terminal growth DCF fair-value sensitivity grid.

    Returns the base case, a labeled matrix suitable for rendering as a
    heatmap table, the raw 2-D grid and the rate/growth axis labels.

    v15: the base case is validated (400 when the discount rate is not above
    terminal growth, shares <= 0 or stage-1 years < 1); grid cells outside
    the valid region stay blank. v15.0.1: FCFE by default, like the CLI.
    """
    from augur.i18n import t
    from dashboard.deps import request_lang

    lang = request_lang(request)
    if body.method is None:
        body.method = "fcff" if body.net_debt else "fcfe"
    rate = body.discount_rate if body.discount_rate is not None else (
        body.wacc if body.wacc is not None else 0.10)
    if body.method == "fcfe" and body.net_debt:
        raise HTTPException(status_code=400, detail=t("dashboard.valuation_net_debt_fcfe", lang))
    if rate <= body.growth_rate_terminal:
        raise HTTPException(status_code=400, detail=t(
            "dashboard.valuation_rate_le_growth", lang,
            rate=f"{rate:.2%}", growth=f"{body.growth_rate_terminal:.2%}"))
    if body.shares_outstanding <= 0:
        raise HTTPException(status_code=400, detail=t("dashboard.valuation_bad_shares", lang))
    if body.stage1_years < 1:
        raise HTTPException(status_code=400, detail=t("dashboard.valuation_bad_years", lang))
    net_debt = body.net_debt if body.method == "fcff" else 0.0
    dcf = DCFInputs(
        free_cash_flow=body.free_cash_flow,
        growth_rate_stage1=body.growth_rate_stage1,
        stage1_years=body.stage1_years,
        growth_rate_terminal=body.growth_rate_terminal,
        wacc=rate,  # DCFInputs.wacc is the discount rate of either basis
        shares_outstanding=body.shares_outstanding,
        net_debt=net_debt,
    )
    out = compute_dcf(dcf)
    base: Dict[str, Any] = {
        "fair_value_per_share": out.fair_value_per_share,
        "equity_value": out.equity_value,
    }
    if body.method == "fcff":
        base["enterprise_value"] = out.enterprise_value
        base["net_debt"] = net_debt

    # Auto-derive ranges (±2 pp around base values) if not explicitly provided
    rate_min = next((v for v in (body.rate_min, body.wacc_min) if v is not None), rate - 0.02)
    rate_max = next((v for v in (body.rate_max, body.wacc_max) if v is not None), rate + 0.02)
    growth_min = body.growth_min if body.growth_min is not None else body.growth_rate_terminal - 0.02
    growth_max = body.growth_max if body.growth_max is not None else body.growth_rate_terminal + 0.02

    steps = max(3, min(body.steps, 25))  # clamp for sanity

    # Compute the raw grid
    raw_grid: List[List[float]] = sensitivity_grid(
        dcf,
        wacc_range=(rate_min, rate_max),
        growth_range=(growth_min, growth_max),
        steps=steps,
    )

    # Build axis labels
    rate_step = (rate_max - rate_min) / max(steps - 1, 1)
    growth_step = (growth_max - growth_min) / max(steps - 1, 1)
    rate_labels = [round(rate_min + i * rate_step, 4) for i in range(steps)]
    growth_labels = [round(growth_min + j * growth_step, 4) for j in range(steps)]

    # Build labeled rows for table rendering
    labeled_rows: List[Dict[str, Any]] = []
    for i, rate_label in enumerate(rate_labels):
        cells: List[Dict[str, Any]] = []
        for j, growth_label in enumerate(growth_labels):
            val = raw_grid[i][j]
            cells.append({
                "growth": growth_label,
                "fair_value": val if val > 0 else None,
                "highlight": _highlight_cell(val, rate_label, growth_label),
            })
        labeled_rows.append({
            "rate": rate_label,
            "wacc": rate_label,  # deprecated alias (v15.0.1), removed in v16
            "cells": cells,
        })

    return {
        "status": "ok",
        "method": body.method,
        "base": base,
        "grid": raw_grid,
        "rate_labels": rate_labels,
        "wacc_labels": rate_labels,  # deprecated alias (v15.0.1), removed in v16
        "growth_labels": growth_labels,
        "labeled_rows": labeled_rows,
        "params": {
            "method": body.method,
            "free_cash_flow": body.free_cash_flow,
            "growth_rate_stage1": body.growth_rate_stage1,
            "growth_rate_terminal": body.growth_rate_terminal,
            "discount_rate": rate,
            "wacc": rate,  # deprecated alias
            "shares_outstanding": body.shares_outstanding,
            "net_debt": net_debt,
            "stage1_years": body.stage1_years,
            "rate_range": [rate_min, rate_max],
            "wacc_range": [rate_min, rate_max],  # deprecated alias
            "growth_range": [growth_min, growth_max],
        },
    }


def _highlight_cell(fair_value: float, rate: float, growth: float) -> Optional[str]:
    """Return a CSS class hint for heatmap-style cells."""
    if fair_value <= 0 or rate <= growth:
        return "cell-invalid"
    return None


# ---------------------------------------------------------------------------
# POST /api/export  —  valuation / generic table export
# ---------------------------------------------------------------------------

@router.post("/api/export", summary="Export table data as Markdown / JSON / PDF")
async def api_export(body: ExportRequest):
    """Export tabular data (e.g. sensitivity grid) in Markdown, JSON, or PDF format.

    ``format``: ``"json"``, ``"markdown"`` (or ``"md"``), or ``"pdf"``.
    ``title``: used as the document heading.
    ``headers``: column header strings.
    ``rows``: list of row lists (each row is a list of cell values).
    ``params``: optional key-value metadata block rendered above the table.
    """
    fmt = body.format.lower().strip()

    if fmt in ("json",):
        return _export_json(body)

    if fmt in ("markdown", "md"):
        md = _export_markdown(body)
        return Response(
            content=md,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=valuation.md"},
        )

    if fmt in ("pdf",):
        pdf_bytes = _export_pdf(body)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=valuation.pdf"},
        )

    raise HTTPException(
        status_code=400,
        detail=f"Unsupported export format: {fmt!r}. Supported: json, markdown, pdf.",
    )


# ---------------------------------------------------------------------------
# Format helpers
# ---------------------------------------------------------------------------

def _export_json(body: ExportRequest) -> JSONResponse:
    """Return the structured data as JSON."""
    payload: Dict[str, Any] = {
        "title": body.title,
        "headers": body.headers,
        "rows": body.rows,
    }
    if body.params:
        payload["params"] = body.params
    return JSONResponse(content=payload)


def _export_markdown(body: ExportRequest) -> str:
    """Build a Markdown table document."""
    lines: List[str] = []
    lines.append(f"# {body.title}")
    lines.append("")

    if body.params:
        lines.append("## Parameters")
        lines.append("")
        for key, val in body.params.items():
            lines.append(f"- **{key}**: {val}")
        lines.append("")

    if body.headers:
        lines.append("## Sensitivity Grid")
        lines.append("")
        # Header row
        hdrs = [""] + [str(h) for h in body.headers]
        lines.append("| " + " | ".join(hdrs) + " |")
        # Separator
        lines.append("|" + "|".join(["---"] * len(hdrs)) + "|")
        # Data rows
        for row in body.rows:
            cells = [str(cell) if cell is not None else "N/A" for cell in row]
            lines.append("| " + " | ".join(cells) + " |")

    lines.append("")
    lines.append("*Generated by Augur Valuation Engine*")
    return "\n".join(lines)


def _export_pdf(body: ExportRequest) -> bytes:
    """Build a simple HTML page and convert it to PDF with weasyprint (501
    when weasyprint is not installed). Every request value is HTML-escaped:
    weasyprint fetches resources named in the HTML (``<img src=file://...>``)."""
    try:
        from weasyprint import HTML
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="PDF export requires weasyprint. Install with: pip install weasyprint",
        )
    pdf_buffer = BytesIO()
    HTML(string=_build_export_html(body)).write_pdf(pdf_buffer)
    return pdf_buffer.getvalue()


def _build_export_html(body: ExportRequest) -> str:
    """Build a standalone HTML document for PDF export; request values are escaped."""
    esc = _html.escape
    # Build table HTML
    table_html = ""
    if body.headers:
        hdr_cells = "".join(f"<th>{esc(str(h))}</th>" for h in body.headers)
        table_html += f"<thead><tr><th>Discount rate \\ Growth</th>{hdr_cells}</tr></thead><tbody>"
        for row in body.rows:
            cells = "".join(
                f"<td>{esc(str(cell)) if cell is not None else 'N/A'}</td>" for cell in row
            )
            table_html += f"<tr>{cells}</tr>"
        table_html += "</tbody>"

    params_html = ""
    if body.params:
        params_html = "<h2>Parameters</h2><ul>"
        for key, val in body.params.items():
            params_html += f"<li><strong>{esc(str(key))}</strong>: {esc(str(val))}</li>"
        params_html += "</ul>"

    body_html = f"""
    {params_html}
    <h2>Sensitivity Grid</h2>
    <table>{table_html}</table>
    """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{esc(str(body.title))}</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
       max-width: 960px; margin: 40px auto; padding: 0 20px; line-height: 1.6;
       color: #1a1a2e; }}
h1, h2 {{ color: #1a1a2e; }}
table {{ border-collapse: collapse; width: 100%; margin: 16px 0; font-size: 0.85em; }}
th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: right; }}
th {{ background-color: #f4f4f8; font-weight: 600; }}
td:first-child, th:first-child {{ font-weight: 600; background-color: #fafafa; }}
tr:nth-child(even) td {{ background-color: #fafbfc; }}
</style>
</head>
<body>
<h1>{esc(str(body.title))}</h1>
{body_html}
<p style="color:#888;font-size:0.85em;margin-top:2em;">Generated by Augur Valuation Engine</p>
</body>
</html>"""
