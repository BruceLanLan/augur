# -*- coding: utf-8 -*-
"""v14.3 i18n: persona identity / system prompts, chat prompts, dashboard
routes that were still Chinese-only, and the bots' fixed text."""

import importlib
import re

import pytest

from augur import i18n
from augur.personas.base import MarketContext

CJK = re.compile(r"[　-〿一-鿿＀-￯]")


def _agents():
    from augur.registry import _BUILTIN_AGENTS
    for aid, (mp, cn) in sorted(_BUILTIN_AGENTS.items()):
        yield aid, getattr(importlib.import_module(mp), cn)()


# ---------------------------------------------------------------- personas

def test_zh_identity_entries_match_persona_attribute():
    zh = i18n.load_catalog("persona")["zh"]
    for aid, agent in _agents():
        assert zh[f"identity_{aid}"] == agent.identity, aid


@pytest.mark.parametrize("aid", [a for a, _ in _agents()])
def test_identity_and_system_prompt_in_english(aid):
    agent = dict(_agents())[aid]
    for text in (agent.identity_text("en"), agent.get_system_prompt("en")):
        assert text.strip()
        assert not CJK.search(text), (aid, [line for line in text.splitlines() if CJK.search(line)])
    assert agent.identity_text("zh") == agent.identity
    assert agent.identity_text() == agent.identity


def test_system_prompt_default_is_chinese_and_follows_env(monkeypatch):
    from augur.personas.buffett import BuffettAgent
    from augur.personas.soros import SorosAgent
    b, s = BuffettAgent(), SorosAgent()
    assert b.get_system_prompt().startswith("你是一个Warren Buffett风格的投资者。\n人格定义：价值投资大师")
    assert b.get_system_prompt() == b.get_system_prompt("zh")
    assert s.get_system_prompt().startswith("你是George Soros，反身性理论的创造者。")
    monkeypatch.setenv("AUGUR_LANG", "en")
    assert b.get_system_prompt().startswith("You are a Warren Buffett-style investor.")
    assert s.get_system_prompt().startswith("You are George Soros")
    assert b.get_system_prompt("zh").startswith("你是一个")


def test_chinese_named_persona_prompt_uses_english_name():
    from augur.personas.duan_yongping import DuanYongpingAgent
    text = DuanYongpingAgent().get_system_prompt("en")
    assert text.startswith("You are a Duan Yongping-style investor.") or "Duan Yongping" in text.splitlines()[0]


def test_yaml_persona_accepts_lang():
    from augur.persona_loader import YamlAgent
    import inspect
    assert "lang" in inspect.signature(YamlAgent.get_system_prompt).parameters


# ---------------------------------------------------------------- chat prompts

def test_chat_system_prompt_languages():
    from augur.chat import ChatEngine
    ce = ChatEngine()
    zh = ce._build_chat_system_prompt("buffett")
    assert zh.startswith("你是投资大师「Warren Buffett」。\n你的身份与背景：\n价值投资大师")
    assert "你的核心投资哲学：护城河、owner earnings、安全边际、优质管理层" in zh
    for aid, _ in _agents():
        en = ce._build_chat_system_prompt(aid, "en")
        assert en and not CJK.search(en), (aid, en)
    assert ce._build_chat_system_prompt("li_lu", "en").startswith('You are the investment master "Li Lu"')


def test_llm_framing_language(monkeypatch):
    import augur.llm_client as lc
    seen = {}

    class _Completions:
        @staticmethod
        def create(**kw):
            seen["system"] = kw["messages"][0]["content"]
            raise RuntimeError("stop")

    class _Client:
        class chat:
            completions = _Completions

    monkeypatch.setattr(lc, "_get_client", lambda: _Client)
    lc.llm_persona_reply("SYS", [], "hi", "Warren Buffett")
    assert "你正在以「Warren Buffett」的身份" in seen["system"]
    lc.llm_persona_reply("SYS", [], "hi", "Warren Buffett", lang="en")
    assert not CJK.search(seen["system"].replace("⚠️", "")), seen["system"]
    assert "Reply in English." in seen["system"]


def test_chat_engine_passes_lang_to_llm(monkeypatch):
    import augur.llm_client as lc
    from augur.chat import ChatEngine
    calls = {}

    def fake_reply(system_prompt, history, message, persona_name="", lang=None):
        calls["system"], calls["lang"] = system_prompt, lang
        return "ok"

    monkeypatch.setattr(lc, "is_llm_available", lambda: True)
    monkeypatch.setattr(lc, "llm_persona_reply", fake_reply)
    out = ChatEngine().get_response("What about AAPL?", agent_id="dan_bin", lang="en")
    assert out["source"] == "llm" and calls["lang"] == "en"
    assert not CJK.search(calls["system"])


# ---------------------------------------------------------------- dashboard

@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient

    from dashboard.app import app
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    return TestClient(app)


@pytest.fixture
def shared_ctx(monkeypatch):
    """fetch_market_context stub that returns the *same* object every call,
    like the 3-minute fetch cache does."""
    import augur.data
    ctx = MarketContext(ticker="AAPL", price=210.0, pe=32.0, roe=0.5, gross_margins=0.46,
                        revenue_growth=0.08, sma20=205.0, sma50=200.0, sma200=190.0,
                        rsi=58.0, macd=1.2, macd_signal=0.9, volume=5e7, lang="zh")
    monkeypatch.setattr(augur.data, "fetch_market_context", lambda *a, **k: ctx)
    return ctx


def test_api_personas_lang(client):
    en = client.get("/api/personas?lang=en").json()
    assert en["lang"] == "en"
    for p in en["personas"]:
        for text in [p["name"], p["identity"], *p["philosophy"]]:
            assert not CJK.search(text), (p["agent_id"], text)
    zh = client.get("/api/personas").json()
    assert zh["lang"] == "zh"
    buffett = next(p for p in zh["personas"] if p["agent_id"] == "buffett")
    assert buffett["identity"].startswith("价值投资大师")
    one = client.get("/api/persona/li_lu?lang=en").json()
    assert one["name"] == "Li Lu" and not CJK.search(one["identity"])
    # the UI-language cookie written by i18n.js is honoured when no lang is given
    client.cookies.set("augur_lang", "en")
    assert client.get("/api/personas").json()["lang"] == "en"


def test_persona_opinion_and_compare_names(client, shared_ctx):
    op = client.get("/api/persona/buffett/opinion?ticker=AAPL&lang=en").json()
    assert op["agent_name"] == "Warren Buffett"
    assert client.get("/api/persona/buffett/opinion?ticker=AAPL").json()["agent_name"] == "沃伦·巴菲特"
    cmp_ = client.get("/api/persona/compare?persona1=buffett&persona2=dan_bin&ticker=AAPL&lang=en").json()
    assert cmp_["persona2"]["agent_name"] == "Dan Bin"
    assert shared_ctx.lang == "zh"


def test_ws_analyze_lang(client, shared_ctx):
    msgs = []
    with client.websocket_connect("/ws/analyze/AAPL?lang=en") as ws:
        while True:
            m = ws.receive_json()
            msgs.append(m)
            if m["type"] in ("consensus", "error"):
                break
    agents = [m for m in msgs if m["type"] == "agent"]
    assert len(agents) == 18
    for m in agents:
        assert not CJK.search(m["reasoning"] + m["agent_name"]), (m["agent_id"], m["reasoning"][:80])
    assert msgs[-1]["type"] == "consensus" and msgs[-1]["lang"] == "en"
    assert shared_ctx.lang == "zh"     # the shared (cached) context was not mutated


def test_ws_workflow_lang(client, shared_ctx):
    with client.websocket_connect("/ws/workflow") as ws:
        ws.send_json({"ticker": "AAPL", "steps": "analyze,consensus", "lang": "en"})
        done = None
        while done is None:
            m = ws.receive_json()
            if m["type"] in ("done", "error"):
                done = m
    assert done["type"] == "done" and done["lang"] == "en"
    names = [r["agent_name"] for r in done["results"]["analyze"].values()]
    assert "Duan Yongping" in names and not any(CJK.search(n) for n in names)
    assert not CJK.search(done["results"]["consensus"]["reasoning"])
    assert shared_ctx.lang == "zh"


def test_watchlist_run_lang(client, shared_ctx, monkeypatch):
    import augur.cron as cron
    saved = {}
    monkeypatch.setattr(cron, "load_watchlist",
                        lambda *a, **k: {"watchlist": [{"ticker": "AAPL", "pe": 30.0}]})
    monkeypatch.setattr(cron, "save_watchlist", lambda cfg, *a, **k: saved.update(cfg))
    data = client.post("/api/watchlist/run?lang=en").json()
    assert data["lang"] == "en"
    item = data["results"][0]
    for text in item.get("key_findings") or []:
        assert not CJK.search(text), text
    # the override and the language went onto a copy, not the cached context
    assert shared_ctx.lang == "zh" and shared_ctx.pe == 32.0
    monkeypatch.setattr(cron, "load_watchlist", lambda *a, **k: {"watchlist": []})
    assert client.post("/api/watchlist/run?lang=en").json()["message"] == "The watchlist is empty"
    assert client.post("/api/watchlist/run").json()["message"] == "自选股列表为空"


def test_debate_lang(client, shared_ctx):
    body = {"ticker": "AAPL", "agent_ids": ["buffett", "duan_yongping"], "lang": "en"}
    data = client.post("/api/debate", json=body).json()
    assert data["lang"] == "en" and data["summary"].startswith("Debate over")
    for r in data["rounds"]:
        assert not CJK.search(r["reasoning"] + r["agent_name"]), r["agent_id"]
    body["lang"] = ""
    assert client.post("/api/debate", json=body).json()["summary"].startswith("辩论结束")
    bad = client.post("/api/debate", json={"ticker": "AAPL", "agent_ids": ["buffett"], "lang": "en"})
    assert bad.status_code == 400 and bad.json()["detail"] == "Choose 2-4 masters"


def test_chat_route_lang(client, monkeypatch):
    import augur.llm_client as lc
    seen = {}
    monkeypatch.setattr(lc, "is_llm_available", lambda: True)
    monkeypatch.setattr(lc, "llm_persona_reply",
                        lambda sp, h, m, n="", lang=None: seen.update(sp=sp, lang=lang) or "fine")
    r = client.post("/api/chat", json={"message": "hi", "agent_id": "zhang_lei", "lang": "en"})
    assert r.status_code == 200 and seen["lang"] == "en" and not CJK.search(seen["sp"])
    empty = client.post("/api/chat", json={"message": " ", "lang": "en"})
    assert empty.json()["detail"] == "The message cannot be empty"


def test_persona_cards_follow_ui_cookie():
    from dashboard.routes.personas import _persona_meta
    en = {p["id"]: p for p in _persona_meta("en")}
    zh = {p["id"]: p for p in _persona_meta("zh")}
    assert zh["buffett"]["cn_name"] == "沃伦·巴菲特"
    assert en["buffett"]["cn_name"] == "Warren Buffett"
    for p in en.values():
        for text in [p["name"], p["cn_name"], p["description"], p["style"], p["quote"],
                     p["status"], p["country"], *p["core_principles"]]:
            assert not CJK.search(text), (p["id"], text)


# ---------------------------------------------------------------- bots

def _bot_fixtures(lang):
    from augur.consensus.engine import ConsensusEngine
    from augur.registry import AgentRegistry
    out = {}
    for name, ctx in {
        "equity": MarketContext(ticker="AAPL", price=210.0, pe=32.0, roe=0.5, gross_margins=0.46,
                                revenue_growth=0.08, sma50=200.0, sma200=190.0, lang=lang),
        "fund": MarketContext(ticker="SPY", asset_type="etf", lang=lang),
    }.items():
        results = {a.agent_id: a.analyze(ctx) for a in AgentRegistry().get_all()}
        out[name] = (ConsensusEngine().compute(results, ticker=ctx.ticker, context=ctx), results)
    return out


def _bot_texts(lang):
    import json

    from augur.bots import lark_bot, slack_bot, telegram_bot, wechat_bot
    texts = {}
    for name, (cons, results) in _bot_fixtures(lang).items():
        one = results["duan_yongping"]
        texts.update({
            f"tg/{name}": telegram_bot.format_consensus_message("AAPL", cons, results, lang),
            f"tg1/{name}": telegram_bot.format_single_agent_message("AAPL", one, lang),
            f"slack/{name}": json.dumps(slack_bot.format_consensus_blocks("AAPL", cons, results, lang), ensure_ascii=False),
            f"slack1/{name}": json.dumps(slack_bot.format_single_agent_blocks("AAPL", one, lang), ensure_ascii=False),
            f"slacktxt/{name}": slack_bot.format_consensus_text("AAPL", cons, results, lang),
            f"lark/{name}": json.dumps(lark_bot.format_lark_card("AAPL", cons, results, lang), ensure_ascii=False),
            f"larkrt/{name}": json.dumps(lark_bot.format_lark_rich_text("AAPL", cons, results, lang), ensure_ascii=False),
            f"wechat/{name}": wechat_bot.format_wechat_message("AAPL", cons, results, lang),
            f"wechat1/{name}": wechat_bot.format_single_agent_wechat("AAPL", one, lang),
        })
    texts["tg/help"] = telegram_bot.help_text(lang)
    texts["tg/personas"] = telegram_bot.personas_text(lang)
    texts["slack/help"] = json.dumps(slack_bot.format_help_blocks(lang), ensure_ascii=False)
    texts["slack/personas"] = json.dumps(slack_bot.format_personas_blocks(lang), ensure_ascii=False)
    return texts


def test_bot_text_in_english():
    for key, text in _bot_texts("en").items():
        bad = [line for line in text.splitlines() if CJK.search(line)]
        assert not bad, (key, bad[:3])


def test_bot_text_default_chinese():
    texts = _bot_texts("zh")
    assert texts["tg/equity"].startswith("\U0001f989 Augur 共识分析 — AAPL")
    assert "━━━ Agent 明细 ━━━" in texts["tg/equity"]
    assert texts["tg/help"].startswith("\U0001f989 *Augur - 多智能体投资分析系统*")
    assert texts["wechat/equity"].startswith("**\U0001f989 Augur 共识分析 - AAPL**")
    assert '"zh_cn"' in texts["larkrt/equity"]
    assert '"en_us"' in _bot_texts("en")["larkrt/equity"]


def test_bot_lang_resolution(monkeypatch):
    from augur.bots.utils import bot_lang
    for bot in ("telegram", "slack", "lark", "wechat"):
        assert bot_lang(bot) == "zh"
    monkeypatch.setenv("AUGUR_LANG", "en")
    assert bot_lang("wechat") == "en"
    monkeypatch.setenv("AUGUR_WECHAT_LANG", "zh")
    assert bot_lang("wechat") == "zh" and bot_lang("slack") == "en"
    monkeypatch.setenv("AUGUR_SLACK_LANG", "zh-CN")
    assert bot_lang("slack") == "zh"
    assert bot_lang("slack", "en") == "en"


def test_bot_help_and_personas_follow_env(monkeypatch):
    from augur.bots import lark_bot, wechat_bot
    lark = lark_bot.LarkEventBot.__new__(lark_bot.LarkEventBot)
    gewe = wechat_bot.GeWeChatBot.__new__(wechat_bot.GeWeChatBot)
    wecom = wechat_bot.WeComBot.__new__(wechat_bot.WeComBot)
    assert lark._help_text().startswith("\U0001f989 Augur - 多智能体投资分析")
    assert "大宇 (BTCdayu)" in gewe._personas_text()
    monkeypatch.setenv("AUGUR_LARK_LANG", "en")
    monkeypatch.setenv("AUGUR_WECHAT_LANG", "en")
    for text in (lark._help_text(), lark._personas_text(), gewe._help_text(),
                 gewe._personas_text(), wecom._help_text(), wecom._personas_text()):
        assert not CJK.search(text), text[:200]
    # the English help only advertises commands the parsers accept
    assert lark.handle_message({"event": {"message": {"message_type": "text",
                                                      "content": '{"text": "help"}'}}}).startswith("\U0001f989 Augur")


def test_bot_context_language_and_cache_copy(monkeypatch):
    import augur.data
    from augur.bots import lark_bot, slack_bot, telegram_bot, wechat_bot
    shared = MarketContext(ticker="AAPL", price=1.0, lang="zh")
    monkeypatch.setattr(augur.data, "fetch_market_context", lambda *a, **k: shared)
    monkeypatch.setenv("AUGUR_TELEGRAM_LANG", "en")
    ctx = telegram_bot._build_market_context("AAPL", {})
    assert ctx.lang == "en" and ctx is not shared and shared.lang == "zh"
    assert telegram_bot._build_market_context("AAPL", {"pe": 30.0}).lang == "en"
    for mod in (slack_bot, lark_bot, wechat_bot):
        assert mod._build_market_context("AAPL", {"pe": 30.0}).lang == "zh"
        assert mod._build_market_context("AAPL", {"pe": 30.0}, "en").lang == "en"


def test_dashboard_route_keys_and_placeholders():
    """Static check of ``t("dashboard.key", lang, ...)`` calls in the routes
    (tests/test_i18n.py does the same for src/augur)."""
    import ast
    from pathlib import Path
    routes = Path(__file__).resolve().parents[1] / "src" / "dashboard"
    problems, checked = [], 0
    for path in [*routes.glob("*.py"), *(routes / "routes").glob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("t", "_t") and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
                    and "." in node.args[0].value):
                continue
            key, given = node.args[0].value, {kw.arg for kw in node.keywords}
            checked += 1
            for lang in ("zh", "en"):
                tpl = i18n.template(key, lang)
                if tpl is None:
                    problems.append(f"{path.name}:{node.lineno} {key} missing")
                elif set(i18n.placeholders(tpl)) - given:
                    problems.append(f"{path.name}:{node.lineno} {key} [{lang}] kwargs")
    assert checked >= 15 and not problems, (checked, problems)
