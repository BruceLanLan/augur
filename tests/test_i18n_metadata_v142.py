"""v14.2: persona metadata (philosophy keywords) follows the context language."""
import re

import pytest

from augur.personas.base import MarketContext
from augur.registry import AgentRegistry

CJK = re.compile(r"[一-鿿]")


def _ctx(lang):
    return MarketContext(ticker="AAPL", price=190.0, market_cap=2900.0, pe=30.0, pb=40.0,
                         roe=0.5, revenue_growth=0.08, sector="Technology", rsi=55.0, lang=lang)


@pytest.fixture(scope="module")
def agents():
    reg = AgentRegistry()
    return reg.agents if hasattr(reg, "agents") else reg._agents


def test_english_philosophy_has_no_cjk(agents):
    for aid, agent in agents.items():
        meta = agent.analyze(_ctx("en")).metadata
        if "philosophy" in meta:
            assert not CJK.search(" ".join(meta["philosophy"])), aid


def test_chinese_philosophy_unchanged(agents):
    for aid, agent in agents.items():
        meta = agent.analyze(_ctx("zh")).metadata
        if "philosophy" in meta:
            assert meta["philosophy"] == list(agent.philosophy), aid
