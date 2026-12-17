# -*- coding: utf-8 -*-
"""SEC EDGAR point-in-time fundamentals provider — supersedes pit_fundamentals.py.

Why this exists
----------------
``pit_fundamentals.py`` (P2-4, v10.16.9) solved the "backtest feeds constant-
zero fundamentals to value agents" bug using yfinance's annual statements,
but two limitations of that approach motivated this replacement (see
docs/superpowers/specs/2026-07-03-edgar-fundamentals-design.md):

1. yfinance's retained annual history is short — historical coverage only
   reaches back to ~2022, which is why P2-4's own OOS validation ended up
   with just 9 usable bear-high-vol-regime days.
2. The "available as of" date was a guessed +90-day filing-lag buffer, since
   no per-ticker real filing-date dataset was available in that environment
   (yfinance's ``earnings_dates`` needs ``lxml``, not installed there).

SEC EDGAR is the primary source those figures were filed *from* in the
first place: its ``companyfacts`` API exposes every XBRL fact tagged with
its real ``filed`` (SEC submission) date, and coverage reaches back to
whenever a company started filing XBRL-tagged reports (~2009-2011 for most
large caps) — both limitations above are structural, not just "try harder
with the same data source."

Point-in-time discipline
-------------------------
Same principle as ``pit_fundamentals.py``, but now the "available from" date
is the real ``filed`` date on the record instead of a guess. Only annual
(``form="10-K"``, ``fp="FY"``) periods are used for Phase 1 — matching
``pit_fundamentals.py``'s own annual-only granularity. Quarterly XBRL facts
are deliberately excluded here, not just unused: SEC XBRL commonly reports
the *same* concept twice within one quarterly filing (a cumulative
year-to-date value and a discrete single-quarter value share the same
``fp`` label but different ``start`` dates) — picking the wrong one silently
would be exactly the kind of null-by-construction bug this module exists to
prevent. Restricting to annual filings sidesteps that ambiguity entirely.

XBRL tag drift across a company's own history is real and must be merged,
not chosen once: Apple, for example, reported revenue under the ``Revenues``
tag through FY2018 and switched to
``RevenueFromContractWithCustomerExcludingAssessedTax`` starting FY2019
(confirmed against real EDGAR data during implementation). A naive port of
``pit_fundamentals.py``'s "first tag with any data wins for the whole
company" pattern would silently lose one side of that split. Instead, every
concept here is defined as a *family* of alternative tags, and matching
periods are merged across every tag in the family before period selection
happens.

Filing-restatement duplicates are also real: the same fiscal-year-end
period routinely reappears as a prior-year comparative figure in one or two
subsequent annual filings, each with a later ``filed`` date and (usually)
an identical value. The correct "first available" date for a period is the
*earliest* ``filed`` date across every filing that reports it, not
whichever happens to be scanned first.

``debt_ratio`` here is Liabilities / Assets (both listed as core concepts
in the spec), not yfinance's narrower "Total Debt" (interest-bearing debt
only) that ``pit_fundamentals.py`` used — XBRL has no single universal tag
for "total debt" the way yfinance's normalized statement does, and hunting
for a fragile per-company approximation isn't worth it for Phase 1. This is
a deliberate, documented definitional change, not an oversight.

Caching
-------
Unlike ``pit_fundamentals.py``'s process-lifetime-only in-memory cache, this
module persists both the CIK map and each ticker's companyfacts payload to
``~/.augur/edgar_cache/`` — a multi-day annual dataset doesn't need
re-fetching every process run. See ``EdgarClient`` for TTLs.

SEC fair-use requirements
--------------------------
SEC enforces a 10 req/sec rate limit and requires every request to carry a
``User-Agent`` header with a real, reachable contact (fair-use policy —
long-term use of a placeholder risks the caller's IP being blocked). Set
``AUGUR_EDGAR_CONTACT_EMAIL`` to your real email; a placeholder is used
otherwise with a one-time warning.
"""

from __future__ import annotations

import gzip
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

from augur.data_dir import get_data_dir

_CACHE_DIR = get_data_dir() / "edgar_cache"
_TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"
_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
_SUBMISSIONS_PAGE_URL = "https://data.sec.gov/submissions/{name}"
_FILING_DOC_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_nodash}/{filename}"
_FILING_INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_nodash}/index.json"

_TICKER_MAP_TTL_SECONDS = 7 * 86400       # CIK map changes rarely; refresh weekly
_TICKER_MAP_RETRY_SECONDS = 60            # after a failed download, wait this long before retrying
_COMPANYFACTS_TTL_SECONDS = 24 * 3600     # a new annual filing appears at most once a year
_HTTP_TIMEOUT = 15                        # companyfacts payloads can be several MB
_RATE_LIMIT_PER_SEC = 10.0                # SEC's documented fair-use cap
_DEFAULT_CONTACT_EMAIL = "augur-agents-user@example.com"

# ---- Predecessor entities (v14.4) ----
# SEC's ticker map (company_tickers.json) gives the entity that holds the
# ticker *today*. After a holding-company reorganisation that is a new CIK
# with no 10-K yet, while the annual reports and XBRL history stay under the
# predecessor CIK, which no longer has a ticker. ``EdgarClient.get_entities``
# finds such predecessors from SEC data (a 10-K/10-Q filed jointly by both
# entities; see ``_find_predecessors``) and from this explicit table, which
# keeps the link after the joint filing rolls out of the successor's recent
# filing list (~1000 filings). Every entry needs a comment with the evidence.
_PREDECESSOR_OVERRIDES: Dict[str, Tuple[int, ...]] = {
    # ExxonMobil holding-company reorganisation, effective 2026-07-01: the map
    # now gives ExxonMobil Holdings Corp (CIK 2115436; 8-K12B 2026-07-01,
    # first own 10-Q 2026-11-02, no 10-K yet). 10-K history (latest filed
    # 2026-02-18) is under Exxon Mobil Corp (CIK 34088), which filed Form
    # 25-NSE on 2026-07-02 and has no ticker. Their Q2 2026 10-Q
    # 0000034088-26-000093 lists both as filers.
    "XOM": (34088,),
}
# Periodic reports are filed only by the registrant(s) themselves, so a
# shared accession on one of these forms means the two CIKs filed jointly
# (a 13G about the company, by contrast, is also in the holder's list).
_PERIODIC_FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")
_MAX_PREDECESSOR_CANDIDATES = 3

# Only annual figures are used (see module docstring for why quarterly is
# deliberately excluded). Each entry is a family of alternative XBRL tags
# for the same underlying concept — records are merged across every tag in
# the family, not "first tag that has any data wins for the whole ticker".
_CONCEPT_TAGS: Dict[str, List[str]] = {
    # SalesRevenueNet (v15): the pre-ASC 606 total-revenue tag (e.g. MSFT
    # FY2011-FY2017 report only this one), lowest preference. Component tags
    # (SalesRevenueGoodsNet / SalesRevenueServicesNet) are not totals and are
    # deliberately not in the family.
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "SalesRevenueNet"],
    "net_income": ["NetIncomeLoss"],
    "stockholders_equity": ["StockholdersEquity"],
    "assets": ["Assets"],
    "liabilities": ["Liabilities"],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss"],
    "diluted_eps": ["EarningsPerShareDiluted"],
    # Never CommonStockSharesIssued: it includes treasury stock (KO's issued
    # count is ~1.64x its outstanding shares). See _shares_as_of.
    "shares_outstanding": ["CommonStockSharesOutstanding"],
    "diluted_shares": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "assets_current": ["AssetsCurrent"],
    "liabilities_current": ["LiabilitiesCurrent"],
}

# Inventory, for the point-in-time quick ratio only (v15). Kept out of
# _CONCEPT_TAGS, which fetch_annual_financials also merges into its output.
# A filer that tags no inventory gets no quick ratio (an absent tag is not
# evidence of zero inventory).
_INVENTORY_TAGS: List[str] = ["InventoryNet"]

# Derivation inputs (v15.0.1), used only when the filer does not tag the
# concept itself: GOOGL, AMZN and WMT never tag GrossProfit; AMZN and WMT
# never tag Liabilities. Gross profit = revenue - cost of revenue; total
# liabilities = assets - total equity. Equity including the noncontrolling
# interest is preferred so NCI equity is not counted as a liability. Kept
# out of _CONCEPT_TAGS (fetch_annual_financials merges that into its output).
# CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization is not
# in the family: it would overstate the gross margin.
_COST_OF_REVENUE_TAGS: List[str] = ["CostOfRevenue", "CostOfGoodsAndServicesSold",
                                    "CostOfGoodsSold"]
_TOTAL_EQUITY_TAGS: List[str] = [
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "StockholdersEquity",
]

# Additional concepts used only by fetch_annual_financials (skills: filing
# delta and covenant review). Kept separate so the point-in-time fundamentals
# above are unaffected.
_STATEMENT_TAGS: Dict[str, List[str]] = {
    "interest_expense": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "depreciation_amortization": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
                                  "DepreciationAmortizationAndAccretionNet"],
    "long_term_debt": ["LongTermDebt", "LongTermDebtNoncurrent"],
    "current_debt": ["LongTermDebtCurrent", "ShortTermBorrowings"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    # shares_outstanding (v15.0.1): no longer CommonStockSharesIssued (which
    # includes treasury stock); fetch_annual_financials uses _shares_as_of,
    # the same preference as the point-in-time replay.
}


# ============ Rate limiting ============

class _TokenBucket:
    """Thread-safe token bucket limiting to ``rate`` requests/sec."""

    def __init__(self, rate: float = _RATE_LIMIT_PER_SEC) -> None:
        self._rate = rate
        self._tokens = rate
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            self._tokens = min(self._rate, self._tokens + (now - self._last) * self._rate)
            self._last = now
            if self._tokens < 1.0:
                wait = (1.0 - self._tokens) / self._rate
                time.sleep(wait)
                self._tokens = 0.0
            else:
                self._tokens -= 1.0


# ============ EdgarClient ============

class EdgarClient:
    """CIK lookup + companyfacts fetch, with rate limiting and disk caching.

    Never raises: every network/parse failure returns ``None`` so callers
    can degrade to the next fallback (yfinance) rather than crash.
    """

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = Path(cache_dir) if cache_dir is not None else _CACHE_DIR
        self._bucket = _TokenBucket()
        self._ticker_to_cik: Optional[Dict[str, int]] = None
        self._ticker_map_loaded_at = 0.0
        self._ticker_map_failed_at: Optional[float] = None
        # v15.1: one download at a time (a dashboard warm-up and a first
        # lookup share it); a stale map is served while a refresh runs.
        self._ticker_map_lock = threading.Lock()
        self._ticker_map_refreshing = False
        self._contact_email = self._resolve_contact_email()
        self._filing_doc_cache: Dict[tuple, str] = {}
        self._entities: Dict[str, List[Dict[str, Any]]] = {}

    @staticmethod
    def _resolve_contact_email() -> str:
        email = os.environ.get("AUGUR_EDGAR_CONTACT_EMAIL", "").strip()
        if email:
            return email
        logger.warning(
            "AUGUR_EDGAR_CONTACT_EMAIL is not set — using a placeholder contact "
            "email in the SEC EDGAR User-Agent header. SEC's fair-use policy "
            "requires a real, reachable contact; sustained use of the "
            "placeholder risks your IP being rate-limited or blocked. Set "
            "this environment variable to your real email address."
        )
        return _DEFAULT_CONTACT_EMAIL

    def _user_agent(self) -> str:
        return f"augur-agents ({self._contact_email})"

    def _http_get_bytes(self, url: str) -> Optional[bytes]:
        """GET ``url`` with rate limiting, the User-Agent and gzip; ``None`` on failure.

        One retry on a transient network error (EDGAR is a first-party REST
        API, not the flaky scraped-internals yfinance path pit_fundamentals
        had to defend against with 3 retries — one is enough here).

        Asks for gzip: EDGAR compresses JSON and HTML ~14-20x (AAPL's
        companyfacts is 3.9 MB raw, 0.28 MB gzipped; MSFT's 10-K 8.6 MB).
        A server that ignores the header answers uncompressed, which is
        read as is.
        """
        self._bucket.acquire()
        req = urllib.request.Request(url, headers={"User-Agent": self._user_agent(),
                                                   "Accept-Encoding": "gzip"})
        for attempt in range(2):
            try:
                with urllib.request.urlopen(req, timeout=_HTTP_TIMEOUT) as resp:  # noqa: S310
                    body = resp.read()
                    headers = getattr(resp, "headers", None) or {}
                    if str(headers.get("Content-Encoding") or "").lower() == "gzip":
                        body = gzip.decompress(body)
                    return body
            except urllib.error.HTTPError as exc:
                # 4xx (unknown CIK, bad request) won't succeed on retry.
                logger.debug("EDGAR HTTP error for %s: %s", url, exc)
                return None
            except Exception as exc:
                logger.debug("EDGAR request failed for %s (attempt %d/2): %s", url, attempt + 1, exc)
                if attempt == 0:
                    continue
                return None
        return None

    def _http_get_json(self, url: str) -> Optional[Any]:
        """GET ``url`` and parse as JSON (gzip-compressed on the wire).
        Separated for easy test mocking."""
        body = self._http_get_bytes(url)
        if body is None:
            return None
        try:
            return json.loads(body.decode("utf-8"))
        except Exception as exc:
            logger.debug("EDGAR response for %s is not JSON: %s", url, exc)
            return None

    # ---- CIK mapping ----

    def _ticker_map_cache_path(self) -> Path:
        return self._cache_dir / "company_tickers.json"

    def _load_ticker_map(self) -> Dict[str, int]:
        """Ticker -> CIK map: memory, then the disk cache, then SEC.

        Fresh (younger than ``_TICKER_MAP_TTL_SECONDS``) in memory or on
        disk: returned as is. v15.1: a stale map (memory or disk) is
        returned at once and refreshed on a background thread, so only a
        process with no map at all waits for the download (``get_cik``
        still waits for the refresh when the ticker is missing from a stale
        map: a new listing is not reported as "no CIK").

        A failed download (no usable cache either) is not memoised: this
        call returns the previous map, or ``{}``, and the download is
        retried after ``_TICKER_MAP_RETRY_SECONDS``, so one network blip
        does not leave every US ticker without a CIK for the rest of a
        long-lived process.
        """
        now = time.time()
        if self._ticker_to_cik is not None and not self._ticker_map_stale(now):
            return self._ticker_to_cik
        disk = (self._read_ticker_map_cache()
                if self._ticker_to_cik is None or self._ticker_map_cache_mtime() > self._ticker_map_loaded_at
                else None)
        if disk is not None:
            # First load, or another process refreshed the file.
            raw, mtime = disk
            self._set_ticker_map(raw, mtime)
            if not self._ticker_map_stale(now):
                return self._ticker_to_cik  # type: ignore[return-value]
        if self._ticker_to_cik is not None:
            # Stale: serve it, refresh in the background.
            self._refresh_ticker_map_async()
            return self._ticker_to_cik
        return self._refresh_ticker_map()

    def _ticker_map_stale(self, now: Optional[float] = None) -> bool:
        now = time.time() if now is None else now
        return now - self._ticker_map_loaded_at >= _TICKER_MAP_TTL_SECONDS

    def _ticker_map_cache_mtime(self) -> float:
        try:
            return self._ticker_map_cache_path().stat().st_mtime
        except OSError:
            return 0.0

    def _read_ticker_map_cache(self) -> Optional[Tuple[Dict[str, Any], float]]:
        path = self._ticker_map_cache_path()
        try:
            if not path.exists():
                return None
            mtime = path.stat().st_mtime
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            logger.debug("EDGAR ticker map cache unreadable", exc_info=True)
            return None
        return (raw, mtime) if isinstance(raw, dict) else None

    def _refresh_ticker_map(self) -> Dict[str, int]:
        """Download the map now (single flight: a caller arriving while a
        download runs waits for it instead of starting another)."""
        with self._ticker_map_lock:
            now = time.time()
            if self._ticker_to_cik is not None and not self._ticker_map_stale(now):
                return self._ticker_to_cik  # someone else just refreshed it
            if (self._ticker_map_failed_at is not None
                    and now - self._ticker_map_failed_at < _TICKER_MAP_RETRY_SECONDS):
                return self._ticker_to_cik or {}
            raw = self._http_get_json(_TICKER_MAP_URL)
            if not isinstance(raw, dict):
                # Keep whatever map we have (stale beats none); retry later.
                self._ticker_map_failed_at = now
                return self._ticker_to_cik or {}
            self._write_ticker_map_cache(raw)
            return self._set_ticker_map(raw, now)

    def _refresh_ticker_map_async(self) -> None:
        """Start one background refresh unless one is running or the last
        attempt failed less than ``_TICKER_MAP_RETRY_SECONDS`` ago."""
        now = time.time()
        if (self._ticker_map_failed_at is not None
                and now - self._ticker_map_failed_at < _TICKER_MAP_RETRY_SECONDS):
            return
        with self._ticker_map_lock:
            if self._ticker_map_refreshing:
                return
            self._ticker_map_refreshing = True

        def run() -> None:
            try:
                self._refresh_ticker_map()
            except Exception:
                logger.debug("EDGAR ticker map background refresh failed", exc_info=True)
            finally:
                self._ticker_map_refreshing = False

        _spawn_background(run, "augur-sec-ticker-map")

    def _write_ticker_map_cache(self, raw: Dict[str, Any]) -> None:
        """Atomic write (temp file + rename): a reader in another process
        never sees half a file."""
        path = self._ticker_map_cache_path()
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            tmp.write_text(json.dumps(raw), encoding="utf-8")
            os.replace(tmp, path)
        except Exception:
            logger.debug("failed to persist EDGAR ticker map cache", exc_info=True)

    def _set_ticker_map(self, raw: Dict[str, Any], now: float) -> Dict[str, int]:
        self._ticker_to_cik = {
            v["ticker"].upper(): int(v["cik_str"])
            for v in raw.values()
            if isinstance(v, dict) and v.get("ticker") and v.get("cik_str") is not None
        }
        self._ticker_map_loaded_at = now
        self._ticker_map_failed_at = None
        return self._ticker_to_cik

    def get_cik(self, ticker: str) -> Optional[int]:
        """Return the CIK for ``ticker``, or ``None`` if not found (e.g. a
        non-US ticker with no SEC filings). A ticker missing from a stale
        map waits for the refreshed map (v15.1)."""
        try:
            t = ticker.strip().upper()
            cik = self._load_ticker_map().get(t)
            if cik is None and self._ticker_to_cik is not None and self._ticker_map_stale():
                cik = self._refresh_ticker_map().get(t)
            return cik
        except Exception:
            return None

    # ---- entities (mapped CIK + predecessors) ----

    def get_entities(self, ticker: str) -> List[Dict[str, Any]]:
        """SEC entities whose filings belong to ``ticker``, mapped one first.

        ``[{"cik", "name", "role": "mapped"}, {"cik", "name",
        "role": "predecessor", "via": "joint_filing" | "override"}, ...]``;
        empty when the ticker has no CIK. A predecessor is a CIK without a
        ticker that is listed in ``_PREDECESSOR_OVERRIDES``, or -- searched
        only while the mapped entity has no 10-K in its recent filings --
        that filed a 10-K/10-Q jointly with it and has 10-Ks of its own.
        Cached per client.
        """
        t = (ticker or "").strip().upper()
        if t in self._entities:
            return [dict(e) for e in self._entities[t]]
        cik = self.get_cik(t)
        if cik is None:
            return []
        subs = self.get_submissions(cik)
        subs = subs if isinstance(subs, dict) else {}
        out: List[Dict[str, Any]] = [{"cik": cik, "name": str(subs.get("name") or ""), "role": "mapped"}]
        try:
            for pred_cik, name, via in self._find_predecessors(t, cik, subs):
                out.append({"cik": pred_cik, "name": name, "role": "predecessor", "via": via})
        except Exception:
            logger.debug("EDGAR predecessor search failed for %s", t, exc_info=True)
        if len(out) > 1:
            logger.info("EDGAR: %s maps to CIK %s; also using predecessor(s) %s", t, cik,
                        ", ".join(f"{e['name']} (CIK {e['cik']}, {e['via']})" for e in out[1:]))
        self._entities[t] = out
        return [dict(e) for e in out]

    def _find_predecessors(self, ticker: str, cik: int, subs: Dict[str, Any]) -> List[Tuple[int, str, str]]:
        recent = _recent_table(subs)
        mapped_10k = [d for f, d in zip(recent.get("form", []), recent.get("filingDate", []))
                      if f == "10-K"]
        first_mapped_10k = min(mapped_10k) if mapped_10k else None

        candidates: Dict[int, Tuple[str, str]] = {}
        # Search joint filings only when the mapped entity has no 10-K of its
        # own in its recent filings; ordinary filers cost no extra requests.
        search = first_mapped_10k is None
        for form, accn in zip(recent.get("form", []) if search else [],
                              recent.get("accessionNumber", []) if search else []):
            if form not in _PERIODIC_FORMS:
                continue
            try:
                prefix = int(str(accn).split("-")[0])
            except (TypeError, ValueError):
                continue
            if prefix != cik and prefix not in candidates:
                candidates[prefix] = (str(accn), "joint_filing")
            if len(candidates) >= _MAX_PREDECESSOR_CANDIDATES:
                break
        for pred in _PREDECESSOR_OVERRIDES.get(ticker, ()):
            if pred != cik:
                candidates.setdefault(pred, ("", "override"))

        found: List[Tuple[int, str, str]] = []
        for pred, (accn, via) in candidates.items():
            other = self.get_submissions(pred)
            if not isinstance(other, dict):
                continue
            orecent = _recent_table(other)
            if via == "joint_filing" and accn not in orecent.get("accessionNumber", []):
                continue  # e.g. a filing agent's CIK, not a co-registrant
            if other.get("tickers"):
                continue  # still a listed company in its own right (parent / subsidiary)
            tenk = [d for f, d in zip(orecent.get("form", []), orecent.get("filingDate", []))
                    if f == "10-K"]
            if via == "joint_filing":
                if not tenk:
                    continue
                # Successor, not co-filer: every predecessor 10-K came before
                # the mapped entity's first one (combined utility filings, where
                # parent and subsidiaries file 10-Ks every year, fail this).
                if first_mapped_10k is not None and max(tenk) >= first_mapped_10k:
                    continue
            found.append((pred, str(other.get("name") or ""), via))
        return found

    # ---- companyfacts ----

    def _companyfacts_cache_path(self, ticker: str) -> Path:
        return self._cache_dir / f"companyfacts_{ticker.strip().upper()}.json"

    def get_company_facts(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Return the ``companyfacts`` payload for ``ticker`` (cached to
        disk, refreshed after ``_COMPANYFACTS_TTL_SECONDS``). ``None`` if
        the ticker has no CIK or the fetch fails with nothing cached to
        fall back to.

        When the ticker has predecessor entities (``get_entities``), their
        facts are merged in: records the mapped entity does not have are
        appended with ``augur_cik`` set to the predecessor's CIK, and the
        payload gets ``augur_entities``. Otherwise the payload is SEC's,
        unchanged."""
        data = self._mapped_company_facts(ticker)
        t = (ticker or "").strip().upper()
        if self.get_cik(t) is None:
            return data
        # Only when the mapped entity has no annual 10-K facts (or the ticker
        # is in the override table): ordinary tickers make no extra requests
        # and get SEC's payload unchanged.
        if t not in _PREDECESSOR_OVERRIDES and _has_annual_10k(data):
            return data
        entities = self.get_entities(t)
        preds = [e for e in entities if e.get("role") == "predecessor"]
        if not preds:
            return data
        extra = []
        for e in preds:
            facts = self._company_facts_for_cik(e["cik"])
            if isinstance(facts, dict) and isinstance(facts.get("facts"), dict):
                extra.append((e["cik"], facts))
        if not extra:
            return data
        merged = _merge_company_facts(data, extra)
        merged["augur_entities"] = entities
        return merged

    def _company_facts_for_cik(self, cik: int) -> Optional[Dict[str, Any]]:
        path = self._cache_dir / f"companyfacts_CIK{int(cik)}.json"
        if path.exists():
            try:
                if time.time() - path.stat().st_mtime < _COMPANYFACTS_TTL_SECONDS:
                    return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("EDGAR companyfacts cache unreadable for CIK %s", cik, exc_info=True)
        data = self._http_get_json(_COMPANYFACTS_URL.format(cik=int(cik)))
        if data is None:
            if path.exists():
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    return None
            return None
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        except Exception:
            logger.debug("failed to persist EDGAR companyfacts cache for CIK %s", cik, exc_info=True)
        return data

    def _mapped_company_facts(self, ticker: str) -> Optional[Dict[str, Any]]:
        path = self._companyfacts_cache_path(ticker)
        if path.exists():
            try:
                age = time.time() - path.stat().st_mtime
                if age < _COMPANYFACTS_TTL_SECONDS:
                    return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("EDGAR companyfacts cache unreadable for %s, refetching", ticker, exc_info=True)

        cik = self.get_cik(ticker)
        if cik is None:
            return None

        data = self._http_get_json(_COMPANYFACTS_URL.format(cik=cik))
        if data is None:
            # Serve a stale cache rather than nothing if the refresh failed.
            if path.exists():
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    return None
            return None

        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        except Exception:
            logger.debug("failed to persist EDGAR companyfacts cache for %s", ticker, exc_info=True)

        return data

    # ---- submissions (filing index) + raw filing documents ----
    # Shared by every phase that needs to enumerate a company's filings by
    # form type (Phase 2: Form 4 insider trading; Phase 3: 13F institutional
    # holdings, keyed off the *filer's* own submissions instead of the
    # issuer's) -- see the spec's "all four phases share EdgarClient"
    # architecture note.

    def _http_get_text(self, url: str) -> Optional[str]:
        """GET ``url`` and return raw text (for non-JSON documents like
        Form 4 XML and 10-K HTML). Same rate limiting / retry / User-Agent /
        gzip as ``_http_get_json``, just skips the JSON parse. Uncompressed,
        one MSFT 10-K took 60-130 s to download."""
        body = self._http_get_bytes(url)
        return None if body is None else body.decode("utf-8", errors="replace")

    def _submissions_cache_path(self, cik: int) -> Path:
        return self._cache_dir / f"submissions_{cik}.json"

    def get_submissions(self, cik: int) -> Optional[Dict[str, Any]]:
        """Return the raw ``submissions`` payload for a CIK (recent filing
        index — accession numbers, form types, filing dates). Cached to
        disk with the same TTL as companyfacts, since new filings appear
        at most a few times a year for most companies but can appear daily
        for an actively-traded insider."""
        path = self._submissions_cache_path(cik)
        if path.exists():
            try:
                age = time.time() - path.stat().st_mtime
                if age < _COMPANYFACTS_TTL_SECONDS:
                    return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                logger.debug("EDGAR submissions cache unreadable for CIK %s, refetching", cik, exc_info=True)

        data = self._http_get_json(_SUBMISSIONS_URL.format(cik=cik))
        if data is None:
            if path.exists():
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except Exception:
                    return None
            return None

        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        except Exception:
            logger.debug("failed to persist EDGAR submissions cache for CIK %s", cik, exc_info=True)

        return data

    def get_filing_document(self, cik: int, accession_number: str, filename: str) -> Optional[str]:
        """Fetch a single raw document from a filing's directory (e.g. a
        Form 4's ``form4.xml``). In-memory only (not disk-cached): filed
        documents are small and immutable once filed, but a disk cache
        keyed by every (cik, accession, filename) triple would create many
        tiny files for comparatively little benefit versus just relying on
        the rate limiter -- this may be revisited if a backtest replay
        profile shows it's a real bottleneck."""
        accn_nodash = accession_number.replace("-", "")
        cache_key = (cik, accession_number, filename)
        if cache_key in self._filing_doc_cache:
            return self._filing_doc_cache[cache_key]
        url = _FILING_DOC_URL.format(cik=cik, accn_nodash=accn_nodash, filename=filename)
        text = self._http_get_text(url)
        if text is not None:
            self._filing_doc_cache[cache_key] = text
        return text

    def get_submissions_page(self, name: str) -> Optional[Dict[str, Any]]:
        """Return an older page of a company's filing index.

        ``get_submissions`` only holds the ~1000 most recent filings; for a
        heavy filer (JPM files 8-Ks and prospectus supplements daily) the
        previous 10-K has already rolled off. Older filings sit in
        ``filings.files[].name`` pages with the same columns as
        ``filings.recent``. Not cached: rarely needed and fetched once.
        """
        if not re.fullmatch(r"CIK\d{10}-submissions-\d{3}\.json", name or ""):
            return None
        return self._http_get_json(_SUBMISSIONS_PAGE_URL.format(name=name))

    def get_filing_index(self, cik: int, accession_number: str) -> Optional[List[str]]:
        """Return the list of document filenames in a filing's directory
        (via its ``index.json``). Needed because the raw document filename
        is not predictable across filings/filers -- confirmed against real
        13F-HR data: the same issuer's holdings table is named
        ``form13fInfoTable.xml`` in one year's filing and a filer-generated
        numeric name (e.g. ``53405.xml``) in another. In-memory cached
        (same reasoning as ``get_filing_document``)."""
        accn_nodash = accession_number.replace("-", "")
        cache_key = (cik, accession_number, "__index__")
        if cache_key in self._filing_doc_cache:
            cached = self._filing_doc_cache[cache_key]
            return json.loads(cached) if cached else None
        url = _FILING_INDEX_URL.format(cik=cik, accn_nodash=accn_nodash)
        data = self._http_get_json(url)
        if data is None:
            return None
        try:
            names = [item["name"] for item in data["directory"]["item"]]
        except (KeyError, TypeError):
            return None
        self._filing_doc_cache[cache_key] = json.dumps(names)
        return names


def _has_annual_10k(facts: Any) -> bool:
    try:
        ns = facts["facts"]["us-gaap"]
    except (KeyError, TypeError):
        return False
    tags = _CONCEPT_TAGS["net_income"] + _CONCEPT_TAGS["revenue"]
    return bool(_annual_records({"us-gaap": ns}, tags))


def _recent_table(submissions: Any) -> Dict[str, Any]:
    try:
        recent = submissions["filings"]["recent"]
    except (KeyError, TypeError):
        return {}
    return recent if isinstance(recent, dict) else {}


def _merge_company_facts(primary: Optional[Dict[str, Any]],
                         extra: List[Tuple[int, Dict[str, Any]]]) -> Dict[str, Any]:
    """Union of companyfacts payloads: ``primary`` first, then each
    predecessor's records that ``primary`` lacks (same accession, period and
    value count as the same record), tagged ``augur_cik``."""
    base = primary if isinstance(primary, dict) else {}
    out: Dict[str, Any] = {k: v for k, v in base.items() if k != "facts"}
    if not out and extra:
        out = {k: v for k, v in extra[0][1].items() if k != "facts"}
    facts: Dict[str, Any] = {}
    seen: Dict[Tuple[str, str, str], set] = {}

    def _key(r: Dict[str, Any]) -> tuple:
        return (r.get("accn"), r.get("start"), r.get("end"), r.get("val"), r.get("form"), r.get("fp"))

    sources = [(None, base)] + list(extra)
    for src_cik, payload in sources:
        for ns, concepts in (payload.get("facts") or {}).items():
            if not isinstance(concepts, dict):
                continue
            dst_ns = facts.setdefault(ns, {})
            for tag, concept in concepts.items():
                if not isinstance(concept, dict):
                    continue
                dst = dst_ns.setdefault(tag, {k: v for k, v in concept.items() if k != "units"})
                units = dst.setdefault("units", {})
                for unit, records in (concept.get("units") or {}).items():
                    lst = units.setdefault(unit, [])
                    keys = seen.setdefault((ns, tag, unit), set())
                    for r in records or []:
                        k = _key(r)
                        if k in keys:
                            continue
                        keys.add(k)
                        lst.append(r if src_cik is None else {**r, "augur_cik": src_cik})
    out["facts"] = facts
    return out


def sec_entities(client: Any, ticker: str) -> List[Dict[str, Any]]:
    """``client.get_entities(ticker)`` when the client has it, else just the
    mapped CIK (test doubles and older clients)."""
    getter = getattr(type(client), "get_entities", None)
    if getter is not None:
        try:
            ents = client.get_entities(ticker)
            if isinstance(ents, list):
                return ents
        except Exception:
            logger.debug("EDGAR entity lookup failed for %s", ticker, exc_info=True)
    cik = client.get_cik(ticker)
    return [] if cik is None else [{"cik": cik, "name": "", "role": "mapped"}]


def merged_submissions(client: Any, ticker: str) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """The mapped entity's submissions with its predecessors' recent filings
    merged in (newest first, deduplicated by accession), plus the entity
    list. With predecessors, ``filings.recent`` gets an ``augur_cik`` column
    naming the CIK each filing is fetched under; without, the payload is
    returned unchanged."""
    ents = sec_entities(client, ticker)
    if not ents:
        return None, []
    base = client.get_submissions(ents[0]["cik"])
    if not isinstance(base, dict) or len(ents) == 1:
        return (base if isinstance(base, dict) else None), ents
    cols = ("accessionNumber", "filingDate", "form", "primaryDocument")
    rows: List[Dict[str, Any]] = []
    seen: set = set()
    for e in ents:
        subs = base if e is ents[0] else client.get_submissions(e["cik"])
        recent = _recent_table(subs)
        n = len(recent.get("accessionNumber", []))
        for i in range(n):
            accn = recent["accessionNumber"][i]
            if accn in seen:
                continue
            seen.add(accn)
            row: Dict[str, Any] = {}
            for c in set(recent) | set(cols):
                col = recent.get(c) or []
                row[c] = col[i] if i < len(col) else None
            row["augur_cik"] = e["cik"]
            rows.append(row)
    rows.sort(key=lambda r: str(r.get("filingDate") or ""), reverse=True)
    keys = sorted({k for r in rows for k in r})
    merged_recent = {k: [r.get(k) for r in rows] for k in keys}
    out = dict(base)
    out["filings"] = dict(base.get("filings") or {})
    out["filings"]["recent"] = merged_recent
    out["augur_entities"] = ents
    return out, ents


def describe_entity(entity: Dict[str, Any], mapped: Optional[Dict[str, Any]] = None) -> str:
    """``"EXXON MOBIL CORP (CIK 34088), predecessor of ExxonMobil Holdings
    Corp (CIK 2115436)"``-style label for output."""
    label = f"{entity.get('name') or 'CIK'} (CIK {entity.get('cik')})"
    if entity.get("role") == "predecessor" and mapped:
        label += f", predecessor of {mapped.get('name') or 'the ticker'} (CIK {mapped.get('cik')})"
    return label


def _spawn_background(fn: Any, name: str) -> None:
    """Run ``fn`` on a daemon thread (patch point: tests run it inline)."""
    threading.Thread(target=fn, name=name, daemon=True).start()


def warm_ticker_map() -> None:
    """Load the SEC ticker map on a daemon thread (v15.1): called when the
    dashboard starts, so a first US lookup does not wait for the download.
    Never raises; a failure is retried by the next lookup."""
    client = _get_client()

    def run() -> None:
        try:
            client._load_ticker_map()
        except Exception:
            logger.debug("EDGAR ticker map warm-up failed", exc_info=True)

    _spawn_background(run, "augur-sec-warmup")


_client_lock = threading.Lock()
_client: Optional[EdgarClient] = None


def _get_client() -> EdgarClient:
    global _client
    with _client_lock:
        if _client is None:
            _client = EdgarClient()
        return _client


def reset_edgar_client() -> None:
    """Reset the module-level client singleton (for tests)."""
    global _client
    with _client_lock:
        _client = None


# ============ XBRL fact extraction ============

_MIN_ANNUAL_DURATION_DAYS = 300  # see _is_full_year_duration


def _is_full_year_duration(record: Dict[str, Any]) -> bool:
    """True if a duration-type record (has both ``start`` and ``end``)
    actually spans close to a full fiscal year, not a shorter period.

    Confirmed against real EDGAR data (NVDA FY2015 10-K, filed 2015-03-12):
    ``form="10-K", fp="FY"`` alone does NOT reliably mean "the annual
    figure" for duration concepts (revenue, net income, EPS, margins). The
    same 10-K also XBRL-tags supplementary Q4-only figures with the exact
    same ``form``/``fp`` combination — distinguishable only by ``start`` to
    ``end`` being ~90 days instead of ~365. Picking the wrong one silently
    produces a nonsense YoY comparison (confirmed: an unfiltered version of
    this function computed NVDA's FY2015-vs-Q3FY2015 "growth" as +282%,
    which is not a real year-over-year figure). Instant-type records (no
    ``start`` at all — balance sheet items) always pass, since they're
    inherently point-in-time and have no such ambiguity.
    """
    start = record.get("start")
    end = record.get("end")
    if not start:
        return True  # instant fact (balance sheet item) -- no duration to check
    try:
        days = (datetime.strptime(end, "%Y-%m-%d") - datetime.strptime(start, "%Y-%m-%d")).days
    except (TypeError, ValueError):
        return False
    return days >= _MIN_ANNUAL_DURATION_DAYS


def _annual_records(facts: Dict[str, Any], tag_family: List[str], namespace: str = "us-gaap") -> List[Dict[str, Any]]:
    """Merge annual (form=10-K, fp=FY, full-year duration) records for
    every tag in ``tag_family`` into one list, across every unit type
    present (concepts are normally single-unit, but this stays defensive)."""
    out: List[Dict[str, Any]] = []
    ns_facts = facts.get(namespace, {})
    for rank, tag in enumerate(tag_family):
        concept = ns_facts.get(tag)
        if not concept:
            continue
        for unit, unit_records in concept.get("units", {}).items():
            for r in unit_records:
                if (
                    r.get("form") == "10-K"
                    and r.get("fp") == "FY"
                    and r.get("end")
                    and r.get("filed")
                    and _is_full_year_duration(r)
                ):
                    # Copy, so the cached payload is not mutated; the rank
                    # keeps the family's tag preference for _record_as_of.
                    out.append({**r, "augur_tag_rank": rank, "augur_unit": unit})
    return out


def _record_currency(record: Optional[Dict[str, Any]]) -> Optional[str]:
    """ISO currency of a monetary companyfacts record, from its unit key
    (``"USD"``, ``"CAD"``, ``"TWD/shares"``); ``None`` for share counts,
    ``pure`` ratios or records without a unit."""
    if not record:
        return None
    head = str(record.get("augur_unit") or "").split("/")[0].strip()
    if len(head) == 3 and head.isalpha() and head.isupper():
        return head
    return None


# Fields whose value is in the statement currency (an amount, or a price
# over a per-share amount). Ratios of two figures from the same filing
# (ROE, margins, growth, debt ratio, current ratio) are currency-free, and
# market cap is the traded price times a share count.
_CURRENCY_FIELDS = ("pe", "pb", "ps", "fcf", "revenue")


def _available_periods(records: List[Dict[str, Any]], as_of: datetime) -> List[str]:
    """Return period-end date strings (sorted ascending) that are as-of
    available: the *earliest* filed date across every filing reporting that
    period must be <= as_of (restatement duplicates in later filings don't
    change when the period first became public)."""
    earliest_filed: Dict[str, str] = {}
    for r in records:
        end = r["end"]
        filed = r["filed"]
        if end not in earliest_filed or filed < earliest_filed[end]:
            earliest_filed[end] = filed

    as_of_str = as_of.strftime("%Y-%m-%d")
    periods = [end for end, filed in earliest_filed.items() if filed <= as_of_str]
    periods.sort()
    return periods


def _record_as_of(records: List[Dict[str, Any]], period_end: str,
                  as_of_str: str) -> Optional[Dict[str, Any]]:
    """The record for ``period_end`` that was public on ``as_of_str``: of
    the filings reporting the period on or before that day, the latest one
    (a later 10-K restates a prior year's per-share figures after a split,
    e.g. NVDA FY2024 diluted EPS 11.93 as filed 2024-02-21, 1.19 in the
    10-K filed 2025-02-26). Filings after ``as_of_str`` are never used.
    Within a tag family the first tag with such a record wins (NVDA reports
    both CommonStockSharesOutstanding and CommonStockSharesIssued in one
    filing)."""
    best: Optional[Dict[str, Any]] = None
    for r in records:
        if r.get("end") != period_end or r.get("filed", "") > as_of_str:
            continue
        try:
            v = float(r["val"])
        except (TypeError, ValueError, KeyError):
            continue
        if v != v:  # NaN
            continue
        if best is None:
            best = r
            continue
        rank, best_rank = r.get("augur_tag_rank", 0), best.get("augur_tag_rank", 0)
        if rank < best_rank or (rank == best_rank and r["filed"] > best["filed"]):
            best = r
    return best


def _value_at(records: List[Dict[str, Any]], period_end: str,
              as_of_str: Optional[str] = None) -> Optional[float]:
    """Value of :func:`_record_as_of` as of ``as_of_str``. Without it, the
    first record for the period in list order (usually the original filing;
    ``fetch_annual_financials`` reports figures as first filed)."""
    if as_of_str is not None:
        r = _record_as_of(records, period_end, as_of_str)
        return float(r["val"]) if r is not None else None
    for r in records:
        if r.get("end") == period_end:
            try:
                v = float(r["val"])
                if v == v:  # NaN check
                    return v
            except (TypeError, ValueError, KeyError):
                continue
    return None


_COVER_FORMS = ("10-K", "10-Q", "10-K/A", "10-Q/A")


def _derived_gross_profit(fact_data: Dict[str, Any], revenue_records: List[Dict[str, Any]],
                          period_end: str, as_of_str: str) -> Optional[float]:
    """Revenue minus cost of revenue for ``period_end``, as public on
    ``as_of_str``; ``None`` unless both are reported for the same period
    (same end and same start: never a 52-week cost against a 53-week
    revenue)."""
    rev = _record_as_of(revenue_records, period_end, as_of_str)
    cost = _record_as_of(_annual_records(fact_data, _COST_OF_REVENUE_TAGS), period_end, as_of_str)
    if rev is None or cost is None or rev.get("start") != cost.get("start"):
        return None
    revenue, cost_v = float(rev["val"]), float(cost["val"])
    if revenue <= 0 or cost_v < 0:
        return None
    return revenue - cost_v


def _derived_liabilities(fact_data: Dict[str, Any], period_end: str,
                         as_of_str: str) -> Optional[float]:
    """Total assets minus total equity at ``period_end``, as public on
    ``as_of_str``; ``None`` unless both are reported for that balance sheet
    date."""
    assets = _record_as_of(_annual_records(fact_data, _CONCEPT_TAGS["assets"]), period_end, as_of_str)
    equity = _record_as_of(_annual_records(fact_data, _TOTAL_EQUITY_TAGS), period_end, as_of_str)
    if assets is None or equity is None:
        return None
    assets_v, equity_v = float(assets["val"]), float(equity["val"])
    if assets_v <= 0 or equity_v > assets_v:
        return None
    return assets_v - equity_v


def _shares_as_of(fact_data: Dict[str, Any], period_end: str,
                  as_of_str: str) -> Optional[Dict[str, Any]]:
    """Shares outstanding public on ``as_of_str``, as a record (``val`` and
    ``filed``, for the split conversion).

    1. ``dei:EntityCommonStockSharesOutstanding`` from the cover page of the
       latest 10-K / 10-Q filed by then (what yfinance's market cap uses;
       KO 2026-10: 4.30B shares);
    2. the annual ``CommonStockSharesOutstanding`` balance;
    3. the annual weighted-average diluted share count (META has neither
       of the above in companyfacts).
    Shares *issued* are never used: they include treasury stock."""
    best: Optional[Dict[str, Any]] = None
    concept = fact_data.get("dei", {}).get("EntityCommonStockSharesOutstanding") or {}
    for unit_records in concept.get("units", {}).values():
        for r in unit_records:
            if r.get("form") not in _COVER_FORMS or not r.get("filed") or r["filed"] > as_of_str:
                continue
            try:
                v = float(r["val"])
            except (TypeError, ValueError, KeyError):
                continue
            if not v > 0:
                continue
            if best is None or (r["filed"], r.get("end", "")) > (best["filed"], best.get("end", "")):
                best = r
    # A cover figure older than the annual report would be stale.
    if best is not None and best["filed"] >= period_end:
        return best
    for family in ("shares_outstanding", "diluted_shares"):
        rec = _record_as_of(_annual_records(fact_data, _CONCEPT_TAGS[family]), period_end, as_of_str)
        if rec is not None:
            return rec
    return best


# ============ Stock splits ============
#
# SEC facts are per-share and share-count figures on the share basis of the
# day they were filed: a split after the period end but before the filing is
# already reflected (WMT: FY ending 2024-01-31, 3:1 split 2024-02-26, 10-K
# filed 2024-03-15 reports diluted EPS 1.91 = post-split), a split after the
# filing is not (NVDA: 10-K filed 2024-02-21 reports EPS 11.93; 10:1 split
# 2024-06-10). Valuation ratios divide the price actually traded on the
# as-of day, so a figure filed on F is converted by the splits with an
# ex-date in (F, as_of]. See docs/SPLIT_ADJUSTED_FUNDAMENTALS.md.

_SPLITS_TTL_SECONDS = 24 * 3600
_SPLITS_FAILURE_TTL_SECONDS = 600
_splits_lock = threading.Lock()
_splits_memo: Dict[str, Tuple[float, Optional[List[Tuple[str, float]]]]] = {}
_unadjusted_memo: Dict[Tuple[str, str], Tuple[float, Optional[Dict[str, float]]]] = {}
_UNADJUSTED_TTL_SECONDS = 3600


def _fetch_split_history_remote(ticker: str) -> Optional[List[Tuple[str, float]]]:
    """Yahoo's split events ``[(ex_date, ratio)]`` (ratio = new shares per
    old share; 0.125 for a 1:8 reverse split); ``[]`` when there are none,
    ``None`` when the lookup failed."""
    try:
        from augur.data import _get_yfinance

        tk = _get_yfinance().Ticker(ticker)
        splits = tk.splits
        # yfinance 1.7 gives None (not an exception) when the lookup fails,
        # and an empty series may also mean "nothing fetched": only trust
        # "no splits" when the same source returns price history.
        if splits is None or not hasattr(splits, "items"):
            return None
        out = []
        for idx, ratio in splits.items():
            r = float(ratio)
            if r > 0 and r == r:
                out.append((idx.strftime("%Y-%m-%d"), r))
        if not out:
            hist = tk.history(period="5d")
            if hist is None or getattr(hist, "empty", True):
                return None
        return sorted(out)
    except Exception:
        logger.debug("split history unavailable for %s", ticker, exc_info=True)
        return None


def fetch_split_history(ticker: str) -> Optional[List[Tuple[str, float]]]:
    """Cached :func:`_fetch_split_history_remote` (disk for a day, failures
    in-process for 10 minutes so a replay does not retry every day)."""
    t = (ticker or "").strip().upper()
    now = time.time()
    with _splits_lock:
        hit = _splits_memo.get(t)
    if hit is not None:
        ts, val = hit
        ttl = _SPLITS_TTL_SECONDS if val is not None else _SPLITS_FAILURE_TTL_SECONDS
        if now - ts < ttl:
            return val
    path = _get_client()._cache_dir / f"splits_{t}.json"
    val: Optional[List[Tuple[str, float]]] = None
    try:
        if now - path.stat().st_mtime < _SPLITS_TTL_SECONDS:
            val = [(str(d), float(r)) for d, r in json.loads(path.read_text(encoding="utf-8"))]
    except (OSError, ValueError, TypeError):
        val = None
    if val is None:
        val = _fetch_split_history_remote(t)
        if val is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(val), encoding="utf-8")
            except OSError:
                pass
    with _splits_lock:
        _splits_memo[t] = (now, val)
    return val


def _is_share_split(ratio: float) -> bool:
    """True for a real change in the share count (2:1, 3:2, 1:8...).

    Yahoo also lists spin-offs as fractional "splits" that only rescale its
    price history (GE 1.281 on 2023-01-04 for GE HealthCare, 1.253 on
    2024-04-02 for GE Vernova; PFE 1.054, MRK 1.048, HON 1.061): the
    company's share count did not change, so SEC share figures must not be
    rescaled by them. A real split is a ratio of small integers."""
    if ratio <= 0 or abs(ratio - 1.0) < 1e-9:
        return False
    x = ratio if ratio >= 1 else 1.0 / ratio
    return any(abs(x * q - round(x * q)) < 5e-3 for q in (1, 2, 3, 4))


def _share_split_factor(splits: List[Tuple[str, float]], after: str, upto: str) -> float:
    """Product of real share splits with an ex-date in ``(after, upto]``."""
    k = 1.0
    for d, r in splits:
        if after < d <= upto and _is_share_split(r):
            k *= r
    return k


def _fetch_unadjusted_closes_remote(ticker: str, period: str) -> Optional[Dict[str, float]]:
    """Yahoo closes with ``auto_adjust=False``: not adjusted for dividends,
    but still on today's split basis (Yahoo rescales ``Close`` for splits
    and spin-offs). ``None`` on failure."""
    try:
        from augur.data import _get_yfinance

        hist = _get_yfinance().Ticker(ticker).history(period=period, auto_adjust=False)
        if hist is None or hist.empty:
            return None
        out = {}
        for idx, row in hist.iterrows():
            c = float(row.get("Close", 0) or 0)
            if c > 0 and c == c:
                out[idx.strftime("%Y-%m-%d")] = c
        return out or None
    except Exception:
        logger.debug("unadjusted closes unavailable for %s", ticker, exc_info=True)
        return None


def traded_prices(ticker: str, bars: List[Dict[str, Any]], period: str) -> Dict[str, float]:
    """The price each bar's day actually traded at, for valuation ratios.

    ``bars`` come from ``augur.data.fetch_history`` (yfinance
    ``auto_adjust=True``): split- and dividend-adjusted to today, right for
    returns and technicals but not for P/E or market cap against SEC
    figures. NVDA closed at 1208.88 on 2024-06-07; Yahoo's history shows
    120.89 (``Close``) or 120.35 (adjusted), and KO two years back is 5%
    below its traded close after dividend adjustment.

    Each day's close without dividend adjustment (falling back to the
    adjusted bar when that lookup fails), times every Yahoo split ratio with
    an ex-date after that day. Days are omitted when the split history is
    unknown: no price is better than one that may be 10x off."""
    splits = fetch_split_history(ticker)
    if splits is None:
        return {}
    key = ((ticker or "").strip().upper(), period)
    now = time.time()
    with _splits_lock:
        hit = _unadjusted_memo.get(key)
    if hit is not None and now - hit[0] < _UNADJUSTED_TTL_SECONDS:
        raw = hit[1]
    else:
        raw = _fetch_unadjusted_closes_remote(key[0], period)
        with _splits_lock:
            _unadjusted_memo[key] = (now, raw)
    out: Dict[str, float] = {}
    for bar in bars:
        d = bar.get("date")
        c = (raw or {}).get(d) or bar.get("close")
        if not d or not c or c <= 0:
            continue
        k = 1.0
        for sd, r in splits:
            if sd > d:
                k *= r
        out[d] = float(c) * k
    return out


def reset_split_caches() -> None:
    """Clear the in-process split / unadjusted-close caches (for tests)."""
    with _splits_lock:
        _splits_memo.clear()
        _unadjusted_memo.clear()


# ============ Public API ============

def fetch_edgar_fundamentals(
    ticker: str,
    as_of_date: str,
    price: Optional[float] = None,
) -> Dict[str, Any]:
    """Return point-in-time fundamentals for ``ticker`` as of ``as_of_date``,
    sourced from real SEC EDGAR filing dates.

    Same contract as the ``pit_fundamentals.fetch_pit_fundamentals`` it
    supersedes:

    Args:
        ticker: stock symbol.
        as_of_date: ``"YYYY-MM-DD"`` — the day being evaluated.
        price: closing price near ``as_of_date``. If ``None``, fetched
            internally via ``augur.data.fetch_history``.

    Returns:
        ``{"insufficient": True}`` if no 10-K annual period is as-of
        available yet, or the ticker has no SEC CIK (non-US ticker, or a US
        entity that doesn't file XBRL-tagged 10-Ks). Otherwise a dict with
        whatever subset of ``pe/pb/roe/gross_margins/operating_margins/
        revenue_growth/earnings_growth/debt_ratio/market_cap/fcf/
        current_ratio/revenue/ps/roa/quick_ratio`` could be
        computed — fields that couldn't be computed because a required
        concept was absent are left at 0, never raised. When the filing's
        statements are not in USD (v15.1), ``reporting_currency`` holds the
        currency code(s), and pe/pb/ps/fcf/revenue are 0 (listed in
        ``currency_withheld``) instead of a foreign-currency figure read as
        USD.

    Never raises: any unexpected exception is swallowed and treated as
    "insufficient" so a single bad ticker/date can't crash a backtest loop
    or a live analysis request.
    """
    try:
        as_of = datetime.strptime(as_of_date, "%Y-%m-%d")
    except (TypeError, ValueError):
        return {"insufficient": True}

    try:
        client = _get_client()
        facts = client.get_company_facts(ticker)
        if not facts or "facts" not in facts:
            return {"insufficient": True}
        fact_data = facts["facts"]

        net_income_records = _annual_records(fact_data, _CONCEPT_TAGS["net_income"])
        anchor_records = net_income_records
        if not anchor_records:
            anchor_records = _annual_records(fact_data, _CONCEPT_TAGS["revenue"])
        periods = _available_periods(anchor_records, as_of)
        if not periods:
            return {"insufficient": True}

        period_end = periods[-1]  # most recent as-of-available fiscal year-end

        if price is None:
            price = _fetch_price_near(ticker, as_of_date)
        if price is None or price <= 0:
            return {"insufficient": True}

        as_of_str = as_of.strftime("%Y-%m-%d")
        revenue_records = _annual_records(fact_data, _CONCEPT_TAGS["revenue"])
        equity_records = _annual_records(fact_data, _CONCEPT_TAGS["stockholders_equity"])
        assets_records = _annual_records(fact_data, _CONCEPT_TAGS["assets"])
        liabilities_records = _annual_records(fact_data, _CONCEPT_TAGS["liabilities"])
        gross_profit_records = _annual_records(fact_data, _CONCEPT_TAGS["gross_profit"])
        operating_income_records = _annual_records(fact_data, _CONCEPT_TAGS["operating_income"])
        eps_records = _annual_records(fact_data, _CONCEPT_TAGS["diluted_eps"])
        ocf_records = _annual_records(fact_data, _CONCEPT_TAGS["operating_cash_flow"])
        capex_records = _annual_records(fact_data, _CONCEPT_TAGS["capex"])
        cur_assets_records = _annual_records(fact_data, _CONCEPT_TAGS["assets_current"])
        cur_liab_records = _annual_records(fact_data, _CONCEPT_TAGS["liabilities_current"])
        inventory_records = _annual_records(fact_data, _INVENTORY_TAGS)

        def value(records: List[Dict[str, Any]], end: str) -> Optional[float]:
            return _value_at(records, end, as_of_str)

        # Fields computed from a derived input rather than a tagged one.
        derived: Dict[str, str] = {}

        net_income = value(net_income_records, period_end)
        total_revenue = value(revenue_records, period_end)
        stockholders_equity = value(equity_records, period_end)
        total_assets = value(assets_records, period_end)
        total_liabilities = value(liabilities_records, period_end)
        gross_profit = value(gross_profit_records, period_end)
        operating_income = value(operating_income_records, period_end)
        eps_rec = _record_as_of(eps_records, period_end, as_of_str)
        shares_rec = _shares_as_of(fact_data, period_end, as_of_str)
        operating_cash_flow = value(ocf_records, period_end)
        capex = value(capex_records, period_end)
        assets_current = value(cur_assets_records, period_end)
        liabilities_current = value(cur_liab_records, period_end)
        inventory = value(inventory_records, period_end)

        if gross_profit is None:
            gross_profit = _derived_gross_profit(fact_data, revenue_records, period_end, as_of_str)
            if gross_profit is not None:
                derived["gross_margins"] = "revenue - cost_of_revenue"
        if total_liabilities is None:
            total_liabilities = _derived_liabilities(fact_data, period_end, as_of_str)
            if total_liabilities is not None:
                derived["debt_ratio"] = "assets - total_equity"

        # Per-share and share-count figures onto the share basis of the
        # traded ``price`` (see "Stock splits" above). With the split history
        # unknown they are left out (0 = not computed) rather than risking a
        # 10x error.
        diluted_eps: Optional[float] = None
        shares_outstanding: Optional[float] = None
        if eps_rec is not None or shares_rec is not None:
            splits = fetch_split_history(ticker)
            if splits is None:
                logger.warning("edgar_fundamentals: split history unknown for %s; "
                               "P/E, P/B and market cap not computed", ticker)
            else:
                if eps_rec is not None:
                    diluted_eps = float(eps_rec["val"]) / _share_split_factor(
                        splits, eps_rec["filed"], as_of_str)
                if shares_rec is not None:
                    shares_outstanding = float(shares_rec["val"]) * _share_split_factor(
                        splits, shares_rec["filed"], as_of_str)

        result: Dict[str, Any] = {}

        # --- EPS / PE ---
        if diluted_eps is None and net_income is not None and shares_outstanding and shares_outstanding > 0:
            diluted_eps = net_income / shares_outstanding
        result["pe"] = price / diluted_eps if diluted_eps and diluted_eps > 0 else 0.0

        # --- Book value / PB ---
        book_value_per_share = None
        if stockholders_equity is not None and shares_outstanding and shares_outstanding > 0:
            book_value_per_share = stockholders_equity / shares_outstanding
        result["pb"] = (
            price / book_value_per_share
            if book_value_per_share and book_value_per_share > 0
            else 0.0
        )

        # --- ROE ---
        result["roe"] = (
            net_income / stockholders_equity
            if net_income is not None and stockholders_equity and stockholders_equity > 0
            else 0.0
        )

        # --- Margins ---
        result["gross_margins"] = (
            gross_profit / total_revenue if gross_profit is not None and total_revenue else 0.0
        )
        result["operating_margins"] = (
            operating_income / total_revenue if operating_income is not None and total_revenue else 0.0
        )

        # --- YoY growth (only using two as-of-available periods, never a future one) ---
        result["revenue_growth"] = 0.0
        result["earnings_growth"] = 0.0
        if len(periods) >= 2:
            prior_period_end = periods[-2]
            prior_revenue = value(revenue_records, prior_period_end)
            if total_revenue is not None and prior_revenue:
                result["revenue_growth"] = (total_revenue / prior_revenue) - 1.0
            prior_net_income = value(net_income_records, prior_period_end)
            if net_income is not None and prior_net_income:
                result["earnings_growth"] = (net_income / prior_net_income) - 1.0

        # --- Debt ratio: Liabilities/Assets (see module docstring — a
        # deliberate definitional change from pit_fundamentals.py's
        # narrower "Total Debt", since XBRL has no single universal
        # interest-bearing-debt-only tag). ---
        result["debt_ratio"] = (
            total_liabilities / total_assets
            if total_liabilities is not None and total_assets
            else 0.0
        )

        # --- Market cap, in billions of USD (MarketContext's unit, the same
        # one YFinanceProvider produces and every persona threshold assumes).
        # This used to be raw USD, which made the live overlay and historical
        # replay report a market cap 1e9x too large. ---
        result["market_cap"] = (
            price * shares_outstanding / 1e9
            if shares_outstanding and shares_outstanding > 0
            else 0.0
        )

        # --- Free cash flow (billions of USD, like YFinanceProvider) and
        # current ratio, from the same annual report. ---
        result["fcf"] = (
            (operating_cash_flow - capex) / 1e9
            if operating_cash_flow is not None and capex is not None
            else 0.0
        )
        result["current_ratio"] = (
            assets_current / liabilities_current
            if assets_current is not None and liabilities_current
            else 0.0
        )

        # --- v15: revenue (billions of USD, like YFinanceProvider), price to
        # sales, return on assets and quick ratio, from the same annual
        # report. Annual-report basis, not the vendor's trailing twelve months.
        # 0 = not computed (the module's sentinel).
        result["revenue"] = total_revenue / 1e9 if total_revenue and total_revenue > 0 else 0.0
        result["ps"] = (
            result["market_cap"] / result["revenue"]
            if result["market_cap"] > 0 and result["revenue"] > 0
            else 0.0
        )
        result["roa"] = (
            net_income / total_assets
            if net_income is not None and total_assets and total_assets > 0
            else 0.0
        )
        result["quick_ratio"] = (
            (assets_current - inventory) / liabilities_current
            if (assets_current is not None and inventory is not None
                and liabilities_current and liabilities_current > 0)
            else 0.0
        )

        # --- v15.1: statement currency. Some 10-K filers report in their
        # home currency (Imperial Oil: CAD). Converting at today's FX rate
        # would be wrong for a past as-of date, so the currency-dependent
        # fields are withheld (0 = not computed; the live overlay keeps the
        # provider's FX-converted value) and the currency is reported.
        currencies = {
            c for c in (
                _record_currency(_record_as_of(recs, period_end, as_of_str))
                for recs in (net_income_records, revenue_records, equity_records,
                             ocf_records, capex_records, eps_records)
            ) if c
        }
        if currencies and currencies != {"USD"}:
            result["reporting_currency"] = ",".join(sorted(currencies))
            withheld = [f for f in _CURRENCY_FIELDS if result.get(f)]
            for f in _CURRENCY_FIELDS:
                result[f] = 0.0
            if withheld:
                result["currency_withheld"] = withheld

        derived = {k: v for k, v in derived.items() if result.get(k)}
        if derived:
            result["derived"] = derived
        entity = _period_entity(facts, anchor_records, period_end)
        if entity is not None:
            result["sec_entity"] = entity
        return result
    except Exception:
        logger.debug("edgar_fundamentals: unexpected failure for %s as of %s", ticker, as_of_date, exc_info=True)
        return {"insufficient": True}


def _fetch_price_near(ticker: str, as_of_date: str) -> Optional[float]:
    """The traded close at/near ``as_of_date`` (see :func:`traded_prices`)."""
    try:
        from augur.data import fetch_history

        history = fetch_history(ticker, period="5y")
        if not history:
            return None
        candidates = [day for day in history if day.get("date", "") <= as_of_date]
        if not candidates:
            return None
        return traded_prices(ticker, candidates[-1:], "5y").get(candidates[-1]["date"])
    except Exception:
        return None


def _period_entity(facts: Dict[str, Any], anchor_records: List[Dict[str, Any]],
                   period_end: str) -> Optional[Dict[str, Any]]:
    """The predecessor entity whose 10-K first reported ``period_end``, or
    ``None`` when it came from the mapped entity (the usual case: nothing is
    added to the output then)."""
    entities = facts.get("augur_entities") if isinstance(facts, dict) else None
    if not entities:
        return None
    first = None
    for r in anchor_records:
        if r.get("end") == period_end and (first is None or r["filed"] < first["filed"]):
            first = r
    src = (first or {}).get("augur_cik")
    if src is None:
        return None
    mapped = entities[0]
    ent = next((e for e in entities if e.get("cik") == src), {"cik": src, "name": ""})
    return {"cik": src, "name": ent.get("name", ""), "role": "predecessor",
            "via": ent.get("via"), "mapped_cik": mapped.get("cik"),
            "mapped_name": mapped.get("name", ""),
            "label": describe_entity({**ent, "role": "predecessor"}, mapped)}


def fetch_annual_financials(ticker: str, years: int = 2) -> List[Dict[str, Any]]:
    """Annual statement figures for the most recent ``years`` fiscal years.

    Returns newest first: ``[{"fiscal_year_end", "accession", "filed",
    "metrics": {...}}]`` where ``metrics`` holds whichever of revenue,
    net_income, gross_profit, operating_income, eps_diluted, total_assets,
    total_liabilities, total_equity, shares_outstanding, interest_expense,
    depreciation_amortization, long_term_debt, current_debt,
    operating_cash_flow, free_cash_flow, gross_margin, operating_margin,
    net_margin, roe, debt_to_equity, total_debt and ebitda could be derived.
    Values are in reported units (the filing's currency -- ``currency``,
    usually USD -- and shares). ``accession``/``filed`` come
    from the 10-K that first reported the period. Empty list when the ticker
    has no SEC CIK or no annual data.
    """
    client = _get_client()
    facts = client.get_company_facts(ticker)
    if not facts or "facts" not in facts:
        return []
    fact_data = facts["facts"]
    tags = {**_CONCEPT_TAGS, **_STATEMENT_TAGS}
    records = {name: _annual_records(fact_data, family) for name, family in tags.items()}
    if not records["net_income"] and not records["revenue"]:
        return []

    first_filing: Dict[str, Tuple[str, str]] = {}
    first_cik: Dict[str, Any] = {}
    for r in records["net_income"] or records["revenue"]:
        end, filed, accn = r["end"], r["filed"], r.get("accn", "")
        if end not in first_filing or filed < first_filing[end][0]:
            first_filing[end] = (filed, accn)
            first_cik[end] = r.get("augur_cik")
    periods = sorted(first_filing, reverse=True)[:years]

    out: List[Dict[str, Any]] = []
    for end in periods:
        raw = {name: _value_at(recs, end) for name, recs in records.items()}
        # Shares as public with the 10-K that first reported the period:
        # cover page (dei) -> CommonStockSharesOutstanding -> weighted
        # diluted; never shares issued (v15.0.1, as in the replay).
        shares_rec = _shares_as_of(fact_data, end, first_filing[end][0])
        raw["shares_outstanding"] = float(shares_rec["val"]) if shares_rec is not None else None
        m: Dict[str, float] = {}
        rename = {"diluted_eps": "eps_diluted", "assets": "total_assets",
                  "liabilities": "total_liabilities", "stockholders_equity": "total_equity"}
        for name, value in raw.items():
            if value is not None:
                m[rename.get(name, name)] = value
        revenue = m.get("revenue")
        if revenue:
            for num, key in (("gross_profit", "gross_margin"), ("operating_income", "operating_margin"),
                             ("net_income", "net_margin")):
                if num in m:
                    m[key] = m[num] / revenue
        if m.get("total_equity"):
            if "net_income" in m:
                m["roe"] = m["net_income"] / m["total_equity"]
        debt = sum(m.get(k, 0.0) for k in ("long_term_debt", "current_debt"))
        if debt:
            m["total_debt"] = debt
            if m.get("total_equity"):
                m["debt_to_equity"] = debt / m["total_equity"]
        if "operating_income" in m and "depreciation_amortization" in m:
            m["ebitda"] = m["operating_income"] + m["depreciation_amortization"]
        if "operating_cash_flow" in m and "capex" in m:
            m["free_cash_flow"] = m["operating_cash_flow"] - m["capex"]
        filed, accn = first_filing[end]
        period = {"fiscal_year_end": end, "accession": accn, "filed": filed, "metrics": m}
        anchor = next((r for r in (records["net_income"] or records["revenue"])
                       if r.get("end") == end and _record_currency(r)), None)
        # v15.1: the statement currency (IMO reports in CAD), not assumed USD.
        period["currency"] = _record_currency(anchor) or "USD"
        if first_cik.get(end) is not None:
            # Filed by a predecessor entity (see EdgarClient.get_entities).
            period["sec_cik"] = first_cik[end]
        out.append(period)
    return out
