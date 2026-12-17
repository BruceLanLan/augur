# -*- coding: utf-8 -*-
"""Where Item 1A is, when the 10-K does not say "Item 1A" (v15, ROADMAP 37).

Small HTML fixtures modelled on the filings that came back with 0-2 risks
before v15 (latest two 10-Ks, checked live in 2026-12):

* INTC -- annual-report layout: the section is titled "Risk Factors" with no
  "Item 1A"; every page of it carries a "Risk Factors" / page-number footer;
  items map to pages in a cross-reference index at the end. FY2024 ends the
  section at "Sales and Marketing", a heading only the contents page names.
* MCD -- "RISK FACTORS", then a forward-looking-statements preamble, then a
  second "Risk Factors" title and the risks; ends at "CYBERSECURITY".
* GE -- run-in title: "RISK FACTORS. The following discussion ...", ended by
  a run-in "LEGAL PROCEEDINGS. ...".
* IBM / MRK / NKE -- the section was found, but a risk starting "Risk
  Factors Related to ..." (or a preamble merged into "Risk Factors The risks
  below ...") made the risk splitter cut the whole section in two.
* WFC -- Item 1A only says the risk factors are incorporated by reference
  from the annual report, filed as Exhibit 13.
"""
import pytest

import augur.risk_review as rr
from augur.risk_review import RiskReviewer

BODY = ("Any of these events could reduce demand for our products, increase our costs and "
        "harm our results of operations, financial condition and reputation over time. ") * 4

RISKS = [
    "We face intense competition in every market we serve.",
    "We depend on a complex global supply chain.",
    "Security vulnerabilities in our products could harm our business.",
    "We are subject to laws and regulations that can change quickly.",
    "Our debt obligations could limit our flexibility.",
    "Changes in our effective tax rate may affect our results.",
]


def _risks_html(headings=RISKS, footer=None):
    out = []
    for i, h in enumerate(headings):
        out.append(f"<p>{h}</p><p>{h.split()[0]} details. {BODY}</p>")
        if footer:
            out.append(footer(i))
    return "".join(out)


def _section(html):
    return rr.extract_risk_factor_section(rr._filing_html_to_text(html))


def _risks(html):
    return RiskReviewer().extract_risks(rr.risk_section_from_html(html))


def _headings(risks):
    return [r.description.split(".")[0] + "." for r in risks]


# ---------------------------------------------------------------------------
# INTC: "Risk Factors" title, running footer, cross-reference index
# ---------------------------------------------------------------------------

def _intc(next_title="Sales and Marketing"):
    return (
        "<html><body>"
        "<p>Overview3</p><p>Risk Factors and Other Key Information</p>"
        f"<p>Risk Factors</p><p>37</p><p>{next_title}</p><p>45</p><p>Properties</p><p>47</p>"
        "<p>Our Business</p><p>We make chips. For a discussion of IP-related risks, see \"Risk Factors\". "
        + "Business text. " * 60 + "</p>"
        "<p>MD&amp;A</p><p>36</p>"
        "<p>Risk Factors</p>"
        "<p>The following summarizes what we believe to be the material factors that make an investment "
        "in our securities speculative or risky. " + "These risk factors do not identify all risks. " * 4 + "</p>"
        + _risks_html(footer=lambda i: f"<p>Risk Factors</p><p>{38 + i}</p>")
        + f"<p>{next_title}</p><p>Customers</p><p>We sell to OEMs and distributors around the world. "
        + "Sales text. " * 40 + "</p>"
        "<p>Form 10-K Cross-Reference Index</p>"
        "<p>Item 1A.Risk FactorsPages 37-51</p><p>Item 1B.Unresolved Staff CommentsNone</p>"
        "<p>Item 2.PropertiesPage 47</p>"
        "</body></html>"
    )


def test_intc_title_without_item_1a_is_found():
    section = _section(_intc())
    assert "We face intense competition" in section
    assert "Changes in our effective tax rate" in section
    assert "Customers" not in section and "Cross-Reference" not in section
    assert "Business text" not in section


def test_intc_section_ends_at_the_title_the_contents_page_lists_next():
    risks = _risks(_intc())
    assert _headings(risks) == RISKS
    assert not any("Sales text" in r.description for r in risks)


def test_intc_running_footer_is_not_a_risk():
    risks = _risks(_intc())
    assert len(risks) == len(RISKS)
    assert not any(r.description.startswith("Risk Factors") for r in risks)


def test_toc_entry_is_not_the_section_start():
    # The contents entry "Risk Factors / 37" is followed by short lines only.
    raw = rr._filing_html_to_text(_intc())
    start, _end = rr._locate_by_title(raw)
    assert raw[start:start + 300].count("The following summarizes") == 1


def test_running_footer_does_not_supply_an_end_title():
    # A footer "Risk Factors" / "38" is followed by a risk heading, which
    # must not end the section (only contents entries before the start do).
    titles = [t for _pos, t in rr._toc_next_titles(rr._filing_html_to_text(_intc()))]
    assert "Sales and Marketing" in titles
    raw = rr._filing_html_to_text(_intc())
    start, end = rr._locate_by_title(raw)
    assert "Changes in our effective tax rate" in raw[start:end]


# ---------------------------------------------------------------------------
# MCD: preamble before a second "Risk Factors" title
# ---------------------------------------------------------------------------

def _mcd():
    return (
        "<html><body><p>Risk Factors27</p><p>Cybersecurity34</p>"
        "<p>Business text. " + "We run restaurants. " * 50 + "</p>"
        "<p>RISK FACTORS</p>"
        "<p>Cautionary Statement Regarding Forward-Looking Statements</p>"
        "<p>The information in this report includes forward-looking statements about future events "
        "and circumstances. " + "You should not rely unduly on forward-looking statements. " * 5 + "</p>"
        "<p>Risk Factors</p>"
        "<p>Our business results are subject to a variety of risks, including those that are described "
        "below and elsewhere in our filings with the SEC.</p>"
        + _risks_html() +
        "<p>CYBERSECURITY</p><p>Risk Management and Strategy</p><p>" + "We manage cyber risk. " * 30 + "</p>"
        "</body></html>"
    )


def test_mcd_preamble_before_the_title_is_dropped():
    risks = _risks(_mcd())
    assert _headings(risks) == RISKS
    assert not any("forward-looking" in r.description.lower() for r in risks)


def test_stray_title_late_in_the_section_does_not_drop_the_risks_above_it():
    # A single "Risk Factors" line past the first 30% of the section is not
    # a title with a preamble before it (a running header the artifact
    # filter missed): nothing above it may be dropped.
    html = ("<html><body><p>Item 1A. Risk Factors</p>" + _risks_html(RISKS[:4])
            + "<p>Risk Factors</p>" + _risks_html(RISKS[4:]) + "<p>Item 1B. Unresolved Staff Comments</p>"
            "<p>None.</p></body></html>")
    assert _headings(_risks(html)) == RISKS


# ---------------------------------------------------------------------------
# GE: run-in title
# ---------------------------------------------------------------------------

def _ge():
    return (
        "<html><body><p>Cybersecurity</p><p>25</p><p>Risk Factors</p><p>26</p><p>Legal Proceedings</p><p>33</p>"
        "<p>Business text. " + "We build engines. " * 50 + "</p>"
        "<p>RISK FACTORS. The following discussion of the material factors, events and uncertainties that "
        "may make an investment in the Company speculative or risky contains forward-looking statements. "
        "The risks described below should not be considered a complete list.</p>"
        + _risks_html() +
        "<p>LEGAL PROCEEDINGS. The following information supplements the legal proceedings in Note 24. "
        + "Legal text. " * 30 + "</p>"
        "</body></html>"
    )


def test_ge_run_in_title_and_run_in_end():
    risks = _risks(_ge())
    assert _headings(risks) == RISKS
    assert not any("Legal text" in r.description for r in risks)


# ---------------------------------------------------------------------------
# IBM / MRK / NKE: a risk that starts with "Risk Factors ..."
# ---------------------------------------------------------------------------

def test_risk_starting_with_risk_factors_does_not_split_the_section():
    paras = [f"{h} {BODY}" for h in RISKS[:3]]
    paras.append("Risk Factors Related to IBM Securities: The company and its subsidiaries issue debt. " + BODY)
    paras += [f"{h} {BODY}" for h in RISKS[3:]]
    risks = RiskReviewer().extract_risks("\n\n".join(paras))
    assert len(risks) == len(RISKS) + 1


def test_numbered_risks_without_blank_lines_still_split_on_markers():
    text = "\n".join(f"Risk {i + 1}. {h} {BODY}" for i, h in enumerate(RISKS))
    assert len(RiskReviewer().extract_risks(text)) == len(RISKS)


def test_preamble_merged_into_risk_factors_title_is_not_a_risk():
    # MRK / NKE: a prose overview, then "Risk Factors" and the intro.
    html = ("<html><body><p>Item 1A. Risk Factors</p>"
            "<p>The Company is subject to a number of risks that if realized could materially adversely "
            "affect its business. " + "Overview text. " * 20 + "</p>"
            "<p>Risk Factors</p><p>The risks below are not the only ones the Company faces.</p>"
            + _risks_html() + "<p>Item 1B. Unresolved Staff Comments</p><p>None.</p></body></html>")
    risks = _risks(html)
    assert _headings(risks) == RISKS


# ---------------------------------------------------------------------------
# WFC: Item 1A incorporated by reference from Exhibit 13
# ---------------------------------------------------------------------------

_WFC_MAIN = (
    "<html><body><p>Item 1A. Risk Factors 41</p><p>Item 1B. Unresolved Staff Comments 41</p>"
    "<p>ITEM 1. BUSINESS</p><p>" + "We are a bank. " * 60 + "</p>"
    "<p>ITEM 1A.RISK FACTORS</p>"
    "<p>Information in response to this Item 1A can be found in this report under Item 1 and in the "
    "2025 Annual Report to Shareholders under \u201cFinancial Review \u2013 Risk Factors.\u201d That "
    "information is incorporated into this item by reference.</p>"
    "<p>ITEM 1B.UNRESOLVED STAFF COMMENTS</p><p>Not applicable.</p></body></html>"
)
_WFC_EX13 = (
    "<html><body><p>Risk Factors134</p><p>14 Fair Value Measurements</p><p>Controls and Procedures144</p>"
    "<p>Financial Review</p><p>" + "Review text. " * 60 + "</p>"
    "<p>Risk Factors</p>"
    "<p>An investment in the Company involves risk, including the possibility that the value of the "
    "investment could fall substantially and that dividends or other distributions on the investment "
    "could be reduced or eliminated.</p>"
    + _risks_html(footer=lambda i: f"<p>Wells Fargo &amp; Company{61 + i}</p><p>Risk Factors (continued)</p>")
    + "<p>Controls and Procedures</p><p>" + "Controls text. " * 30 + "</p></body></html>"
)
_WFC_INDEX = (
    "<html><body><table>"
    "<tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>"
    "<tr><td>1</td><td>FORM 10-K</td><td><a href='x'>main.htm</a> &nbsp;&nbsp;iXBRL</td><td>10-K</td><td>1</td></tr>"
    "<tr><td>6</td><td>EXHIBIT 13</td><td><a href='y'>annual.htm</a> &nbsp;&nbsp;iXBRL</td><td>EX-13</td><td>2</td></tr>"
    "<tr><td>7</td><td>EXHIBIT 21</td><td><a href='z'>ex21.htm</a></td><td>EX-21</td><td>3</td></tr>"
    "</table></body></html>"
)


class _WfcEdgar:
    def __init__(self, with_exhibit=True):
        self.with_exhibit = with_exhibit

    def get_cik(self, ticker):
        return 72971

    def get_submissions(self, cik):
        return {"filings": {"recent": {
            "form": ["10-K", "8-K", "10-K"], "accessionNumber": ["new-acc", "k8", "prev-acc"],
            "primaryDocument": ["main.htm", "k8.htm", "main.htm"],
            "filingDate": ["2026-02-20", "2026-01-15", "2025-02-25"]}}}

    def get_filing_document(self, cik, accession, document):
        docs = {"main.htm": _WFC_MAIN, f"{accession}-index.html": _WFC_INDEX}
        if self.with_exhibit:
            docs["annual.htm"] = _WFC_EX13
        return docs.get(document)


def test_wfc_risk_factors_are_read_from_exhibit_13():
    src = rr.fetch_10k_risk_sections("WFC", client=_WfcEdgar())
    assert src["new_source"] == "annual.htm" and src["prev_source"] == "annual.htm"
    risks = RiskReviewer().extract_risks(src["new_text"])
    assert _headings(risks) == RISKS
    assert "Controls text" not in src["new_text"]
    assert "Risk Factors (continued)" not in src["new_text"]


def test_wfc_without_a_readable_exhibit_says_not_extracted(monkeypatch):
    monkeypatch.setenv("AUGUR_LANG", "en")
    with pytest.raises(LookupError, match="incorporates its risk factors by reference.*none were extracted"):
        rr.fetch_10k_risk_sections("WFC", client=_WfcEdgar(with_exhibit=False))


def test_exhibit_documents_reads_types_from_the_index():
    assert rr._exhibit_documents(_WfcEdgar(), 72971, "new-acc") == ["annual.htm"]


def test_cli_names_the_exhibit(monkeypatch):
    from click.testing import CliRunner

    from augur.cli import main

    monkeypatch.setattr(rr, "fetch_10k_risk_sections", lambda t: _ORIG_FETCH(t, client=_WfcEdgar()))
    out = CliRunner().invoke(main, ["--lang", "en", "risk-review", "WFC"])
    assert out.exit_code == 0, out.output
    assert "risk factors read from exhibit annual.htm (incorporated by reference)" in out.output
    zh = CliRunner().invoke(main, ["risk-review", "WFC"])
    assert "风险因素取自附件 annual.htm" in zh.output


_ORIG_FETCH = rr.fetch_10k_risk_sections
