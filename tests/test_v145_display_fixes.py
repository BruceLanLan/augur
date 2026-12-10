"""v14.5 leftover fixes: localized agent names in dashboard APIs, the report
page regex, and the zh consensus text."""

import re
from pathlib import Path

from augur.personas.base import MarketContext

CJK = re.compile(r"[一-鿿]")
_TEMPLATES = Path(__file__).resolve().parent.parent / "src" / "dashboard" / "templates"


def test_localized_agent_name():
    from dashboard.routes.personas import localized_agent_name
    assert localized_agent_name("lynch", "zh") == "彼得·林奇"
    assert localized_agent_name("lynch", "en") == "Peter Lynch"
    assert localized_agent_name("lynch", "ja") == "Peter Lynch"
    assert localized_agent_name("duan_yongping", "en") == "Duan Yongping"
    # non-zh keeps the response's own (already English) name
    assert localized_agent_name("dayu", "en", "Dayu (BTCdayu)") == "Dayu (BTCdayu)"
    # custom persona: keeps the fallback; agent_id is untouched
    assert localized_agent_name("my_custom", "zh", "My Guru") == "My Guru"


def test_dashboard_analyze_agent_names_follow_lang(monkeypatch):
    from fastapi.testclient import TestClient

    from dashboard.app import app
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    client = TestClient(app)
    q = "price=210&pe=32&roe=0.5&gross_margins=0.46&auto_fetch=false"
    zh = {a["agent_id"]: a["agent_name"] for a in client.get(f"/api/analyze/AAPL?{q}&lang=zh").json()["agents"]}
    en = {a["agent_id"]: a["agent_name"] for a in client.get(f"/api/analyze/AAPL?{q}&lang=en").json()["agents"]}
    assert set(zh) == set(en)
    assert zh["lynch"] == "彼得·林奇" and en["lynch"] == "Peter Lynch"
    # Serenity is a handle and stays Latin in zh; every other built-in has a zh name.
    assert all(CJK.search(n) for aid, n in zh.items() if aid != "serenity"), zh
    assert not any(CJK.search(n) for n in en.values()), en
    # en names are exactly the personas' own English display names
    from augur.registry import AgentRegistry
    assert en == {a.agent_id: a.display_name("en") for a in AgentRegistry().get_all()}


def test_zh_consensus_reasoning_has_no_english_note(monkeypatch):
    from augur.consensus.engine import ConsensusEngine
    from augur.registry import AgentRegistry
    monkeypatch.setattr("augur.consensus.weighting.fetch_macro_features",
                        lambda *_a, **_k: {"regime": "SIDEWAYS"})
    ctx = MarketContext(ticker="AAPL", price=210, pe=32, roe=0.5, sector="Technology", lang="zh")
    results = {a.agent_id: a.analyze(ctx) for a in AgentRegistry().get_all()}
    cons = ConsensusEngine().compute(results, ticker="AAPL", context=ctx)
    assert cons.reasoning.endswith("位大师的共识；市场环境：震荡市；行业：科技"), cons.reasoning
    assert not re.search(r"Consensus|Regime|Industry", cons.reasoning)


def test_templates_have_no_raw_newline_inside_regex_class():
    """A literal newline inside a JS regex ``[^|\\n]`` is a SyntaxError
    ("Invalid regular expression: missing /") that kills the whole script."""
    bad = []
    for path in _TEMPLATES.glob("*.html"):
        for m in re.finditer(r"\[\^[^\]\n]*\n", path.read_text(encoding="utf-8")):
            bad.append(f"{path.name}:{path.read_text(encoding='utf-8').count(chr(10), 0, m.start()) + 1}")
    assert not bad, bad
