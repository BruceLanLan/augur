# -*- coding: utf-8 -*-
"""Two years of Item 1A split the same way (ROADMAP 28, v14.5).

Each 10-K used to be segmented on its own: a year whose HTML sets risk
headings in bold was grouped by style, a year without styling by the
paragraph heuristic. The two rules cut the same text differently (here: a
short closing paragraph stays inside its risk under the style rule and is
dropped as a title by the paragraph rule), so identical risks came out as
"modified". The synthetic filings below have the same words in both years
and differ only in markup.
"""
from click.testing import CliRunner

import augur.risk_review as rr

RISKS = [
    ("We face intense competition in all of our markets",
     "Competitors may reduce prices and we may lose market share in several product lines. ",
     "Any of these could reduce our margins."),
    ("Our supply chain depends on a small number of suppliers",
     "A disruption at a single supplier could delay shipments of our products for several months. ",
     "That would lower our revenue."),
    ("Changes in trade policy could raise our costs",
     "New tariffs and export controls may increase the cost of components and limit where we sell. ",
     "Costs could rise sharply."),
    ("We depend on key personnel to run the business",
     "The loss of members of our senior management team could disrupt operations and strategy. ",
     "Hiring takes a long time."),
    ("Security breaches could harm our reputation",
     "Attacks on our systems could expose customer data and lead to claims and regulatory fines. ",
     "Recovery would be costly."),
    ("Fluctuations in currency exchange rates affect results",
     "Most of our sales are outside the United States, so a stronger dollar lowers reported revenue. ",
     "Hedges cover only part of it."),
]


def _tenk(styles):
    """``styles``: CSS for headings, one per risk ("" = unstyled)."""
    body = "".join(
        f'<div><span style="{css}">{head}</span></div><div><span>{text.strip()}</span></div>'
        f"<div><span>{close}</span></div>"
        for (head, text, close), css in zip(RISKS, styles)
    )
    return (
        "<html><body><div>Item 1. Business</div><div>" + "Long business description. " * 120 + "</div>"
        "<div>Item 1A. Risk Factors</div>" + body
        + "<div>Item 1B. Unresolved Staff Comments</div><div>None.</div></body></html>"
    )


BOLD = ["font-weight:700"] * len(RISKS)
BOLD_ITALIC = ["font-weight:700;font-style:italic"] * len(RISKS)
PLAIN = [""] * len(RISKS)


def _section(html):
    return rr.extract_risk_factor_section(rr._filing_html_to_text(html))


class _Edgar:
    def __init__(self, new_html, prev_html):
        self.docs = {"new.htm": new_html, "prev.htm": prev_html}

    def get_cik(self, ticker):
        return 1234

    def get_submissions(self, cik):
        return {"filings": {"recent": {
            "form": ["10-K", "10-K"],
            "accessionNumber": ["new-acc", "prev-acc"],
            "primaryDocument": ["new.htm", "prev.htm"],
            "filingDate": ["2026-10-30", "2025-10-31"],
        }}}

    def get_filing_document(self, cik, accession, document):
        return self.docs[document]


def _counts(src):
    report = rr.RiskReviewer("ACME").review(src["new_text"], src["prev_text"])
    return (len(report.new_risks), len(report.removed_risks), len(report.modified_risks),
            report.unchanged_risks)


class TestSegmentationMode:
    def test_mode_per_year(self):
        for styles, mode in ((BOLD, "style:b"), (BOLD_ITALIC, "style:bi"), (PLAIN, "paragraph")):
            html = _tenk(styles)
            assert rr.segmentation_mode(_section(html), rr.styled_blocks(html)) == mode
        assert rr.segmentation_mode(_section(_tenk(BOLD))) == "paragraph"  # no styled blocks given

    def test_too_few_styled_headings_is_paragraph(self):
        html = _tenk(BOLD[:3] + PLAIN[3:])
        assert rr.segmentation_mode(_section(html), rr.styled_blocks(html)) == "paragraph"

    def test_align(self):
        assert rr.align_segmentation("style:b", "style:b") == ("style:b", None)
        assert rr.align_segmentation("paragraph", "paragraph") == ("paragraph", None)
        assert rr.align_segmentation("style:b", "") == ("style:b", None)  # only one 10-K
        assert rr.align_segmentation("style:b", "paragraph") == ("paragraph", "one_unstyled")
        assert rr.align_segmentation("paragraph", "style:bi") == ("paragraph", "one_unstyled")
        assert rr.align_segmentation("style:b", "style:bi") == ("paragraph", "styles_differ")

    def test_forced_mode(self):
        html = _tenk(BOLD)
        section, styled = _section(html), rr.styled_blocks(html)
        by_style = rr.group_risk_paragraphs(section, styled)
        assert by_style == rr.group_risk_paragraphs(section, styled, mode="style:b")
        assert len(by_style.split("\n\n")) == len(RISKS)
        assert "Any of these could reduce our margins." in by_style  # closing kept with its risk
        by_para = rr.group_risk_paragraphs(section, styled, mode="paragraph")
        assert by_para == rr.group_risk_paragraphs(section)
        assert "Any of these could reduce our margins." not in by_para
        # A style the filing does not use enough falls back to paragraphs.
        assert rr.group_risk_paragraphs(section, styled, mode="style:bi") == by_para


class TestFetchAlignment:
    def test_mixed_years_are_resplit_with_paragraph_rule(self):
        src = rr.fetch_10k_risk_sections("ACME", client=_Edgar(_tenk(BOLD), _tenk(PLAIN)))
        assert src["segmentation_mode"] == "paragraph"
        assert src["segmentation_modes"] == {"new": "style:b", "prev": "paragraph"}
        assert src["segmentation_reason"] == "one_unstyled"
        assert src["new_text"] == src["prev_text"]
        assert _counts(src) == (0, 0, 0, len(RISKS))

    def test_without_alignment_the_split_differs(self):
        # What the comparison looked like before v14.5: risks "modified".
        new, prev = _tenk(BOLD), _tenk(PLAIN)
        new_text = rr.risk_section_from_html(new)
        prev_text = rr.risk_section_from_html(prev)
        report = rr.RiskReviewer("ACME").review(new_text, prev_text)
        # Only the last risk survives: its closing paragraph has no heading
        # after it, so the paragraph rule keeps it in the risk too.
        assert len(report.modified_risks) == len(RISKS) - 1 and report.unchanged_risks == 1

    def test_different_heading_styles(self):
        src = rr.fetch_10k_risk_sections("ACME", client=_Edgar(_tenk(BOLD_ITALIC), _tenk(BOLD)))
        assert src["segmentation_mode"] == "paragraph"
        assert src["segmentation_reason"] == "styles_differ"
        assert _counts(src) == (0, 0, 0, len(RISKS))

    def test_matching_years_keep_their_style(self):
        src = rr.fetch_10k_risk_sections("ACME", client=_Edgar(_tenk(BOLD), _tenk(BOLD)))
        assert src["segmentation_mode"] == "style:b"
        assert src["segmentation_reason"] is None
        assert rr.segmentation_note(src) is None
        assert src["new_text"] == rr.risk_section_from_html(_tenk(BOLD))
        assert "Any of these could reduce our margins." in src["new_text"]


def _run_in_tenk():
    """MSFT-style run-in headings: bold heading and body share one paragraph,
    so the paragraph rule finds no headings at all."""
    body = "".join(
        f'<div><span style="font-weight:700">{head}.</span><span> {text.strip()} {text.strip()} '
        f"{text.strip()} {text.strip()} {close}</span></div>"
        for head, text, close in RISKS
    )
    return (
        "<html><body><div>Item 1. Business</div><div>" + "Long business description. " * 120 + "</div>"
        "<div>Item 1A. Risk Factors</div>" + body
        + "<div>Item 1B. Unresolved Staff Comments</div><div>None.</div></body></html>"
    )


class TestAlignmentGuard:
    def test_collapsed_paragraph_split_keeps_each_years_own(self):
        new = _run_in_tenk()
        assert rr.segmentation_mode(_section(new), rr.styled_blocks(new)) == "style:b"
        assert len(rr.group_risk_paragraphs(_section(new), rr.styled_blocks(new), mode="paragraph")
                   .split("\n\n")) == 1
        src = rr.fetch_10k_risk_sections("ACME", client=_Edgar(new, _tenk(PLAIN)))
        assert src["segmentation_mode"] == "unaligned"
        assert src["segmentation_reason"] == "align_failed"
        assert src["segmentation_realigned_counts"] == {"new": 1, "prev": len(RISKS)}
        assert src["new_text"] == rr.risk_section_from_html(new)  # own (styled) split kept
        assert len(src["new_text"].split("\n\n")) == len(RISKS)
        note = rr.segmentation_note(src, "en")
        assert "(1 vs 6)" in note and "keeps its own split" in note
        assert rr.describe_mode("unaligned", "en") == "each year split on its own (could not align)"


class TestOutput:
    def test_note_and_mode_names(self):
        src = {"segmentation_reason": "one_unstyled",
               "segmentation_modes": {"new": "style:bi", "prev": "paragraph"}}
        en = rr.segmentation_note(src, "en")
        assert "bold-italic headings" in en and "paragraph rule" in en
        zh = rr.segmentation_note(src, "zh")
        assert "粗体斜体标题" in zh and "段落规则" in zh
        assert rr.describe_mode("style:b", "en") == "bold headings"

    def test_cli_text_and_json(self, monkeypatch):
        import json

        from augur.cli import main

        orig = rr.fetch_10k_risk_sections
        monkeypatch.setattr(rr, "fetch_10k_risk_sections",
                            lambda t: orig(t, client=_Edgar(_tenk(BOLD), _tenk(PLAIN))))
        out = CliRunner().invoke(main, ["--lang", "en", "risk-review", "ACME"])
        assert out.exit_code == 0, out.output
        assert "Segmentation: paragraph rule" in out.output
        assert "new: bold headings; previous: paragraph rule" in out.output

        out = CliRunner().invoke(main, ["--lang", "zh", "risk-review", "ACME"])
        assert "切分方式：段落规则" in out.output

        out = CliRunner().invoke(main, ["--lang", "en", "risk-review", "ACME", "--json"])
        payload = json.loads(out.output)
        assert payload["segmentation_mode"] == "paragraph"
        assert payload["segmentation_modes"] == {"new": "style:b", "prev": "paragraph"}
        assert "re-split with the paragraph rule" in payload["segmentation_note"]
        assert payload["unchanged_risks"] == len(RISKS)
