# -*- coding: utf-8 -*-
"""v14.2: risk-review pairs reworded risk factors instead of reporting new + removed.

``fixtures/risk_review_aapl_excerpt.json`` holds seven / six risk factors
copied unchanged from Apple's two latest 10-K Item 1A sections (see its
``_source``): the boilerplate intro, three heavily reworded risks (product
defects, confidential information, legal proceedings), one genuinely new risk
(artificial intelligence), one identical risk (tax) and one lightly edited
risk (stock price). Before v14.2 this excerpt produced 4 "new" and 3
"removed" items and the intro counted as a critical risk.
"""
import dataclasses
import json
from pathlib import Path

from click.testing import CliRunner

import augur.risk_review as rr
from augur.risk_review import RiskReviewer

FIX = json.loads((Path(__file__).parent / "fixtures" / "risk_review_aapl_excerpt.json").read_text(encoding="utf-8"))
NEW_TEXT = "\n\n".join(FIX["new"])
PREV_TEXT = "\n\n".join(FIX["prev"])


def _report():
    return RiskReviewer("AAPL").review(NEW_TEXT, PREV_TEXT)


def test_aapl_reworded_risks_are_modified_not_new_and_removed():
    r = _report()
    assert r.total_risks == 6, "intro paragraph is not a risk factor"
    assert [x.description[:40] for x in r.new_risks] == ["Artificial intelligence technologies are"]
    assert r.removed_risks == []
    starts = sorted(x.description[:30] for x in r.modified_risks)
    assert starts == sorted([
        "The Company’s products, servic",      # design and manufacturing defects (+AI wording)
        "The Company experiences cybers",      # was "Losses or unauthorized access ..."
        "The Company is subject to the ",      # legal proceedings, new heading
        "The price of the Company’s sto",      # lightly edited
    ])
    assert r.unchanged_risks == 1              # tax risk, identical
    assert len(r.new_risks) + len(r.modified_risks) + r.unchanged_risks == r.total_risks


def test_modified_items_carry_similarity_and_previous_text(monkeypatch):
    monkeypatch.setenv("AUGUR_LANG", "en")
    r = _report()
    sims = [x.similarity for x in r.modified_risks]
    assert sims == sorted(sims), "most-changed first"
    for x in r.modified_risks:
        assert RiskReviewer.MATCH_SIMILARITY <= x.similarity < RiskReviewer.UNCHANGED_SIMILARITY
        assert x.is_modified and not x.is_new and x.previous_description
    legal = next(x for x in r.modified_risks if "legal proceedings" in x.description)
    assert legal.previous_description.startswith("The Company’s business, results of operations")
    assert "summarizes" not in r.summary and "4 risk(s) reworded or modified" in r.summary


def test_new_ai_risk_is_far_below_the_match_threshold():
    ai = next(p for p in FIX["new"] if p.startswith("Artificial intelligence"))
    best = max(RiskReviewer.similarity(ai, p) for p in FIX["prev"])
    assert best < RiskReviewer.MATCH_SIMILARITY / 2


def test_intro_is_not_a_critical_risk():
    r = _report()
    assert not any(x.description.startswith("The following summarizes") for x in r.critical_risks)
    assert all(not x.description.startswith("The following") for x in RiskReviewer().extract_risks(NEW_TEXT))


def test_intro_detection_is_limited_to_the_section_opening():
    risk = ("The Company depends on suppliers. Supply disruption could materially adversely "
            "affect results, as further described below in this risk factor and elsewhere.")
    intros = [
        "The following summarizes factors that could have a material adverse effect on the business.",
        "You should carefully consider the risks described below, together with all other information.",
        "Investing in our common stock involves a high degree of risk. The risks below are not the only risks we face.",
        "Item 1A. Risk Factors In addition to the other information set forth in this report, consider the following.",
    ]
    for intro in intros:
        risks = RiskReviewer().extract_risks(f"{intro}\n\n{risk}\n\n{risk.replace('suppliers', 'retailers')}")
        assert len(risks) == 2, intro
    # Intro wording in the middle of the section is a risk factor, kept as is.
    text = f"{risk}\n\n{intros[1]}\n\n{risk.replace('suppliers', 'retailers')}"
    assert len(RiskReviewer().extract_risks(text)) == 3
    assert not RiskReviewer._is_intro(risk)


def test_best_match_assignment_beats_first_hit():
    base = "the company faces intense competition in markets for smartphones tablets and wearables "
    prev = [base + "from large rivals " * 3, base + "and pricing pressure could reduce margins " * 3]
    # new[0] resembles both priors but prev[1] most; new[1] matches only prev[0].
    new = [base + "and pricing pressure could reduce margins " * 2 + "from large rivals",
           base + "from large rivals " * 3 + "in asia"]
    out = RiskReviewer()._assign_matches(new, prev)
    assert {i: j for i, (j, _) in out.items()} == {0: 1, 1: 0}


def test_cli_lists_modified_risks_with_similarity(monkeypatch):
    from augur.cli import main

    src = {"new_text": NEW_TEXT, "prev_text": PREV_TEXT, "new_accession": "n-acc", "new_filed": "2026-11-03",
           "prev_accession": "p-acc", "prev_filed": "2025-10-31"}
    monkeypatch.setattr(rr, "fetch_10k_risk_sections", lambda t: src)
    out = CliRunner().invoke(main, ["--lang", "en", "risk-review", "AAPL"])
    assert out.exit_code == 0, out.output
    assert "── Modified (most changed first) (4) ──" in out.output
    assert "% similar]" in out.output
    assert "── Removed" not in out.output

    js = CliRunner().invoke(main, ["risk-review", "AAPL", "--json"])
    payload = json.loads(js.output)
    assert len(payload["modified_risks"]) == 4 and payload["removed_risks"] == []
    assert all(0 < m["similarity"] < 1 for m in payload["modified_risks"])
    # Full paragraph text is used for matching but not dumped into the JSON.
    assert max(len(json.dumps(m)) for m in payload["modified_risks"]) < 2000


def test_report_dataclass_keeps_legacy_fields():
    names = {f.name for f in dataclasses.fields(rr.RiskReviewReport)}
    assert {"new_risks", "escalated_risks", "removed_risks", "unchanged_risks",
            "critical_risks", "summary", "modified_risks"} <= names


def test_same_heading_with_rewritten_body_is_one_modified_risk():
    """NVDA FY2026: identical headings whose bodies were regrouped scored < 0.40."""
    heading = "Business disruptions could harm our operations, lead to a decline in revenue and increase our costs."
    prev = [f"{heading} Our worldwide operations could be disrupted by earthquakes, telecommunications "
            "failures, water shortages, tsunamis, floods, hurricanes, typhoons, fires, extreme weather."]
    new = [f"Table of Contents {heading} Cyber-attacks, power loss, pandemics and geopolitical conflict "
           "in regions where our suppliers operate may interrupt production and logistics for long periods."]
    r = RiskReviewer().review("\n\n".join(new), "\n\n".join(prev))
    assert r.new_risks == [] and r.removed_risks == []
    assert len(r.modified_risks) == 1
    assert r.modified_risks[0].similarity < RiskReviewer.UNCHANGED_SIMILARITY
    # A short shared heading ("Risks Related to Our Business") is not enough.
    assert RiskReviewer._title_key("Risks Related to Our Business") == ""
