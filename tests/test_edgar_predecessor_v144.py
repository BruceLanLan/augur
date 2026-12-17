# -*- coding: utf-8 -*-
"""v14.4: a ticker whose SEC map entry moved to a successor CIK with no 10-K
(XOM after the July 2026 holding-company reorganisation) still resolves to
its 10-K history under the predecessor CIK, and outputs say which entity
was used. Recorded, trimmed SEC responses: fixtures/edgar_xom_reorg_2026-12.json.
"""

import copy
import json
from pathlib import Path

import pytest

import augur.consensus.edgar_fundamentals as ef

_REAL_FETCH = ef.fetch_edgar_fundamentals  # conftest stubs it per test

FIX = json.loads((Path(__file__).parent / "fixtures" / "edgar_xom_reorg_2026-12.json")
                 .read_text(encoding="utf-8"))
NEW, OLD = 2115436, 34088


def _client(tmp_path, monkeypatch, fixture=None, extra_json=None, docs=None):
    fx = fixture or FIX
    calls = []

    def get_json(url):
        calls.append(url)
        if url == ef._TICKER_MAP_URL:
            return copy.deepcopy(fx["ticker_map"])
        for cik, payload in fx["submissions"].items():
            if url == ef._SUBMISSIONS_URL.format(cik=int(cik)):
                return copy.deepcopy(payload)
        for cik, payload in fx["companyfacts"].items():
            if url == ef._COMPANYFACTS_URL.format(cik=int(cik)):
                return copy.deepcopy(payload)
        if extra_json and url in extra_json:
            return copy.deepcopy(extra_json[url])
        return None

    def get_text(url):
        calls.append(url)
        return (docs or {}).get(url)

    c = ef.EdgarClient(cache_dir=tmp_path)
    monkeypatch.setattr(c, "_http_get_json", get_json)
    monkeypatch.setattr(c, "_http_get_text", get_text)
    monkeypatch.setattr(ef, "_get_client", lambda: c)
    return c, calls


# ---------------------------------------------------------------- resolution

def test_ticker_map_points_xom_at_the_successor():
    assert FIX["ticker_map"]["0"] == {"cik_str": NEW, "ticker": "XOM",
                                      "title": "ExxonMobil Holdings Corp"}
    forms = FIX["submissions"][str(NEW)]["filings"]["recent"]["form"]
    assert "10-K" not in forms


def test_predecessor_found_from_the_joint_filing_without_the_override(tmp_path, monkeypatch):
    monkeypatch.setattr(ef, "_PREDECESSOR_OVERRIDES", {})
    c, _ = _client(tmp_path, monkeypatch)
    ents = c.get_entities("XOM")
    assert [e["cik"] for e in ents] == [NEW, OLD]
    assert ents[0]["role"] == "mapped" and ents[0]["name"] == "ExxonMobil Holdings Corp"
    assert ents[1] == {"cik": OLD, "name": "EXXON MOBIL CORP", "role": "predecessor",
                       "via": "joint_filing"}


def test_override_keeps_the_link_after_the_joint_filing_is_gone(tmp_path, monkeypatch):
    fx = copy.deepcopy(FIX)
    recent = fx["submissions"][str(NEW)]["filings"]["recent"]
    keep = [i for i, a in enumerate(recent["accessionNumber"]) if not a.startswith("0000034088")]
    for k in recent:
        recent[k] = [recent[k][i] for i in keep]
    c, _ = _client(tmp_path, monkeypatch, fixture=fx)
    assert c.get_entities("XOM")[1]["via"] == "override"
    monkeypatch.setattr(ef, "_PREDECESSOR_OVERRIDES", {})
    c2, _ = _client(tmp_path / "b", monkeypatch, fixture=fx)
    assert [e["cik"] for e in c2.get_entities("XOM")] == [NEW]


def test_filing_agent_and_listed_coregistrant_are_not_predecessors(tmp_path, monkeypatch):
    monkeypatch.setattr(ef, "_PREDECESSOR_OVERRIDES", {})
    fx = copy.deepcopy(FIX)
    # A filing agent's CIK as accession prefix: the agent's own filing list
    # does not contain that accession.
    agent = {"cik": "950170", "name": "AGENT", "tickers": [],
             "filings": {"recent": {"accessionNumber": ["0000950170-26-000001"],
                                    "form": ["10-K"], "filingDate": ["2020-01-01"],
                                    "primaryDocument": ["x.htm"]}}}
    recent = fx["submissions"][str(NEW)]["filings"]["recent"]
    recent["accessionNumber"][recent["form"].index("10-Q")] = "0000950170-26-009999"
    fx["submissions"]["950170"] = agent
    # The real predecessor still has a ticker -> treated as a separate company.
    fx["submissions"][str(OLD)]["tickers"] = ["XOMOLD"]
    c, _ = _client(tmp_path, monkeypatch, fixture=fx)
    assert [e["cik"] for e in c.get_entities("XOM")] == [NEW]


def test_ordinary_filer_makes_no_extra_requests(tmp_path, monkeypatch):
    facts = {"cik": 320193, "entityName": "Apple Inc.", "facts": {"us-gaap": {"NetIncomeLoss": {
        "units": {"USD": [{"start": "2024-09-29", "end": "2025-09-27", "val": 1.0, "form": "10-K",
                           "fp": "FY", "fy": 2025, "filed": "2025-10-31", "accn": "a"}]}}}}}
    c, calls = _client(tmp_path, monkeypatch,
                       extra_json={ef._COMPANYFACTS_URL.format(cik=320193): facts})
    out = c.get_company_facts("AAPL")
    assert out == facts and "augur_entities" not in out
    assert [u for u in calls if "submissions" in u] == []


# ---------------------------------------------------------------- consumers

def test_company_facts_merge_predecessor_history(tmp_path, monkeypatch):
    c, _ = _client(tmp_path, monkeypatch)
    facts = c.get_company_facts("XOM")
    assert [e["cik"] for e in facts["augur_entities"]] == [NEW, OLD]
    ann = ef._annual_records(facts["facts"], ["NetIncomeLoss"])
    assert ann and all(r.get("augur_cik") == OLD for r in ann)
    # Successor's own 10-Q records are kept untagged.
    q = [r for r in facts["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
         if r.get("accn", "").startswith("0002115436")]
    assert q and all("augur_cik" not in r for r in q)


def test_point_in_time_fundamentals_name_the_predecessor(tmp_path, monkeypatch):
    _client(tmp_path, monkeypatch)
    out = _REAL_FETCH("XOM", "2026-09-15", price=110.0)
    assert not out.get("insufficient")
    assert out["pe"] > 0
    ent = out["sec_entity"]
    assert ent["cik"] == OLD and ent["mapped_cik"] == NEW
    assert ent["label"] == ("EXXON MOBIL CORP (CIK 34088), predecessor of "
                            "ExxonMobil Holdings Corp (CIK 2115436)")
    # No look-ahead: as of mid-2025 the FY2025 10-K (filed 2026-02) is unused.
    early = _REAL_FETCH("XOM", "2025-06-30", price=110.0)
    late = _REAL_FETCH("XOM", "2026-03-02", price=110.0)
    assert early["pe"] != late["pe"]


def test_annual_financials_carry_the_filer_cik(tmp_path, monkeypatch):
    _client(tmp_path, monkeypatch)
    periods = ef.fetch_annual_financials("XOM", years=2)
    assert [p["fiscal_year_end"] for p in periods] == ["2025-12-31", "2024-12-31"]
    assert all(p["sec_cik"] == OLD for p in periods)


def test_merged_submissions_tag_each_filing_with_its_cik(tmp_path, monkeypatch):
    c, _ = _client(tmp_path, monkeypatch)
    subs, ents = ef.merged_submissions(c, "XOM")
    recent = subs["filings"]["recent"]
    assert len(ents) == 2 and subs["augur_entities"] == ents
    dates = recent["filingDate"]
    assert dates == sorted(dates, reverse=True)
    # The joint 10-Q appears once, under the mapped entity.
    joint = recent["accessionNumber"].index("0000034088-26-000093")
    assert recent["accessionNumber"].count("0000034088-26-000093") == 1
    assert recent["augur_cik"][joint] == NEW
    tenk = recent["form"].index("10-K")
    assert recent["augur_cik"][tenk] == OLD


def test_risk_review_reads_the_predecessor_10ks(tmp_path, monkeypatch):
    from augur.risk_review import fetch_10k_risk_sections

    # Any real 10-K body works here (trimmed JPM fixture from v14.3); the
    # point is which CIK it is fetched under.
    html = (Path(__file__).parent / "fixtures" / "risk_review" / "jpm_10k_fy2025.htm").read_text(
        encoding="utf-8")
    sub = FIX["submissions"][str(OLD)]["filings"]["recent"]
    docs = {}
    for f, a, d in zip(sub["form"], sub["accessionNumber"], sub["primaryDocument"]):
        if f == "10-K":
            docs[ef._FILING_DOC_URL.format(cik=OLD, accn_nodash=a.replace("-", ""), filename=d)] = html
    c, calls = _client(tmp_path, monkeypatch, docs=docs)
    src = fetch_10k_risk_sections("XOM", client=c)
    assert src["new_accession"] == "0000034088-26-000045"
    assert src["prev_accession"] == "0000034088-25-000010"
    assert src["new_text"] and src["prev_text"]
    assert src["new_entity"].startswith("EXXON MOBIL CORP (CIK 34088), predecessor of")
    assert all(f"/data/{OLD}/" in u for u in calls if "Archives" in u)


def test_risk_review_cli_names_the_filer(tmp_path, monkeypatch):
    from click.testing import CliRunner

    import augur.risk_review as rr
    from augur.cli import main

    text = ("Oil and gas prices are volatile and a sustained decline could reduce our "
            "earnings and cash flow significantly.")
    monkeypatch.setattr(rr, "fetch_10k_risk_sections", lambda t: {
        "new_text": text, "prev_text": text, "new_accession": "A1", "new_filed": "2026-02-18",
        "prev_accession": "A0", "prev_filed": "2025-02-19",
        "new_entity": "EXXON MOBIL CORP (CIK 34088), predecessor of ExxonMobil Holdings Corp (CIK 2115436)",
        "prev_entity": "EXXON MOBIL CORP (CIK 34088), predecessor of ExxonMobil Holdings Corp (CIK 2115436)"})
    out = CliRunner().invoke(main, ["--lang", "en", "risk-review", "XOM"])
    assert out.exit_code == 0, out.output
    assert "by EXXON MOBIL CORP (CIK 34088), predecessor of ExxonMobil Holdings Corp" in out.output


def test_insider_form4s_fetched_under_their_filer(tmp_path, monkeypatch):
    import augur.consensus.edgar_insider as ins

    c, calls = _client(tmp_path, monkeypatch)
    monkeypatch.setattr(ins, "_get_client", lambda: c)
    ins._fetch_form4_transactions("XOM", "2026-07-15")
    form4 = [u for u in calls if u.endswith("form4.xml")]
    assert form4 and all(f"/data/{OLD}/" in u for u in form4)


def test_earnings_calendar_submissions_include_predecessor_filings(tmp_path, monkeypatch):
    from augur.earnings_calendar import fetch_submissions

    _client(tmp_path, monkeypatch)
    data = fetch_submissions("XOM")
    assert "10-K" in data["filings"]["recent"]["form"]
    assert [e["cik"] for e in data["augur_entities"]] == [NEW, OLD]


def test_fetch_output_and_backtest_line_name_the_entity():
    from types import SimpleNamespace

    from augur.cli_commands.backtest import format_pnl
    from augur.cli_helpers import describe_data_source

    label = "EXXON MOBIL CORP (CIK 34088), predecessor of ExxonMobil Holdings Corp (CIK 2115436)"
    ctx = SimpleNamespace(data_source="yfinance", fundamentals_source="edgar",
                          fundamentals_sec_entity=label)
    assert describe_data_source(ctx).endswith(f"SEC EDGAR fundamentals (filed by {label})")
    plain = SimpleNamespace(data_source="yfinance", fundamentals_source="edgar")
    assert describe_data_source(plain) == "Data source: yfinance (live) + SEC EDGAR fundamentals"

    pnl = {"status": "no_signals", "reason_code": "no_signals", "config": {}, "sec_entity": label}
    assert format_pnl(pnl, lang="en")  # no-signal path unaffected
    ok = {"status": "ok", "config": {"bearish": "flat"}, "fill": "next_open", "start_date": "a",
          "end_date": "b", "n_bars": 100, "sec_entity": label,
          "strategy": {k: 0.0 for k in ("total_return", "annualized_return", "volatility",
                                        "max_drawdown", "exposure")} | {"sharpe_ratio": None},
          "benchmark": {k: 0.0 for k in ("total_return", "annualized_return", "volatility",
                                         "max_drawdown", "exposure")} | {"sharpe_ratio": None}}
    # v14.5: notes are wrapped to 80 columns; compare with whitespace folded.
    assert f"Fundamentals filed by {label}" in " ".join(format_pnl(ok, lang="en").split())


@pytest.mark.parametrize("ticker", ["XOM"])
def test_override_entries_are_documented(ticker):
    import inspect

    src = inspect.getsource(ef)
    block = src[src.index("_PREDECESSOR_OVERRIDES: Dict"):src.index("_PERIODIC_FORMS =")]
    assert f'"{ticker}"' in block and "CIK" in block and "#" in block
