# -*- coding: utf-8 -*-
"""
Change Ledger — cross-quarter change accounting (B04).

Compares two analysis "run" snapshots (one per fiscal quarter) and produces a
:class:`ChangeLedger` of individual :class:`LedgerEntry` records, one per
detected change, tagged by category:

  - ``guidance``       — management guidance raised / lowered / narrowed / new / withdrawn
  - ``fundamentals``   — financial metrics that moved materially
  - ``risk``           — risk factors added or removed
  - ``disagreement``   — analyst disagreement / consensus shifts
  - ``language``       — (reserved) management language drift
  - ``ownership``      — (reserved) ownership-structure changes

The builder consumes plain dicts (the same shape produced/consumed by
:mod:`augur.filing_delta`), so it can be driven directly off filing-evidence
snapshots.  ``language`` and ``ownership`` are part of the entry vocabulary but
are not auto-extracted yet.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

# Valid entry categories, in a stable display order.
CATEGORIES = (
    "guidance",
    "fundamentals",
    "risk",
    "language",
    "ownership",
    "disagreement",
)

# A metric move at or above this absolute percentage counts as material.
_MATERIALITY_THRESHOLD_PCT = 5.0

# Guidance midpoint shift at or above this percentage is raised/lowered.
_GUIDANCE_MOVE_THRESHOLD_PCT = 2.0


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

@dataclass
class LedgerEntry:
    """A single cross-quarter change.

    Attributes:
        entry_id: Stable identifier (``TICKER_QUARTER_CATEGORY_NNN``).
        ticker: Instrument ticker.
        quarter: The quarter the change lands in (the "to" quarter), e.g. ``"Q4_2025"``
            for a ``"Q3_2025"`` → ``"Q4_2025"`` transition.
        category: One of :data:`CATEGORIES`.
        before: Human-readable "before" value (``"—"`` when there was no prior value).
        after: Human-readable "after" value (``"—"`` when the value was removed).
        material: Whether this change is material to the thesis.
        evidence_refs: Source locators backing this change.
    """

    entry_id: str
    ticker: str
    quarter: str
    category: str
    before: str
    after: str
    material: bool
    evidence_refs: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to a JSON-compatible dict."""
        return {
            "entry_id": self.entry_id,
            "ticker": self.ticker,
            "quarter": self.quarter,
            "category": self.category,
            "before": self.before,
            "after": self.after,
            "material": self.material,
            "evidence_refs": list(self.evidence_refs),
        }


@dataclass
class ChangeLedger:
    """All cross-quarter changes for a ticker between two quarters."""

    ticker: str
    from_quarter: str
    to_quarter: str
    entries: List[LedgerEntry] = field(default_factory=list)
    summary: str = ""
    # Where the period labels come from (v15.0.1): "period" (an explicit
    # quarter / fiscal period), "fiscal_year" (an annual filing, FY<year>),
    # "filing_date" (calendar quarter of the filing date) or "run_date"
    # (calendar quarter of the analysis run date: Q4_2026 for a December
    # 2026 run, not a fiscal quarter); "" when unknown.
    period_basis: str = ""

    @property
    def material_entries(self) -> List[LedgerEntry]:
        """Return only the material entries."""
        return [e for e in self.entries if e.material]

    @property
    def material_change_count(self) -> int:
        """Number of material entries."""
        return len(self.material_entries)

    @property
    def by_category(self) -> Dict[str, int]:
        """Count of entries per category."""
        counts = Counter(e.category for e in self.entries)
        return dict(counts)

    # ------------------------------------------------------------------
    # Serialization helpers
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to a JSON-compatible dict."""
        return {
            "ticker": self.ticker,
            "from_quarter": self.from_quarter,
            "to_quarter": self.to_quarter,
            "entries": [e.to_dict() for e in self.entries],
            "summary": self.summary,
            "period_basis": self.period_basis,
        }

    def to_json(self, indent: int = 2) -> str:
        """Serialize to a JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def to_markdown(self) -> str:
        """Render the ledger as a Markdown table."""
        lines: List[str] = [
            f"# Change Ledger: {self.ticker} ({self.from_quarter or '—'} → "
            f"{self.to_quarter or '—'})",
            "",
            self.summary,
            "",
        ]
        if not self.entries:
            return "\n".join(lines)

        lines += [
            "| # | Category | Before | After | Material |",
            "|---|----------|--------|-------|----------|",
        ]
        for e in self.entries:
            material_mark = "⚠️ Yes" if e.material else "No"
            before = e.before.replace("|", "\\|")
            after = e.after.replace("|", "\\|")
            lines.append(
                f"| {e.entry_id} | {e.category} | {before} | {after} | {material_mark} |"
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Change Ledger Builder
# ---------------------------------------------------------------------------

# Metrics stored as fractions (0.47 = 47%).
_PERCENT_METRICS = frozenset({
    "gross_margin", "operating_margin", "net_margin", "ebitda_margin", "fcf_margin",
    "roe", "roa", "roic", "revenue_growth", "earnings_growth", "dividend_yield",
    "payout_ratio",
})
# Per-share or multiple metrics: plain two decimals.
_PLAIN_METRICS = frozenset({
    "eps_diluted", "eps_basic", "dividend_per_share", "current_ratio",
    "quick_ratio", "debt_to_equity", "interest_coverage",
})


def format_metric_value(metric: str, value: Any) -> str:
    """Readable value for a financial metric (v15).

    Fractions print as percentages (``roe 1.52`` -> ``152.0%``), large
    amounts in compact units (``73,733,000,000`` -> ``73.73B``); per-share
    figures and multiples keep two decimals. No currency symbol: the filing's
    currency is not carried here.
    """
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if metric in _PERCENT_METRICS:
        return f"{v * 100:.1f}%"
    if metric in _PLAIN_METRICS:
        return f"{v:,.2f}"
    for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(v) >= size:
            return f"{v / size:,.2f}{unit}"
    return f"{v:,.2f}"


class ChangeLedgerBuilder:
    """Build a :class:`ChangeLedger` from two quarter run snapshots.

    A "run" dict is a per-quarter snapshot with any of the following keys
    (all optional, unknown keys ignored)::

        quarter | fiscal_period | filing_date   — used to infer the quarter label
        guidance                                — {metric: (low, high) | {low, high} | scalar}
        metrics | financials | fundamentals     — {metric: number}
        risks | risk_factors                    — [str, ...]
        sections                                — {section_name: text}
        disagreement                            — dict or list (consensus/conflict data)
    """

    @staticmethod
    def build(prev_run: dict, new_run: dict, ticker: str) -> ChangeLedger:
        """Compare two quarter snapshots and produce a :class:`ChangeLedger`.

        Args:
            prev_run: Snapshot for the earlier quarter.
            new_run: Snapshot for the later quarter.
            ticker: Instrument ticker.
        """
        ticker = ticker.upper()
        from_quarter = ChangeLedgerBuilder._extract_quarter(prev_run)
        to_quarter = ChangeLedgerBuilder._extract_quarter(new_run) or from_quarter

        grouped: List[List[LedgerEntry]] = [
            ChangeLedgerBuilder.diff_guidance(prev_run, new_run),
            ChangeLedgerBuilder.diff_fundamentals(prev_run, new_run),
            ChangeLedgerBuilder.diff_risks(prev_run, new_run),
            ChangeLedgerBuilder.diff_disagreement(prev_run, new_run),
        ]

        entries: List[LedgerEntry] = []
        for group in grouped:
            entries.extend(group)

        # Fill in per-entry context and assign stable ids.
        for i, entry in enumerate(entries):
            entry.ticker = ticker
            entry.quarter = to_quarter
            entry.entry_id = f"{ticker}_{to_quarter}_{entry.category}_{i + 1:03d}"

        basis = ChangeLedgerBuilder._period_basis(new_run) or ChangeLedgerBuilder._period_basis(prev_run)
        summary = ChangeLedgerBuilder._summarize(
            ticker, from_quarter, to_quarter, entries,
            span=ChangeLedgerBuilder._same_quarter_span(prev_run, new_run, from_quarter, to_quarter),
        )
        return ChangeLedger(
            ticker=ticker,
            from_quarter=from_quarter,
            to_quarter=to_quarter,
            entries=entries,
            summary=summary,
            period_basis=basis,
        )

    # ------------------------------------------------------------------
    # Guidance diff
    # ------------------------------------------------------------------

    @staticmethod
    def diff_guidance(prev: dict, new: dict) -> List[LedgerEntry]:
        """Diff guidance ranges between two snapshots."""
        prev_g = prev.get("guidance", {}) or {}
        new_g = new.get("guidance", {}) or {}
        if not isinstance(prev_g, dict) or not isinstance(new_g, dict):
            return []

        entries: List[LedgerEntry] = []
        for metric in sorted(set(prev_g) | set(new_g)):
            prev_range = ChangeLedgerBuilder._parse_range(prev_g.get(metric))
            new_range = ChangeLedgerBuilder._parse_range(new_g.get(metric))

            if prev_range is None and new_range is None:
                continue
            if prev_range is None:
                direction, material = "new", True
            elif new_range is None:
                direction, material = "withdrawn", True
            else:
                direction = ChangeLedgerBuilder._range_direction(
                    prev_range, new_range
                )
                material = direction in ("raised", "lowered")

            entries.append(LedgerEntry(
                entry_id="",
                ticker="",
                quarter="",
                category="guidance",
                before=f"{metric}: {ChangeLedgerBuilder._fmt_range(prev_range)}",
                after=(
                    f"{metric}: {ChangeLedgerBuilder._fmt_range(new_range)} "
                    f"({direction})"
                ),
                material=material,
                evidence_refs=[f"guidance:{metric}"],
            ))
        return entries

    # ------------------------------------------------------------------
    # Fundamentals diff
    # ------------------------------------------------------------------

    @staticmethod
    def diff_fundamentals(prev: dict, new: dict) -> List[LedgerEntry]:
        """Diff fundamental metrics between two snapshots."""
        prev_m = ChangeLedgerBuilder._extract_metrics(prev)
        new_m = ChangeLedgerBuilder._extract_metrics(new)

        entries: List[LedgerEntry] = []
        for metric in sorted(set(prev_m) | set(new_m)):
            p = prev_m.get(metric)
            n = new_m.get(metric)

            if p is None and n is None:
                continue
            if p is None:
                entries.append(LedgerEntry(
                    entry_id="",
                    ticker="",
                    quarter="",
                    category="fundamentals",
                    before="—",
                    after=f"{metric}: {format_metric_value(metric, n)} (new)",
                    material=True,
                    evidence_refs=[f"fundamentals:{metric}"],
                ))
                continue
            if n is None:
                entries.append(LedgerEntry(
                    entry_id="",
                    ticker="",
                    quarter="",
                    category="fundamentals",
                    before=f"{metric}: {format_metric_value(metric, p)}",
                    after="—",
                    material=True,
                    evidence_refs=[f"fundamentals:{metric}"],
                ))
                continue

            p_f, n_f = float(p), float(n)
            if p_f == 0 and n_f == 0:
                continue
            change_pct = ChangeLedgerBuilder._change_pct(p_f, n_f)
            if abs(change_pct) < 0.01:
                continue  # unchanged metric — skip entirely
            material = abs(change_pct) >= _MATERIALITY_THRESHOLD_PCT

            entries.append(LedgerEntry(
                entry_id="",
                ticker="",
                quarter="",
                category="fundamentals",
                before=f"{metric}: {format_metric_value(metric, p_f)}",
                after=(
                    f"{metric}: {format_metric_value(metric, n_f)} "
                    f"({change_pct:+.1f}%)"
                ),
                material=material,
                evidence_refs=[f"fundamentals:{metric}"],
            ))
        return entries

    # ------------------------------------------------------------------
    # Risk diff
    # ------------------------------------------------------------------

    @staticmethod
    def diff_risks(prev: dict, new: dict) -> List[LedgerEntry]:
        """Diff risk factors between two snapshots (added / removed)."""
        prev_risks = ChangeLedgerBuilder._extract_risks(prev)
        new_risks = ChangeLedgerBuilder._extract_risks(new)

        entries: List[LedgerEntry] = []
        for text in sorted(new_risks - prev_risks):
            entries.append(LedgerEntry(
                entry_id="",
                ticker="",
                quarter="",
                category="risk",
                before="—",
                after=f"Added risk: {text}",
                material=True,
                evidence_refs=[ChangeLedgerBuilder._text_ref("risk", text)],
            ))
        for text in sorted(prev_risks - new_risks):
            entries.append(LedgerEntry(
                entry_id="",
                ticker="",
                quarter="",
                category="risk",
                before=f"Removed risk: {text}",
                after="—",
                material=True,
                evidence_refs=[ChangeLedgerBuilder._text_ref("risk", text)],
            ))
        return entries


    # ------------------------------------------------------------------
    # Disagreement helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _consensus_strength(d: Any) -> str:
        """Extract consensus strength from a disagreement dict."""
        if isinstance(d, dict):
            return str(d.get("consensus_strength", d.get("strength", "unknown")))
        return "unknown"

    @staticmethod
    def _conflict_count(d: Any) -> int:
        """Count conflict points in a disagreement dict."""
        if isinstance(d, dict):
            conflicts = d.get("conflict_points", d.get("conflicts", []))
            if isinstance(conflicts, list):
                return len(conflicts)
        return 0

    # ------------------------------------------------------------------
    # Disagreement diff
    # ------------------------------------------------------------------

    @staticmethod
    def diff_disagreement(prev: dict, new: dict) -> List[LedgerEntry]:
        """Diff analyst disagreement / consensus signals between snapshots."""
        prev_d = prev.get("disagreement")
        new_d = new.get("disagreement")
        if not prev_d and not new_d:
            return []

        prev_strength = ChangeLedgerBuilder._consensus_strength(prev_d)
        new_strength = ChangeLedgerBuilder._consensus_strength(new_d)
        prev_count = ChangeLedgerBuilder._conflict_count(prev_d)
        new_count = ChangeLedgerBuilder._conflict_count(new_d)

        if prev_strength == new_strength and prev_count == new_count:
            return []

        def describe(d: Any) -> str:
            strength = ChangeLedgerBuilder._consensus_strength(d)
            count = ChangeLedgerBuilder._conflict_count(d)
            return f"consensus: {strength} ({count} conflict(s))"

        return [LedgerEntry(
            entry_id="",
            ticker="",
            quarter="",
            category="disagreement",
            before=describe(prev_d),
            after=describe(new_d),
            material=prev_strength != new_strength or prev_count != new_count,
            evidence_refs=["disagreement:consensus"],
        )]

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _summarize(
        ticker: str,
        from_quarter: str,
        to_quarter: str,
        entries: List[LedgerEntry],
        span: str = "",
    ) -> str:
        kind = "" if span else "cross-quarter "
        span = span or f"{from_quarter or '—'} and {to_quarter or '—'}"
        if not entries:
            return f"No {kind}changes detected for {ticker} between {span}."
        material_count = sum(1 for e in entries if e.material)
        counts = Counter(e.category for e in entries)
        parts = ", ".join(
            f"{n} {cat}" for cat, n in sorted(counts.items())
        )
        return f"{len(entries)} changes ({material_count} material) between {span}: {parts}."

    @staticmethod
    def _same_quarter_span(prev_run: dict, new_run: dict, from_quarter: str, to_quarter: str) -> str:
        """Date-based span for two runs in the same quarter, or for two
        analysis runs labelled by run date; empty otherwise."""
        dates = [str(r.get("filing_date") or r.get("date") or "")[:10] for r in (prev_run, new_run)]
        by_run_date = all(ChangeLedgerBuilder._period_basis(r) == "run_date" for r in (prev_run, new_run))
        if by_run_date and all(dates) and from_quarter and to_quarter:
            # v15.0.1: a run-date label is the calendar quarter the analysis
            # ran in (a December 2026 run is Q4_2026), not a fiscal quarter.
            if from_quarter == to_quarter:
                return f"runs on {dates[0]} and {dates[1]} (both in calendar {from_quarter}, by run date)"
            return f"runs on {dates[0]} and {dates[1]} (calendar {from_quarter} → {to_quarter}, by run date)"
        if not from_quarter or from_quarter != to_quarter:
            return ""
        if not all(dates):
            return ""
        return f"runs on {dates[0]} and {dates[1]} (both {from_quarter})"

    @staticmethod
    def _period_basis(run: dict) -> str:
        """Which rule ``_extract_quarter`` used for ``run`` (see
        ``ChangeLedger.period_basis``)."""
        for key in ("quarter", "fiscal_period", "period"):
            raw = run.get(key)
            if raw and re.search(r"Q[1-4][\s_\-]*\d{4}|FY[\s_\-]*\d{4}", str(raw), re.IGNORECASE):
                return "period"
        if str(run.get("filing_type") or "").upper().startswith(("10-K", "20-F", "40-F")) and (
                re.match(r"\d{4}", str(run.get("fiscal_year_end") or ""))
                or re.match(r"\d{4}", str(run.get("filing_date") or ""))):
            return "fiscal_year"
        try:
            if run.get("filing_date"):
                datetime.strptime(str(run["filing_date"])[:10], "%Y-%m-%d")
                return "filing_date"
            if run.get("date"):
                datetime.strptime(str(run["date"])[:10], "%Y-%m-%d")
                return "run_date"
        except ValueError:
            pass
        return ""

    @staticmethod
    def _extract_quarter(run: dict) -> str:
        """Best-effort period label from a run dict: ``Q{N}_{YYYY}``, or
        ``FY{YYYY}`` for an annual filing (v15: a 10-K used to be labelled with
        the calendar quarter of its filing date, e.g. Apple's FY2026 10-K as
        ``Q4_2026``)."""
        for key in ("quarter", "fiscal_period", "period"):
            raw = run.get(key)
            if raw:
                m = re.search(r"Q([1-4])[\s_\-]*(\d{4})", str(raw), re.IGNORECASE)
                if m:
                    return f"Q{m.group(1)}_{m.group(2)}"
                m = re.search(r"FY[\s_\-]*(\d{4})", str(raw), re.IGNORECASE)
                if m:
                    return f"FY{m.group(1)}"

        if str(run.get("filing_type") or "").upper().startswith(("10-K", "20-F", "40-F")):
            fye = str(run.get("fiscal_year_end") or "")
            if re.match(r"\d{4}", fye):
                return f"FY{fye[:4]}"
            filed = str(run.get("filing_date") or "")
            if re.match(r"\d{4}", filed):
                # Annual reports are filed after the fiscal year closes.
                return f"FY{int(filed[:4]) - (1 if filed[5:7] in ('01', '02', '03') else 0)}"

        filing_date = run.get("filing_date") or run.get("date")
        if filing_date:
            try:
                dt = datetime.strptime(str(filing_date)[:10], "%Y-%m-%d")
                return f"Q{(dt.month - 1) // 3 + 1}_{dt.year}"
            except ValueError:
                pass
        return ""

    @staticmethod
    def _extract_metrics(run: dict) -> Dict[str, Any]:
        for key in ("metrics", "financials", "fundamentals"):
            val = run.get(key)
            if isinstance(val, dict):
                return val
        return {}

    @staticmethod
    def _extract_risks(run: dict) -> "set[str]":
        for key in ("risks", "risk_factors"):
            val = run.get(key)
            if isinstance(val, list):
                return {str(x).strip() for x in val if str(x).strip()}

        sections = run.get("sections")
        if isinstance(sections, dict):
            risk_text = sections.get("Risk Factors") or sections.get("risk_factors")
            if risk_text:
                return {str(risk_text).strip()}
        return set()

    @staticmethod
    def _parse_range(val: Any) -> Optional[tuple]:
        """Parse a guidance value as ``(low, high)`` or ``None``."""
        if isinstance(val, (list, tuple)) and len(val) == 2:
            try:
                return (float(val[0]), float(val[1]))
            except (TypeError, ValueError):
                return None
        if isinstance(val, dict):
            lo = val.get("low", val.get("min"))
            hi = val.get("high", val.get("max"))
            if lo is not None and hi is not None:
                try:
                    return (float(lo), float(hi))
                except (TypeError, ValueError):
                    return None
        if isinstance(val, (int, float)):
            return (float(val), float(val))
        return None

    @staticmethod
    def _range_direction(prev_range: tuple, new_range: tuple) -> str:
        """Classify a guidance range move as raised/lowered/narrowed."""
        prev_mid = (prev_range[0] + prev_range[1]) / 2
        new_mid = (new_range[0] + new_range[1]) / 2
        if prev_mid == 0:
            return "narrowed"
        delta_pct = ((new_mid - prev_mid) / abs(prev_mid)) * 100
        if delta_pct > _GUIDANCE_MOVE_THRESHOLD_PCT:
            return "raised"
        if delta_pct < -_GUIDANCE_MOVE_THRESHOLD_PCT:
            return "lowered"
        return "narrowed"

    @staticmethod
    def _change_pct(prev: float, new: float) -> float:
        if prev == 0:
            return 100.0 if new > 0 else -100.0
        return ((new - prev) / abs(prev)) * 100

    @staticmethod
    def _fmt_range(r: Optional[tuple]) -> str:
        if r is None:
            return "—"
        lo, hi = r
        if lo == hi:
            return f"{lo:,.0f}"
        return f"{lo:,.0f}–{hi:,.0f}"

    @staticmethod
    def _text_ref(kind: str, text: str) -> str:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
        return f"{kind}:{digest}"

    @staticmethod
    def _consensus_strength(d: Any) -> str:
        """Extract a consensus-strength label from a disagreement payload."""
        if isinstance(d, dict):
            return str(d.get("consensus_strength") or "unknown")
        return "unknown"

    @staticmethod
    def _conflict_count(d: Any) -> int:
        """Count conflict points in a disagreement payload."""
        if isinstance(d, dict):
            cps = d.get("conflict_points")
            if isinstance(cps, list):
                return len(cps)
        if isinstance(d, list):
            return len(d)
        return 0
