# -*- coding: utf-8 -*-
"""v14.2 i18n: message catalogs, language resolution, English persona text."""

import ast
import importlib
import re
from pathlib import Path

import pytest

from augur import i18n
from augur.personas.base import MarketContext

_SRC = Path(__file__).resolve().parents[1] / "src" / "augur"
CJK = re.compile(r"[　-〿一-鿿＀-￯]")

# Built-in personas whose user-facing text lives in augur/locales/<id>.py.
CONVERTED_PERSONAS = [
    "arps", "aschenbrenner", "buffett", "cathie_wood", "dalio", "dan_bin", "dayu",
    "duan_yongping", "fisher", "graham", "li_lu", "lynch", "marks", "munger",
    "serenity", "soros", "thiel", "zhang_lei",
]


def test_all_builtin_personas_converted():
    from augur.registry import _BUILTIN_AGENTS
    assert sorted(_BUILTIN_AGENTS) == sorted(CONVERTED_PERSONAS)


# ---------------------------------------------------------------- resolution

def test_normalize_and_resolve(monkeypatch):
    assert i18n.normalize_lang("en-US") == "en"
    assert i18n.normalize_lang("zh_CN") == "zh"
    assert i18n.normalize_lang("EN") == "en"
    assert i18n.normalize_lang("ja") == "en"
    assert i18n.normalize_lang("ko-KR") == "en"
    assert i18n.normalize_lang("xx") is None
    assert i18n.normalize_lang("") is None
    assert i18n.resolve_lang() == "zh"
    monkeypatch.setenv("AUGUR_LANG", "en")
    assert i18n.resolve_lang() == "en"
    assert i18n.resolve_lang("zh") == "zh"          # explicit beats env
    assert i18n.resolve_lang("bogus") == "en"       # unknown explicit -> env
    monkeypatch.setenv("AUGUR_LANG", "bogus")
    assert i18n.resolve_lang() == "zh"


def test_market_context_lang_default(monkeypatch):
    assert MarketContext(ticker="X").lang == "zh"
    monkeypatch.setenv("AUGUR_LANG", "en")
    assert MarketContext(ticker="X").lang == "en"
    assert MarketContext(ticker="X", lang="zh").lang == "zh"


def test_lookup_fallback_and_missing_key():
    assert i18n.t("common.na", "en") == "N/A"
    assert i18n.t("common.no_such_key", "en") == "common.no_such_key"
    assert i18n.t("no_such_namespace.x") == "no_such_namespace.x"
    _ = i18n.Translator("en", "common")
    assert _("fund_not_applicable", name="X", asset="ETF").startswith("Not applicable")
    assert _("common.na") == "N/A"


# ---------------------------------------------------------------- catalogs

def _catalogs():
    for ns in i18n.catalog_namespaces():
        yield ns, i18n.load_catalog(ns)


def test_every_catalog_has_zh_and_en_with_same_keys():
    problems = []
    for ns, cat in _catalogs():
        zh, en = cat.get("zh", {}), cat.get("en", {})
        if not zh or not en:
            problems.append(f"{ns}: missing zh or en")
            continue
        for k in sorted(set(zh) ^ set(en)):
            problems.append(f"{ns}.{k}: only in {'zh' if k in zh else 'en'}")
    assert not problems, "\n".join(problems)


def test_placeholders_match_across_languages():
    problems = []
    for ns, cat in _catalogs():
        for lang, msgs in cat.items():
            if lang == "zh":
                continue
            for k, tpl in msgs.items():
                ref = cat["zh"].get(k)
                if ref is None:
                    continue
                if sorted(set(i18n.placeholders(tpl))) != sorted(set(i18n.placeholders(ref))):
                    problems.append(f"{ns}.{k} [{lang}]: {i18n.placeholders(tpl)} "
                                    f"vs zh {i18n.placeholders(ref)}")
    assert not problems, "\n".join(problems)


def test_english_catalogs_have_no_cjk():
    problems = [f"{ns}.{k}: {v!r}" for ns, cat in _catalogs()
                for k, v in cat.get("en", {}).items() if CJK.search(v)]
    assert not problems, "\n".join(problems)


def test_zh_philosophy_entries_match_persona_attribute():
    from augur.registry import _BUILTIN_AGENTS
    for aid in CONVERTED_PERSONAS:
        mp, cn = _BUILTIN_AGENTS[aid]
        agent = getattr(importlib.import_module(mp), cn)()
        zh = i18n.load_catalog(aid)["zh"].get("philosophy")
        if zh is not None:
            assert zh.split("|") == agent.philosophy, aid


def _literal_keys(tree, namespace):
    """Literal first arguments of ``_("...")`` / ``t("...")`` calls."""
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and isinstance(node.func, ast.Name) and node.func.id in ("_", "_t", "t")):
            key = node.args[0].value
            yield key if "." in key else f"{namespace}.{key}"


@pytest.mark.parametrize("aid", CONVERTED_PERSONAS)
def test_persona_catalog_keys_exist(aid):
    tree = ast.parse((_SRC / "personas" / f"{aid}.py").read_text(encoding="utf-8"))
    missing = [k for k in _literal_keys(tree, aid) if i18n.template(k, "zh") is None]
    assert not missing, missing


def _cjk_literals_in_code(path: Path):
    """CJK string literals outside docstrings, comments and ``__init__``
    (identity / philosophy / weights are persona definitions, not output)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in ("__init__", "get_system_prompt"):
            skip.update(id(n) for n in ast.walk(node))
    hits = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and id(node) not in docstrings and id(node) not in skip
                and CJK.search(node.value)):
            hits.append(f"{path.name}:{node.lineno}: {node.value[:60]!r}")
    return hits


@pytest.mark.parametrize("aid", CONVERTED_PERSONAS)
def test_converted_persona_code_has_no_cjk_output_literals(aid):
    hits = _cjk_literals_in_code(_SRC / "personas" / f"{aid}.py")
    assert not hits, "\n".join(hits)


# ---------------------------------------------------------------- persona output

def _baseline_contexts():
    import importlib.util
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "gen_persona_baseline", root / "scripts" / "gen_persona_baseline.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    return gen.build_contexts()


def _fund_contexts():
    full = MarketContext(
        ticker="SPY", asset_type="etf", price=500.0, sma20=495.0, sma50=490.0,
        sma200=470.0, rsi=62.0, macd=2.0, macd_signal=1.5, macd_histogram=0.5,
        atr=6.0, volatility_20d=0.15, max_drawdown=-0.1, price_vs_52w_high=-2.0,
        price_vs_52w_low=25.0, change_pct=0.004, volume=8e7,
        etf={"expense_ratio": 0.012, "aum_usd_bn": 0.02, "premium_pct": 1.5,
             "top10_weight": 0.65, "spread_pct": 0.6, "source": "test"},
    )
    thin = MarketContext(ticker="QQQ", asset_type="etf")
    return {"fund_full": full, "fund_thin": thin}


def _all_contexts():
    out = dict(_baseline_contexts())
    out.update(_fund_contexts())
    return out


@pytest.mark.parametrize("aid", CONVERTED_PERSONAS)
def test_english_persona_output_has_no_cjk(aid):
    from augur.registry import _BUILTIN_AGENTS
    mp, cn = _BUILTIN_AGENTS[aid]
    agent = getattr(importlib.import_module(mp), cn)()
    for name, ctx in _all_contexts().items():
        ctx.lang = "en"
        r = agent.analyze(ctx)
        for text in [r.reasoning, r.agent_name, *r.key_findings, *r.risks]:
            assert not CJK.search(text), f"{aid}/{name}: {text!r}"


def test_fund_abstention_text_in_english():
    from augur.personas.buffett import BuffettAgent
    ctx = MarketContext(ticker="SPY", asset_type="etf", lang="en")
    r = BuffettAgent().analyze(ctx)
    assert r.metadata.get("not_applicable")
    assert r.reasoning.startswith("Not applicable to funds: Warren Buffett")
    ctx.lang = "zh"
    assert BuffettAgent().analyze(ctx).reasoning.startswith("不适用于基金：Warren Buffett")


# ---------------------------------------------------------------- wiring

def test_with_lang_copies_and_keeps_extra_attributes():
    ctx = MarketContext(ticker="X", lang="zh")
    ctx.data_source = "mock"
    out = i18n.with_lang(ctx, "en")
    assert out is not ctx and out.lang == "en" and ctx.lang == "zh"
    assert out.data_source == "mock"


def test_engine_withheld_and_fund_notes_in_english():
    from augur.consensus.engine import ConsensusEngine
    from augur.registry import AgentRegistry
    ctx = MarketContext(ticker="QQQ", asset_type="etf", lang="en",
                        etf={"expense_ratio": 0.02})
    results = {a.agent_id: a.analyze(ctx) for a in AgentRegistry().get_all()}
    cons = ConsensusEngine().compute(results, ticker="QQQ", context=ctx)
    assert cons.metadata.get("consensus_withheld")
    for text in [cons.reasoning, cons.metadata["withheld_reason"], *cons.metadata["etf_findings"]]:
        assert not CJK.search(text), text
    assert cons.metadata["etf_findings"][0].startswith("Very high expense ratio")


def test_cli_lang_en_consensus_json(monkeypatch):
    import json

    from click.testing import CliRunner

    from augur.cli import main
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    res = CliRunner().invoke(main, ["--lang", "en", "consensus", "AAPL", "--pe", "30",
                                    "--roe", "0.5", "--json"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output[res.output.index("{"):])
    assert payload["lang"] == "en"
    for r in payload["individual"].values():
        for text in [r["reasoning"], r["agent_name"], *r["key_findings"], *r["risks"]]:
            assert not CJK.search(text), (r["agent_id"], text)
    import os
    assert os.environ.get("AUGUR_LANG") is None     # restored after the command


def test_cli_default_stays_chinese(monkeypatch):
    import json

    from click.testing import CliRunner

    from augur.cli import main
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    res = CliRunner().invoke(main, ["analyze", "AAPL", "--pe", "30", "--roe", "0.5",
                                    "-p", "buffett", "--json"])
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output[res.output.index("{"):])
    assert payload["lang"] == "zh"
    assert "护城河" in payload["agents"]["buffett"]["reasoning"]


def test_dashboard_analyze_and_report_lang_en(monkeypatch):
    from fastapi.testclient import TestClient

    from dashboard.app import app
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    client = TestClient(app)
    q = "price=210&pe=32&roe=0.5&gross_margins=0.46&auto_fetch=false"
    data = client.get(f"/api/analyze/AAPL?{q}&lang=en").json()
    assert data["lang"] == "en"
    for r in data["agents"]:
        for text in [r["reasoning"], *r["key_findings"], *r["risks"]]:
            assert not CJK.search(text), (r["agent_id"], text)
    # ja / ko UIs fall back to English analysis text
    assert client.get(f"/api/analyze/AAPL?{q}&lang=ja").json()["lang"] == "en"
    assert client.get(f"/api/analyze/AAPL?{q}").json()["lang"] == "zh"
    rep = client.get(f"/api/report/AAPL?{q}&lang=en").json()
    assert rep["lang"] == "en"
    bad = [line for line in rep["report"].splitlines() if CJK.search(line)]
    assert not bad, bad[:5]


def test_mcp_build_context_lang(monkeypatch):
    from augur.mcp_server import _build_context
    assert _build_context("AAPL", pe=30, roe=0.5, lang="en").lang == "en"
    assert _build_context("AAPL", pe=30, roe=0.5).lang == "zh"
    monkeypatch.setenv("AUGUR_LANG", "en")
    assert _build_context("AAPL", pe=30, roe=0.5).lang == "en"


def _only_float_sum_rounding(expected: str, got: str) -> bool:
    """Python 3.12 made ``sum()`` of floats compensated, so a weighted score
    that lands exactly on x.x5 (buffett on large_cap_us: 7.75) prints one
    decimal apart on 3.10/3.11. The fixture was generated on 3.12; on older
    interpreters allow lines that differ only by a number 0.1 apart."""
    import re
    import sys
    if sys.version_info >= (3, 12):
        return False
    a, b = expected.splitlines(), got.splitlines()
    if len(a) != len(b):
        return False
    num = re.compile(r"-?\d+\.\d+")
    for x, y in zip(a, b):
        if x == y:
            continue
        if num.sub("#", x) != num.sub("#", y):
            return False
        if any(abs(float(p) - float(q)) > 0.1 + 1e-9
               for p, q in zip(num.findall(x), num.findall(y))):
            return False
    return True


def _only_half_up_rounding(expected: str, got: str) -> bool:
    """v15.0.1 (ROADMAP 45): score fields (``score`` / ``total``) round
    half-up on the decimal form, so a score that sits exactly on x.x5 and
    printed rounded down under half-to-even (5.05 -> "5.0") now prints 0.1
    higher ("5.1"), matching the tables and the dashboard. Allow lines that
    differ only by numbers exactly 0.1 higher."""
    import re
    a, b = expected.splitlines(), got.splitlines()
    if len(a) != len(b):
        return False
    num = re.compile(r"-?\d+\.\d+")
    for x, y in zip(a, b):
        if x == y:
            continue
        if num.sub("#", x) != num.sub("#", y):
            return False
        for p, q in zip(num.findall(x), num.findall(y)):
            d = float(q) - float(p)
            if p != q and abs(d - 0.1) > 1e-9:
                return False
    return True


# Intentional v14.5 reasoning-line changes, applied to the v14.1 fixture
# before comparing (the fixture itself is not regenerated):
# - dalio: stoch_k is no longer a placeholder 50; the fixture contexts carry
#   no high/low history, so the line reads N/A and is not scored.
# - marks: the PE comparison value 25 is a fixed market reference, not the
#   stock's own history; a missing/negative PE no longer reads "fear end".
# - dan_bin / duan_yongping / zhang_lei: FCF is in billions USD and now
#   prints with its unit and one decimal (sub-$1B no longer rounds to 0).
_V145_ZH_REASONING_EDITS = [
    ("empty", "dalio", '- Stochastic K: 50.0',
     '- Stochastic K: N/A（数据不足无法计算，未计入评分）'),
    ("empty", "dan_bin", '- FCF: 0 ✗',
     '- FCF: $0.0B ✗'),
    ("empty", "duan_yongping", '- FCF: 0 ✗ 尚未产生现金流',
     '- FCF: $0.0B ✗ 尚未产生现金流'),
    ("empty", "marks", '- PE: 0.0 vs 历史均值 25.0 （恐惧端）',
     '- PE: 0.0 vs 全市场参考PE 25.0（固定参考值，非本股历史）（PE缺失或为负，不作判断）'),
    ("empty", "zhang_lei", '- FCF: 0 ✗',
     '- FCF: $0.0B ✗'),
    ("hk_stock", "dalio", '- Stochastic K: 50.0',
     '- Stochastic K: N/A（数据不足无法计算，未计入评分）'),
    ("hk_stock", "dan_bin", '- FCF: 160 ✓',
     '- FCF: $160.0B ✓'),
    ("hk_stock", "duan_yongping", '- FCF: 160 ✓ 真实现金流',
     '- FCF: $160.0B ✓ 真实现金流'),
    ("hk_stock", "marks", '- PE: 18.0 vs 历史均值 25.0 （恐惧端）',
     '- PE: 18.0 vs 全市场参考PE 25.0（固定参考值，非本股历史）（恐惧端）'),
    ("hk_stock", "zhang_lei", '- FCF: 160 ✓',
     '- FCF: $160.0B ✓'),
    ("large_cap_us", "dalio", '- Stochastic K: 50.0',
     '- Stochastic K: N/A（数据不足无法计算，未计入评分）'),
    ("large_cap_us", "dan_bin", '- FCF: 105 ✓',
     '- FCF: $105.0B ✓'),
    ("large_cap_us", "duan_yongping", '- FCF: 105 ✓ 真实现金流',
     '- FCF: $105.0B ✓ 真实现金流'),
    ("large_cap_us", "marks", '- PE: 32.0 vs 历史均值 25.0 （中性）',
     '- PE: 32.0 vs 全市场参考PE 25.0（固定参考值，非本股历史）（中性）'),
    ("large_cap_us", "zhang_lei", '- FCF: 105 ✓',
     '- FCF: $105.0B ✓'),
    ("small_cap_growth", "dalio", '- Stochastic K: 50.0',
     '- Stochastic K: N/A（数据不足无法计算，未计入评分）'),
    ("small_cap_growth", "dan_bin", '- FCF: -0 ✗',
     '- FCF: $-0.1B ✗'),
    ("small_cap_growth", "duan_yongping", '- FCF: -0 ✗ 尚未产生现金流',
     '- FCF: $-0.1B ✗ 尚未产生现金流'),
    ("small_cap_growth", "marks", '- PE: 0.0 vs 历史均值 25.0 （恐惧端）',
     '- PE: 0.0 vs 全市场参考PE 25.0（固定参考值，非本股历史）（PE缺失或为负，不作判断）'),
    ("small_cap_growth", "zhang_lei", '- FCF: -0 ✗',
     '- FCF: $-0.1B ✗'),
    # v14.5.1: the value is price as a percent of the 52-week high (en label
    # "Price as % of 52-week high"); the zh label said "distance from the high".
    ("empty", "serenity", '- 52周高点距离: 100.0%',
     '- 现价 / 52周高点: 100.0%'),
    ("hk_stock", "serenity", '- 52周高点距离: 90.0%',
     '- 现价 / 52周高点: 90.0%'),
    ("large_cap_us", "serenity", '- 52周高点距离: 94.0%',
     '- 现价 / 52周高点: 94.0%'),
    ("small_cap_growth", "serenity", '- 52周高点距离: 65.0%',
     '- 现价 / 52周高点: 65.0%'),
    # v15: ARPS no longer prints its 20% stand-in for a missing volatility.
    ("empty", "arps", '- 波动率(IV代理): 20.0%', '- 波动率(IV代理): n/a'),
    ("empty", "arps", '- 波动率: 20.0%', '- 波动率: n/a'),
]


def _apply_v145_edits(name: str, aid: str, text: str) -> str:
    for ctx_name, persona, old, new in _V145_ZH_REASONING_EDITS:
        if ctx_name == name and persona == aid:
            assert old in text, f"stale v14.5 edit for {name}/{aid}: {old!r}"
            text = text.replace(old, new)
    return text


def test_zh_reasoning_unchanged_from_v141():
    """The v13 baseline pins findings/risks but not reasoning; this fixture
    (reasoning of every built-in persona at v14.1.0, before the catalog
    move) pins the full Chinese reasoning text byte-for-byte."""
    import json
    from augur.registry import _BUILTIN_AGENTS
    fixture = json.loads((Path(__file__).resolve().parent / "fixtures"
                          / "v141_persona_reasoning_zh.json").read_text(encoding="utf-8"))
    ctxs = _baseline_contexts()
    problems = []
    for name, per in fixture.items():
        for aid, expected in per.items():
            expected = _apply_v145_edits(name, aid, expected)
            mp, cn = _BUILTIN_AGENTS[aid]
            got = getattr(importlib.import_module(mp), cn)().analyze(ctxs[name]).reasoning
            if (got != expected and not _only_float_sum_rounding(expected, got)
                    and not _only_half_up_rounding(expected, got)):
                import difflib
                diff = "\n".join(difflib.unified_diff(
                    expected.splitlines(), got.splitlines(), "expected", "got", lineterm="", n=0))
                problems.append(f"{name}/{aid}:\n{diff}")
    assert not problems, "\n".join(problems)


def test_report_in_english_and_zh_unchanged_headings():
    from augur.consensus.engine import ConsensusEngine
    from augur.registry import AgentRegistry
    from augur.report import generate_report
    for lang in ("en", "zh"):
        ctx = _baseline_contexts()["large_cap_us"]
        ctx.lang = lang
        results = {a.agent_id: a.analyze(ctx) for a in AgentRegistry().get_all()}
        cons = ConsensusEngine().compute(results, ticker="AAPL", context=ctx)
        md = generate_report("AAPL", ctx, results, cons)
        if lang == "en":
            bad = [line for line in md.splitlines() if CJK.search(line)]
            assert not bad, bad[:5]
            assert "| **Overall Signal** |" in md and "| **Overall Score** |" in md
        else:
            assert "综合信号" in md and "综合评分" in md


def test_fund_report_in_english():
    from augur.consensus.engine import ConsensusEngine
    from augur.registry import AgentRegistry
    from augur.report import generate_report
    for ctx in _fund_contexts().values():
        ctx.lang = "en"
        results = {a.agent_id: a.analyze(ctx) for a in AgentRegistry().get_all()}
        cons = ConsensusEngine().compute(results, ticker=ctx.ticker, context=ctx)
        md = generate_report(ctx.ticker, ctx, results, cons)
        bad = [line for line in md.splitlines() if CJK.search(line)]
        assert not bad, bad[:5]


_CALL_SITES = {  # file -> namespace for bare keys
    **{f"personas/{aid}.py": aid for aid in CONVERTED_PERSONAS},
    "report.py": "report", "etf.py": "etf", "consensus/engine.py": "consensus",
    "personas/base.py": "common",
    # v14.3
    "bots/telegram_bot.py": "bots", "bots/slack_bot.py": "bots", "bots/lark_bot.py": "bots",
    "bots/wechat_bot.py": "bots", "chat.py": "chat", "llm_client.py": "chat",
    # v15 time machine
    "timemachine.py": "timemachine",
    # v15.1 research-record CLI
    "cli_commands/research_cmd.py": "records",
}


FUND_TR_NAMESPACES = {"soros", "marks", "arps"}
FUND_TR_KWARGS = {"asset", "reading", "reading_title", "basis"}


def test_every_literal_key_call_passes_all_placeholders():
    """A missing catalog key only renders the key, but a missing kwarg raises
    KeyError at runtime -- in branches the sample contexts may never reach.
    Statically check every ``_("key", ...)``-style call."""
    problems = []
    for rel, ns in _CALL_SITES.items():
        tree = ast.parse((_SRC / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("_", "tr", "_t", "t") and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                continue
            if any(kw.arg is None for kw in node.keywords):
                continue  # **kwargs splat: cannot check statically
            key = node.args[0].value
            key = key if "." in key else f"{ns}.{key}"
            given = {kw.arg for kw in node.keywords}
            if ns in FUND_TR_NAMESPACES and key.split(".", 1)[1].startswith("fund_"):
                # v15: fund-path text goes through BaseAgent.fund_tr, which
                # fills these (test_fx_v15 renders every fund path).
                given |= FUND_TR_KWARGS
            for lang in ("zh", "en"):
                tpl = i18n.template(key, lang)
                if tpl is None:
                    problems.append(f"{rel}:{node.lineno} {key}: missing")
                    continue
                need = set(i18n.placeholders(tpl))
                if need - given:
                    problems.append(f"{rel}:{node.lineno} {key} [{lang}]: missing kwargs {sorted(need - given)}")
    assert not problems, "\n".join(problems)
