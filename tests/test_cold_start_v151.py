# -*- coding: utf-8 -*-
"""v15.1 cold start (plan step A2): the SEC ticker map and the first US
lookup.

* A stale ticker map (older than 7 days) is served at once and refreshed
  on a background thread; a ticker missing from the stale map waits for
  the refresh (a new listing is not called "no CIK").
* One download at a time (dashboard warm-up and a first lookup share it);
  the cache file is written atomically.
* The dashboard warms the map on a daemon thread when it starts.
* The time machine starts Yahoo's split history alongside the SEC
  downloads instead of after companyfacts.
Hermetic.
"""

import json
import os
import threading
import time
from unittest.mock import patch

import pytest

from augur import timemachine as tm
from augur.consensus import edgar_fundamentals as ef
from tests.test_timemachine_core import (  # noqa: F401  (_clean is an autouse fixture)
    _clean, _patch_downloads, make_facts, make_rows,
)

_OLD = {"0": {"cik_str": 1, "ticker": "AAPL", "title": "Apple (old map)"}}
_NEW = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple"},
        "1": {"cik_str": 2, "ticker": "NEWCO", "title": "New listing"}}


def _stale_cache(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_OLD), encoding="utf-8")
    old = time.time() - ef._TICKER_MAP_TTL_SECONDS - 3600
    os.utime(path, (old, old))


@pytest.fixture
def spawned(monkeypatch):
    """Record background jobs instead of starting threads."""
    jobs = []
    monkeypatch.setattr(ef, "_spawn_background", lambda fn, name: jobs.append((name, fn)))
    return jobs


def test_stale_map_is_served_then_refreshed_in_background(tmp_path, spawned):
    client = ef.EdgarClient(cache_dir=tmp_path)
    _stale_cache(tmp_path / "company_tickers.json")
    with patch.object(client, "_http_get_json", return_value=_NEW) as get:
        assert client._load_ticker_map() == {"AAPL": 1}  # stale, no wait
        assert get.call_count == 0
        assert [name for name, _ in spawned] == ["augur-sec-ticker-map"]
        # A second lookup while the refresh is pending starts no other.
        client._load_ticker_map()
        assert len(spawned) == 1
        spawned[0][1]()  # the background refresh runs
        assert get.call_count == 1
    assert client._load_ticker_map()["AAPL"] == 320193
    assert json.loads((tmp_path / "company_tickers.json").read_text())["0"]["cik_str"] == 320193
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


def test_ticker_missing_from_stale_map_waits_for_refresh(tmp_path, spawned):
    client = ef.EdgarClient(cache_dir=tmp_path)
    _stale_cache(tmp_path / "company_tickers.json")
    with patch.object(client, "_http_get_json", return_value=_NEW) as get:
        assert client.get_cik("NEWCO") == 2
        assert get.call_count == 1


def test_time_machine_does_not_call_a_new_listing_a_non_filer(tmp_path, spawned, monkeypatch):
    client = ef.EdgarClient(cache_dir=tmp_path)
    _stale_cache(tmp_path / "company_tickers.json")
    monkeypatch.setattr(ef, "_get_client", lambda: client)
    with patch.object(client, "_http_get_json", return_value=_NEW), \
            patch.object(client, "get_company_facts", return_value=make_facts()):
        assert tm._sec_status("NEWCO").status == "ok"
        assert tm._sec_status("NOPE").status == "not_filer"


def test_failed_refresh_keeps_the_stale_map_and_waits_before_retrying(tmp_path, spawned):
    client = ef.EdgarClient(cache_dir=tmp_path)
    _stale_cache(tmp_path / "company_tickers.json")
    with patch.object(client, "_http_get_json", return_value=None) as get:
        client._load_ticker_map()
        spawned[0][1]()
        assert get.call_count == 1
        assert client._load_ticker_map() == {"AAPL": 1}
        assert len(spawned) == 1  # within the retry window: no new attempt


def test_one_download_at_a_time(tmp_path):
    client = ef.EdgarClient(cache_dir=tmp_path)
    gate = threading.Event()
    calls = []

    def slow_get(url):
        calls.append(url)
        gate.wait(5)
        return _NEW

    results = []
    with patch.object(client, "_http_get_json", side_effect=slow_get):
        threads = [threading.Thread(target=lambda: results.append(client.get_cik("AAPL")))
                   for _ in range(4)]
        for th in threads:
            th.start()
        time.sleep(0.2)
        gate.set()
        for th in threads:
            th.join(5)
    assert len(calls) == 1
    assert results == [320193] * 4


def test_warm_ticker_map_loads_it_in_the_background(tmp_path, spawned, monkeypatch):
    client = ef.EdgarClient(cache_dir=tmp_path)
    monkeypatch.setattr(ef, "_get_client", lambda: client)
    with patch.object(client, "_http_get_json", return_value=_NEW) as get:
        ef.warm_ticker_map()
        assert get.call_count == 0  # nothing on the caller's thread
        assert [name for name, _ in spawned] == ["augur-sec-warmup"]
        spawned[0][1]()
        assert get.call_count == 1
    assert client._load_ticker_map()["AAPL"] == 320193
    # A failing warm-up never raises.
    client2 = ef.EdgarClient(cache_dir=tmp_path / "other")
    monkeypatch.setattr(ef, "_get_client", lambda: client2)
    with patch.object(client2, "_http_get_json", side_effect=RuntimeError("offline")):
        ef.warm_ticker_map()
        spawned[-1][1]()


def test_dashboard_start_warms_the_map(monkeypatch):
    calls = []
    monkeypatch.setattr(ef, "warm_ticker_map", lambda: calls.append(1))
    from augur.cli_commands import server
    server._warm_sec_ticker_map()
    assert calls == [1]
    monkeypatch.setattr(ef, "warm_ticker_map", lambda: (_ for _ in ()).throw(RuntimeError("x")))
    server._warm_sec_ticker_map()  # best effort: never raises


def test_split_history_starts_alongside_companyfacts(monkeypatch):
    """companyfacts waits (up to 5 s) until the split history has been
    asked for: before v15.1 that request came only after companyfacts, in
    fetch_edgar_fundamentals."""
    split_asked = threading.Event()
    facts_waited = []

    class Client:
        _ticker_to_cik = None

        def _load_ticker_map(self):
            return {"XYZ": 1}

        def get_company_facts(self, ticker):
            facts_waited.append(split_asked.wait(5))
            return make_facts()

    monkeypatch.setattr(ef, "_get_client", lambda: Client())
    monkeypatch.setattr(ef, "fetch_split_history", lambda t: split_asked.set() or [])
    rows, _ = make_rows()
    spy, _ = make_rows(base=400.0)
    _patch_downloads(monkeypatch, {"XYZ": rows, "SPY": spy},
                     {"XYZ": {"instrumentType": "EQUITY", "currency": "USD"},
                      "SPY": {"instrumentType": "ETF", "currency": "USD"}})
    t0 = time.perf_counter()
    tm.timemachine("XYZ", "2023-06-01", lang="en")
    assert facts_waited == [True]
    assert time.perf_counter() - t0 < 5


def test_fund_and_non_sec_tickers_skip_the_split_prefetch(monkeypatch):
    asked = []
    monkeypatch.setattr(ef, "fetch_split_history", lambda t: asked.append(t) or [])
    rows, _ = make_rows()
    _patch_downloads(monkeypatch, {"SPY": rows, "0700.HK": rows, "2800.HK": rows},
                     {"SPY": {"instrumentType": "ETF", "currency": "USD"},
                      "0700.HK": {"instrumentType": "EQUITY", "currency": "HKD"},
                      "2800.HK": {"instrumentType": "ETF", "currency": "HKD"}})
    monkeypatch.setattr(ef, "_get_client", lambda: type("C", (), {
        "_ticker_to_cik": None, "_load_ticker_map": lambda self: {"SPY": 1}})())
    tm.timemachine("SPY", "2023-06-01")
    tm.timemachine("0700.HK", "2023-06-01")
    assert asked == []


def test_a_newer_file_from_another_process_is_picked_up(tmp_path, spawned):
    client = ef.EdgarClient(cache_dir=tmp_path)
    _stale_cache(tmp_path / "company_tickers.json")
    assert client._load_ticker_map() == {"AAPL": 1}
    (tmp_path / "company_tickers.json").write_text(json.dumps(_NEW), encoding="utf-8")  # fresh mtime
    with patch.object(client, "_http_get_json") as get:
        assert client._load_ticker_map()["AAPL"] == 320193
        assert get.call_count == 0
