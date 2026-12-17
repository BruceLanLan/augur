# -*- coding: utf-8 -*-
"""augur.backtest_pnl - P&L simulation for replayed backtest signals.

The IC backtester (augur.backtest) only measures whether signals ranked
forward returns well. This module turns the same replayed signals into an
equity curve and money metrics, with no invented numbers:

* Signals come from the replay records (one per agent per day); returns come
  from the daily price bars. The overlapping 5d/20d/60d forward returns on the
  records are never compounded.
* A signal computed on the close of bar t is executed on bar t+1: at the open
  when every bar in the window has a usable open (``fill="next_open"``),
  otherwise at the t+1 close (``fill="next_close"``). On a next-open fill day
  the old position earns close(t) -> open(t+1) and the new position earns
  open(t+1) -> close(t+1).
* Positions: bullish -> long (+1); neutral -> flat (0); bearish -> flat by
  default or short (-1) with ``bearish="short"``. Daily rebalanced, no
  leverage, no slippage model beyond ``cost_bps`` per unit of turnover (a
  long -> short flip is turnover 2).
* A bar without a signal of its own (the replay dropped that day) keeps the
  previous position; those days are counted as ``carried_days``.
* Benchmark: buy-and-hold over exactly the strategy's window, entered at the
  same fill point as the strategy's first possible trade, no cost.

All returns and drawdowns are fractions (0.05 == 5%); see
docs/BACKTEST_METRICS.md for the method and its limits.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from statistics import mean, stdev
from typing import Any, Dict, Iterable, List, Mapping, Optional

#: The position rule applied to every surface (stated in the payload so a UI
#: option such as "Kelly sizing" can never look like it was honoured).
POSITION_RULE = ("long 100% when bullish, flat when neutral, "
                 "flat or short 100% when bearish (config), daily")

#: v14.4 rules that turn the day's persona readings into a position
#: (pre-registered in docs/research/SIGNAL_STUDY_2026-12.md). ``majority``
#: is the default and reproduces v14.3 exactly.
RULES = ("majority", "mean_score", "net_vote", "agreement")
DEFAULT_RULE = "majority"
#: Score -> exposure scale: mean 5 is flat, mean 7.5 is fully long (2.5 is
#: also the dispersion at which ``agreement`` goes to zero). Fixed before any
#: evaluation; not tuned.
SCORE_MID = 5.0
SCORE_SCALE = 2.5
RULE_DESCRIPTIONS = {
    "majority": POSITION_RULE,
    "mean_score": ("exposure = clip((mean score - 5) / 2.5, 0, 1) "
                   "(to -1 when bearish=short), daily"),
    "net_vote": ("exposure = (bullish - bearish votes) / votes, floored at 0 "
                 "(not floored when bearish=short), daily"),
    "agreement": ("exposure = clip((mean score - 5) / 2.5, 0, 1) x "
                  "clip(1 - score stdev / 2.5, 0, 1) (signed when bearish=short), daily"),
}
CONSENSUS_METHOD = ("equal-weight majority vote of the per-agent replay "
                    "signals; ties -> neutral (error signals excluded); "
                    "not the live consensus score")
FUND_CONSENSUS_METHOD = ("fund rule: fund-applicable personas only, weighted by "
                         "coverage_confidence; ties -> neutral; fewer than 3 "
                         "readings -> withheld (flat); technical inputs only; "
                         "not the live consensus score")
#: v15: what each rule trades, in one line (payload ``rule_label``). Since v15
#: the live consensus signal is read off the weighted consensus score
#: (>= 7.0 bullish, <= 4.0 bearish); none of these pre-registered rules
#: replays that signal, and ``majority`` is a vote over the masters' own
#: signals, which can disagree with it (docs/BACKTEST_METRICS.md,
#: "majority vs the live consensus").
RULE_LABELS = {
    "majority": "majority vote of the masters' signals (not the live consensus score)",
    "mean_score": "mean master score -> exposure (not the live consensus score)",
    "net_vote": "net vote of the masters' signals -> exposure (not the live consensus score)",
    "agreement": "mean master score x agreement -> exposure (not the live consensus score)",
}

_DIRECTIONS = ("bullish", "neutral", "bearish")

#: Annualisation constants: scheduled exchange trading days per year by
#: listing market (docs/BACKTEST_METRICS.md cites the basis). Fixed constants,
#: not observed bar counts, so a window with a typhoon closure or a missing
#: vendor bar does not move the annualisation.
MARKET_PERIODS_PER_YEAR = {"us": 252, "cn": 242, "hk": 247}
_CN_SUFFIXES = (".SS", ".SZ", ".BJ")


def market_for(ticker: str) -> str:
    """``"cn"`` (Shanghai/Shenzhen/Beijing suffix), ``"hk"`` (``.HK``) or
    ``"us"`` for everything else (bare US tickers and any other suffix)."""
    t = str(ticker or "").strip().upper()
    if t.endswith(_CN_SUFFIXES):
        return "cn"
    if t.endswith(".HK"):
        return "hk"
    return "us"


def periods_per_year_for(ticker: str) -> int:
    """Trading days per year used to annualise ``ticker``'s P&L metrics."""
    return MARKET_PERIODS_PER_YEAR[market_for(ticker)]


@dataclass
class PnLConfig:
    """Simulation settings. ``risk_free`` is an annual rate (fraction).

    ``periods_per_year`` defaults to the US 252; callers that know the ticker
    pass ``periods_per_year_for(ticker)`` (A-share 242, Hong Kong 247)."""
    cost_bps: float = 5.0
    bearish: str = "flat"          # "flat" or "short"
    risk_free: float = 0.0
    periods_per_year: int = 252
    min_bars: int = 60
    rule: str = DEFAULT_RULE       # one of RULES

    def __post_init__(self) -> None:
        if self.bearish not in ("flat", "short"):
            raise ValueError("bearish must be 'flat' or 'short'")
        if self.rule not in RULES:
            raise ValueError("rule must be one of " + ", ".join(RULES))
        if not math.isfinite(self.cost_bps) or self.cost_bps < 0:
            raise ValueError("cost_bps must be a finite number >= 0")
        if not math.isfinite(self.risk_free) or self.risk_free <= -1:
            raise ValueError("risk_free must be a finite annual rate > -1")
        if self.periods_per_year <= 0:
            raise ValueError("periods_per_year must be > 0")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ============ Signals ============

def consensus_signals(records: Iterable[Any], fund: bool = False,
                      stats: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """``{date: signal}`` by majority vote of the agent records.

    Equities: equal weight per persona. Same tie rule as the production
    consensus vote (ConsensusEngine): any tie for the top weight goes neutral.
    Production weights (industry, regime, learned) are not reproduced: they
    depend on state that did not exist on the replayed dates.

    Funds (``fund=True``): production's fund voters -- only the applicable
    personas vote (abstentions never become records), each signal weighted by
    its coverage_confidence (the live fund consensus reads its signal off the
    coverage-weighted mean score since v15; this pre-registered vote is unchanged), and a day with fewer than
    ``MIN_APPLICABLE_FOR_CONSENSUS`` readings gets no consensus (withheld,
    traded as flat; counted in ``stats["withheld_days"]``).
    """
    from augur.etf import MIN_APPLICABLE_FOR_CONSENSUS

    weights: Dict[str, Dict[str, float]] = {}
    voters: Dict[str, int] = {}
    for r in records:
        sig = _get(r, "signal")
        if sig not in _DIRECTIONS:
            continue
        date = _get(r, "date")
        w = 1.0
        if fund:
            cov = _num(_get(r, "coverage_confidence"))
            w = 1.0 if cov is None else max(0.0, min(1.0, cov))
        day = weights.setdefault(date, {s: 0.0 for s in _DIRECTIONS})
        day[sig] += w
        voters[date] = voters.get(date, 0) + 1
    out: Dict[str, str] = {}
    withheld = 0
    for date, c in weights.items():
        if fund and voters[date] < MIN_APPLICABLE_FOR_CONSENSUS:
            out[date] = "neutral"
            withheld += 1
            continue
        top = max(c.values())
        tied = [s for s in _DIRECTIONS if c[s] == top]
        out[date] = tied[0] if len(tied) == 1 and top > 0 else "neutral"
    if stats is not None:
        stats["withheld_days"] = withheld
    return out


def agent_signals(records: Iterable[Any]) -> Dict[str, Dict[str, str]]:
    """``{agent_id: {date: signal}}`` from the replay records."""
    out: Dict[str, Dict[str, str]] = {}
    for r in records:
        sig = _get(r, "signal")
        if sig in _DIRECTIONS:
            out.setdefault(_get(r, "agent_id"), {})[_get(r, "date")] = sig
    return out


def _clip(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def consensus_targets(records: Iterable[Any], rule: str = DEFAULT_RULE,
                      fund: bool = False, bearish: str = "flat",
                      stats: Optional[Dict[str, Any]] = None) -> Dict[str, float]:
    """``{date: target position}`` for ``rule`` (see ``RULES``).

    Uses only the records dated ``date`` (no other day), so a target never
    depends on a later reading. ``majority`` gives the integer targets of
    ``consensus_signals`` (+1 / 0 / -1 with ``bearish="short"``). The score
    rules give fractional exposure in [0, 1] (in [-1, 1] with
    ``bearish="short"``); see ``RULE_DESCRIPTIONS``:

    * ``mean_score``: clip((mean - 5) / 2.5)
    * ``net_vote``: (n_bullish - n_bearish) / n
    * ``agreement``: mean_score's exposure x clip(1 - sd / 2.5, 0, 1),
      sd = population stdev of the scores

    Equities weight each persona equally; funds weight each reading by its
    coverage_confidence (clipped to [0, 1]) and a day with fewer than
    ``MIN_APPLICABLE_FOR_CONSENSUS`` readings is withheld (target 0, counted
    in ``stats["withheld_days"]``), as in ``consensus_signals``.
    """
    if rule not in RULES:
        raise ValueError("rule must be one of " + ", ".join(RULES))
    short = bearish == "short"
    if rule == "majority":
        sigs = consensus_signals(records, fund=fund, stats=stats)
        return {d: (1 if s == "bullish" else -1 if (s == "bearish" and short) else 0)
                for d, s in sigs.items()}

    from augur.etf import MIN_APPLICABLE_FOR_CONSENSUS

    lo = -1.0 if short else 0.0
    days: Dict[str, List[tuple]] = {}
    for r in records:
        sig = _get(r, "signal")
        if sig not in _DIRECTIONS:
            continue
        w = 1.0
        if fund:
            cov = _num(_get(r, "coverage_confidence"))
            w = 1.0 if cov is None else max(0.0, min(1.0, cov))
        score = _num(_get(r, "score"))
        days.setdefault(_get(r, "date"), []).append((sig, score, w))
    out: Dict[str, float] = {}
    withheld = 0
    for date, rows in days.items():
        if fund and len(rows) < MIN_APPLICABLE_FOR_CONSENSUS:
            out[date] = 0.0
            withheld += 1
            continue
        wsum = sum(w for _, _, w in rows)
        if wsum <= 0:
            out[date] = 0.0
            continue
        if rule == "net_vote":
            net = sum(w * (1 if s == "bullish" else -1 if s == "bearish" else 0)
                      for s, _, w in rows) / wsum
            out[date] = _clip(net, lo, 1.0)
            continue
        scored = [(sc, w) for _, sc, w in rows if sc is not None]
        ws = sum(w for _, w in scored)
        if ws <= 0:
            out[date] = 0.0
            continue
        m = sum(sc * w for sc, w in scored) / ws
        e = _clip((m - SCORE_MID) / SCORE_SCALE, lo, 1.0)
        if rule == "agreement":
            var = sum(w * (sc - m) ** 2 for sc, w in scored) / ws
            e *= _clip(1.0 - math.sqrt(var) / SCORE_SCALE, 0.0, 1.0)
        out[date] = e
    if stats is not None:
        stats["withheld_days"] = withheld
    return out


def sma_trend_targets(bars: Iterable[Mapping[str, Any]], window: int = 200,
                      dates: Optional[Iterable[str]] = None) -> Dict[str, int]:
    """Trend control: ``{date: 1 if close > mean of the last ``window`` closes
    (ending that day) else 0}``. Uses bars up to and including the day only;
    days with fewer than ``window`` bars of history get no target. When
    ``dates`` is given only those days are returned."""
    rows = clean_bars(bars)
    want = set(dates) if dates is not None else None
    out: Dict[str, int] = {}
    run = 0.0
    closes = [r["close"] for r in rows]
    for i, r in enumerate(rows):
        run += closes[i]
        if i >= window:
            run -= closes[i - window]
        if i + 1 < window:
            continue
        if want is not None and r["date"] not in want:
            continue
        out[r["date"]] = 1 if closes[i] > run / window else 0
    return out


def _get(obj: Any, name: str) -> Any:
    return obj.get(name) if isinstance(obj, Mapping) else getattr(obj, name, None)


# ============ Simulation ============

def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def clean_bars(bars: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Date-sorted bars with a positive close; ``open`` kept only when > 0
    (fetch_history writes 0 for a missing open)."""
    out: Dict[str, Dict[str, Any]] = {}
    for b in bars or []:
        date = b.get("date")
        close = _num(b.get("close"))
        if not date or close is None or close <= 0:
            continue
        op = _num(b.get("open"))
        out[str(date)] = {"date": str(date), "close": close,
                          "open": op if op is not None and op > 0 else None}
    return [out[d] for d in sorted(out)]


def simulate(
    signals: Mapping[str, str],
    bars: Iterable[Mapping[str, Any]],
    config: Optional[PnLConfig] = None,
) -> Dict[str, Any]:
    """Run the signal position rule over ``bars``.

    bullish -> +1, neutral -> 0, bearish -> 0 (or -1 with
    ``bearish="short"``); see ``simulate_targets`` for the execution and
    the returned dict.
    """
    cfg = config or PnLConfig()
    short = cfg.bearish == "short"
    targets: Dict[str, int] = {}
    for d, sig in signals.items():
        if sig == "bullish":
            targets[d] = 1
        elif sig == "bearish" and short:
            targets[d] = -1
        elif sig in _DIRECTIONS:
            targets[d] = 0
    return simulate_targets(targets, bars, cfg)


def simulate_targets(
    targets: Mapping[str, float],
    bars: Iterable[Mapping[str, Any]],
    config: Optional[PnLConfig] = None,
) -> Dict[str, Any]:
    """Trade ``{date: target position}`` (a fraction of equity, -1..1) over
    ``bars``: the target dated t is executed on bar t+1.

    Returns ``{"status": "ok", "fill", "days": [...], "trades", "turnover",
    "signal_days", "carried_days", "start_date"}`` where each day is
    ``{"date", "position", "ret", "equity"}`` (equity starts at 1.0 on
    ``start_date``, the bar of the first target). ``status`` is
    ``"no_signals"`` or ``"no_trades"`` (nothing executable) otherwise.
    A fractional target is held as a constant fraction of equity each day
    (the drift back to the target costs nothing); only target changes pay
    ``cost_bps`` per unit.
    """
    cfg = config or PnLConfig()
    rows = clean_bars(bars)
    index = {b["date"]: i for i, b in enumerate(rows)}
    targets = {d: v for d, v in targets.items() if d in index and _num(v) is not None}
    sig_idx = sorted(index[d] for d in targets)
    if not sig_idx:
        return {"status": "no_signals"}
    i0 = sig_idx[0]
    last = min(sig_idx[-1] + 1, len(rows) - 1)
    if last <= i0:
        return {"status": "no_trades", "start_date": rows[i0]["date"]}

    use_open = all(rows[k]["open"] is not None for k in range(i0 + 1, last + 1))
    cost = cfg.cost_bps / 10000.0

    pos = 0          # position held coming into the bar
    decision = 0     # latest target
    equity = 1.0
    days: List[Dict[str, Any]] = []
    trades = 0
    turnover = 0.0
    carried = 0
    signal_days = 0
    for k in range(i0 + 1, last + 1):
        prev, bar = rows[k - 1], rows[k]
        if prev["date"] in targets:
            decision = targets[prev["date"]]
            signal_days += 1
        else:
            carried += 1
        start_equity = equity
        change = abs(decision - pos)
        if use_open:
            # Old position over the overnight gap, trade at the open, new
            # position over the session.
            equity *= max(0.0, 1.0 + pos * (bar["open"] / prev["close"] - 1.0))
            equity *= (1.0 - change * cost)
            equity *= max(0.0, 1.0 + decision * (bar["close"] / bar["open"] - 1.0))
            held = decision
        else:
            # Old position for the whole bar, trade at this bar's close.
            equity *= max(0.0, 1.0 + pos * (bar["close"] / prev["close"] - 1.0))
            equity *= (1.0 - change * cost)
            held = pos
        if change:
            trades += 1
            turnover += change
        pos = decision
        ret = equity / start_equity - 1.0 if start_equity > 0 else 0.0
        days.append({"date": bar["date"], "position": held, "ret": ret, "equity": equity})

    return {
        "status": "ok",
        "fill": "next_open" if use_open else "next_close",
        "start_date": rows[i0]["date"],
        "days": days,
        "trades": trades,
        "turnover": turnover,
        "signal_days": signal_days,
        "carried_days": carried,
    }


# ============ Metrics ============

def compute_metrics(
    start_date: str,
    days: List[Mapping[str, Any]],
    config: Optional[PnLConfig] = None,
) -> Dict[str, Any]:
    """Money metrics for a simulated day list (see ``simulate``).

    * ``annualized_return``: geometric, ``(1+total)^(periods_per_year/n) - 1``.
    * ``volatility``: sample stdev (ddof=1) of daily returns x sqrt(ppy).
    * ``sharpe_ratio``: mean(daily - rf_daily) / stdev(daily, ddof=1) x
      sqrt(ppy), rf_daily = (1+rf)^(1/ppy) - 1. ``None`` when the daily
      returns do not vary (e.g. always flat) or there are fewer than 2.
    * ``max_drawdown``: most negative equity / running peak - 1 (<= 0), the
      curve starting at 1.0 on ``start_date``; with peak / trough / recovery
      dates (recovery ``None`` if not regained).
    """
    cfg = config or PnLConfig()
    n = len(days)
    rets = [float(d["ret"]) for d in days]
    final = float(days[-1]["equity"]) if days else 1.0
    total = final - 1.0
    ppy = cfg.periods_per_year
    if n == 0:
        annual = None
    elif final <= 0:
        annual = -1.0
    else:
        annual = final ** (ppy / n) - 1.0
    vol = sharpe = None
    sharpe_note = None
    if n >= 2:
        sd = stdev(rets)
        vol = sd * math.sqrt(ppy)
        if sd > 1e-12:
            rf_d = (1.0 + cfg.risk_free) ** (1.0 / ppy) - 1.0
            sharpe = (mean(rets) - rf_d) / sd * math.sqrt(ppy)
        else:
            sharpe_note = "daily returns do not vary (position never in the market or constant)"
    else:
        sharpe_note = "fewer than 2 daily returns"

    peak, peak_date = 1.0, start_date
    mdd, mdd_peak, mdd_trough = 0.0, None, None
    for d in days:
        eq = float(d["equity"])
        if eq > peak:
            peak, peak_date = eq, d["date"]
        dd = eq / peak - 1.0 if peak > 0 else 0.0
        if dd < mdd:
            mdd, mdd_peak, mdd_trough = dd, peak_date, d["date"]
    recovery = None
    if mdd_trough is not None:
        peak_eq = 1.0 if mdd_peak == start_date else next(
            float(d["equity"]) for d in days if d["date"] == mdd_peak)
        after = False
        for d in days:
            if d["date"] == mdd_trough:
                after = True
                continue
            if after and float(d["equity"]) >= peak_eq:
                recovery = d["date"]
                break

    exposure = (sum(1 for d in days if d.get("position")) / n) if n else 0.0
    avg_position = (sum(abs(float(d.get("position") or 0)) for d in days) / n) if n else 0.0
    out = {
        "total_return": total,
        "annualized_return": annual,
        "volatility": vol,
        "sharpe_ratio": sharpe,
        "max_drawdown": mdd,
        "max_drawdown_peak_date": mdd_peak,
        "max_drawdown_trough_date": mdd_trough,
        "max_drawdown_recovery_date": recovery,
        "exposure": exposure,
        "avg_position": avg_position,
        "final_equity": final,
    }
    if sharpe_note:
        out["sharpe_note"] = sharpe_note
    return out


def _rounded(d: Dict[str, Any], nd: int = 6) -> Dict[str, Any]:
    return {k: (round(v, nd) if isinstance(v, float) else v) for k, v in d.items()}


# ============ Full report ============

def run_pnl(
    records: Iterable[Any],
    bars: Iterable[Mapping[str, Any]],
    config: Optional[PnLConfig] = None,
    data_source: str = "unknown",
    include_agents: bool = True,
    fund: bool = False,
    no_signal_reason: Optional[str] = None,
    asset_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Consensus strategy + benchmark (+ per-agent strategies) as one
    JSON-ready dict. Fractions throughout; ``units`` says so.

    ``config.rule`` picks how the day's readings become a position (see
    ``RULES``); each master alone (``agents``) always trades its own signal.
    ``asset_type`` is the replayed asset type stated in the payload (v15:
    "index" and "crypto" take the fund rule too); when None it is "etf"
    for ``fund`` and "equity" otherwise.
    """
    cfg = config or PnLConfig()
    records = list(records or [])
    rows = clean_bars(bars)
    out: Dict[str, Any] = {
        "data_source": data_source,
        "synthetic": data_source == "demo",
        "units": "fraction (0.05 = 5%); sharpe_ratio annualized, daily ddof=1",
        "config": cfg.to_dict(),
        "rule": cfg.rule,
        "position_rule": RULE_DESCRIPTIONS[cfg.rule],
        "rule_label": RULE_LABELS[cfg.rule],
        "consensus_method": FUND_CONSENSUS_METHOD if fund else CONSENSUS_METHOD,
        "asset_type": asset_type or ("etf" if fund else "equity"),
        "warnings": [],
    }
    if data_source == "demo":
        out["warnings"].append("synthetic demo prices and signals, not real history")

    cons_stats: Dict[str, Any] = {}
    cons = consensus_targets(records, rule=cfg.rule, fund=fund, bearish=cfg.bearish,
                             stats=cons_stats)
    sim = simulate_targets(cons, rows, cfg)
    if sim["status"] != "ok":
        out["status"] = sim["status"]
        out["reason_code"] = no_signal_reason or sim["status"]
        out["reason"] = _REASONS.get(out["reason_code"], out["reason_code"])
        out["strategy"] = None
        # Benchmark over the whole bar window, so the price move is still shown.
        bench = _buy_and_hold(rows, rows[0]["date"] if rows else None, cfg) if len(rows) >= 2 else None
        out["benchmark"] = bench
        out["n_bars"] = 0
        out["low_sample"] = True
        out["agents"] = []
        out["equity_curve"] = []
        return out

    days = sim["days"]
    n = len(days)
    bench_cfg = PnLConfig(cost_bps=0.0, bearish="flat", risk_free=cfg.risk_free,
                          periods_per_year=cfg.periods_per_year, min_bars=cfg.min_bars)
    bench_sim = simulate({d: "bullish" for d in cons}, rows, bench_cfg)
    strat = compute_metrics(sim["start_date"], days, cfg)
    strat.update({"trades": sim["trades"], "turnover": sim["turnover"]})
    bench = compute_metrics(bench_sim["start_date"], bench_sim["days"], cfg)

    out.update({
        "status": "ok",
        "fill": sim["fill"],
        "start_date": sim["start_date"],
        "end_date": days[-1]["date"],
        "n_bars": n,
        "min_bars": cfg.min_bars,
        "low_sample": n < cfg.min_bars,
        "signal_days": sim["signal_days"],
        "carried_days": sim["carried_days"],
        "withheld_days": cons_stats.get("withheld_days", 0),
        "strategy": _rounded(strat),
        "benchmark": _rounded(bench),
        "excess_return": round(strat["total_return"] - bench["total_return"], 6),
        "excess_annualized_return": (
            round(strat["annualized_return"] - bench["annualized_return"], 6)
            if strat["annualized_return"] is not None and bench["annualized_return"] is not None
            else None),
        "equity_curve": [
            {"date": d["date"], "strategy": round(d["equity"], 6),
             "benchmark": round(b["equity"], 6), "position": (round(d["position"], 6) if isinstance(d["position"], float)
                                      else d["position"])}
            for d, b in zip(days, bench_sim["days"])
        ],
    })
    if n < cfg.min_bars:
        out["warnings"].append(
            f"low sample: {n} daily bars < {cfg.min_bars}; return, drawdown and Sharpe are not reliable")
    if cons_stats.get("withheld_days"):
        out["warnings"].append(
            f"{cons_stats['withheld_days']} days had fewer than 3 applicable fund readings; "
            "consensus withheld and traded as flat")
    if sim["carried_days"]:
        out["warnings"].append(
            f"{sim['carried_days']} bars had no replayed signal; the previous position was kept")

    agents: List[Dict[str, Any]] = []
    if include_agents:
        for agent_id, sigs in sorted(agent_signals(records).items()):
            a_sim = simulate(sigs, rows, cfg)
            if a_sim["status"] != "ok":
                continue
            m = compute_metrics(a_sim["start_date"], a_sim["days"], cfg)
            agents.append(_rounded({
                "agent_id": agent_id,
                "n_bars": len(a_sim["days"]),
                "total_return": m["total_return"],
                "annualized_return": m["annualized_return"],
                "max_drawdown": m["max_drawdown"],
                "sharpe_ratio": m["sharpe_ratio"],
                "exposure": m["exposure"],
                "trades": a_sim["trades"],
                "excess_return": m["total_return"] - bench["total_return"],
            }))
        agents.sort(key=lambda a: a["total_return"], reverse=True)
    out["agents"] = agents
    return out


_REASONS = {
    "no_signals": "no replayed signals in the window",
    "no_trades": "no bar after the last signal to execute on",
    "no_sec_annual_report": ("no SEC annual report as of the last replayed day "
                             "(non-US listing or not an XBRL 10-K filer); fundamentals "
                             "are not invented, so the equity personas have nothing to replay"),
}


def _buy_and_hold(rows: List[Dict[str, Any]], start: Optional[str],
                  cfg: PnLConfig) -> Optional[Dict[str, Any]]:
    """Buy-and-hold over all ``rows`` (used when the strategy has no signals)."""
    if not start:
        return None
    sim = simulate({r["date"]: "bullish" for r in rows[:-1]}, rows,
                   PnLConfig(cost_bps=0.0, risk_free=cfg.risk_free,
                             periods_per_year=cfg.periods_per_year))
    if sim["status"] != "ok":
        return None
    m = compute_metrics(sim["start_date"], sim["days"], cfg)
    m.update({"start_date": sim["start_date"], "end_date": sim["days"][-1]["date"],
              "n_bars": len(sim["days"]), "fill": sim["fill"]})
    return _rounded(m)
