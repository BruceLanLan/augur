# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 45): one rounding rule for shown scores.

Python's ``round`` / ``{:.1f}`` is half-to-even on the binary value
(2.25 -> 2.2) while the dashboard's ``toFixed`` rounded the binary value
half-up (2.25 -> 2.3), so a persona at x.x5 differed by 0.1 between the CLI
and the dashboard. Both now round half-up on the shortest decimal form.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from augur.consensus_display import display_persona_score, round_score, score_fixed, shown_score

CASES = [2.25, 0.15, 2.35, 6.65, 6.95, 7.05, 1.005, 0.0, 10.0, 4.45, 5.55, 3.14159, 9.999, 0.05]


def test_round_score_half_up_on_decimal_form():
    assert round_score(2.25) == pytest.approx(2.3)
    assert round_score(0.15) == pytest.approx(0.2)  # 0.1499... in binary
    assert round_score(2.24) == pytest.approx(2.2)
    assert round_score(1.005, 2) == pytest.approx(1.01)
    assert score_fixed(2.25) == "2.3"
    assert score_fixed(10.0) == "10.0"
    assert round_score(float("nan")) != round_score(float("nan"))


def test_persona_score_display_uses_rule():
    assert display_persona_score({"score": 2.25}) == "2.3/10"
    assert display_persona_score({"score": 2.25}, "{:.1f}") == "2.3"


def test_consensus_shown_score_uses_rule():
    # 5.25 is neutral either way; shown with the same half-up rule.
    assert shown_score(5.25)[0] == pytest.approx(5.3)


def test_timemachine_text_persona_row_half_up():
    from augur.timemachine import render_text

    result = {
        "ticker": "AAPL", "requested_date": "2024-12-02", "as_of": "2024-12-02",
        "price_traded": 100.0, "coverage_label": "full",
        "consensus": {"signal": "neutral", "score": 5.0, "confidence": 0.5},
        "personas": {"buffett": {"applicable": True, "score": 2.25, "signal": "bearish",
                                 "fields_missing": []}},
    }
    text = render_text(result, "en")
    row = [line for line in text.splitlines() if "buffett" in line.lower()]
    assert row and "2.3" in row[0] and "2.2" not in row[0]


def _base_helper_js() -> str:
    base = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates" / "base.html"
    m = re.search(r"    function augurFixed\(.*?\n    }\n", base.read_text(encoding="utf-8"), re.S)
    assert m, "augurFixed helper missing from base.html"
    return m.group(0)


def test_dashboard_helper_present_and_used():
    _base_helper_js()
    tm = (Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates" / "timemachine.html").read_text(encoding="utf-8")
    assert "Number(p.score).toFixed(1)" not in tm
    assert "augurFixed(Number(p.score), 1)" in tm


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_dashboard_helper_matches_python():
    script = _base_helper_js() + (
        "const cases = %s;\n"
        "console.log(JSON.stringify(cases.map(c => [augurFixed(c, 1), augurFixed(c, 2)])));\n"
    ) % json.dumps(CASES)
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    js = json.loads(out.stdout)
    py = [[score_fixed(c, 1), score_fixed(c, 2)] for c in CASES]
    assert js == py


def test_persona_reasoning_score_half_up():
    """Persona reasoning templates ({total:.1f}) use the same rule as the
    tables (augur.i18n wraps score/total fields)."""
    from augur.i18n import t
    from augur.rounding import ScoreFloat

    assert f"{ScoreFloat(2.25):.1f}" == "2.3"
    assert f"{ScoreFloat(2.25):.0%}" == "225%"
    text = t("timemachine.consensus_line", "en", signal="neutral", score="5.3", confidence=0.5)
    assert "5.3/10" in text
    from augur.i18n import SCORE_FIELDS
    assert {"score", "total"} <= SCORE_FIELDS


def test_disagreement_scores_half_up():
    from augur.rounding import round_half_up
    assert round_half_up(6.25, 1) == pytest.approx(6.3)


def test_report_debate_and_theme_scores_half_up():
    """The debate line and the school average round like the persona header."""
    from augur.i18n import t
    for lang in ("zh", "en"):
        text = t("report.debate_focus", lang, bull="A", bull_score=7.25, bear="B", bear_score=2.25, spread=5.0)
        assert "7.3/10" in text and "2.3/10" in text
        assert "6.5/10" in t("report.theme_consensus", lang, bull=1, neut=1, bear=0, avg=6.45)
        assert "7.3/10" in t("report.agent_header", lang, name="A", signal="x", score=7.25, conf=0.5)
