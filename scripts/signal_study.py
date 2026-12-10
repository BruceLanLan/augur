#!/usr/bin/env python3
"""v14.4 signal-to-position study (pre-registered in
docs/research/SIGNAL_STUDY_2026-12.md -- read that first; this script only
implements it and must not choose anything the document does not fix).

Two steps:

1. ``--fetch``: replay each ticker once with
   ``Backtester.run_live_backtest(ticker, days=1200)`` and cache the
   persona readings (date, agent, signal, score, coverage) plus 10y of daily
   bars (``fetch_history(period="10y")``, for the SMA200 control) as JSON in
   ``--cache``. Re-runs skip cached tickers, so later steps are offline.
2. evaluate (default): every rule in ``augur.backtest_pnl.RULES`` plus the
   buy-and-hold and SMA200 controls on the same cached records, per ticker
   and window, then equal-weight portfolios, paired Sharpe differences and
   stationary block-bootstrap intervals. Writes ``--out`` (JSON) and
   ``--csv`` (per-ticker table).

Usage (network only for --fetch; unset the proxy, scratch data dir):
    env -u HTTPS_PROXY -u HTTP_PROXY -u ALL_PROXY AUGUR_DATA_DIR=<tmp> \\
        PYTHONPATH=src python scripts/signal_study.py --fetch --cache <dir>
    PYTHONPATH=src python scripts/signal_study.py --cache <dir> \\
        --out docs/research/signal_study_2026-12.json \\
        --csv docs/research/signal_study_2026-12_tickers.csv

Manual research script (no pytest coverage for main()); the rule and
simulation code it calls is tested in tests/test_backtest_rules_v144.py.
"""

import argparse
import csv
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from _replay_universe import UNIVERSE  # noqa: E402

from augur.backtest_pnl import (  # noqa: E402
    RULES,
    PnLConfig,
    consensus_targets,
    simulate,
    simulate_targets,
    sma_trend_targets,
)

# ---- Pre-registered constants (SIGNAL_STUDY_2026-12.md sections 3-5) ----
ETFS = ["SPY", "QQQ", "510300.SS", "2800.HK"]
REPLAY_DAYS = 1200
IS_WINDOW = ("2022-01-03", "2023-12-29")
OOS_WINDOW = ("2024-01-02", "2026-08-31")
GROUP_A = UNIVERSE[0::2]
GROUP_B = UNIVERSE[1::2]
COST_BPS = 5.0
SMA_WINDOW = 200
BLOCK_MEAN = 20
N_BOOT = 5000
SEED = 20261210
ALPHA = 0.05
N_RULES = len(RULES)            # Bonferroni family size
MIN_AVG_POSITION = 0.10
PPY = 252
CONTROLS = ("buy_hold", "sma200")
STRATS = tuple(RULES) + CONTROLS


# ============ fetch ============

def _fetch(tickers: List[str], cache: Path) -> None:
    from augur.backtest import Backtester
    from augur.data import fetch_history

    cache.mkdir(parents=True, exist_ok=True)
    bt = Backtester()
    for t in tickers:
        path = cache / f"{t}.json"
        if path.exists():
            print(f"{t}: cached", flush=True)
            continue
        t0 = time.time()
        try:
            res = bt.run_live_backtest(t, days=REPLAY_DAYS)
            hist = fetch_history(t, period="10y")
        except Exception as exc:  # recorded, never substituted
            path.with_suffix(".error").write_text(f"{type(exc).__name__}: {exc}\n")
            print(f"{t}: ERROR {exc}", flush=True)
            continue
        payload = {
            "ticker": t,
            "asset_type": res.asset_type,
            "no_signal_reason": res.no_signal_reason,
            "records": [{"date": r.date, "agent_id": r.agent_id, "signal": r.signal,
                         "score": r.score, "coverage_confidence": r.coverage_confidence}
                        for r in res.records],
            "bars": [{"date": b["date"], "open": b.get("open"), "close": b.get("close")}
                     for b in hist],
        }
        path.write_text(json.dumps(payload))
        print(f"{t}: {len(payload['records'])} records, {len(payload['bars'])} bars, "
              f"{time.time() - t0:.0f}s", flush=True)


# ============ per-ticker simulation ============

def _series(payload: Dict, window) -> Optional[Dict]:
    """Daily returns / positions of every strategy for one ticker in one
    window, all on the same signal dates (paired)."""
    lo, hi = window
    fund = payload["asset_type"] in ("etf", "fund")
    recs = [r for r in payload["records"] if lo <= r["date"] <= hi]
    if not recs:
        return None
    bars = payload["bars"]
    cfg = PnLConfig(cost_bps=COST_BPS, bearish="flat")
    out: Dict[str, Dict] = {}
    rule_dates = None
    for rule in RULES:
        tg = consensus_targets(recs, rule=rule, fund=fund, bearish="flat")
        if rule_dates is None:
            rule_dates = sorted(tg)
        sim = simulate_targets(tg, bars, cfg)
        if sim["status"] != "ok":
            return None
        out[rule] = sim
    sma = sma_trend_targets(bars, SMA_WINDOW, dates=rule_dates)
    if len(sma) != len(rule_dates):
        return None  # not enough history for the control: drop, never fill
    out["sma200"] = simulate_targets(sma, bars, cfg)
    out["buy_hold"] = simulate({d: "bullish" for d in rule_dates}, bars,
                               PnLConfig(cost_bps=0.0))
    days0 = [d["date"] for d in out[RULES[0]]["days"]]
    for k, sim in out.items():
        assert [d["date"] for d in sim["days"]] == days0, (payload["ticker"], k)
    return {
        "dates": days0,
        "ret": {k: [d["ret"] for d in sim["days"]] for k, sim in out.items()},
        "pos": {k: [abs(float(d["position"])) for d in sim["days"]] for k, sim in out.items()},
        "fill": out[RULES[0]]["fill"],
        "turnover": {k: sim["turnover"] for k, sim in out.items()},
    }


# ============ metrics ============

def _sharpe(r: np.ndarray) -> Optional[float]:
    if r.size < 2:
        return None
    sd = r.std(ddof=1)
    if sd <= 1e-12:
        return None
    return float(r.mean() / sd * math.sqrt(PPY))


def _sharpe_cols(m: np.ndarray) -> np.ndarray:
    sd = m.std(axis=0, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        s = m.mean(axis=0) / sd * math.sqrt(PPY)
    s[sd <= 1e-12] = np.nan
    return s


def _summary(r: np.ndarray, pos: Optional[np.ndarray] = None) -> Dict:
    eq = np.cumprod(1.0 + r)
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    n = r.size
    out = {
        "sharpe": _sharpe(r),
        "total_return": float(eq[-1] - 1.0),
        "annualized_return": float(eq[-1] ** (PPY / n) - 1.0) if eq[-1] > 0 else -1.0,
        "volatility": float(r.std(ddof=1) * math.sqrt(PPY)),
        "max_drawdown": float((eq / peak - 1.0).min()),
        "n_days": int(n),
    }
    if pos is not None:
        out["avg_position"] = float(pos.mean())
        out["time_in_market"] = float((pos > 0).mean())
    return out


def _stationary_indices(n: int, rng: np.random.Generator) -> np.ndarray:
    idx = np.empty(n, dtype=np.int64)
    p = 1.0 / BLOCK_MEAN
    idx[0] = rng.integers(n)
    jumps = rng.random(n) < p
    starts = rng.integers(n, size=n)
    for i in range(1, n):
        idx[i] = starts[i] if jumps[i] else (idx[i - 1] + 1) % n
    return idx


def _portfolio(per_ticker: Dict[str, Dict]):
    """Equal-weight daily portfolio per strategy over the union of dates
    (each day averages the tickers that have it; every strategy of a ticker
    has the same days, so the strategies stay paired)."""
    dates = sorted({d for s in per_ticker.values() for d in s["dates"]})
    pos_of = {d: i for i, d in enumerate(dates)}
    R = {k: np.zeros(len(dates)) for k in STRATS}
    P = {k: np.zeros(len(dates)) for k in STRATS}
    cnt = np.zeros(len(dates))
    for s in per_ticker.values():
        ix = np.array([pos_of[d] for d in s["dates"]])
        cnt[ix] += 1
        for k in STRATS:
            R[k][ix] += np.array(s["ret"][k])
            P[k][ix] += np.array(s["pos"][k])
    for k in STRATS:
        R[k] /= cnt
        P[k] /= cnt
    return dates, R, P, cnt


def _evaluate(per_ticker: Dict[str, Dict], seed_offset: int = 0) -> Dict:
    dates, R, P, cnt = _portfolio(per_ticker)
    M = np.column_stack([R[k] for k in STRATS])
    point = _sharpe_cols(M)
    rng = np.random.default_rng(SEED + seed_offset)
    boots = np.empty((N_BOOT, len(STRATS)))
    n = M.shape[0]
    for b in range(N_BOOT):
        boots[b] = _sharpe_cols(M[_stationary_indices(n, rng)])
    col = {k: i for i, k in enumerate(STRATS)}
    bonf = ALPHA / N_RULES
    out = {
        "n_tickers": len(per_ticker),
        "tickers": sorted(per_ticker),
        "start": dates[0], "end": dates[-1], "n_days": len(dates),
        "min_tickers_per_day": int(cnt.min()),
        "portfolio": {k: _summary(R[k], P[k]) for k in STRATS},
        "delta_sharpe": {},
    }
    for rule in RULES:
        d: Dict[str, Dict] = {}
        for ctl in CONTROLS + (("majority",) if rule != "majority" else ()):
            pt = point[col[rule]] - point[col[ctl]]
            diff = boots[:, col[rule]] - boots[:, col[ctl]]
            nan = int(np.isnan(diff).sum())
            diff = diff[~np.isnan(diff)]
            d[ctl] = {
                "point": None if math.isnan(pt) else float(pt),
                "ci95": [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))]
                if diff.size else None,
                "ci_bonferroni": [float(np.quantile(diff, bonf / 2)),
                                  float(np.quantile(diff, 1 - bonf / 2))] if diff.size else None,
                "nan_draws": nan,
            }
        out["delta_sharpe"][rule] = d
    return out


def _per_ticker_rows(window_name: str, per_ticker: Dict[str, Dict]) -> List[Dict]:
    rows = []
    for t, s in sorted(per_ticker.items()):
        for k in STRATS:
            m = _summary(np.array(s["ret"][k]), np.array(s["pos"][k]))
            rows.append({"window": window_name, "ticker": t, "strategy": k,
                         "start": s["dates"][0], "end": s["dates"][-1], "n_days": m["n_days"],
                         "total_return": round(m["total_return"], 6),
                         "sharpe": None if m["sharpe"] is None else round(m["sharpe"], 4),
                         "max_drawdown": round(m["max_drawdown"], 6),
                         "avg_position": round(m["avg_position"], 4),
                         "turnover": round(s["turnover"][k], 4), "fill": s["fill"]})
    return rows


def _verdict(oos_all: Dict, is_a: Dict, oos_b: Dict) -> Dict:
    out = {}
    for rule in RULES:
        ds = oos_all["delta_sharpe"][rule]
        c1 = all(ds[c]["ci_bonferroni"] is not None and ds[c]["ci_bonferroni"][0] > 0
                 and ds[c]["nan_draws"] == 0 for c in CONTROLS)
        c2 = all((x["delta_sharpe"][rule][c]["point"] or -1) > 0
                 for x in (is_a, oos_b) for c in CONTROLS)
        c3 = oos_all["portfolio"][rule]["avg_position"] >= MIN_AVG_POSITION
        out[rule] = {"primary_ci_above_zero_vs_both": c1, "same_sign_is_and_group_b": c2,
                     "avg_position_ok": c3, "passes": bool(c1 and c2 and c3)}
    return out


def _evaluate_all(cache: Path) -> Dict:
    payloads = {}
    missing = {}
    for t in UNIVERSE + ETFS:
        p = cache / f"{t}.json"
        if p.exists():
            payloads[t] = json.loads(p.read_text())
        else:
            err = p.with_suffix(".error")
            missing[t] = err.read_text().strip() if err.exists() else "not fetched"

    def collect(tickers, window):
        got, dropped = {}, {}
        for t in tickers:
            if t not in payloads:
                dropped[t] = missing.get(t, "missing")
                continue
            s = _series(payloads[t], window)
            if s is None:
                dropped[t] = (payloads[t].get("no_signal_reason")
                              or "no records / control undefined in window")
            else:
                got[t] = s
        return got, dropped

    res: Dict = {"preregistration": "docs/research/SIGNAL_STUDY_2026-12.md",
                 "rules": list(RULES), "controls": list(CONTROLS),
                 "settings": {"cost_bps": COST_BPS, "bearish": "flat", "risk_free": 0.0,
                              "sma_window": SMA_WINDOW, "block_mean": BLOCK_MEAN,
                              "n_boot": N_BOOT, "seed": SEED, "alpha": ALPHA,
                              "bonferroni_family": N_RULES, "replay_days": REPLAY_DAYS,
                              "is_window": IS_WINDOW, "oos_window": OOS_WINDOW},
                 "evaluated": {}, "dropped": {}}
    rows: List[Dict] = []
    sets = {
        "is_group_a": (GROUP_A, IS_WINDOW),
        "oos_all": (UNIVERSE, OOS_WINDOW),
        "oos_group_b": (GROUP_B, OOS_WINDOW),
        "is_all": (UNIVERSE, IS_WINDOW),
    }
    for i, (name, (tickers, window)) in enumerate(sets.items()):
        got, dropped = collect(tickers, window)
        res["dropped"][name] = dropped
        res["evaluated"][name] = _evaluate(got, seed_offset=i)
        if name in ("oos_all", "is_all"):
            rows += _per_ticker_rows(name, got)
    res["verdict"] = _verdict(res["evaluated"]["oos_all"], res["evaluated"]["is_group_a"],
                              res["evaluated"]["oos_group_b"])
    # ETFs: secondary, one at a time (different calendars), 95% intervals.
    res["etfs"] = {}
    for j, t in enumerate(ETFS):
        for wname, window in (("is", IS_WINDOW), ("oos", OOS_WINDOW)):
            got, dropped = collect([t], window)
            if not got:
                res["etfs"][f"{t}/{wname}"] = {"dropped": dropped.get(t)}
                continue
            res["etfs"][f"{t}/{wname}"] = _evaluate(got, seed_offset=100 + 2 * j + (wname == "oos"))
            rows += _per_ticker_rows(f"etf_{wname}", got)
    return {"result": res, "rows": rows}


def _git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT,
                                       text=True).strip()
    except Exception:
        return "unknown"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", required=True, type=Path)
    ap.add_argument("--fetch", action="store_true", help="replay and cache (network)")
    ap.add_argument("--tickers", nargs="*", help="subset for --fetch")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--csv", type=Path)
    a = ap.parse_args(argv)
    if a.fetch:
        _fetch(a.tickers or (UNIVERSE + ETFS), a.cache)
        return 0
    t0 = time.time()
    both = _evaluate_all(a.cache)
    res = both["result"]
    res["code_commit"] = _git_head()
    res["runtime_s"] = round(time.time() - t0, 1)
    text = json.dumps(res, indent=1, sort_keys=False)
    if a.out:
        a.out.write_text(text + "\n")
    else:
        print(text)
    if a.csv:
        with a.csv.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(both["rows"][0]))
            w.writeheader()
            w.writerows(both["rows"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
