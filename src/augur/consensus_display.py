# -*- coding: utf-8 -*-
"""augur.consensus_display - show a withheld consensus as withheld, not 5.0.

When too few personas apply to a fund, ``ConsensusEngine`` returns a
neutral result with ``score=5.0`` and ``metadata["consensus_withheld"]``.
The 5.0 is a placeholder, not a reading. Every surface that prints or
stores a consensus goes through these helpers so the placeholder never
shows up as a HOLD 5.0/10.

The helpers key off the withheld flag only, never off the asset type: a
fund can get a real consensus once enough personas apply to it.

They accept an ``AgentResponse``-like object or a dict in any of the
shapes already in use: ``to_dict()`` output (flag under ``metadata``), API
payloads with a top-level ``consensus_withheld``, and workflow / committee
payloads with ``withheld``.
"""

import math
from typing import Any, Dict, List, Optional, Tuple

from augur.etf import FUND_ASSET_TYPES

WITHHELD_SIGNAL = "WITHHELD (fund)"
WITHHELD_NO_DATA_SIGNAL = "WITHHELD (no data)"
WITHHELD_NO_PERSONAS_SIGNAL = "WITHHELD (no personas)"
WITHHELD_NO_USABLE_WEIGHT_SIGNAL = "WITHHELD (no usable weight)"
WITHHELD_SCORE = "--"

#: Stable machine-readable codes for *why* a consensus was withheld
#: (``metadata["withheld_code"]``; ``withheld_reason`` is localized text).
WITHHELD_CODE_FUND = "fund_too_few_applicable"
WITHHELD_CODE_NO_DATA = "no_data"
#: v14.5.2: no persona took part (unknown ids in ``enabled_personas``, or an
#: empty selection), so there is nothing to aggregate.
WITHHELD_CODE_NO_PERSONAS = "no_personas"
#: v15: personas ran but no reading carries weight (all ERROR / non-finite,
#: or every weight is 0, e.g. all coverage 0), so there is nothing to average.
WITHHELD_CODE_NO_USABLE_WEIGHT = "no_usable_weight"
#: Withheld codes that mean "no verdict at all" (as opposed to a fund the
#: rules do not apply to): no score, no position, no persona list.
NO_VERDICT_CODES = (WITHHELD_CODE_NO_DATA, WITHHELD_CODE_NO_PERSONAS,
                    WITHHELD_CODE_NO_USABLE_WEIGHT)

_WITHHELD_SIGNALS = {
    WITHHELD_CODE_FUND: WITHHELD_SIGNAL,
    WITHHELD_CODE_NO_DATA: WITHHELD_NO_DATA_SIGNAL,
    WITHHELD_CODE_NO_PERSONAS: WITHHELD_NO_PERSONAS_SIGNAL,
    WITHHELD_CODE_NO_USABLE_WEIGHT: WITHHELD_NO_USABLE_WEIGHT_SIGNAL,
}
#: Position text for a withheld consensus, by code (finding: the no-data
#: branch used to print "n/a (fund)" for equities).
_WITHHELD_POSITION = {
    WITHHELD_CODE_FUND: "n/a (fund)",
    WITHHELD_CODE_NO_DATA: "n/a (no data)",
    WITHHELD_CODE_NO_PERSONAS: "n/a (no personas)",
    WITHHELD_CODE_NO_USABLE_WEIGHT: "n/a (no usable weight)",
}

#: ``data_source`` tags the fetch layer puts on a context it could not fill:
#: "none" = every provider failed, "error" = the ticker was rejected.
NO_DATA_SOURCES = ("none", "error")
#: ``data_source`` values that mean the user supplied the numbers.
_MANUAL_SOURCES = ("", "manual")


def context_has_no_data(context: Any) -> bool:
    """True when the fetch layer tagged ``context`` as carrying no market data.

    Keys off the explicit tag only: a context built from manual metrics (or
    in a test) has no ``data_source`` and is analysed as given, zeros or not.
    """
    return getattr(context, "data_source", None) in NO_DATA_SOURCES



def _field_defaults() -> Dict[str, Any]:
    """``{name: default}`` for the numeric ``MarketContext`` fields."""
    global _NUMERIC_DEFAULTS
    if _NUMERIC_DEFAULTS is None:
        import dataclasses

        from augur.personas.base import MarketContext

        out: Dict[str, Any] = {}
        for f in dataclasses.fields(MarketContext):
            if f.default is dataclasses.MISSING:
                continue
            ann = str(f.type)
            if any(k in ann for k in ("float", "int")) or isinstance(f.default, (int, float)):
                if not isinstance(f.default, bool):
                    out[f.name] = f.default
        _NUMERIC_DEFAULTS = out
    return _NUMERIC_DEFAULTS


_NUMERIC_DEFAULTS: Optional[Dict[str, Any]] = None


def context_is_blank(context: Any) -> bool:
    """True for an *untagged* context that carries no metric at all.

    v14.5.2 rule: a context with no ``data_source`` tag (or ``"manual"``) is
    blank when every numeric ``MarketContext`` field is zero, ``None`` or
    its dataclass default (``rsi=50``, ``beta_1y=1.0`` ...).
    A fund profile (``etf`` dict) with a non-zero number counts as data;
    text fields (ticker, sector, industry, lang, asset_type) do not.
    One real number (a price, a PE, an RSI of 61) makes it a manual context
    that is analysed as given. ``None`` (no context passed) is not blank:
    there is nothing to judge.
    """
    if context is None:
        return False
    source = getattr(context, "data_source", None)
    if source not in (None,) + _MANUAL_SOURCES:
        return False  # tagged: the fetch-layer rules decide
    for name, default in _field_defaults().items():
        value = getattr(context, name, default)
        if value is None or isinstance(value, bool):
            continue
        try:
            v = float(value)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(v):
            continue  # NaN / inf is missing, not data (v15.0.1)
        if v != 0 and v != default:
            return False
    etf = getattr(context, "etf", None)
    if isinstance(etf, dict) and any(
            _num(v) not in (None, 0.0) and math.isfinite(_num(v)) for v in etf.values()):
        return False  # a fund profile (expense ratio, AUM ...) is data
    return True


def canonical_ticker(ticker: Any) -> str:
    """Yahoo-canonical form of ``ticker`` (``600519`` -> ``600519.SS``,
    ``00700.HK`` -> ``0700.HK``); never raises. An empty or malformed value
    comes back stripped and upper-cased."""
    raw = str(ticker or "").strip().upper()
    if not raw:
        return ""
    try:
        from augur.data import _normalize_ticker
        return _normalize_ticker(raw)
    except Exception:
        return raw


#: Shown instead of a placeholder for a field the data source did not report.
MISSING_TEXT = "n/a"


def field_missing(ctx: Any, name: str) -> bool:
    """True when ``ctx.field_availability`` marks ``name`` as missing (v15).

    Keys off the explicit flag only: hand-built contexts (no availability
    map) and genuine zeros are rendered as numbers, as before.
    """
    avail = getattr(ctx, "field_availability", None)
    return isinstance(avail, dict) and avail.get(name) == "missing"


def field_value(ctx: Any, name: str) -> Any:
    """``ctx.<name>`` for a JSON payload, ``None`` when the data source did
    not report it (v15: an ETF's P/E is not 0, a bank's gross margin is not
    0%). Hand-built contexts (no availability map) keep their numbers."""
    if field_missing(ctx, name):
        return None
    return getattr(ctx, name, None)


def fmt_field(ctx: Any, name: str, spec: str = "{:.2f}", value: Any = None) -> str:
    """``spec`` applied to the field (or ``value``), or ``n/a`` when missing."""
    if field_missing(ctx, name):
        return MISSING_TEXT
    return spec.format(getattr(ctx, name, 0) if value is None else value)


def no_data_context(ticker: str, error: str) -> Any:
    """Empty ``MarketContext`` tagged like a failed fetch (``data_source="none"``),
    for callers whose fetch raised: the engine then withholds instead of
    scoring all-zero metrics."""
    from augur.personas.base import MarketContext

    ctx = MarketContext(ticker=str(ticker or "").upper())
    ctx.data_source = "none"
    ctx.data_error = error
    return ctx

#: Fields a fetched context needs at least one of to be worth analysing:
#: fundamentals, size, or price-history technicals.
_ANALYSIS_FIELDS = ("pe", "pb", "ps", "roe", "gross_margins", "operating_margins",
                    "revenue_growth", "earnings_growth", "market_cap", "fcf",
                    "sma20", "sma50")


def context_is_price_only(context: Any) -> bool:
    """True for a *fetched* context that holds a quote but nothing to analyse.

    The stooq fallback (used when yfinance is down) returns price, volume and
    day change only; every fundamental and technical field stays at its
    default, so 18 personas would be scoring zeros. Manual / untagged
    contexts and funds are never price-only.
    """
    source = getattr(context, "data_source", None)
    if source is None or source in _MANUAL_SOURCES or source in NO_DATA_SOURCES:
        return False
    if str(getattr(context, "asset_type", "") or "").lower() in FUND_ASSET_TYPES:
        # Funds have no company fundamentals by design; the fund guard makes
        # personas abstain when the technicals are missing.
        return False
    for name in _ANALYSIS_FIELDS:
        try:
            if float(getattr(context, name, 0) or 0) != 0:
                return False
        except (TypeError, ValueError):
            return False
    return True


def context_lacks_analysis_data(context: Any) -> bool:
    """No consensus (and no persona scores) should be given: the fetch layer
    found nothing, only a bare price quote, or the context is blank
    (untagged, every number at its default). See docs/NO_DATA.md."""
    return (context_has_no_data(context) or context_is_price_only(context)
            or context_is_blank(context))


def consensus_withheld(consensus: Any) -> bool:
    """True when the engine withheld this consensus."""
    if consensus is None:
        return False
    if isinstance(consensus, dict):
        if consensus.get("consensus_withheld") or consensus.get("withheld") is True:
            return True
        meta = consensus.get("metadata")
    else:
        meta = getattr(consensus, "metadata", None)
    return bool(isinstance(meta, dict) and meta.get("consensus_withheld"))


LEGACY_WITHHELD_REASON = (
    "inferred: saved before v14.1 without the withheld flag "
    "(neutral 5.0 at 0% confidence is the withheld placeholder)"
)


def _num(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def infer_legacy_withheld(result: Any) -> bool:
    """Read-time inference for history records saved before v14.1.

    v14.0 withheld a fund consensus as neutral / 5.0 / confidence 0.0 and the
    compact history writers (cron, watchlist, committee) kept only signal,
    score and confidence, so the flag was lost. That exact triple is what
    ``ConsensusEngine._withheld`` returns; a real consensus never has zero
    confidence (no results -> score 0; diversity floor 0.2). A real fund
    consensus can be neutral 5.0, but not at 0% confidence.

    Counter-evidence keeps the record a reading: an explicit ``asset_type``
    of ``equity``, or saved persona opinions with at least
    ``MIN_APPLICABLE_FOR_CONSENSUS`` non-abstaining personas.

    ``result`` is the stored ``result`` payload (with a ``consensus`` dict).
    Records that already carry the flag are left to ``consensus_withheld``.
    """
    if not isinstance(result, dict):
        return False
    consensus = result.get("consensus")
    if not isinstance(consensus, dict) or consensus_withheld(consensus):
        return False
    if str(consensus.get("signal") or "").lower() != "neutral":
        return False
    if _num(consensus.get("score")) != 5.0 or _num(consensus.get("confidence")) != 0.0:
        return False
    meta = consensus.get("metadata") if isinstance(consensus.get("metadata"), dict) else {}
    asset_type = str(result.get("asset_type") or meta.get("asset_type") or "").lower()
    if asset_type == "equity":
        return False
    opinions = result.get("opinions")
    if isinstance(opinions, list) and opinions and all(
            isinstance(o, dict) and "not_applicable" in o for o in opinions):
        from augur.etf import MIN_APPLICABLE_FOR_CONSENSUS
        applicable = sum(1 for o in opinions if not o.get("not_applicable"))
        return applicable < MIN_APPLICABLE_FOR_CONSENSUS
    return True


def withheld_reason(consensus: Any) -> str:
    """The engine's explanation, or '' when not withheld / not recorded."""
    if not consensus_withheld(consensus):
        return ""
    if isinstance(consensus, dict):
        meta = consensus.get("metadata") if isinstance(consensus.get("metadata"), dict) else {}
        return str(consensus.get("withheld_reason") or meta.get("withheld_reason") or "")
    meta = getattr(consensus, "metadata", None) or {}
    return str(meta.get("withheld_reason") or "")


def withheld_code(consensus: Any) -> str:
    """Why the consensus was withheld: ``"no_data"``, ``"fund_too_few_applicable"``,
    or '' when not withheld. Records saved before v14.5 carry no code; every
    withheld consensus before then was a fund one."""
    if not consensus_withheld(consensus):
        return ""
    if isinstance(consensus, dict):
        meta = consensus.get("metadata") if isinstance(consensus.get("metadata"), dict) else {}
        code = consensus.get("withheld_code") or meta.get("withheld_code")
    else:
        code = (getattr(consensus, "metadata", None) or {}).get("withheld_code")
    return str(code or WITHHELD_CODE_FUND)


def _field(consensus: Any, name: str, default: Any = None) -> Any:
    if isinstance(consensus, dict):
        return consensus.get(name, default)
    return getattr(consensus, name, default)


def _signal_value(consensus: Any) -> str:
    sig = _field(consensus, "signal", "")
    return str(getattr(sig, "value", sig) or "")


def _non_company_kind(consensus: Any) -> str:
    """``"index"`` / ``"crypto"`` / ``"fund"`` for a fund-path consensus, from
    the engine's ``fund_basis.asset_class`` (the class it decided), else its
    ``asset_type`` (v15.0.1: an index is not called a fund)."""
    if isinstance(consensus, dict):
        meta = consensus.get("metadata") if isinstance(consensus.get("metadata"), dict) else {}
        asset = consensus.get("asset_type") or meta.get("asset_type")
    else:
        meta = getattr(consensus, "metadata", None) or {}
        asset = meta.get("asset_type")
    basis = meta.get("fund_basis") if isinstance(meta.get("fund_basis"), dict) else {}
    asset = str(basis.get("asset_class") or asset or "").lower()
    return asset if asset in ("index", "crypto") else "fund"


def display_signal(consensus: Any, labels: Optional[Dict[str, str]] = None) -> str:
    """Signal text: ``WITHHELD (fund)`` / ``WITHHELD (index)`` /
    ``WITHHELD (no data)`` when withheld, else the (labelled) signal."""
    if consensus_withheld(consensus):
        code = withheld_code(consensus)
        if code == WITHHELD_CODE_FUND:
            return f"WITHHELD ({_non_company_kind(consensus)})"
        return _WITHHELD_SIGNALS.get(code, WITHHELD_SIGNAL)
    value = _signal_value(consensus)
    if labels:
        return labels.get(value, value)
    return value.upper()


def withheld_position_text(consensus: Any) -> str:
    """Position text for a withheld consensus (``n/a (no data)`` ...), ''
    when it was not withheld."""
    if not consensus_withheld(consensus):
        return ""
    code = withheld_code(consensus)
    if code == WITHHELD_CODE_FUND:
        return f"n/a ({_non_company_kind(consensus)})"
    return _WITHHELD_POSITION.get(code, _WITHHELD_POSITION[WITHHELD_CODE_FUND])


#: Deprecated alias (v15): the size was never Kelly. Removed in v16.
withheld_kelly_text = withheld_position_text


def _score_agrees(value: float, signal: str) -> bool:
    from augur.personas.base import BEARISH_THRESHOLD, BULLISH_THRESHOLD
    if signal == "bullish":
        return value >= BULLISH_THRESHOLD
    if signal == "bearish":
        return value <= BEARISH_THRESHOLD
    if signal == "neutral":
        return BEARISH_THRESHOLD < value < BULLISH_THRESHOLD
    return True


def round_score(value: Any, digits: int = 1) -> float:
    """Round a score half-up on its shortest decimal form (v15.0.1); see
    ``augur.rounding``. 2.25 -> 2.3 and 0.15 -> 0.2, like the dashboard's
    ``augurFixed``. Non-finite values are returned unchanged."""
    from augur.rounding import round_half_up
    return round_half_up(value, digits)


def score_fixed(value: Any, digits: int = 1) -> str:
    """``value`` as text with ``digits`` decimals, rounded by ``round_score``."""
    return f"{round_score(value, digits):.{digits}f}"


def shown_score(score: Any, signal: Any = None, digits: int = 1) -> Tuple[float, int]:
    """``(value, decimals)`` to show for a consensus score so the shown
    number agrees with the signal (v15).

    6.9909 is NEUTRAL (bullish needs >= 7.0) but ``{:.1f}`` printed it as
    "7.0". The score is rounded to ``digits``; when that lands on the other
    side of a threshold, more decimals are used (6.99), and as a last resort
    the value is truncated toward its own side. ``signal`` defaults to the
    one the score implies.
    """
    import math

    from augur.personas.base import signal_from_score

    s = float(score)
    if not math.isfinite(s):
        return s, digits
    sig = signal.value if hasattr(signal, "value") else signal
    sig = str(sig or signal_from_score(round(s, 6)).value).lower()
    if not _score_agrees(round(s, 6), sig):
        # Not a rounding artifact (e.g. a risk veto changed the signal):
        # extra decimals would not help, show the plain rounding.
        return round_score(s, digits), digits
    for d in range(digits, digits + 4):
        value = round_score(s, d)
        if _score_agrees(value, sig):
            return value, d
    d = digits + 3
    q = 10 ** d
    value = math.floor(s * q) / q if value >= 5.0 else math.ceil(s * q) / q
    return value, d


def score_text(score: Any, signal: Any = None, digits: int = 1) -> str:
    """``shown_score`` as text (``"6.99"``, ``"7.2"``)."""
    value, decimals = shown_score(score, signal, digits)
    return f"{value:.{decimals}f}"


def display_score(consensus: Any, fmt: str = "{}/10") -> str:
    """Score text: ``--`` when withheld, else the score (in agreement with
    the signal, see ``shown_score``) placed in ``fmt``."""
    if consensus_withheld(consensus):
        return WITHHELD_SCORE
    score = _field(consensus, "score", 0.0)
    try:
        text = score_text(float(score or 0.0), _signal_value(consensus) or None)
    except (TypeError, ValueError):
        return WITHHELD_SCORE
    return fmt.format(text)


def display_confidence(consensus: Any, fmt: str = "{:.0%}") -> str:
    """Confidence text: ``--`` when withheld."""
    if consensus_withheld(consensus):
        return WITHHELD_SCORE
    try:
        return fmt.format(float(_field(consensus, "confidence", 0.0) or 0.0))
    except (TypeError, ValueError):
        return WITHHELD_SCORE


def consensus_record(consensus: Any, score_digits: int = 1,
                     confidence_digits: int = 2) -> Dict[str, Any]:
    """Compact dict for history / API payloads that keeps the withheld flag.

    The numeric ``score`` stays (old readers expect a number); readers must
    check ``consensus_withheld`` before plotting or comparing it.
    """
    record: Dict[str, Any] = {
        "signal": _signal_value(consensus),
        # v15: rounded so the number agrees with the signal (6.9909 neutral
        # is stored as 6.99, not 7.0).
        "score": shown_score(float(_field(consensus, "score", 0.0) or 0.0),
                             _signal_value(consensus) or None, score_digits)[0],
        "confidence": round(float(_field(consensus, "confidence", 0.0) or 0.0), confidence_digits),
    }
    if consensus_withheld(consensus):
        record["consensus_withheld"] = True
        record["withheld_reason"] = withheld_reason(consensus)
        record["withheld_code"] = withheld_code(consensus)
    return record


def persona_abstained(result: Any) -> bool:
    """True when a persona abstained (its rules do not apply to a fund)."""
    if isinstance(result, dict):
        meta = result.get("metadata")
        if result.get("not_applicable"):
            return True
    else:
        meta = getattr(result, "metadata", None)
    return bool(isinstance(meta, dict) and meta.get("not_applicable"))


def display_persona_score(result: Any, fmt: str = "{:.1f}/10") -> str:
    """A persona's score text: ``N/A`` when it abstained. The score is
    rounded half-up first (``round_score``) so it matches the dashboard."""
    if persona_abstained(result):
        return "N/A"
    try:
        return fmt.format(round_score(float(_field(result, "score", 0.0) or 0.0), 1))
    except (TypeError, ValueError):
        return "N/A"


FUND_DATA_MISSING = "fund_data_missing"


def _abstain_reason(result: Any) -> str:
    if isinstance(result, dict):
        meta = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
        return str(result.get("abstain_reason") or meta.get("reason") or "")
    return str((getattr(result, "metadata", None) or {}).get("reason") or "")


def split_abstained(results: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """(rules not applicable, fund data missing) persona ids among abstainers.

    Accepts ``AgentResponse`` objects (reason in ``metadata["reason"]``) or
    persisted persona dicts (``abstain_reason``). A missing reason counts as
    "rules not applicable", which is what every pre-14.1 abstention meant.
    """
    no_rules: List[str] = []
    no_data: List[str] = []
    for aid in sorted(results):
        r = results[aid]
        if not (persona_abstained(r) or (isinstance(r, dict) and r.get("abstained"))):
            continue
        (no_data if _abstain_reason(r) == FUND_DATA_MISSING else no_rules).append(aid)
    return no_rules, no_data


def not_applicable_text(result: Any) -> str:
    """``"not applicable to funds"`` / ``"... to indices"`` / ``"... to
    crypto"`` for an abstention, from the abstention's own metadata (v15:
    the fund path also covers indices and crypto)."""
    meta = (result.get("metadata") if isinstance(result, dict) else getattr(result, "metadata", None)) or {}
    asset = str(meta.get("asset_type") or "").lower()
    if meta.get("reason") == "crypto" or asset == "crypto":
        return "not applicable to crypto"
    if asset == "index":
        return "not applicable to indices"
    return "not applicable to funds"


def abstained_label(no_rules: List[str], no_data: List[str]) -> str:
    """Abstainers named by reason; counts per reason only when both occur.

    ``"rules not applicable to funds: a, b"`` or
    ``"14 rules not applicable to funds: ...; 3 fund technicals missing: ..."``.
    """
    both = bool(no_rules and no_data)
    parts = []
    for ids, why in ((no_rules, "rules not applicable to funds"),
                     (no_data, "fund technicals missing")):
        if ids:
            parts.append(f"{f'{len(ids)} ' if both else ''}{why}: {', '.join(ids)}")
    return "; ".join(parts)


def count_votes(results: Dict[str, Any]) -> Dict[str, int]:
    """Bullish / neutral / bearish votes of the personas that gave a reading.

    Abstentions (not applicable to a fund) and errors are counted apart and
    never as a neutral vote. Accepts ``AgentResponse`` objects or dicts.
    """
    out = {"bullish": 0, "neutral": 0, "bearish": 0, "abstain": 0, "error": 0}
    for r in (results or {}).values():
        if persona_abstained(r) or (isinstance(r, dict) and r.get("abstained")):
            out["abstain"] += 1
            continue
        sig = _signal_value(r).lower()
        out[sig if sig in ("bullish", "neutral", "bearish") else "error"] += 1
    return out


def persona_row(result: Any) -> Dict[str, Any]:
    """One persona for a listing: an abstainer has ``signal="abstain"``,
    ``score=None`` and ``not_applicable=True`` (never a neutral 5.0)."""
    if isinstance(result, dict):
        aid = result.get("agent_id", "")
        name = result.get("agent_name", aid)
        conf = result.get("confidence", 0.0)
    else:
        aid = getattr(result, "agent_id", "")
        name = getattr(result, "agent_name", aid)
        conf = getattr(result, "confidence", 0.0)
    if persona_abstained(result) or (isinstance(result, dict) and result.get("abstained")):
        return {"agent_id": aid, "agent_name": name, "signal": "abstain", "score": None,
                "confidence": None, "not_applicable": True,
                "abstain_reason": _abstain_reason(result) or "fund"}
    return {"agent_id": aid, "agent_name": name, "signal": _signal_value(result),
            "score": _num(_field(result, "score", 0.0)), "confidence": _num(conf),
            "not_applicable": False}


def withheld_fields(consensus: Any, context: Any = None) -> Dict[str, Any]:
    """Top-level API flags: ``consensus_withheld`` always; ``withheld_code``
    / ``withheld_reason`` when withheld; ``data_source`` / ``data_error``
    for a no-data withhold. Same keys on every REST / dashboard surface."""
    out: Dict[str, Any] = {"consensus_withheld": consensus_withheld(consensus)}
    if out["consensus_withheld"]:
        out["withheld_code"] = withheld_code(consensus)
        out["withheld_reason"] = withheld_reason(consensus)
        if out["withheld_code"] == WITHHELD_CODE_NO_DATA:
            out["data_source"] = str(getattr(context, "data_source", "") or "none")
    error = getattr(context, "data_error", None)
    if error:
        out["data_error"] = error
    return out


def persona_dict(result: Any) -> Dict[str, Any]:
    """``result.to_dict()`` for API listings. An abstainer gets
    ``signal="abstain"``, ``score``/``confidence`` ``None`` and a top-level
    ``not_applicable: True`` (the flag used to sit only in ``metadata``, so a
    client reading ``signal``/``score`` saw a neutral 5.0)."""
    out = result.to_dict() if hasattr(result, "to_dict") else dict(result)
    if persona_abstained(result):
        # Same shape as persona_row: no reading, not a neutral 5.0.
        out.update(signal="abstain", score=None, confidence=None, not_applicable=True,
                   abstain_reason=_abstain_reason(result) or "fund")
    return out
