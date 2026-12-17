# -*- coding: utf-8 -*-
"""
augur.backtest - 历史回测系统 + Agent IC 实盘追踪

功能:
  - 回放历史数据给所有18位Agent
  - 记录预测信号与评分
  - 对比实际价格走势
  - 计算每位Agent的IC (Information Coefficient)
  - 追踪累积表现
  - 提供排行榜与报告
"""

import json
import logging
import math
import random
from collections import deque
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Any, List, Dict, Optional, Tuple

from augur.etf import NON_COMPANY_ASSET_TYPES
from augur.personas.base import centered_score

logger = logging.getLogger(__name__)

# Production technicals are computed on ``stock.history(period="3mo")``
# (~63 daily bars, see datasources/yfinance_provider.py); historical replays
# use a trailing window of the same length so Wilder RSI/ATR and the MACD
# EMAs see the same amount of history as a live analysis would.
TECHNICALS_WINDOW = 63

# Technical fields production puts on a MarketContext, with the defaults
# YFinanceProvider uses when a value cannot be computed.
_TECHNICAL_DEFAULTS = (
    ("rsi", 50), ("macd", 0), ("macd_signal", 0), ("macd_histogram", 0),
    ("sma20", 0), ("sma50", 0), ("atr", 0), ("volatility_20d", 0),
    ("stoch_k", None),
)


def _technicals_as_of(prices: List[Dict], i: int) -> Dict[str, Any]:
    """Production-equivalent technical fields for bar ``i`` of ``prices``.

    Uses only bars ``<= i`` (no look-ahead), at most ``TECHNICALS_WINDOW`` of
    them, including highs/lows so ATR is the same true-range ATR production
    computes.
    """
    from augur.data import calculate_technicals

    window = prices[max(0, i - TECHNICALS_WINDOW + 1):i + 1]
    technicals = calculate_technicals(window) if len(window) >= 5 else {}
    return {k: technicals.get(k, default) for k, default in _TECHNICAL_DEFAULTS}


# Vendor-style long-window fields (52-week range, 200-day average). Live
# contexts take them from yfinance ``info`` (fiftyTwoWeekHigh/Low,
# twoHundredDayAverage); historical replays compute equivalents from the bars
# up to and including the replayed day. Differences from the vendor figures:
# replay uses the adjusted daily bars ``fetch_history`` returns (dividends and
# splits back-adjusted, so a dividend payer's range sits slightly below the
# vendor's unadjusted one), and a range is "the last 252 trading bars", not
# the vendor's calendar-year window. A day without enough history gets no
# value at all (left out of the record), never a 0 that reads as "at the high".
LONG_WINDOW_52W = 252
LONG_WINDOW_SMA200 = 200


def _long_window_fields(prices: List[Dict], i: int) -> Dict[str, float]:
    """``price_vs_52w_high`` / ``price_vs_52w_low`` (percent, like the live
    provider) and ``sma200`` for bar ``i``, from bars ``<= i`` only."""
    out: Dict[str, float] = {}
    close = _finite_or_none(prices[i].get("close"))
    if close is None or close <= 0:
        return out
    if i + 1 >= LONG_WINDOW_52W:
        window = prices[i - LONG_WINDOW_52W + 1:i + 1]
        highs, lows = [], []
        for bar in window:
            c = _finite_or_none(bar.get("close"))
            h = _finite_or_none(bar.get("high"))
            lo = _finite_or_none(bar.get("low"))
            # Intraday high/low like the vendor's 52-week range; the close
            # stands in for a bar without a usable high/low.
            if h is not None and h > 0:
                highs.append(h)
            elif c is not None and c > 0:
                highs.append(c)
            if lo is not None and lo > 0:
                lows.append(lo)
            elif c is not None and c > 0:
                lows.append(c)
        if highs and lows:
            out["price_vs_52w_high"] = (close / max(highs) - 1.0) * 100.0
            out["price_vs_52w_low"] = (close / min(lows) - 1.0) * 100.0
    if i + 1 >= LONG_WINDOW_SMA200:
        closes = [_finite_or_none(b.get("close")) for b in prices[i - LONG_WINDOW_SMA200 + 1:i + 1]]
        closes = [c for c in closes if c is not None and c > 0]
        if len(closes) == LONG_WINDOW_SMA200:
            out["sma200"] = sum(closes) / LONG_WINDOW_SMA200
    return out


#: Bars in the average volume (about three months), as in the time machine.
AVG_VOLUME_BARS = 63


def _range_volume_fields(prices: List[Dict], i: int) -> Dict[str, float]:
    """Absolute 52-week high / low (the last 252 bars' intraday high / low)
    and the day's volume plus its ``AVG_VOLUME_BARS``-bar average, from bars
    ``<= i`` only (v15). Shared by the backtest replay and the time machine,
    so both build the same context. Left out when the history is too short
    or the bars carry no usable value."""
    out: Dict[str, float] = {}
    window = prices[max(0, i - LONG_WINDOW_52W + 1):i + 1]
    if i + 1 >= LONG_WINDOW_52W:
        highs = [h for h in (_finite_or_none(b.get("high")) for b in window) if h is not None and h > 0]
        lows = [lo for lo in (_finite_or_none(b.get("low")) for b in window) if lo is not None and lo > 0]
        if len(highs) == len(window) and len(lows) == len(window):
            out["fifty_two_week_high"] = max(highs)
            out["fifty_two_week_low"] = min(lows)
    vols = [v for v in (_finite_or_none(b.get("volume")) for b in window[-AVG_VOLUME_BARS:])
            if v is not None and v > 0]
    today = _finite_or_none(prices[i].get("volume"))
    if today is not None and today > 0:
        out["volume"] = today
    if vols:
        out["avg_volume"] = sum(vols) / len(vols)
    return out


def _change_pct_as_of(prices: List[Dict], i: int) -> Dict[str, float]:
    """``change_pct`` for bar ``i``: close[i] / close[i-1] - 1 as a fraction
    (0.02 = +2%), like the live context. Uses bars ``i-1`` and ``i`` only; no
    value (context default) for the first bar or a bad close."""
    if i < 1:
        return {}
    prev = _finite_or_none(prices[i - 1].get("close"))
    cur = _finite_or_none(prices[i].get("close"))
    if prev is None or cur is None or prev <= 0 or cur <= 0:
        return {}
    return {"change_pct": cur / prev - 1.0}


def _replay_asset_type(ticker: str) -> str:
    """``"etf"`` / ``"index"`` / ``"crypto"`` / ``"equity"`` for a replay,
    decided once per run with the same rule as the live provider (yfinance
    quoteType, index symbols, crypto pairs, A-share ETF code rule). Falls back to the code rule alone when the lookup fails."""
    from augur.datasources.fund_profile import asset_type_for

    quote_type = ""
    try:
        from augur.data import search_ticker
        hits = search_ticker(ticker) or []
        if hits:
            quote_type = str(hits[0].get("type") or "")
    except Exception:
        logger.debug("asset type lookup failed for %s", ticker, exc_info=True)
    return asset_type_for(ticker, quote_type)


def _forward_return(prices: List[Dict], i: int, horizon: int) -> Optional[float]:
    """Close-to-close return from bar ``i`` to ``i + horizon``; ``None`` when
    the history does not reach that far (unknown is not the same as flat)."""
    if i + horizon >= len(prices):
        return None
    return round((prices[i + horizon]["close"] / prices[i]["close"]) - 1, 5)


def _finite_or_none(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


# ============ Data Classes ============

@dataclass
class BacktestRecord:
    """单条预测记录"""
    date: str
    ticker: str
    agent_id: str
    signal: str           # bullish / neutral / bearish
    score: float          # 0-10
    confidence: float     # 0-1
    # Forward returns. 20d is always realised (records without a 20d return
    # are not created; ``hit`` is defined on it). 5d/60d are ``None`` when the
    # history did not reach that horizon -- never 0.0, which would read as a
    # flat move and score a neutral call as a hit. Records persisted before
    # v14.1 may carry a 0.0 that really meant "missing"; those cannot be told
    # apart from a true zero and are read back as-is.
    actual_return_5d: Optional[float] = None
    actual_return_20d: float = 0.0
    actual_return_60d: Optional[float] = None
    hit: bool = False     # 预测是否正确
    # "live" (real yfinance history), "demo" (generate_sample_data synthetic
    # data), or "unknown" (legacy records persisted before this field existed,
    # or any direct run_backtest() caller that didn't specify). Leaderboard
    # aggregation defaults to live-only so a synthetic record can never be
    # silently blended into a number presented as a real track record.
    data_source: str = "unknown"
    # v14.3: the persona's coverage_confidence for this reading (the weight a
    # fund consensus gives it) and the replayed asset type. Personas that
    # abstain on a fund (not_applicable) produce no record at all.
    coverage_confidence: Optional[float] = None
    asset_type: str = "equity"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "BacktestRecord":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class AgentIC:
    """Agent IC追踪"""
    agent_id: str
    total_predictions: int = 0
    correct_predictions: int = 0
    ic_5d: float = 0.0
    ic_20d: float = 0.0
    ic_60d: float = 0.0
    hit_rate: float = 0.0
    avg_score_when_right: float = 0.0
    avg_score_when_wrong: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class BacktestResult:
    """完整回测结果"""
    ticker: str
    dates: List[str] = field(default_factory=list)
    records: List[BacktestRecord] = field(default_factory=list)
    agent_ics: List[AgentIC] = field(default_factory=list)
    consensus_ic: float = 0.0
    summary: str = ""
    # P&L simulation (augur.backtest_pnl.run_pnl) of the replayed signals
    # against ``price_bars``; None when no price bars were available.
    pnl: Optional[Dict[str, Any]] = None
    # Daily bars of the replay window (date/open/close...), kept so the P&L
    # can be re-run with other settings; not serialised by to_dict().
    price_bars: List[Dict[str, Any]] = field(default_factory=list, repr=False)
    data_source: str = "unknown"
    asset_type: str = "equity"
    # Why the replay has no signals (e.g. no SEC annual report), when known.
    no_signal_reason: Optional[str] = None
    # Set when the replayed fundamentals came from a predecessor SEC entity
    # (the ticker now maps to a successor CIK with no 10-K yet), e.g.
    # "EXXON MOBIL CORP (CIK 34088), predecessor of ...". Also in pnl.
    sec_entity: Optional[str] = None
    # v14.5: the readings the P&L trades when its window differs from the IC
    # window (live replays: the latest ``days`` signals, run to the latest
    # bar, including signals too recent to have a 20d forward return). Not
    # scored, not persisted, not serialised; None = the P&L trades ``records``.
    pnl_records: Optional[List[BacktestRecord]] = field(default=None, repr=False)

    def ic_window(self) -> Optional[Dict[str, Any]]:
        """First / last scored date and the number of scored days."""
        if not self.dates:
            return None
        return {"start_date": self.dates[0], "end_date": self.dates[-1],
                "n_days": len(self.dates)}

    def simulate_pnl(self, config: Any = None, include_agents: bool = True) -> Optional[Dict[str, Any]]:
        """Run the P&L simulation with ``config`` (a ``PnLConfig``)."""
        if not self.price_bars:
            return None
        from augur.backtest_pnl import run_pnl
        readings = self.records if self.pnl_records is None else self.pnl_records
        pnl = run_pnl(readings, self.price_bars, config,
                      data_source=self.data_source, include_agents=include_agents,
                      fund=self.asset_type in NON_COMPANY_ASSET_TYPES,
                      asset_type=self.asset_type,
                      no_signal_reason=self.no_signal_reason)
        if self.pnl_records is not None and isinstance(pnl, dict):
            # Live replay: the IC is scored on an earlier window (signals
            # with complete forward returns) than the P&L; state both.
            pnl["ic_window"] = self.ic_window()
        return pnl

    def to_dict(self) -> dict:
        return {
            "ticker": self.ticker,
            "dates": self.dates,
            "records": [r.to_dict() for r in self.records],
            "agent_ics": [a.to_dict() for a in self.agent_ics],
            "consensus_ic": self.consensus_ic,
            "summary": self.summary,
            "data_source": self.data_source,
            "asset_type": self.asset_type,
            "pnl": self.pnl,
            "ic_window": self.ic_window(),
            **({"sec_entity": self.sec_entity} if self.sec_entity else {}),
        }


# ============ Backtester ============

class Backtester:
    """历史回测引擎"""

    from augur.data_dir import get_data_dir
    RECORDS_DIR = get_data_dir() / "backtest"
    RECORDS_FILE = RECORDS_DIR / "records.jsonl"

    def __init__(self):
        self.RECORDS_DIR.mkdir(parents=True, exist_ok=True)

    def run_backtest(
        self,
        ticker: str,
        historical_data: List[Dict],
        forward_returns: List[Dict],
        data_source: str = "unknown",
        price_bars: Optional[List[Dict]] = None,
        pnl_config: Any = None,
        asset_type: str = "equity",
        no_signal_reason: Optional[str] = None,
        pnl_only_data: Optional[List[Dict]] = None,
        pnl_start: Optional[str] = None,
    ) -> "BacktestResult":
        """
        Run backtest: replay historical data through all agents.

        Args:
            ticker: Stock ticker
            historical_data: List of daily market contexts (dicts with metrics)
            forward_returns: List of forward returns for each date
                             Each dict has: date, return_5d, return_20d, return_60d
            data_source: Tag stamped on every persisted BacktestRecord —
                         "live" or "demo" for callers that know which they're
                         feeding in (run_live_backtest / generate_sample_data
                         callers), left as "unknown" for direct/legacy
                         callers. Only "live"-tagged records count toward
                         get_leaderboard()/get_ic_report() by default.

            price_bars: Daily bars (``date``, ``close``, optional ``open``)
                        covering the replay window plus the bar after it,
                        used for the P&L simulation. When omitted the bars
                        are rebuilt from ``historical_data`` (``price`` as the
                        close, no open), which is only right when no day was
                        dropped from it.
            pnl_only_data: Day contexts (same shape as ``historical_data``)
                        after the IC window, replayed for the P&L only: never
                        scored, never in ``records`` / ``dates``, never
                        persisted. Their readings go to ``pnl_records``.
            pnl_start: First signal date of the P&L window. When given, the
                        P&L trades the readings dated on or after it
                        (``historical_data`` days included, scored or not) plus
                        ``pnl_only_data``; when None (direct callers) the
                        P&L trades exactly the scored ``records`` as before.
            pnl_config: ``augur.backtest_pnl.PnLConfig``; when None, the
                        defaults with the ticker's market annualisation
                        (``periods_per_year_for``: US 252, A-share 242, HK 247).

        Returns:
            BacktestResult with all records and IC calculations
        """
        if price_bars is None:
            price_bars = [
                {"date": d.get("date"), "close": d.get("price"), "open": d.get("open")}
                for d in (historical_data or []) if d.get("date")
            ]

        if pnl_config is None:
            from augur.backtest_pnl import PnLConfig, periods_per_year_for
            pnl_config = PnLConfig(periods_per_year=periods_per_year_for(ticker))

        def _finish(result: "BacktestResult") -> "BacktestResult":
            result.data_source = data_source
            result.asset_type = asset_type
            result.no_signal_reason = no_signal_reason
            result.price_bars = list(price_bars or [])
            if pnl_start is not None and result.pnl_records is None:
                result.pnl_records = []
            result.pnl = result.simulate_pnl(pnl_config)
            return result

        pnl_only_data = list(pnl_only_data or [])
        if (not historical_data or not forward_returns) and not pnl_only_data:
            return _finish(BacktestResult(ticker=ticker.upper()))

        # Graceful degradation: require at least 5 data points for a meaningful backtest
        if len(historical_data or []) + len(pnl_only_data) < 5:
            return _finish(BacktestResult(
                ticker=ticker.upper(),
                summary="Insufficient data (fewer than 5 data points for meaningful backtest)",
            ))

        from augur.registry import AgentRegistry
        from augur.personas.base import MarketContext

        registry = AgentRegistry()
        agents = registry.get_all()

        records: List[BacktestRecord] = []
        dates: List[str] = []
        # Readings the P&L trades; None = the scored records (legacy callers).
        pnl_records: Optional[List[BacktestRecord]] = [] if pnl_start is not None else None

        # Build forward return lookup
        fwd_lookup = {fr["date"]: fr for fr in (forward_returns or [])}
        n_scored_days = len(historical_data or [])

        for day_i, day_data in enumerate(list(historical_data or []) + pnl_only_data):
            date_str = day_data.get("date", "")
            if not date_str:
                continue

            # Forward returns for this date. A missing / None 20d return means
            # the outcome is unknown: the day is not scored (instead of being
            # scored against 0.0, which would count every neutral call as a
            # hit); it is replayed only when the P&L window needs it.
            fwd = (fwd_lookup.get(date_str) or {}) if day_i < n_scored_days else {}
            ret_20d = _finite_or_none(fwd.get("return_20d"))
            scored = ret_20d is not None
            for_pnl = pnl_records is not None and date_str >= pnl_start
            if not scored and not for_pnl:
                continue
            ret_5d = _finite_or_none(fwd.get("return_5d"))
            ret_60d = _finite_or_none(fwd.get("return_60d"))
            if scored:
                dates.append(date_str)

            # Build MarketContext from day data: same fundamentals + technical
            # fields production fills (see _REPLAY_RECORD_FIELDS).
            ctx_kwargs = {"ticker": ticker.upper()}
            for k in _REPLAY_RECORD_FIELDS:
                if k in day_data:
                    ctx_kwargs[k] = day_data[k]
            ctx = MarketContext(**ctx_kwargs)

            # Run each agent
            for agent in agents:
                try:
                    result = agent.analyze(ctx)
                    # A persona that abstains (fund guard: company rules on a
                    # fund, or missing technicals) makes no prediction; a
                    # neutral 5.0 record would count as a call in the IC /
                    # hit rate and as a vote in the replayed consensus.
                    if (result.metadata or {}).get("not_applicable"):
                        continue
                    signal = result.signal.value
                    hit = self._check_hit(signal, ret_20d) if scored else False

                    record = BacktestRecord(
                        date=date_str,
                        ticker=ticker.upper(),
                        agent_id=agent.agent_id,
                        signal=signal,
                        score=result.score,
                        confidence=result.confidence,
                        actual_return_5d=ret_5d,
                        actual_return_20d=ret_20d,
                        actual_return_60d=ret_60d,
                        hit=hit,
                        data_source=data_source,
                        coverage_confidence=_finite_or_none(getattr(result, "coverage_confidence", None)),
                        asset_type=asset_type,
                    )
                    if scored:
                        records.append(record)
                    if for_pnl:
                        pnl_records.append(record)
                except Exception:
                    pass

        # Calculate ICs
        agent_ics = self._calculate_ics(records)

        # Calculate consensus IC
        consensus_ic = self._calculate_consensus_ic(records, dates, ticker, historical_data, forward_returns)

        # Generate summary
        summary = self._generate_summary(agent_ics, consensus_ic, ticker)

        # Save records. Synthetic (demo) runs are not persisted: the file
        # keeps only its last 5000 lines on rotation, so demo spam could push
        # real replay records out, and nothing reads demo records back.
        if data_source != "demo":
            self._save_records(records)

        return _finish(BacktestResult(
            ticker=ticker.upper(),
            dates=dates,
            records=records,
            agent_ics=agent_ics,
            consensus_ic=consensus_ic,
            summary=summary,
            pnl_records=pnl_records,
        ))

    def _check_hit(self, signal: str, actual_return: float) -> bool:
        """Check if prediction was correct based on 20-day forward returns.

        The 0.02 (2%) threshold for neutral is intentional: since actual_return
        represents the cumulative 20-day forward return (not a single daily return),
        a move of less than 2% over 20 trading days is reasonably considered "flat".
        """
        if signal == "bullish" and actual_return > 0:
            return True
        elif signal == "bearish" and actual_return < 0:
            return True
        elif signal == "neutral" and abs(actual_return) < 0.02:
            return True
        return False

    def _calculate_ics(self, records: List["BacktestRecord"]) -> List["AgentIC"]:
        """Calculate IC for each agent using Spearman rank correlation"""
        # Group by agent
        agent_records: Dict[str, List[BacktestRecord]] = {}
        for r in records:
            if r.agent_id not in agent_records:
                agent_records[r.agent_id] = []
            agent_records[r.agent_id].append(r)

        agent_ics = []
        for agent_id, recs in agent_records.items():
            total = len(recs)
            correct = sum(1 for r in recs if r.hit)
            hit_rate = correct / total if total > 0 else 0.0

            # Scores when right vs wrong
            right_scores = [r.score for r in recs if r.hit]
            wrong_scores = [r.score for r in recs if not r.hit]
            avg_right = sum(right_scores) / len(right_scores) if right_scores else 0.0
            avg_wrong = sum(wrong_scores) / len(wrong_scores) if wrong_scores else 0.0

            # IC: Spearman rank correlation between the centred score and
            # actual returns (v15: score - 5, see ``centered_score``).
            signal_scores = [centered_score(r.score) for r in recs]

            # Per horizon, only records whose return at that horizon is known.
            def _ic(attr: str) -> float:
                pairs = [(s, _finite_or_none(getattr(r, attr)))
                         for s, r in zip(signal_scores, recs)]
                pairs = [(s, v) for s, v in pairs if v is not None]
                return self._rank_correlation([p[0] for p in pairs], [p[1] for p in pairs])

            ic_5d = _ic("actual_return_5d")
            ic_20d = _ic("actual_return_20d")
            ic_60d = _ic("actual_return_60d")

            agent_ics.append(AgentIC(
                agent_id=agent_id,
                total_predictions=total,
                correct_predictions=correct,
                ic_5d=round(ic_5d, 4),
                ic_20d=round(ic_20d, 4),
                ic_60d=round(ic_60d, 4),
                hit_rate=round(hit_rate, 4),
                avg_score_when_right=round(avg_right, 2),
                avg_score_when_wrong=round(avg_wrong, 2),
            ))

        # Sort by IC 20d descending
        agent_ics.sort(key=lambda x: x.ic_20d, reverse=True)
        return agent_ics

    def _rank_correlation(self, x: List[float], y: List[float]) -> float:
        """Simple Spearman rank correlation implementation"""
        n = len(x)
        if n < 3:
            return 0.0

        def _rank(data):
            """Assign ranks (1-indexed, average for ties)"""
            indexed = sorted(enumerate(data), key=lambda t: t[1])
            ranks = [0.0] * n
            i = 0
            while i < n:
                j = i
                while j < n - 1 and indexed[j + 1][1] == indexed[j][1]:
                    j += 1
                avg_rank = (i + j) / 2.0 + 1.0
                for k in range(i, j + 1):
                    ranks[indexed[k][0]] = avg_rank
                i = j + 1
            return ranks

        rank_x = _rank(x)
        rank_y = _rank(y)

        # Pearson correlation on ranks
        mean_x = sum(rank_x) / n
        mean_y = sum(rank_y) / n

        cov = sum((rank_x[i] - mean_x) * (rank_y[i] - mean_y) for i in range(n))
        var_x = sum((rank_x[i] - mean_x) ** 2 for i in range(n))
        var_y = sum((rank_y[i] - mean_y) ** 2 for i in range(n))

        denom = math.sqrt(var_x * var_y)
        if denom == 0:
            return 0.0
        return cov / denom

    def _calculate_consensus_ic(
        self,
        records: List[BacktestRecord],
        dates: List[str],
        ticker: str,
        historical_data: List[Dict],
        forward_returns: List[Dict],
    ) -> float:
        """Calculate consensus IC (average weighted score vs actual return)"""
        # Group records by date and compute consensus score per date
        date_records: Dict[str, List[BacktestRecord]] = {}
        for r in records:
            if r.date not in date_records:
                date_records[r.date] = []
            date_records[r.date].append(r)

        consensus_scores = []
        actual_returns = []

        for date_str in dates:
            recs = date_records.get(date_str, [])
            if not recs:
                continue
            # Consensus = average centred score (v15: score - 5)
            total = sum(centered_score(r.score) for r in recs)
            ret_20d = _finite_or_none(recs[0].actual_return_20d)
            if ret_20d is None:
                continue
            avg = total / len(recs)
            consensus_scores.append(avg)
            # Every record on a date carries the same realised 20d return.
            actual_returns.append(ret_20d)

        return round(self._rank_correlation(consensus_scores, actual_returns), 4)

    def _generate_summary(self, agent_ics: List[AgentIC], consensus_ic: float, ticker: str,
                          lang: Any = "zh") -> str:
        """Generate text summary of backtest results (zh by default)."""
        return format_ic_summary(agent_ics, consensus_ic, ticker, lang)

    def _save_records(self, records: List[BacktestRecord]) -> None:
        """Persist records to ~/.augur/backtest/records.jsonl (with rotation)."""
        self.RECORDS_DIR.mkdir(parents=True, exist_ok=True)

        # Rotate if file exceeds 10MB
        if self.RECORDS_FILE.exists():
            try:
                file_size = self.RECORDS_FILE.stat().st_size
                if file_size > 10 * 1024 * 1024:  # 10MB
                    # Keep last 5000 records using deque for memory efficiency
                    with open(self.RECORDS_FILE, "r", encoding="utf-8") as f:
                        tail = deque(f, maxlen=5000)
                    with open(self.RECORDS_FILE, "w", encoding="utf-8") as f:
                        f.writelines(tail)
            except Exception:
                # best-effort rotation; file integrity handled by single-writer assumption
                pass

        with open(self.RECORDS_FILE, "a", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")

    def load_records(
        self,
        ticker: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> List[BacktestRecord]:
        """Load records with optional filtering.

        Tickers are compared in canonical form (v15.0.1): ``600519.SS``
        finds records stored as bare ``600519`` by older versions, and the
        returned records carry the canonical ticker.
        """
        if not self.RECORDS_FILE.exists():
            return []
        from augur.consensus_display import canonical_ticker

        canon: Dict[str, str] = {}

        def _canon(value: Any) -> str:
            raw = str(value or "")
            if raw not in canon:
                canon[raw] = canonical_ticker(raw)
            return canon[raw]

        want = _canon(ticker) if ticker else ""
        records = []
        with open(self.RECORDS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                    if d.get("ticker"):
                        d["ticker"] = _canon(d["ticker"])
                    if want and d.get("ticker", "") != want:
                        continue
                    if agent_id and d.get("agent_id") != agent_id:
                        continue
                    records.append(BacktestRecord.from_dict(d))
                except (json.JSONDecodeError, TypeError):
                    continue
        return records

    def excluded_record_counts(self, ticker: Optional[str] = None,
                               agent_id: Optional[str] = None) -> Dict[str, int]:
        """How many saved records the live-only filter leaves out (v15.0.1):
        ``{"demo": n, "untagged": m}`` (untagged = legacy records with no
        or an unknown ``data_source``). Callers that drop them say so
        instead of dropping them silently."""
        out = {"demo": 0, "untagged": 0}
        for r in self.load_records(ticker=ticker, agent_id=agent_id):
            if r.data_source == "demo":
                out["demo"] += 1
            elif r.data_source != "live":
                out["untagged"] += 1
        return out

    def get_ic_report(self, agent_id: Optional[str] = None, live_only: bool = True) -> List[AgentIC]:
        """Get IC from saved records.

        live_only=True (default) excludes "demo"/"unknown" records so a
        synthetic backtest run can never quietly move a number that's
        presented to the user as real historical performance. Pass
        live_only=False to see the IC across everything ever persisted,
        demo included (e.g. for debugging/inspection).
        """
        records = self.load_records(agent_id=agent_id)
        if live_only:
            records = [r for r in records if r.data_source == "live"]
        if not records:
            return []
        return self._calculate_ics(records)

    def get_leaderboard(self, live_only: bool = True) -> List[AgentIC]:
        """Get IC leaderboard sorted by IC 20d.

        live_only=True (default): only "live"-tagged records count, so
        historical demo-mode records already on disk (and any legacy
        records predating this field) can't silently blend fake data into
        a leaderboard presented as a real track record. See get_ic_report.
        """
        records = self.load_records()
        if live_only:
            records = [r for r in records if r.data_source == "live"]
        if not records:
            return []
        return self._calculate_ics(records)

    def run_live_backtest(self, ticker: str, days: int = 60, pnl_config: Any = None,
                          asset_type: Optional[str] = None) -> BacktestResult:
        """
        Run backtest using real historical data from yfinance.

        Args:
            ticker: Stock ticker
            days: Number of trading days (bars) in each window: the IC window
                (signals with complete 5/20/60-bar forward returns, so it
                ends 60 bars before the latest bar) and the P&L window
                (the latest ``days`` signals, executed through the latest bar).

            asset_type: "equity" / "etf" / "index" / "crypto"; detected once
                (yfinance quoteType, index symbols, crypto pairs, A-share ETF
                code rule) when None.

        Funds (ETFs), indices and crypto are replayed on technicals only, like
        production's fund path: no SEC fundamentals are looked up and only the
        fund-applicable personas vote (company masters abstain). An equity with no SEC annual report even as of the last
        replayed day (non-US listing, non-filer) is detected with a single
        lookup and returns no records, with ``no_signal_reason`` set.

        Returns:
            BacktestResult with all records and IC calculations
        """
        from augur.data import fetch_history
        from augur.consensus.edgar_fundamentals import fetch_edgar_fundamentals, traded_prices

        if asset_type is None:
            asset_type = _replay_asset_type(ticker)
        # Funds, indices and crypto (v15): no company financials, so no SEC
        # lookup; technical-only replay with the fund-applicable personas
        # (arps / dalio / marks / soros), company masters abstain -- the same
        # voters as a live analysis of the same asset.
        fund = asset_type in NON_COMPANY_ASSET_TYPES

        # Fetch enough history for forward returns (days + 60) plus a
        # warm-up before the first day: TECHNICALS_WINDOW bars for the
        # technicals and LONG_WINDOW_52W bars for the 52-week range and the
        # 200-day average (see _long_window_fields).
        lookback = max(TECHNICALS_WINDOW, LONG_WINDOW_52W) - 1
        total_period = days + 70 + lookback
        # Smallest yfinance period whose trading-day count (~245/yr, with a
        # margin for holidays) covers our needs.
        period = "max"
        for bars, p in ((120, "6mo"), (245, "1y"), (490, "2y"), (1225, "5y"), (2450, "10y")):
            if total_period <= bars:
                period = p
                break

        prices = fetch_history(ticker, period=period)
        if not prices or len(prices) < days + 5:
            raise ValueError(f"Insufficient data for {ticker}: got {len(prices)} days, need at least {days + 5}")

        # Build historical_data and forward_returns: backtest `days` days
        # that each have 60 bars of forward history after them and (when the
        # fetch reaches back far enough) LONG_WINDOW_52W bars of history up
        # to and including them. The replayed days are the same as with a
        # shorter warm-up: always the ``days`` bars that end 60 bars before
        # the latest one.
        if len(prices) > days + 60 + lookback:
            prices = prices[-(days + 60 + lookback):]
        offset = min(lookback, max(0, len(prices) - (days + 60)))

        actual_days = min(days, len(prices) - offset - 5)
        # Two windows (v14.5). IC window: the ``days`` bars above, each with a
        # complete 60-bar forward window (scored, persisted; unchanged).
        # P&L window: the latest ``days`` signal bars, ending on the bar before
        # the latest one, which executes the last signal -- the P&L needs no
        # forward return, so it runs to the latest available bar. Bars of the
        # P&L window after the IC window are replayed for the P&L only.
        ic_end = offset + actual_days                 # exclusive
        last_signal = len(prices) - 2
        pnl_lo = max(offset, last_signal - days + 1)
        replay_idx = sorted(set(range(offset, ic_end)) | set(range(pnl_lo, last_signal + 1)))
        historical_data = []
        forward_returns = []
        pnl_only_data = []
        # Real daily bars of the P&L window plus the latest bar, so the last
        # signal can still be executed.
        price_bars = prices[pnl_lo:]

        sec_entity = None
        # v15: sector / industry for equity replays, from one cached lookup
        # of today's classification (the same one the time machine uses).
        # Thirteen masters' rules and labels read the sector; without it the
        # replay scored a different model than a live analysis.
        profile: Dict[str, str] = {}
        if not fund:
            from augur.timemachine import load_profile
            profile = load_profile(ticker.upper()) or {}
        # Valuation ratios need the price traded that day; the bars are
        # split- and dividend-adjusted to today (traded_prices docstring).
        traded = {} if fund else traded_prices(ticker, prices, period)
        if not fund and replay_idx:
            # Annual reports only accumulate, so no report as of the LAST
            # replayed day means none on any earlier day either: one lookup
            # instead of one per day for a non-filer.
            last = prices[replay_idx[-1]]
            probe = fetch_edgar_fundamentals(
                ticker, last["date"], price=traded.get(last["date"]) or last["close"])
            sec_entity = (probe.get("sec_entity") or {}).get("label")
            if probe.get("insufficient"):
                return self.run_backtest(
                    ticker, [], [], data_source="live", price_bars=price_bars,
                    pnl_config=pnl_config, asset_type=asset_type,
                    no_signal_reason="no_sec_annual_report")

        for i in replay_idx:
            day = prices[i]
            date_str = day["date"]

            day_record = {"date": date_str, "price": day["close"]}
            # Same technical fields and window length as a live analysis
            day_record.update(_technicals_as_of(prices, i))
            day_record.update(_long_window_fields(prices, i))
            day_record.update(_change_pct_as_of(prices, i))
            day_record.update(_range_volume_fields(prices, i))

            if fund:
                # Technical-only replay, like production's fund consensus.
                # The ETF profile (premium, spread, AUM...) has no history,
                # so the profile-based adjustments are not replayed.
                day_record["asset_type"] = asset_type
                if i >= ic_end:
                    pnl_only_data.append(day_record)
                    continue
                historical_data.append(day_record)
                forward_returns.append({
                    "date": date_str,
                    "return_5d": _forward_return(prices, i, 5),
                    "return_20d": _forward_return(prices, i, 20),
                    "return_60d": _forward_return(prices, i, 60),
                })
                continue

            # Point-in-time fundamentals: only what would actually have been
            # filed/available as of this historical date, sourced from real
            # SEC EDGAR filing dates (see edgar_fundamentals module
            # docstring for the look-ahead-guard rationale). A day with no
            # as-of-available annual statement yet is dropped entirely below
            # rather than silently zero-filled, since a silent zero is
            # indistinguishable from "this company has no fundamentals" and
            # would reintroduce the null-by-construction bug this exists to fix.
            pit = fetch_edgar_fundamentals(
                ticker, date_str, price=traded.get(date_str) or day["close"])
            if pit.get("insufficient"):
                continue
            for k, v in pit.items():
                day_record[k] = v
            # Today's static classification, as in the time machine (not
            # point-in-time; stated in the P&L as ``classification``).
            for k in ("sector", "industry"):
                if profile.get(k):
                    day_record[k] = profile[k]

            if i >= ic_end:
                pnl_only_data.append(day_record)
                continue
            historical_data.append(day_record)

            # Forward returns; None where the history ends first
            forward_returns.append({
                "date": date_str,
                "return_5d": _forward_return(prices, i, 5),
                "return_20d": _forward_return(prices, i, 20),
                "return_60d": _forward_return(prices, i, 60),
            })

        result = self.run_backtest(ticker, historical_data, forward_returns, data_source="live",
                                   price_bars=price_bars, pnl_config=pnl_config,
                                   asset_type=asset_type,
                                   no_signal_reason=(None if historical_data or pnl_only_data
                                                     else "no_sec_annual_report"),
                                   pnl_only_data=pnl_only_data,
                                   pnl_start=prices[pnl_lo]["date"])
        classification = {k: profile[k] for k in ("sector", "industry") if profile.get(k)}
        if isinstance(getattr(result, "pnl", None), dict) and historical_data + pnl_only_data \
                and not fund:
            if classification:
                result.pnl["classification"] = {
                    **classification,
                    "basis": "current classification, not as of the replayed dates"}
            else:
                # The profile lookup failed or has no sector: the masters
                # that read the sector scored without it (differs from a
                # live analysis); say so instead of failing silently.
                result.pnl["classification"] = None
                result.pnl.setdefault("warnings", []).append(
                    "sector/industry unavailable (profile lookup failed); masters that "
                    "read the sector were replayed without it")
        if sec_entity:
            result.sec_entity = sec_entity
            if isinstance(result.pnl, dict):
                result.pnl["sec_entity"] = sec_entity
        return result


# ============ Demo Data Generator ============

def generate_sample_data(ticker: str = "AAPL", days: int = 30) -> Tuple[List[Dict], List[Dict]]:
    """
    Generate simulated historical data for demo/backtest.

    Returns:
        (historical_data, forward_returns) tuple
    """
    rng = random.Random(sum(ord(c) for c in ticker) % 10000)

    base_price = 150.0 + rng.uniform(-50, 100)
    base_pe = 20 + rng.uniform(5, 30)
    base_roe = 0.10 + rng.uniform(0.05, 0.30)
    base_gm = 0.30 + rng.uniform(0.05, 0.25)
    base_rg = 0.05 + rng.uniform(-0.05, 0.20)

    historical_data = []
    forward_returns = []
    prices = []

    # Generate price series (days + 60 for forward returns)
    total_days = days + 60
    trend = rng.choice([-0.0003, 0.0005, 0.0002])
    vol = 0.015 + rng.uniform(0, 0.01)

    current_price = base_price
    for i in range(total_days):
        daily_return = trend + rng.gauss(0, vol)
        current_price *= (1 + daily_return)
        prices.append(current_price)

    start_date = datetime.now() - timedelta(days=days + 60)

    for i in range(days):
        date_str = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")

        # Add some noise to metrics each day
        noise = rng.uniform(-0.1, 0.1)
        day_price = prices[i]
        day_pe = base_pe * (1 + noise * 0.3)
        day_roe = base_roe * (1 + noise * 0.2)
        day_gm = base_gm * (1 + noise * 0.1)
        day_rg = base_rg * (1 + noise * 0.5)

        historical_data.append({
            "date": date_str,
            "price": round(day_price, 2),
            "pe": round(day_pe, 1),
            "pb": round(day_pe * day_roe, 2),  # PB ≈ PE × ROE (Du Pont)
            "roe": round(day_roe, 3),
            "gross_margins": round(day_gm, 3),
            "revenue_growth": round(day_rg, 3),
            "debt_ratio": round(0.3 + rng.uniform(-0.1, 0.2), 3),
            "fcf": round(day_price * 0.03 * (1 + noise), 2),
            "market_cap": round(day_price * 1e9 * rng.uniform(0.8, 1.5) / 1e9, 1),
            "rsi": round(50 + rng.gauss(0, 15), 1),
            "macd": round(rng.gauss(0, 2), 3),
        })

        # Forward returns
        def _ret(h: int) -> Optional[float]:
            return round(prices[i + h] / prices[i] - 1, 5) if i + h < len(prices) else None

        forward_returns.append({
            "date": date_str,
            "return_5d": _ret(5),
            "return_20d": _ret(20),
            "return_60d": _ret(60),
        })

    return historical_data, forward_returns


# ============ P2-4: Cross-sectional regime-weight OOS validation ============
#
# Why this section exists (and why it is NOT a per-ticker time-series IC):
# free annual fundamentals only update once per fiscal year per ticker, so a
# per-ticker time series of value-agent scores is a near-constant step
# function for most of the year (see Task 3 axis-check: within-ticker score
# stdev ~0.2-2.0 vs a ~10-point persistent cross-ticker gap for marks/graham).
# Reweighting a near-constant signal cannot move a per-ticker rank-IC -- it
# only adds a constant offset. The only axis on which "trust value agents
# more in a bear regime" can actually be tested is the CROSS-SECTIONAL one:
# on a single day, across many tickers, does ranking by the regime-weighted
# consensus correlate better with subsequent 20d returns than ranking by a
# flat equal-weight consensus? This section builds exactly that, once per
# day, bucketed by the regime that was in force on that day.
#
# Must use ``apply_regime_weights(weights, regime)`` -- NOT
# ``RegimeRouter().get_weights(regime)``, which silently zeroes every agent
# not named in ``_REGIME_ADJUSTMENTS[regime]``. ``apply_regime_weights``
# instead multiplies the full base-weight dict by each agent's adjustment
# (default 1.0 for agents not named) and renormalizes, which is the correct
# semantics for "reweight a consensus that already includes everyone".


def build_date_to_regime(start: str, end: str) -> Dict[str, str]:
    """Precompute a ``date_str -> regime`` map for ``[start, end]``, once.

    Does exactly one network pull of VIX + SPY daily closes for the whole
    range, then classifies every date using the same trailing-window pattern
    as the live path (mirrors ``scripts/regime_backtest_v2.py``'s
    ``fetch_aligned_series`` + ``new_regime_series``). This must NOT be done
    by calling ``fetch_macro_features(date_str)`` once per (ticker, date)
    pair -- that function does a fresh, uncached network fetch on every
    historical call by design, which would be catastrophically slow and
    likely rate-limited across a multi-ticker, multi-year backtest.
    """
    import pandas as pd
    import yfinance as yf

    from augur.consensus.macro_features import classify_regime

    # Pad the start backwards so the trailing window has enough warm-up data
    # to classify the very first requested date correctly (mirrors the live
    # path's ~95 calendar day lookback in macro_features._macro_from_market).
    start_dt = datetime.strptime(start, "%Y-%m-%d") - timedelta(days=130)
    start_padded = start_dt.strftime("%Y-%m-%d")

    vix_hist = yf.Ticker("^VIX").history(start=start_padded, end=end)
    spy_hist = yf.Ticker("SPY").history(start=start_padded, end=end)
    if vix_hist is None or spy_hist is None or len(vix_hist) == 0 or len(spy_hist) == 0:
        return {}

    vix_hist = vix_hist.copy()
    spy_hist = spy_hist.copy()
    vix_hist.index = pd.to_datetime(vix_hist.index.date)
    spy_hist.index = pd.to_datetime(spy_hist.index.date)
    common = vix_hist.index.intersection(spy_hist.index).sort_values()

    dates = [d.strftime("%Y-%m-%d") for d in common]
    vix_closes = vix_hist.loc[common, "Close"].tolist()
    spy_closes = spy_hist.loc[common, "Close"].tolist()

    # Trailing window matching the live path (LIVE_TRADING_WINDOW in
    # scripts/regime_backtest_v2.py / ~95 calendar days in macro_features).
    live_window = 65
    date_to_regime: Dict[str, str] = {}
    for i, d in enumerate(dates):
        if d < start or d > end:
            continue
        lo = max(0, i - live_window + 1)
        window_vix = vix_closes[lo:i + 1]
        window_spy = spy_closes[lo:i + 1]
        result = classify_regime(window_vix, window_spy, end_idx=len(window_vix) - 1)
        date_to_regime[d] = result["regime"]

    return date_to_regime


def fetch_ticker_replay_records(
    ticker: str,
    start: str,
    end: str,
    period: str = "5y",
) -> List[Dict]:
    """Build a list of per-day records for ``ticker`` spanning ``[start, end]``.

    Unlike ``run_live_backtest``, this fetches a long period directly (no
    "2y" period_map cap) so multi-year cross-sectional analysis is actually
    reachable -- EDGAR annual filings typically cover back to ~2011 for
    established large caps (yfinance-derived point-in-time fundamentals
    only reached ~2022; see edgar_fundamentals module docstring). Each
    record has: date, price, the production technical fields (rsi, macd,
    macd_signal, macd_histogram, sma20, sma50, atr, volatility_20d -- on a
    trailing ``TECHNICALS_WINDOW``-bar window), pe, pb, roe, gross_margins,
    operating_margins, revenue_growth, earnings_growth, debt_ratio,
    market_cap, actual_return_20d. Days with insufficient point-in-time
    fundamentals, or without a realized 20-day forward return yet, are
    dropped (not zero-filled) -- see ``fetch_edgar_fundamentals`` and the
    realized-return note below.

    ``period`` is a yfinance lookback window measured from *today* (the
    day this function actually runs), not from ``end`` -- found the hard
    way running scripts/regime_weight_oos_2018_2020.py (2026-07-28): the
    default "5y" silently returned zero price history and therefore zero
    records for every ticker when ``end`` was 2020-12-31, because 5 years
    back from a 2026 run date never reaches 2020. For any ``end`` more
    than ``period`` in the past, pass a longer ``period`` (e.g. "max") or
    this function will quietly produce empty results with no error.
    """
    from augur.data import fetch_history
    from augur.consensus.edgar_fundamentals import fetch_edgar_fundamentals, traded_prices

    prices = fetch_history(ticker, period=period)
    if not prices:
        return []
    traded = traded_prices(ticker, prices, period)
    # v15: same context as run_live_backtest / the time machine: today's
    # sector / industry (current classification) and the bar-derived range
    # and volume fields.
    from augur.timemachine import load_profile
    profile = load_profile(ticker.upper()) or {}

    records: List[Dict] = []

    for i, day in enumerate(prices):
        date_str = day["date"]
        if date_str < start or date_str > end:
            continue
        # Realized-return filter: a day whose +20 trading day neighbor
        # doesn't exist yet has return_20d implicitly 0, which is not a real
        # "flat" return -- it is "we don't know yet". Since every ticker in
        # a shared universe has the same trailing ~20 days unrealized, that
        # would land on the same dates for everyone and produce a
        # degenerate (all-equal-y) cross-sectional IC. Drop instead.
        if i + 20 >= len(prices):
            continue

        pit = fetch_edgar_fundamentals(
            ticker, date_str, price=traded.get(date_str) or day["close"])
        if pit.get("insufficient"):
            continue

        record = {"date": date_str, "price": day["close"]}
        record.update(_technicals_as_of(prices, i))
        record.update(_long_window_fields(prices, i))
        record.update(_change_pct_as_of(prices, i))
        record.update(_range_volume_fields(prices, i))
        for k, v in pit.items():
            record[k] = v
        for k in ("sector", "industry"):
            if profile.get(k):
                record[k] = profile[k]
        # F0.3: insider_ownership / institutional_ownership intentionally NOT
        # added to replay records — no free historical time series exists
        # for ownership %. _record_to_market_context marks them "missing"
        # and MarketContext defaults them to None (not 0). Personas guard
        # with ``is not None`` and abstain/renormalize on missing ownership.
        record["actual_return_20d"] = (prices[i + 20]["close"] / day["close"]) - 1
        records.append(record)

    return records


# Fields fetch_ticker_replay_records() records can populate onto a
# MarketContext for historical replay. Shared by _signed_agent_scores and
# _record_to_market_context so there is exactly one place to update when
# adding a field.
#
# F0.3: insider_ownership/institutional_ownership intentionally NOT in this
# list — they default to None (not 0) via MarketContext, and
# _record_to_market_context marks them "missing" in field_availability.
# Personas now guard with ``is not None`` and abstain/renormalize on missing
# ownership rather than silently treating missing as 0.
_REPLAY_RECORD_FIELDS = (
    "price", "pe", "pb", "roe", "gross_margins", "revenue_growth",
    "debt_ratio", "fcf", "market_cap", "operating_margins",
    "earnings_growth", "current_ratio",
    # v15 (N9): annual-report revenue (billions), price to sales, return on
    # assets and quick ratio (fetch_edgar_fundamentals).
    "revenue", "ps", "roa", "quick_ratio",
    # Long-window fields (_long_window_fields); absent while the history is
    # shorter than the window, so the context keeps its "unknown" default.
    "price_vs_52w_high", "price_vs_52w_low", "sma200",
    # One-day change as a fraction (0.02 = +2%), from bars t-1 and t only.
    "change_pct",
    # v15: absolute 52-week range, volume and its 63-bar average from the
    # bars; today's sector / industry (equity replays, current classification).
    "fifty_two_week_high", "fifty_two_week_low", "volume", "avg_volume",
    "sector", "industry",
    # "etf" / "index" / "crypto" for a technical-only replay (fund-applicable
    # personas vote, company masters abstain).
    "asset_type",
) + tuple(k for k, _ in _TECHNICAL_DEFAULTS)


def _signed_agent_scores(ticker: str, record: Dict, agents) -> Dict[str, float]:
    """Run every agent on one (ticker, day) record, return signed scores.

    Signed-score convention (must match ``Backtester._calculate_consensus_ic``
    exactly, so flat and regime-weighted consensus differ ONLY by weighting,
    never by a drifted scoring convention): ``centered_score`` (score - 5).
    """
    from augur.personas.base import MarketContext

    ctx_kwargs = {"ticker": ticker.upper()}
    for k in _REPLAY_RECORD_FIELDS:
        if k in record:
            ctx_kwargs[k] = record[k]
    ctx = MarketContext(**ctx_kwargs)

    scores: Dict[str, float] = {}
    for agent in agents:
        try:
            result = agent.analyze(ctx)
            if result.signal.value == "error":
                continue
            scores[agent.agent_id] = centered_score(result.score)
        except Exception:
            continue
    return scores


def compute_cross_sectional_regime_ic(
    records_by_ticker: Dict[str, List[Dict]],
    date_to_regime: Dict[str, str],
    min_tickers_per_day: int = 5,
    bootstrap_resamples: int = 1000,
    bootstrap_block_size: int = 7,
    seed: int = 42,
) -> Dict:
    """Cross-sectional, per-day, regime-bucketed IC comparison.

    For each calendar date present in >= ``min_tickers_per_day`` tickers'
    record lists: compute every agent's signed score for every ticker on
    that date, build (a) a flat equal-weight consensus and (b) an
    ``apply_regime_weights``-reweighted consensus (using that date's
    regime), then rank-correlate each consensus across tickers against
    ``actual_return_20d`` (Spearman, via ``Backtester._rank_correlation``).
    Per-day ICs are then bucketed by regime and averaged.

    Returns a dict with:
      - "per_regime": {regime: {"flat_ic_mean", "regime_ic_mean", "delta",
          "n_days"}}
      - "per_agent_by_regime": {regime: {agent_id: mean_cross_sectional_ic}} --
          diagnostic: per-agent daily cross-sectional IC averaged by regime.
          Tells you whether the agents upweighted in that regime actually
          predicted better cross-sectionally, not just whether they were
          more bullish/bearish on average.
      - "bear_high_vol_bootstrap": {"delta_mean", "ci_low", "ci_high",
          "n_days", "n_blocks"} or None if BEAR_HIGH_VOL has zero days.
      - "n_days_total", "n_days_skipped_thin": diagnostics.
    """
    import random as _random

    from augur.registry import AgentRegistry
    from augur.consensus.regime_weights import apply_regime_weights

    registry = AgentRegistry()
    agents = registry.get_all()
    agent_ids = [a.agent_id for a in agents]
    base_weights = {aid: 1.0 / len(agent_ids) for aid in agent_ids}

    bt = Backtester()

    # Build date -> {ticker: record} for tickers that have data on that date.
    dates_to_ticker_records: Dict[str, Dict[str, Dict]] = {}
    for ticker, records in records_by_ticker.items():
        for rec in records:
            dates_to_ticker_records.setdefault(rec["date"], {})[ticker] = rec

    daily_results = []  # list of dicts: date, regime, flat_ic, regime_ic, agent_scores_by_ticker
    n_skipped_thin = 0

    for date_str in sorted(dates_to_ticker_records.keys()):
        ticker_records = dates_to_ticker_records[date_str]
        if len(ticker_records) < min_tickers_per_day:
            n_skipped_thin += 1
            continue

        regime = date_to_regime.get(date_str, "SIDEWAYS")
        regime_weights = apply_regime_weights(dict(base_weights), regime)

        flat_scores = []
        regime_scores = []
        actual_returns = []
        # per_agent_scores[aid] and per_agent_returns[aid] are parallel lists:
        # both appended in the same ticker iteration order so _rank_correlation
        # across them gives each agent's cross-sectional IC for this day.
        per_agent_scores: Dict[str, List[float]] = {aid: [] for aid in agent_ids}
        per_agent_returns: Dict[str, List[float]] = {aid: [] for aid in agent_ids}

        for ticker, rec in ticker_records.items():
            agent_scores = _signed_agent_scores(ticker, rec, agents)
            if not agent_scores:
                continue
            flat_avg = sum(agent_scores.values()) / len(agent_scores)
            regime_avg = sum(
                agent_scores.get(aid, 0.0) * regime_weights.get(aid, 0.0)
                for aid in agent_ids
            )
            flat_scores.append(flat_avg)
            regime_scores.append(regime_avg)
            actual_returns.append(rec["actual_return_20d"])
            ret = rec["actual_return_20d"]
            for aid, sc in agent_scores.items():
                per_agent_scores.setdefault(aid, []).append(sc)
                per_agent_returns.setdefault(aid, []).append(ret)

        if len(flat_scores) < min_tickers_per_day:
            n_skipped_thin += 1
            continue

        flat_ic = bt._rank_correlation(flat_scores, actual_returns)
        regime_ic = bt._rank_correlation(regime_scores, actual_returns)

        # Per-agent cross-sectional IC: rank_corr(agent scores across tickers,
        # actual returns across same tickers). Requires >=3 tickers scored.
        per_agent_ic: Dict[str, float] = {}
        for aid in agent_ids:
            sc_list = per_agent_scores.get(aid, [])
            ret_list = per_agent_returns.get(aid, [])
            if len(sc_list) >= 3:
                per_agent_ic[aid] = bt._rank_correlation(sc_list, ret_list)
            else:
                per_agent_ic[aid] = 0.0

        daily_results.append({
            "date": date_str,
            "regime": regime,
            "flat_ic": flat_ic,
            "regime_ic": regime_ic,
            "delta": regime_ic - flat_ic,
            "per_agent_ic": per_agent_ic,
        })

    # --- Per-regime aggregation ---
    per_regime: Dict[str, Dict] = {}
    per_agent_by_regime: Dict[str, Dict[str, float]] = {}
    for row in daily_results:
        regime = row["regime"]
        bucket = per_regime.setdefault(regime, {"flat_ics": [], "regime_ics": [], "deltas": []})
        bucket["flat_ics"].append(row["flat_ic"])
        bucket["regime_ics"].append(row["regime_ic"])
        bucket["deltas"].append(row["delta"])

        agent_bucket = per_agent_by_regime.setdefault(regime, {})
        for aid, ic_val in row["per_agent_ic"].items():
            agent_bucket.setdefault(aid, []).append(ic_val)

    per_regime_summary: Dict[str, Dict] = {}
    for regime, bucket in per_regime.items():
        n = len(bucket["deltas"])
        per_regime_summary[regime] = {
            "flat_ic_mean": round(sum(bucket["flat_ics"]) / n, 4) if n else 0.0,
            "regime_ic_mean": round(sum(bucket["regime_ics"]) / n, 4) if n else 0.0,
            "delta_mean": round(sum(bucket["deltas"]) / n, 4) if n else 0.0,
            "n_days": n,
        }

    per_agent_by_regime_summary: Dict[str, Dict[str, float]] = {}
    for regime, agent_bucket in per_agent_by_regime.items():
        per_agent_by_regime_summary[regime] = {
            aid: round(sum(vals) / len(vals), 3) for aid, vals in agent_bucket.items() if vals
        }

    # --- BEAR_HIGH_VOL block bootstrap ---
    bear_rows = [row for row in daily_results if row["regime"] == "BEAR_HIGH_VOL"]
    bear_bootstrap = None
    if bear_rows:
        deltas = [row["delta"] for row in bear_rows]
        n = len(deltas)
        rng = _random.Random(seed)
        block = max(1, min(bootstrap_block_size, n))
        n_blocks_needed = max(1, math.ceil(n / block))
        boot_means = []
        for _ in range(bootstrap_resamples):
            sample: List[float] = []
            for _b in range(n_blocks_needed):
                start_idx = rng.randint(0, n - block) if n > block else 0
                sample.extend(deltas[start_idx:start_idx + block])
            sample = sample[:n]
            if sample:
                boot_means.append(sum(sample) / len(sample))
        boot_means.sort()
        if boot_means:
            lo_idx = int(0.05 * len(boot_means))
            hi_idx = min(len(boot_means) - 1, int(0.95 * len(boot_means)))
            # Regime is a market-wide label, not a per-ticker one: a wider
            # ticker universe adds cross-sectional breadth per day, never
            # more days. BEAR_HIGH_VOL days cluster into a handful of short,
            # autocorrelated market episodes (e.g. a single-week selloff),
            # so a small n_days here is not "a small sample of independent
            # observations" -- it can be just 1-2 *episodes* repeated across
            # consecutive days. A bootstrap CI computed on that is a
            # mechanical statistic, not evidence of statistical power, and
            # must be labeled as such rather than read as significance.
            low_power = n < 30
            bear_bootstrap = {
                "delta_mean": round(sum(deltas) / n, 4),
                "ci_low": round(boot_means[lo_idx], 4),
                "ci_high": round(boot_means[hi_idx], 4),
                "n_days": n,
                "n_blocks_per_resample": n_blocks_needed,
                "block_size": block,
                "low_power_warning": (
                    "n_days < 30 and BEAR_HIGH_VOL days cluster into a small number of "
                    "short market episodes (consecutive trading days within the same "
                    "selloff), not independent draws -- this CI is a mechanical "
                    "computation, not inferential evidence of statistical power. "
                    "Treat as directional only."
                    if low_power else None
                ),
            }

    return {
        "per_regime": per_regime_summary,
        "per_agent_by_regime": per_agent_by_regime_summary,
        "bear_high_vol_bootstrap": bear_bootstrap,
        "n_days_total": len(daily_results),
        "n_days_skipped_thin": n_skipped_thin,
    }


def _record_to_market_context(ticker: str, record: Dict):
    """Build a MarketContext from one fetch_ticker_replay_records() record.

    Deliberately a separate small helper from _signed_agent_scores' inline
    version rather than a shared function -- this keeps the new, less-tested
    factor-attribution path from risking a regression in the already-shipped
    regime-IC path by touching its control flow. The field list itself
    (``_REPLAY_RECORD_FIELDS``) IS shared between the two, though -- the two
    functions duplicating that literal is exactly what caused the gap
    documented below to go unnoticed, so the list itself is a single source
    of truth even though the surrounding function bodies stay separate.

    F0.3 fix: ``insider_ownership`` and ``institutional_ownership`` are now
    explicitly ``None`` (not 0) when replay data lacks them. MarketContext
    defaults changed from 0 to None; personas guard with ``is not None``
    and abstain/renormalize on missing ownership. The ``field_availability``
    dict records "replay" for fields populated from records and "missing"
    for ownership fields with no historical source.
    """
    from augur.personas.base import MarketContext

    ctx_kwargs: Dict[str, Any] = {"ticker": ticker.upper()}
    for k in _REPLAY_RECORD_FIELDS:
        if k in record:
            ctx_kwargs[k] = record[k]

    # F0.3: ownership fields are explicitly None, not 0
    ctx_kwargs.setdefault("institutional_ownership", None)
    ctx_kwargs.setdefault("insider_ownership", None)

    ctx = MarketContext(**ctx_kwargs)

    # F0.3: set field_availability for replay data
    availability: Dict[str, str] = {}
    for k in _REPLAY_RECORD_FIELDS:
        if k in record:
            availability[k] = "replay"
    availability["institutional_ownership"] = "missing"
    availability["insider_ownership"] = "missing"
    ctx.field_availability = availability

    # F0.3: as_of_date = record date
    ctx.as_of_date = record.get("date", None)

    return ctx


def compute_factor_cross_sectional_ic(
    records_by_ticker: Dict[str, List[Dict]],
    agents,
    min_tickers_per_day: int = 5,
    min_half_ic: float = 0.02,
) -> Dict:
    """Cross-sectional, per-day, per-factor IC across every persona's
    ``metadata["factors"]`` output.

    Reuses the same replay records as ``compute_cross_sectional_regime_ic``
    (see ``fetch_ticker_replay_records``): for each (ticker, date), builds
    one ``MarketContext`` and runs every agent once, collecting every
    numeric entry of ``result.metadata["factors"]`` namespaced as
    ``"{agent_id}.{factor_name}"`` (personas reuse factor names like
    "quality" or "value" for different formulas, so namespacing avoids
    silently averaging together two unrelated things). Each factor's daily
    cross-sectional values are rank-correlated (Spearman, via
    ``Backtester._rank_correlation``) against ``actual_return_20d`` and
    averaged across qualifying days (>= ``min_tickers_per_day`` tickers
    scored that day).

    Multiple-comparison guard: with on the order of a hundred factor keys
    (18 personas x ~4-6 factors each) tested against the same window, some
    will show a "significant" whole-window IC by chance alone -- this
    project has been burned by exactly this shape of false positive before
    (see docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md's regime-weights
    section). To guard against it cheaply, the qualifying days are split in
    half chronologically and each factor's IC is computed independently in
    each half. ``split_half_stable`` is True only when both halves have
    >= 3 days, both half-ICs meet ``min_half_ic`` in magnitude, and they
    agree in sign -- a factor that flips sign or vanishes between halves is
    still reported (never silently dropped) but flagged as unstable rather
    than presented as a finding.

    Returns:
      {"per_factor": {factor_key: {"ic_mean", "n_days", "first_half_ic",
          "second_half_ic", "split_half_stable"}},
       "n_days_total", "n_days_skipped_thin"}
    """
    bt = Backtester()

    dates_to_ticker_records: Dict[str, Dict[str, Dict]] = {}
    for ticker, records in records_by_ticker.items():
        for rec in records:
            dates_to_ticker_records.setdefault(rec["date"], {})[ticker] = rec

    qualifying_dates: List[str] = []
    per_factor_by_date: Dict[str, Dict[str, Dict[str, List[float]]]] = {}
    n_skipped_thin = 0

    for date_str in sorted(dates_to_ticker_records.keys()):
        ticker_records = dates_to_ticker_records[date_str]
        if len(ticker_records) < min_tickers_per_day:
            n_skipped_thin += 1
            continue
        qualifying_dates.append(date_str)

        factor_values: Dict[str, List[float]] = {}
        factor_returns: Dict[str, List[float]] = {}
        for ticker, rec in ticker_records.items():
            ctx = _record_to_market_context(ticker, rec)
            ret = rec["actual_return_20d"]
            for agent in agents:
                try:
                    result = agent.analyze(ctx)
                except Exception:
                    continue
                factors = (result.metadata or {}).get("factors") or {}
                for fname, fval in factors.items():
                    if isinstance(fval, bool) or not isinstance(fval, (int, float)):
                        continue
                    key = f"{agent.agent_id}.{fname}"
                    factor_values.setdefault(key, []).append(float(fval))
                    factor_returns.setdefault(key, []).append(ret)
        per_factor_by_date[date_str] = {"values": factor_values, "returns": factor_returns}

    n_days_total = len(qualifying_dates)
    half = n_days_total // 2
    first_half_dates = set(qualifying_dates[:half])
    second_half_dates = set(qualifying_dates[half:])

    all_ics: Dict[str, List[float]] = {}
    first_half_ics: Dict[str, List[float]] = {}
    second_half_ics: Dict[str, List[float]] = {}

    for date_str, bundle in per_factor_by_date.items():
        for key, values in bundle["values"].items():
            returns = bundle["returns"][key]
            if len(values) < min_tickers_per_day:
                continue
            ic = bt._rank_correlation(values, returns)
            all_ics.setdefault(key, []).append(ic)
            if date_str in first_half_dates:
                first_half_ics.setdefault(key, []).append(ic)
            elif date_str in second_half_dates:
                second_half_ics.setdefault(key, []).append(ic)

    per_factor: Dict[str, Dict] = {}
    for key, ics in all_ics.items():
        n_days = len(ics)
        ic_mean = sum(ics) / n_days if n_days else 0.0
        fh = first_half_ics.get(key, [])
        sh = second_half_ics.get(key, [])
        fh_mean = sum(fh) / len(fh) if fh else 0.0
        sh_mean = sum(sh) / len(sh) if sh else 0.0
        stable = (
            len(fh) >= 3 and len(sh) >= 3
            and abs(fh_mean) >= min_half_ic and abs(sh_mean) >= min_half_ic
            and (fh_mean > 0) == (sh_mean > 0)
        )
        per_factor[key] = {
            "ic_mean": round(ic_mean, 4),
            "n_days": n_days,
            "first_half_ic": round(fh_mean, 4),
            "second_half_ic": round(sh_mean, 4),
            "split_half_stable": stable,
        }

    return {
        "per_factor": per_factor,
        "n_days_total": n_days_total,
        "n_days_skipped_thin": n_skipped_thin,
    }


def format_ic_summary(agent_ics: List[AgentIC], consensus_ic: float, ticker: str,
                      lang: Any = "zh") -> str:
    """IC / hit-rate text summary in ``lang`` (``BacktestResult.summary`` is zh)."""
    from augur.i18n import Translator

    _ = Translator(lang, "backtest")
    if not agent_ics:
        return _("ic_empty", ticker=ticker)

    # v15: at most floor(n/2) each so the two lists never overlap (with the
    # 4 fund personas, top-3 and bottom-3 shared two agents).
    k = min(3, len(agent_ics) // 2)
    top_agents = agent_ics[:k] if k else agent_ics[:1]
    bottom_agents = agent_ics[-k:] if k else []

    lines = [
        _("ic_title", ticker=ticker),
        _("ic_consensus", ic=consensus_ic),
        _("ic_agents", n=len(agent_ics)),
        "",
        _("ic_top", k=len(top_agents)),
    ]
    for a in top_agents:
        lines.append(_("ic_row_top", agent=a.agent_id, ic=a.ic_20d, hit=a.hit_rate,
                       score=a.avg_score_when_right))

    if bottom_agents:
        lines.append("")
        lines.append(_("ic_bottom", k=len(bottom_agents)))
        for a in bottom_agents:
            lines.append(_("ic_row_bottom", agent=a.agent_id, ic=a.ic_20d, hit=a.hit_rate))

    avg_hit = sum(a.hit_rate for a in agent_ics) / len(agent_ics)
    lines.append("")
    lines.append(_("ic_avg_hit", hit=avg_hit))

    return "\n".join(lines)

