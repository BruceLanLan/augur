# -*- coding: utf-8 -*-
"""CLI hygiene fixes in v14.5 (stream E)."""
import warnings

import pytest


class TestYfinanceWarningFilter:
    def test_only_yfinance_inplace_warnings_are_hidden(self):
        errors = pytest.importorskip("pandas.errors")
        cat = getattr(errors, "Pandas4Warning", None)
        if cat is None:
            pytest.skip("pandas without Pandas4Warning")
        from augur.data import quiet_yfinance_warnings

        msg = "The inplace keyword in DataFrame.drop is deprecated"
        with warnings.catch_warnings(record=True) as seen:
            warnings.simplefilter("always")
            quiet_yfinance_warnings()
            warnings.warn_explicit(msg, cat, "utils.py", 1, module="yfinance.utils")
            warnings.warn_explicit(msg, cat, "x.py", 1, module="augur.something")
            warnings.warn_explicit("Other deprecation", cat, "utils.py", 2, module="yfinance.utils")
        assert [(str(w.message)) for w in seen] == [msg, "Other deprecation"]


class TestSkillHelp:
    def test_help_names_profiles_and_full_run_summary(self):
        from click.testing import CliRunner

        from augur.cli import main

        out = CliRunner().invoke(main, ["skill", "--help"]).output
        assert "Not to be confused" not in out
        assert "profiles" in out and "formerly `augur skills`" in out
        run_line = next(ln for ln in out.splitlines() if ln.strip().startswith("run "))
        assert run_line.split(None, 1)[1] == "Run a skill on a ticker."


class TestReportPlurals:
    """English verdicts agree in number; Chinese text is unchanged."""

    def _split_bear(self, lang, bull, bear, neut):
        from augur.i18n import Translator
        from augur.report import _counted
        _ = Translator(lang, "report")
        return _("verdict_split_bear", bull_part=_counted(_, "vs_bull", bull, themes="Value"),
                 bear_part=_counted(_, "vs_bear", bear, themes="Growth Investing"),
                 neut_part=_counted(_, "vs_neut", neut))

    def test_english_singular_and_plural(self):
        assert self._split_bear("en", 3, 1, 1) == (
            "3 masters (mainly Value) are bullish, 1 (mainly Growth Investing) is cautious, "
            "and 1 is neutral.")
        assert self._split_bear("en", 1, 2, 2) == (
            "1 master (mainly Value) is bullish, 2 (mainly Growth Investing) are cautious, "
            "and 2 are neutral.")

    def test_chinese_text_unchanged(self):
        # The v14.4 template, verbatim.
        old = "{bull} 位大师（以{bull_themes}为主）看多，{bear} 位（以{bear_themes}为主）持谨慎态度，{neut} 位中性观望。"
        for counts in ((3, 1, 1), (1, 2, 0)):
            bull, bear, neut = counts
            assert self._split_bear("zh", *counts) == old.format(
                bull=bull, bear=bear, neut=neut, bull_themes="Value", bear_themes="Growth Investing")
        from augur.i18n import Translator
        from augur.report import _counted
        _ = Translator("zh", "report")
        for n in (1, 4):
            assert _("verdict_split_neut", bull_part=_counted(_, "vs_bull", 2, themes="X"),
                     rest_part=_counted(_, "vs_rest_neut", n)) == f"2 位大师（以X为主）看多，其余 {n} 位保持中性。"

    def test_theme_verdict(self):
        from augur.report import _theme_verdict
        assert "but 1 remains neutral" in _theme_verdict(2, 1, 0, 6.0, "en")
        assert "but 2 remain neutral" in _theme_verdict(2, 2, 0, 6.0, "en")
        assert _theme_verdict(2, 1, 0, 6.0, "zh") == "本流派整体偏积极，但仍有 1 位保持中性，分歧在于估值与时机。"


def test_fetch_shows_debt_ratio_as_percent():
    from augur.cli_commands.data import fetch_text_lines
    from augur.personas.base import MarketContext

    ctx = MarketContext(ticker="ACME", price=10.0, market_cap=5.0, debt_ratio=0.301)
    line = next(ln for ln in fetch_text_lines(ctx) if ln.startswith("Debt Ratio"))
    assert line.split()[-1] == "30.1%"
