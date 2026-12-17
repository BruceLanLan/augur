# -*- coding: utf-8 -*-
"""
augur.sentiment - Social Sentiment Analysis

Fetches real sentiment from StockTwits (no auth) and optionally Reddit (PRAW).

v15: mock values are never shown as data. When no source can be fetched the
result says so (``available=False``, ``data_source="none"``, no per-source
scores, volume 0, not trending); a partial result blends only the sources that
were actually fetched. The old deterministic hash placeholders are kept only
for an explicit demo mode (``SentimentAnalyzer(demo=True)`` or
``AUGUR_SENTIMENT_DEMO=1``), whose results carry ``data_source="mock"`` /
``demo=True``. (StockTwits answers 403 to anonymous clients since 2026, so
without Reddit credentials there is usually no data.)

Sources and weights:
    StockTwits  62.5% — free, no auth, bullish/bearish tags per message
    Reddit      37.5% — optional, needs REDDIT_CLIENT_ID + REDDIT_CLIENT_SECRET env vars
    X (Twitter) excluded (R4) — no free real-data source exists (X API free
                tier is too restrictive); the former 20% hash-mock weight
                was removed from the consensus-facing average rather than
                let fake data influence real scores. (v15: the constant
                `sources["x_score"] = 0.0` was dropped -- it read as data.)
                StockTwits/Reddit absorb the freed weight proportionally
                (0.50/0.80, 0.30/0.80).

Score ranges:
    overall_score: [-1.0, +1.0]
    sentiment_factor: [-0.5, +0.5] added to consensus score in registry.py

Cache TTL: 5 minutes (all sources live); 60 seconds otherwise

Environment variables (optional):
    REDDIT_CLIENT_ID      — Reddit app client ID
    REDDIT_CLIENT_SECRET  — Reddit app client secret
    REDDIT_USER_AGENT     — defaults to "augur-sentiment/8.0"
"""

import hashlib
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple, List


_DEMO_ENV = "AUGUR_SENTIMENT_DEMO"
_WEIGHTS = {"stocktwits_score": 0.625, "reddit_score": 0.375}


def demo_mode_enabled() -> bool:
    """True when ``AUGUR_SENTIMENT_DEMO`` asks for placeholder values."""
    return os.environ.get(_DEMO_ENV, "").strip().lower() in ("1", "true", "yes")


@dataclass
class SentimentResult:
    ticker: str
    overall_score: float          # -1.0 to 1.0 (0.0 when not available)
    # v15: only fetched sources appear here (demo mode: placeholders too).
    sources: Dict[str, float] = field(default_factory=dict)
    volume: int = 0
    trending: bool = False
    # "live" (all sources) | "partial" (some) | "none" (no data) |
    # "mock" (demo placeholders only)
    data_source: str = "none"
    # Keys of ``sources`` that came from a real fetch.
    real_sources: List[str] = field(default_factory=list)
    demo: bool = False

    @property
    def available(self) -> bool:
        """True when at least one source was actually fetched."""
        return bool(self.real_sources)

    def to_dict(self) -> Dict[str, object]:
        return {
            "ticker": self.ticker,
            "available": self.available,
            "overall_score": self.overall_score if self.available or self.demo else None,
            "sources": dict(self.sources),
            "real_sources": list(self.real_sources),
            "volume": self.volume,
            "trending": self.trending,
            "data_source": self.data_source,
            "demo": self.demo,
        }


# ── StockTwits ────────────────────────────────────────────────────────────────

def _fetch_stocktwits(ticker: str) -> Tuple[float, int]:
    """
    Fetch StockTwits stream for ticker. No authentication required.
    Returns (score [-1,1], message_count).
    StockTwits messages optionally include a 'sentiment' tag: Bullish or Bearish.
    """
    try:
        import urllib.request
        import json as _json

        sym = ticker.replace("-", ".")          # StockTwits uses dots for crypto pairs
        url = f"https://api.stocktwits.com/api/2/streams/symbol/{sym}.json"
        req = urllib.request.Request(url, headers={"User-Agent": "augur-sentiment/8.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = _json.loads(resp.read())

        messages = data.get("messages", [])
        if not messages:
            return 0.0, 0

        bullish = sum(
            1 for m in messages
            if m.get("entities", {}).get("sentiment", {}).get("basic") == "Bullish"
        )
        bearish = sum(
            1 for m in messages
            if m.get("entities", {}).get("sentiment", {}).get("basic") == "Bearish"
        )
        total = bullish + bearish
        if total == 0:
            return 0.0, len(messages)

        score = (bullish - bearish) / total   # -1 to +1
        return round(score, 4), len(messages)

    except Exception:
        return None, 0     # None signals fetch failure → fall back to mock


# ── Reddit (optional) ─────────────────────────────────────────────────────────

def _fetch_reddit(ticker: str) -> Optional[float]:
    """
    Fetch Reddit sentiment from r/stocks and r/wallstreetbets.
    Requires REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET env vars.
    Returns score [-1,1] or None if unavailable.
    """
    client_id = os.environ.get("REDDIT_CLIENT_ID", "").strip()
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return None

    try:
        import praw  # type: ignore
        user_agent = os.environ.get("REDDIT_USER_AGENT", "augur-sentiment/8.0")
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
        )

        positive_words = {"bull", "bullish", "buy", "long", "moon", "up", "gain",
                          "strong", "growth", "beat", "upgrade", "outperform"}
        negative_words = {"bear", "bearish", "sell", "short", "crash", "down", "loss",
                          "weak", "miss", "downgrade", "underperform", "dump"}

        pos = neg = 0
        for sub in ("stocks", "wallstreetbets", "investing"):
            try:
                for post in reddit.subreddit(sub).search(ticker, limit=20, time_filter="week"):
                    text = (post.title + " " + (post.selftext or "")).lower()
                    words = set(text.split())
                    pos += len(words & positive_words)
                    neg += len(words & negative_words)
            except Exception:
                continue

        total = pos + neg
        if total == 0:
            return 0.0
        return round((pos - neg) / total, 4)

    except ImportError:
        return None
    except Exception:
        return None


# ── Hash-based mock (deterministic fallback) ──────────────────────────────────

def _mock_score(ticker: str, salt: str) -> float:
    h = hashlib.sha256(f"{ticker.upper()}{salt}".encode()).hexdigest()
    seed = int(h[:8], 16) / 0xFFFFFFFF
    return round((seed * 2) - 1, 4)


# ── Main Analyzer ─────────────────────────────────────────────────────────────

class SentimentAnalyzer:
    """
    Fetches real social sentiment and caches results.

    Real API calls: StockTwits (always attempted), Reddit (if env vars set).
    Without any fetched source the result is "no data"; hash placeholders
    only in demo mode (``demo=True`` / ``AUGUR_SENTIMENT_DEMO=1``).
    """

    REAL_CACHE_TTL = 300.0   # 5 min for live data
    MOCK_CACHE_TTL = 60.0    # 1 min for no-data / demo results

    def __init__(self, demo: Optional[bool] = None):
        self.demo = demo_mode_enabled() if demo is None else bool(demo)
        self._cache: Dict[str, SentimentResult] = {}
        self._cache_timestamps: Dict[str, float] = {}
        self._cache_source: Dict[str, str] = {}
        self._lock = threading.Lock()

    def _is_cached(self, ticker: str) -> bool:
        with self._lock:
            if ticker not in self._cache:
                return False
            src = self._cache_source.get(ticker, "none")
            ttl = self.REAL_CACHE_TTL if src == "live" else self.MOCK_CACHE_TTL
            return (time.time() - self._cache_timestamps.get(ticker, 0)) < ttl

    def _empty(self) -> SentimentResult:
        return SentimentResult(ticker="", overall_score=0.0, sources={}, volume=0,
                               trending=False,
                               data_source="mock" if self.demo else "none",
                               demo=self.demo)

    def get_sentiment(self, ticker: str) -> SentimentResult:
        # Input validation: only accept string tickers, normalise, and reject
        # anything containing whitespace, non-printable chars, or excessive
        # length (which would break the StockTwits URL or pollute the cache).
        if not isinstance(ticker, str) or not ticker.strip():
            return self._empty()
        ticker = ticker.strip().upper()
        if any(ch.isspace() for ch in ticker) or len(ticker) > 12 or not ticker.isprintable():
            return self._empty()
        with self._lock:
            if ticker in self._cache:
                src = self._cache_source.get(ticker, "none")
                ttl = self.REAL_CACHE_TTL if src == "live" else self.MOCK_CACHE_TTL
                if (time.time() - self._cache_timestamps.get(ticker, 0)) < ttl:
                    return self._cache[ticker]

        st_score, st_volume = _fetch_stocktwits(ticker)
        reddit_score = _fetch_reddit(ticker)

        sources: Dict[str, float] = {}
        real: List[str] = []
        if st_score is not None:
            sources["stocktwits_score"] = st_score
            real.append("stocktwits_score")
        if reddit_score is not None:
            sources["reddit_score"] = reddit_score
            real.append("reddit_score")

        if real:
            data_source = "live" if len(real) == len(_WEIGHTS) else "partial"
            # Only fetched sources, re-weighted among themselves (v15: a
            # partial result used to blend 37.5% hash-mock Reddit).
            total = sum(_WEIGHTS[k] for k in real)
            overall = round(sum(sources[k] * _WEIGHTS[k] for k in real) / total, 4)
            overall = max(-1.0, min(1.0, overall))
            volume = st_volume if st_score is not None else 0
            trending = volume > 15000 or abs(overall) > 0.4
        elif self.demo:
            # Explicit demo mode only: deterministic placeholders, labelled.
            data_source = "mock"
            sources = {k: _mock_score(ticker, k.split("_")[0]) for k in _WEIGHTS}
            overall = round(sum(sources[k] * w for k, w in _WEIGHTS.items()), 4)
            overall = max(-1.0, min(1.0, overall))
            volume = int(abs(int(hashlib.sha256(ticker.encode()).hexdigest()[:8], 16) % 40000) + 100)
            trending = volume > 15000 or abs(overall) > 0.4
        else:
            data_source = "none"
            overall, volume, trending = 0.0, 0, False

        result = SentimentResult(
            ticker=ticker,
            overall_score=overall,
            sources=sources,
            volume=volume,
            trending=trending,
            data_source=data_source,
            real_sources=real,
            demo=self.demo and not real,
        )

        with self._lock:
            self._cache[ticker] = result
            self._cache_timestamps[ticker] = time.time()
            self._cache_source[ticker] = data_source
        return result

    def get_sentiment_factor(self, ticker: str) -> float:
        """Return a score adjustment in [-0.5, +0.5] for use in consensus.

        Only sources that were actually fetched count, re-weighted among
        themselves; with none the adjustment is 0. The hash-based mock scores
        used for display must never move a consensus score (they used to:
        with Reddit unconfigured, 37.5% of every adjustment was made up, and
        offline all of it was).
        """
        result = self.get_sentiment(ticker)
        weights = _WEIGHTS
        real = [k for k in result.real_sources if k in weights]
        if not real:
            return 0.0
        total = sum(weights[k] for k in real)
        score = sum(result.sources[k] * weights[k] for k in real) / total
        return round(max(-0.5, min(0.5, score * 0.5)), 4)

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
            self._cache_timestamps.clear()
            self._cache_source.clear()
