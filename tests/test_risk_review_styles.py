# -*- coding: utf-8 -*-
"""Risk headings found from the filing's HTML styling (v14.4).

``*_styled.htm`` fixtures are cut from the same SEC EDGAR primary documents
as the v14.3 fixtures (MSFT 0001193125-26-323660, NVDA 0001045810-26-000021,
JPM 0001628280-26-008131) plus AAPL 10-K FY2026 0000320193-26-000026: the
Item 1A heading through the first five to eight risk factors (NVDA: three
excerpts of Item 1A) and the Item 1B heading. Text is unchanged; XBRL tags
and every inline style except font-weight / font-style / text-decoration are
stripped.

How each filer marks its risk factors:

* AAPL -- bold-italic headings, bold sub-section titles.
* MSFT -- bold headings, most of them run in with the body ("We make
  significant investments ... returns. We will continue ..."), bold-italic
  sub-topics inside a risk, underlined sub-section titles. Paragraph-based
  grouping folded each run-in risk into the one before and split risks at
  the sub-topics.
* NVDA, JPM -- bold headings and bold sub-section titles. JPM's closing body
  paragraphs ("Any such changes could result in ...") used to look like
  headings and became risks of their own.
"""
from pathlib import Path

import pytest

import augur.risk_review as rr

FIX = Path(__file__).parent / "fixtures" / "risk_review"


def _styled(name):
    return rr.risk_section_from_html((FIX / name).read_text(encoding="utf-8")).split("\n\n")


def _heuristic(name):
    html = (FIX / name).read_text(encoding="utf-8")
    return rr.group_risk_paragraphs(rr.extract_risk_factor_section(rr._filing_html_to_text(html))).split("\n\n")


class TestStyledBlocks:
    def test_whole_run_in_and_plain(self):
        html = (
            '<div><span style="font-weight:700">Whole heading sentence that is bold.</span></div>'
            '<div><span style="font-weight:bold">We make significant investments.</span>'
            '<span style="font-weight:400"> Body text follows the run-in heading here.</span></div>'
            '<div><span style="font-weight:400">Plain paragraph.</span></div>'
            '<p><b><i>Bold italic heading via tags</i></b></p>'
            '<p><u>UNDERLINED TITLE</u></p>'
        )
        assert rr.styled_blocks(html) == [
            ("Whole heading sentence that is bold.", "b", True),
            ("We make significant investments.", "b", False),
            ("Bold italic heading via tags", "bi", True),
            ("UNDERLINED TITLE", "u", True),
        ]

    def test_span_split_mid_word_and_nested_reset(self):
        html = ('<div style="font-weight:700"><span>RIS</span><span>K FACTORS</span></div>'
                '<div style="font-weight:700"><span style="font-weight:400">not bold</span></div>'
                '<div><span style="font-style:italic">mostly</span> plain text after a short italic word</div>')
        assert rr.styled_blocks(html) == [
            ("RISK FACTORS", "b", True),
            ("mostly", "i", False),
        ]

    def test_unstyled_html_yields_nothing(self):
        assert rr.styled_blocks("<div><p><span>Just text.</span></p></div>") == []


class TestMicrosoft:
    def test_run_in_headings_open_risks(self):
        groups = _styled("msft_10k_fy2026_styled.htm")
        assert [g[:43] for g in groups] == [
            "We face intense competition across all mark",
            "Our cloud and AI strategy requires substant",
            "Our success depends on our ability to devel",
            "We make significant investments in products",
            "Acquisitions, joint ventures, and strategic",
        ]

    def test_sub_topics_stay_inside_their_risk(self):
        first = _styled("msft_10k_fy2026_styled.htm")[0]
        for sub in ("Competition in the technology sector", "Competition among platform-based ecosystems",
                    "Business model competition"):
            assert sub in first
        assert "For all of these reasons, we may not be able to compete" in first

    def test_titles_and_intro_dropped(self):
        text = "\n\n".join(_styled("msft_10k_fy2026_styled.htm"))
        assert "STRATEGIC AND COMPETITIVE RISKS" not in text
        assert "RISKS RELATING TO THE EVOLUTION OF OUR BUSINESS" not in text
        assert "CYBERSECURITY, DATA PRIVACY" not in text
        assert "Our operations and financial results are subject to various risks" not in text

    def test_heuristic_got_it_wrong(self):
        # Before v14.4: sub-topics split the competition risk and the run-in
        # risks were glued to the previous one.
        old = _heuristic("msft_10k_fy2026_styled.htm")
        assert len(old) == 9
        assert not any(g.startswith("Our cloud and AI strategy") for g in old)


class TestApple:
    def test_bold_italic_headings(self):
        groups = _styled("aapl_10k_fy2026_styled.htm")
        assert len(groups) == 5
        assert groups[0].startswith("The Company’s operations and performance depend significantly")
        assert groups[-1].startswith("The Company depends on component and product manufacturing")
        assert not any("Macroeconomic and Industry Risks" in g for g in groups)


class TestNvidia:
    def test_titles_in_heading_style_are_dropped(self):
        groups = _styled("nvda_10k_fy2026_styled.htm")
        assert len(groups) == 6
        assert groups[0].startswith("Failure to meet the evolving needs of our industry and markets")
        assert groups[0].count("Failure to meet the evolving needs") == 1
        assert not any(g.startswith(("•", "Risks Related", "Risk Factors Summary")) for g in groups)
        assert groups[-1].startswith("Climate change may have a long-term impact")


class TestJPMorgan:
    def test_closing_paragraphs_stay_with_their_risk(self):
        groups = _styled("jpm_10k_fy2025_styled.htm")
        assert len(groups) == 8
        plan = next(g for g in groups if g.startswith("Changes in the requirements for the regulatory evaluation"))
        assert "Any such changes could result in JPMorganChase making changes" in plan
        holders = next(g for g in groups if g.startswith("Holders of JPMorgan Chase & Co."))
        assert "The FDIC has similarly indicated" in holders
        assert not any(g.startswith(("•", "Legal and Regulatory", "The following discussion")) for g in groups)

    def test_heuristic_split_them(self):
        old = _heuristic("jpm_10k_fy2025_styled.htm")
        assert any(g.startswith("Any such changes could result") for g in old)


class TestFallback:
    @pytest.mark.parametrize("name", ["msft_10k_fy2026.htm", "nvda_10k_fy2026.htm", "jpm_10k_fy2025.htm"])
    def test_unstyled_fixture_uses_paragraph_heuristic(self, name):
        html = (FIX / name).read_text(encoding="utf-8")
        assert rr.risk_section_from_html(html) == "\n\n".join(_heuristic(name))

    def test_too_few_styled_paragraphs(self):
        paras = ["Short heading one", "A body paragraph that is clearly longer than the heading above it.",
                 "Short heading two", "Another body paragraph that is longer than its heading line."]
        styled = [("Short heading one", "b", True)]
        assert rr._group_by_style(paras, styled) is None

    def test_far_away_label_does_not_steal_alignment(self):
        heads = [f"Risk heading number {k} is bold." for k in range(6)]
        paras = []
        for h in heads:
            paras += [h, "Body text for this risk factor, long enough to be a paragraph of its own."]
        # A plain paragraph starting like a bold label that sits far later in
        # the document (outside Item 1A) must not move the alignment there.
        paras.insert(3, "JPMorgan Chase & Co. and others appear in this plain body paragraph.")
        styled = [(h, "b", True) for h in heads]
        styled += [("x", "", True)] * 200 + [("JPMorgan Chase & Co.", "b", False)]
        out = rr._group_by_style(paras, styled).split("\n\n")
        assert len(out) == 6
        assert "JPMorgan Chase & Co. and others" in out[1]
