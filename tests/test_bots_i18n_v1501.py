# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 54): bots use the localized persona names, and the
ja/ko backtest rule texts carry the v15 meaning (the majority rule is a vote
of the masters' signals, not the live consensus score)."""

import re
from pathlib import Path

import pytest

from augur.personas.base import AgentResponse, SignalType

ROOT = Path(__file__).resolve().parents[1]


def _results():
    return {aid: AgentResponse(agent_id=aid, agent_name=name, signal=SignalType.BULLISH,
                               confidence=0.7, score=7.5, reasoning="r", coverage_confidence=1.0)
            for aid, name in (("buffett", "Warren Buffett"), ("graham", "Benjamin Graham"),
                              ("munger", "Charlie Munger"))}


def _consensus():
    return AgentResponse(agent_id="consensus", agent_name="Consensus", signal=SignalType.BULLISH,
                         confidence=0.7, score=7.5, reasoning="", coverage_confidence=1.0)


@pytest.mark.parametrize("module,func", [
    ("augur.bots.telegram_bot", "format_consensus_message"),
    ("augur.bots.wechat_bot", "format_wechat_message"),
    ("augur.bots.slack_bot", "format_consensus_text"),
])
def test_bot_consensus_uses_chinese_names_in_zh(module, func):
    import importlib

    fn = getattr(importlib.import_module(module), func)
    zh = fn("AAPL", _consensus(), _results(), "zh")
    assert "巴菲特" in zh and "Warren Buffett" not in zh
    en = fn("AAPL", _consensus(), _results(), "en")
    assert "Warren Buffett"[:8] in en


def test_bot_single_agent_name_zh():
    from augur.bots.telegram_bot import format_single_agent_message

    out = format_single_agent_message("AAPL", _results()["buffett"], "zh")
    assert "巴菲特" in out and "Warren Buffett" not in out


def test_abstained_line_localized():
    from augur.bots.utils import abstained_line

    r = _results()["graham"]
    assert "格雷厄姆" in abstained_line([r], "zh")


def _js_value(js, lang_block_start, key):
    i = js.index(lang_block_start)
    m = re.compile(r'"%s":\s*"([^"]*)"' % re.escape(key)).search(js, i)
    return m.group(1)


@pytest.mark.parametrize("block,needle", [("    ja: {", "コンセンサススコアではない"),
                                          ("    ko: {", "컨센서스 점수가 아님")])
def test_ja_ko_rule_texts_say_not_live_score(block, needle):
    js = (ROOT / "src" / "dashboard" / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    assert needle in _js_value(js, block, "backtest-rule-majority")
    assert needle in _js_value(js, block, "backtest-equity-rule")
    hint = _js_value(js, block, "backtest-rule-hint")
    assert "BACKTEST_METRICS" in hint
