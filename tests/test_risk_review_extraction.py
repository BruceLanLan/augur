# -*- coding: utf-8 -*-
"""Item 1A location and cleanup on trimmed real 10-K filings (v14.3).

Fixtures under ``fixtures/risk_review/`` are cut from SEC EDGAR primary
documents (MSFT 10-K FY2026 0001193125-26-323660, NVDA 10-K FY2026
0001045810-26-000021, JPM 10-K FY2025 0001628280-26-008131): the table of
contents, the end of Item 1, the start of Item 1A, every page header / footer
inside Item 1A (so running headers keep their real frequency), and the
Item 1B / 1C / 2 headings. Text is unchanged; styles and XBRL tags are
stripped to keep them small. Before v14.3:

* MSFT -- every page of Item 1A carries a "PART I / Item 1A" running header,
  so the "closest Item 1A before Item 1B" rule started at the last page and
  returned Item 1B/1C (3 "risks", one of them the cybersecurity section).
* NVDA -- the "Risk Factors Summary" bullets and "Table of Contents" page
  headers became risk factors of their own; sentences cut by a page break
  were split in two.
* JPM -- the summary bullets and the page-split "Parts I and II" header did
  the same.
"""
import gzip
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import augur.risk_review as rr

FIX = Path(__file__).parent / "fixtures" / "risk_review"


def _groups(name):
    html = (FIX / name).read_text(encoding="utf-8")
    section = rr.group_risk_paragraphs(rr.extract_risk_factor_section(rr._filing_html_to_text(html)))
    return section.split("\n\n")


def _no_page_furniture(groups):
    text = "\n\n".join(groups)
    assert rr.PAGE_BREAK not in text
    assert "Table of Contents" not in text
    assert not re.search(r"\bPARTS? I\b", text)
    assert not re.search(r"(?m)^Item 1A\b", text)


class TestMicrosoft:
    def test_locates_item_1a_not_1b_1c(self):
        groups = _groups("msft_10k_fy2026.htm")
        text = "\n\n".join(groups)
        assert groups[0].startswith("Our operations and financial results are subject to")
        assert "We face intense competition across all markets" in text
        assert "UNRESOLVED STAFF COMMENTS" not in text
        assert "CYBERSECURITY RISK MANAGEMENT" not in text.upper().replace("\n", " ")
        assert len(groups) == 6
        _no_page_furniture(groups)

    def test_page_break_does_not_split_paragraphs(self):
        text = "\n\n".join(_groups("msft_10k_fy2026.htm"))
        # The page break between these sits right after "objectives."
        assert "objectives. For all of these reasons, we may not be able to compete" in text


class TestNvidia:
    def test_summary_bullets_are_not_risk_factors(self):
        groups = _groups("nvda_10k_fy2026.htm")
        assert not any(g.startswith(("•", "Risks Related", "Risk Factors Summary")) for g in groups)
        # The first real risk keeps its heading (it follows a sub-section title).
        # v15: the intro and summary ahead of the second "Risk Factors" title
        # are a preamble and are dropped, so the first group is the first risk.
        assert groups[0].startswith("Failure to meet the evolving needs of our industry and markets")
        assert groups[0].count("Failure to meet the evolving needs") == 1
        assert len(groups) == 4
        _no_page_furniture(groups)

    def test_sentence_cut_by_page_break_is_rejoined(self):
        text = "\n\n".join(_groups("nvda_10k_fy2026.htm"))
        assert "procure sufficient foundry capacity" in text

    def test_bullets_fold_into_their_risk(self):
        groups = _groups("nvda_10k_fy2026.htm")
        first = groups[0]
        assert "Our success depends on our ability to: timely identify industry changes" in first
        assert "•" not in first


class TestJPMorgan:
    def test_section_found_and_summary_dropped(self):
        groups = _groups("jpm_10k_fy2025.htm")
        assert groups[0].startswith("The following discussion sets forth the material risk factors")
        assert not any(g.startswith(("•", "The principal risk factors include")) for g in groups)
        assert any(g.startswith("JPMorganChase’s businesses are highly regulated") for g in groups)
        _no_page_furniture(groups)

    def test_parts_header_inside_a_sentence_is_removed(self):
        text = "\n\n".join(_groups("jpm_10k_fy2025.htm"))
        assert "Parts I and II" not in text


def test_join_fragments_rules():
    paras = ["A long body paragraph that the page break cut " + "x " * 200 + "in the middle of",
             "Something that starts upper-case", "Heading sentence.", "•a bullet", "lowercase tail."]
    out = rr._join_fragments(paras, [False, True, False, False, False])
    assert len(out) == 2
    assert out[0].endswith("in the middle of Something that starts upper-case")
    assert out[1] == "Heading sentence. a bullet lowercase tail."


# ---------------------------------------------------------------------------
# fetch_10k_risk_sections: older submission pages and honest errors
# ---------------------------------------------------------------------------

_DOC = (FIX / "jpm_10k_fy2025.htm").read_text(encoding="utf-8")


class _BankEdgar:
    """JPM-like filer: the previous 10-K has rolled off ``filings.recent``."""

    def __init__(self, docs=None):
        self.docs = docs if docs is not None else {"new.htm": _DOC, "old.htm": _DOC}
        self.pages = []

    def get_cik(self, ticker):
        return 19617

    def get_submissions(self, cik):
        return {"filings": {
            "recent": {"form": ["8-K", "10-K", "424B2"], "accessionNumber": ["a", "new-acc", "b"],
                       "primaryDocument": ["a.htm", "new.htm", "b.htm"],
                       "filingDate": ["2026-03-01", "2026-02-13", "2026-01-01"]},
            "files": [{"name": "CIK0000019617-submissions-001.json"}],
        }}

    def get_submissions_page(self, name):
        self.pages.append(name)
        return {"form": ["424B2", "10-K"], "accessionNumber": ["c", "old-acc"],
                "primaryDocument": ["c.htm", "old.htm"], "filingDate": ["2025-03-01", "2025-02-14"]}

    def get_filing_document(self, cik, accession, document):
        return self.docs.get(document)


def test_previous_10k_comes_from_older_submissions_page():
    client = _BankEdgar()
    src = rr.fetch_10k_risk_sections("JPM", client=client)
    assert (src["new_accession"], src["prev_accession"]) == ("new-acc", "old-acc")
    assert client.pages == ["CIK0000019617-submissions-001.json"]
    assert src["prev_text"]


def test_download_failure_is_not_reported_as_missing_item_1a(monkeypatch):
    monkeypatch.setenv("AUGUR_LANG", "en")
    client = _BankEdgar(docs={"old.htm": _DOC})  # new.htm fails to download
    with pytest.raises(LookupError, match="could not download JPM 10-K new-acc"):
        rr.fetch_10k_risk_sections("JPM", client=client)


def test_filing_without_item_1a_says_so(monkeypatch):
    monkeypatch.setenv("AUGUR_LANG", "en")
    client = _BankEdgar(docs={"new.htm": "<html><body><p>Annual report exhibit only.</p></body></html>",
                              "old.htm": _DOC})
    with pytest.raises(LookupError, match="has no Item 1A .* heading in its main document"):
        rr.fetch_10k_risk_sections("JPM", client=client)


def test_edgar_text_fetch_requests_and_decodes_gzip(monkeypatch):
    from augur.consensus import edgar_fundamentals as ef

    body = "<html>10-K body</html>"
    resp = MagicMock()
    resp.read.return_value = gzip.compress(body.encode("utf-8"))
    resp.headers = {"Content-Encoding": "gzip"}
    cm = MagicMock()
    cm.__enter__.return_value = resp
    seen = {}

    def _urlopen(req, timeout):
        seen["enc"] = req.get_header("Accept-encoding")
        return cm

    monkeypatch.setenv("AUGUR_EDGAR_CONTACT_EMAIL", "test@example.com")
    client = ef.EdgarClient(cache_dir=Path("/nonexistent-cache"))
    client._bucket = MagicMock()
    with patch("urllib.request.urlopen", _urlopen):
        assert client._http_get_text("https://www.sec.gov/x.htm") == body
    assert seen["enc"] == "gzip"


@pytest.mark.parametrize("compressed", [True, False])
def test_edgar_json_fetch_requests_gzip(monkeypatch, compressed):
    """companyfacts / submissions JSON is gzip-compressed on the wire (v14.4)."""
    from augur.consensus import edgar_fundamentals as ef

    raw = b'{"facts": {"us-gaap": {}}}'
    resp = MagicMock()
    resp.read.return_value = gzip.compress(raw) if compressed else raw
    resp.headers = {"Content-Encoding": "gzip"} if compressed else {}
    cm = MagicMock()
    cm.__enter__.return_value = resp
    seen = {}

    def _urlopen(req, timeout):
        seen["enc"] = req.get_header("Accept-encoding")
        return cm

    monkeypatch.setenv("AUGUR_EDGAR_CONTACT_EMAIL", "test@example.com")
    client = ef.EdgarClient(cache_dir=Path("/nonexistent-cache"))
    client._bucket = MagicMock()
    with patch("urllib.request.urlopen", _urlopen):
        assert client._http_get_json("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json") == {
            "facts": {"us-gaap": {}}}
    assert seen["enc"] == "gzip"


def test_edgar_text_fetch_plain_response(monkeypatch):
    from augur.consensus import edgar_fundamentals as ef

    resp = MagicMock()
    resp.read.return_value = b"plain"
    resp.headers = {}
    cm = MagicMock()
    cm.__enter__.return_value = resp
    monkeypatch.setenv("AUGUR_EDGAR_CONTACT_EMAIL", "test@example.com")
    client = ef.EdgarClient(cache_dir=Path("/nonexistent-cache"))
    client._bucket = MagicMock()
    with patch("urllib.request.urlopen", lambda req, timeout: cm):
        assert client._http_get_text("https://www.sec.gov/x.htm") == "plain"


def test_submissions_page_name_is_validated():
    from augur.consensus import edgar_fundamentals as ef

    client = ef.EdgarClient.__new__(ef.EdgarClient)
    client._http_get_json = MagicMock(return_value={"form": []})
    assert client.get_submissions_page("../../etc/passwd") is None
    assert client.get_submissions_page("CIK0000019617-submissions-001.json") == {"form": []}
    client._http_get_json.assert_called_once_with(
        "https://data.sec.gov/submissions/CIK0000019617-submissions-001.json")




def test_glossary_entries_are_not_risks():
    text = "\n\n".join(_groups("jpm_10k_fy2025.htm"))
    assert "“applicable law” means" not in text
    assert "“extraordinary events” include" not in text


def test_no_10k_message_names_the_sec_entity(monkeypatch):
    monkeypatch.setenv("AUGUR_LANG", "en")
    class _NewHoldco(_BankEdgar):
        def get_submissions(self, cik):
            return {"name": "Example Holdings Corp", "filings": {"recent": {
                "form": ["8-K"], "accessionNumber": ["a"], "primaryDocument": ["a.htm"],
                "filingDate": ["2026-07-01"]}}}

    with pytest.raises(LookupError, match=r"no 10-K filings found for XOM \(SEC CIK 19617, Example Holdings Corp\)"):
        rr.fetch_10k_risk_sections("XOM", client=_NewHoldco())
