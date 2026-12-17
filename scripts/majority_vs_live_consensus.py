"""Measure how often the backtest's `majority` rule (vote over persona signals)
differs from the production consensus signal (derived from the weighted
consensus score, ConsensusEngine.compute(as_of=True)) on a live replay.

Usage (network; set AUGUR_DATA_DIR to a scratch dir):
    PYTHONPATH=src python scripts/majority_vs_live_consensus.py MSFT 365

The market regime is passed as {} (SIDEWAYS default): it only affects the
consensus note text and the risk manager. Not a pre-registered study.
"""
import sys
from collections import Counter

from augur import backtest as bt
from augur.backtest_pnl import consensus_signals
from augur.consensus.engine import ConsensusEngine
from augur.personas.base import signal_from_score
from augur.registry import AgentRegistry

ticker = sys.argv[1] if len(sys.argv) > 1 else "MSFT"
days = int(sys.argv[2]) if len(sys.argv) > 2 else 365

groups = []          # [(ctx, {aid: resp})] in replay order
_orig_get_all = AgentRegistry.get_all


class _Wrap:
    def __init__(self, agent):
        self._a = agent
        self.agent_id = agent.agent_id

    def analyze(self, ctx):
        resp = self._a.analyze(ctx)
        if not groups or groups[-1][0] is not ctx:
            groups.append((ctx, {}))
        groups[-1][1][self.agent_id] = resp
        return resp


def _get_all(self):
    return [_Wrap(a) for a in _orig_get_all(self)]


AgentRegistry.get_all = _get_all

captured = {}
_orig_run = bt.Backtester.run_backtest


def _run(self, ticker, historical_data, forward_returns, *a, **kw):
    captured["hist"] = list(historical_data or [])
    captured["pnl_only"] = list(kw.get("pnl_only_data") or [])
    captured["fwd"] = {f["date"]: f for f in (forward_returns or [])}
    captured["pnl_start"] = kw.get("pnl_start")
    return _orig_run(self, ticker, historical_data, forward_returns, *a, **kw)


bt.Backtester.run_backtest = _run

res = bt.Backtester().run_live_backtest(ticker, days=days)

# Dates of the days the replay actually ran agents on (same skip rule).
ran = []
n_hist = len(captured["hist"])
for i, d in enumerate(captured["hist"] + captured["pnl_only"]):
    date = d.get("date")
    if not date:
        continue
    fwd = captured["fwd"].get(date) or {} if i < n_hist else {}
    scored = fwd.get("return_20d") is not None
    for_pnl = captured["pnl_start"] is not None and date >= captured["pnl_start"]
    if scored or for_pnl:
        ran.append((date, for_pnl))
assert len(ran) == len(groups), (len(ran), len(groups))

engine = ConsensusEngine()
rows = []
for (date, for_pnl), (ctx, results) in zip(ran, groups):
    recs = [{"date": date, "agent_id": aid, "signal": r.signal.value}
            for aid, r in results.items()
            if not (r.metadata or {}).get("not_applicable")]
    maj = consensus_signals(recs).get(date, "neutral")
    cons = engine.compute(dict(results), ticker=ticker, date_str=date, context=ctx,
                          as_of=True, regime_features={})
    score_sig = signal_from_score(round(cons.score, 6)).value
    rows.append((date, for_pnl, maj, score_sig, cons.signal.value, cons.score))

pnl_rows = [r for r in rows if r[1]]
for label, sub in (("all replayed days", rows), ("P&L window", pnl_rows)):
    n = len(sub)
    diff = [r for r in sub if r[2] != r[3]]
    diff_final = [r for r in sub if r[2] != r[4]]
    print(f"{ticker} {label}: n={n} majority!=score-signal {len(diff)} "
          f"({len(diff) / n:.1%}); majority!=final consensus signal {len(diff_final)} "
          f"({len(diff_final) / n:.1%})" if n else f"{label}: n=0")
    print("  majority:", dict(Counter(r[2] for r in sub)))
    print("  score-derived:", dict(Counter(r[3] for r in sub)))
    print("  flips (majority -> score):", dict(Counter(f"{r[2]}->{r[3]}" for r in diff)))
    if sub:
        sc = [r[5] for r in sub]
        print(f"  consensus score range {min(sc):.2f}..{max(sc):.2f}")
