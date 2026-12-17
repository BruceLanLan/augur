# -*- coding: utf-8 -*-
"""v15.0.1: every dashboard surface that shows a consensus score next to a
signal uses the signal-consistent text (6.9909 NEUTRAL -> "6.99", not "7.0"),
same rule as augur.consensus_display.score_text."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from augur.consensus_display import score_text

TPL = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates"


def _read(name):
    return (TPL / name).read_text(encoding="utf-8")


def _helpers_js() -> str:
    base = _read("base.html")
    parts = []
    for name in ("augurIsWithheld", "augurFixed", "augurScoreText", "consScoreText"):
        m = re.search(r"    function %s\(.*?\n    }\n" % name, base, re.S)
        assert m, name
        parts.append(m.group(0))
    return "\n".join(parts)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_score_helpers_follow_signal():
    cases = [
        ({"signal": "neutral"}, 6.9909), ({"signal": "bullish"}, 6.99999),
        ({"consensus_signal": "neutral"}, 4.0001), ({"signal": "bullish"}, 7.25),
        ({}, 6.9909), ({"signal": "neutral", "withheld": True}, 5.0),
    ]
    script = _helpers_js() + (
        "const cases = %s;\n"
        "console.log(JSON.stringify(cases.map(c => augurScoreText(c[0], c[1]))));\n"
    ) % json.dumps(cases)
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    js = json.loads(out.stdout)
    expected = []
    for x, s in cases:
        if x.get("withheld"):
            expected.append("--")
        else:
            expected.append(score_text(s, x.get("signal") or x.get("consensus_signal")))
    assert js == expected
    assert js[0] == "6.99"


def test_report_page_score_card_uses_signal_consistent_text():
    rv = _read("report_view.html")
    assert "consScoreText(score, signal) + '/10'" in rv
    assert "createScoreGauge(score, 10, signal)" in rv
    gauge = re.search(r"function createScoreGauge\(.*?\n}\n", rv, re.S).group(0)
    assert "augurFixed(score, 1)" not in gauge


@pytest.mark.parametrize("name,needle", [
    ("stocks.html", "consScoreText(rec.score, rec.signal)"),
    ("stocks.html", "consScoreText(item.result.score, signal)"),
    ("stocks.html", "createScoreGauge(score, 10, signal)"),
    ("scanner.html", "consScoreText(row.consensus_score, row.consensus_signal)"),
    ("portfolio.html", "consScoreText(h.score, h.signal)"),
])
def test_consensus_score_surfaces_use_cons_score_text(name, needle):
    assert needle in _read(name)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_report_page_grade_matches_markdown_grade():
    """/report and the stock page show the grade the markdown printed (augur.report._score_to_grade);
    without one it falls back to the same cutoffs (v15.0.1; was 8/7/6/5/4)."""
    from augur.report import _score_to_grade, _tr

    rv = _read("report_view.html")
    fn = re.search(r"    function augurGrade\(.*?\n    }\n", _read("base.html"), re.S).group(0)
    assert "augurGrade(rpMarkdown, score)" in rv
    assert "augurGrade(md, cons.score || 0)" in _read("stocks.html")
    assert "s >= 8) grade" not in _read("stocks.html")
    scores = [9.0, 8.5, 8.4, 7.5, 7.46, 7.0, 6.5, 6.0, 5.5, 5.0, 4.5, 4.0, 3.0, 2.9]
    cases, expected = [], []
    for lang in ("zh", "en"):
        _ = _tr(lang)
        for key in ("row_score_grade", "row_score_grade_card"):
            for s in scores:
                g, label = _score_to_grade(s, lang)
                # A different score in the markdown than the one passed proves the
                # page reads the markdown's grade first.
                cases.append([f"# R\n\n{_(key, score=s, grade=g, label=label)}\n", 0])
                expected.append(g)
    for s in scores:  # no grade in the markdown: same cutoffs as _score_to_grade
        cases.append(["no grade row", s])
        expected.append(_score_to_grade(s)[0])
    script = fn + "console.log(JSON.stringify(%s.map(c => augurGrade(c[0], c[1]))));" % json.dumps(cases)
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == expected


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_score_text_last_resort_matches_python():
    """6.99996 NEUTRAL is "6.9999" on the CLI and the dashboard, never "7.0"."""
    cases = [[6.99996, "neutral"], [6.999999, "neutral"], [4.00004, "neutral"],
             [6.9909, "neutral"], [7.25, "bullish"], [3.95, "bearish"], [2.25, None]]
    script = _helpers_js() + "console.log(JSON.stringify(%s.map(c => consScoreText(c[0], c[1]))));" % json.dumps(cases)
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [score_text(s, sig) for s, sig in cases]
