# -*- coding: utf-8 -*-
"""v14.5.2: one rule on every surface (docs/NO_DATA.md).

Every surface that shows a consensus or persona readings is run against
three hermetic markets (providers monkeypatched, no network):

- ``ZZZZQX``: every provider fails. No persona score anywhere, the
  withheld code / "no data" text is shown, exit codes follow NO_DATA.md.
- ``600519`` vs ``600519.SS``: the provider only ever sees ``600519.SS``,
  both spellings give the same consensus score (one industry weighting),
  and learning / history records are keyed by ``600519.SS`` only.
- ``SPY`` (fund): personas whose rules do not apply abstain. They are
  never shown with a score and never counted in a vote.
"""

import asyncio
import json
import re
from contextlib import contextmanager
from typing import Any, Callable, Dict, List, Optional

import pytest
from click.testing import CliRunner

import augur.data as augur_data
from augur.etf import FUND_APPLICABLE_PERSONAS

NO_DATA = "ZZZZQX"
RAW_CN, CANON_CN = "600519", "600519.SS"
FUND = "SPY"

#: Moutai-like fundamentals. The provider's sector says consumer; only the
#: ".SS" suffix makes it a China name for the industry weights, which is
#: exactly the split v14.5.2 removes.
CN_EQUITY = {
    "price": 1500.0, "pe": 22.0, "pb": 7.5, "roe": 0.32, "gross_margins": 0.91,
    "operating_margins": 0.66, "revenue_growth": 0.15, "earnings_growth": 0.15,
    "market_cap": 260.0, "fcf": 9.0, "debt_ratio": 0.2, "sma20": 1490.0,
    "sma50": 1470.0, "rsi": 55.0, "sector": "Consumer Defensive",
    "industry": "Beverages - Wineries & Distilleries",
}
SPY_FUND = {
    "asset_type": "etf", "price": 600.0, "change_pct": 0.003, "rsi": 55.0,
    "macd": 1.0, "macd_signal": 0.8, "macd_histogram": 0.2, "sma20": 595.0,
    "sma50": 585.0, "sma200": 560.0, "atr": 6.0, "volatility_20d": 0.14,
    "price_vs_52w_high": -3.0, "price_vs_52w_low": 25.0, "volume": 7e7,
    "avg_volume": 7e7, "currency": "USD", "fx_rate_usd": 1.0,
    "company_name": "SPDR S&P 500 ETF Trust",
    "etf": {"aum_usd_bn": 797.0, "expense_ratio": 0.000945, "yield": 0.0115,
            "category": "Large Blend", "top10_weight": 0.36},
}


# ---------------------------------------------------------------- markets


class _Boom:
    name = "boom"

    def fetch(self, ticker):
        raise RuntimeError("simulated outage")


class _Provider:
    name = "mock_api"

    def __init__(self, fields):
        self.fields = fields
        self.seen: List[str] = []

    def fetch(self, ticker):
        self.seen.append(ticker)
        return {"data_source": self.name, **json.loads(json.dumps(self.fields))}


class _Learning:
    has_learned_weights = False

    def __init__(self):
        self.recorded: List[str] = []
        self.swept: List[str] = []

    def record_prediction(self, ticker, *a, **kw):
        self.recorded.append(ticker)

    @contextmanager
    def batch(self):
        yield

    def get_weights(self):
        return {}


@pytest.fixture
def env(monkeypatch, tmp_path):
    """English output, isolated history, a learning recorder, no macro I/O."""
    import augur.history as history
    import augur.registry as registry

    import socket

    def _no_network(*a, **k):
        raise OSError("network disabled in this test")

    # Hermetic: anything that slips past the patched providers fails fast.
    monkeypatch.setattr(socket.socket, "connect", _no_network)
    monkeypatch.setattr(socket, "create_connection", _no_network)
    monkeypatch.setattr(socket, "getaddrinfo", _no_network)
    monkeypatch.setenv("AUGUR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AUGUR_LANG", "en")
    monkeypatch.setenv("AUGUR_SKIP_MACRO_FETCH", "1")
    monkeypatch.setattr(history, "HISTORY_DIR", tmp_path / "history")
    le = _Learning()
    monkeypatch.setattr(registry, "_get_learning_engine", lambda: le)
    monkeypatch.setattr(registry, "_check_and_record_outcomes",
                        lambda _le, ticker: le.swept.append(ticker))
    monkeypatch.setattr(registry, "resolve_pending_outcomes",
                        lambda *a, **k: {"resolved": 0, "failed": 0, "still_pending": 0},
                        raising=False)
    monkeypatch.setattr(augur_data, "_cache", {})
    import augur.cron as cron
    monkeypatch.setattr(cron, "load_watchlist",
                        lambda: {"watchlist": [{"ticker": _WATCH[0]}], "notifications": {}})
    return le


#: Ticker the patched watchlist holds (cron and the dashboard watchlist run).
_WATCH = [""]


def _market(monkeypatch, provider) -> None:
    monkeypatch.setattr(augur_data, "_get_providers", lambda: [provider])
    monkeypatch.setattr(augur_data, "_cache", {})


# ---------------------------------------------------------------- outputs


class Out:
    def __init__(self, text: str = "", data: Any = None, code: Optional[int] = None):
        self.text = text if data is None else text + "\n" + json.dumps(data, default=str)
        self.data = data
        self.code = code


def _cli(args: List[str]) -> Out:
    from augur.cli import main

    res = CliRunner().invoke(main, ["--lang", "en"] + args)
    if res.exception and not isinstance(res.exception, SystemExit):
        raise res.exception
    data = None
    if "--json" in args or "json" in args:
        try:
            data = json.loads(res.stdout)
        except ValueError:
            data = None
    return Out(res.output, data, res.exit_code)


def _mcp(tool: str, **args) -> Out:
    pytest.importorskip("mcp")
    from augur.mcp_server import create_server

    out = asyncio.run(create_server().call_tool(tool, args))
    if hasattr(out, "content"):  # CallToolResult
        out = out.content
    elif isinstance(out, tuple):  # (content, structured)
        out = out[0]
    return Out("\n".join(getattr(c, "text", str(c)) for c in out))


def _mcp_json(tool: str, **args) -> Out:
    out = _mcp(tool, **args)
    try:
        return Out("", json.loads(out.text))
    except ValueError:
        return out


def _dash():
    from fastapi.testclient import TestClient
    from dashboard.app import app
    return TestClient(app, raise_server_exceptions=True)


def _dash_json(method: str, url: str, **kw) -> Out:
    from dashboard.app import get_endpoint_bucket

    for name in ("api_debate", "api_compare"):
        get_endpoint_bucket(name).reset()
    resp = getattr(_dash(), method)(url, **kw)
    assert resp.status_code == 200, resp.text
    return Out("", resp.json(), resp.status_code)


def _rest(method: str, url: str, **kw) -> Out:
    from fastapi.testclient import TestClient
    from augur.api import app

    resp = getattr(TestClient(app), method)(url, **kw)
    assert resp.status_code == 200, resp.text
    return Out("", resp.json(), resp.status_code)


def _ws(url: str, send: Optional[dict], until=("consensus", "verdict", "done", "error")) -> Out:
    msgs = []
    with _dash().websocket_connect(url) as ws:
        if send is not None:
            ws.send_json(send)
        while True:
            msg = ws.receive_json()
            msgs.append(msg)
            if msg.get("type") in until:
                break
    return Out("", msgs)


def _bot(fn: Callable[[], Any]) -> Out:
    out = fn()
    return Out(out if isinstance(out, str) else "", None if isinstance(out, str) else out)


def _unbound(cls, method: str, *args):
    return getattr(cls, method)(object.__new__(cls), *args)


# ---------------------------------------------------------------- surfaces

_SCORE_RE = re.compile(r"Score[^\n\d]*?(\d+\.\d+)\s*/\s*10")


def _text_score(out: Out) -> float:
    m = _SCORE_RE.search(out.text)
    assert m, out.text[:800]
    return float(m.group(1))


def _path(*keys):
    def get(out: Out) -> float:
        cur = out.data
        for k in keys:
            cur = cur[k]
        return float(cur)
    return get


def _ws_consensus_score(out: Out) -> float:
    return float(next(m for m in out.data if m.get("type") == "consensus")["score"])


def _cron(ticker: str) -> Out:
    import augur.cron as cron

    _WATCH[0] = ticker
    results = cron.run_watchlist_analysis()
    return Out("\n".join(r["message"] for r in results))


def _dash_watchlist(ticker: str) -> Out:
    _WATCH[0] = ticker
    return _dash_json("post", "/api/watchlist/run")


def _from_run(ticker: str) -> Out:
    """`augur workflow T -a buffett,dalio` then `augur report from-run T`
    (finding 7: a two-persona run called itself a strong consensus)."""
    wf = _cli(["workflow", ticker, "-a", "buffett,dalio", "--steps", "fetch,analyze,consensus"])
    rep = _cli(["report", "from-run", ticker])
    return Out(wf.text + "\n" + rep.text, None, rep.code if wf.code == 0 else wf.code)


def _watch(ticker: str) -> Out:
    import time as _time

    def _stop(_s):
        raise KeyboardInterrupt
    orig = _time.sleep
    _time.sleep = _stop
    try:
        return _cli(["watch", ticker, "--interval", "1"])
    finally:
        _time.sleep = orig


def _skill(ticker: str) -> Out:
    from augur.skills.runner import run_skill

    res = run_skill("earnings-prep", {"ticker": ticker})
    # v15: a run with no data finishes with status "no_data" (CLI exit 3).
    assert res.status == ("no_data" if ticker == NO_DATA else "success"), res.error
    return Out("", res.outputs)


# id -> (runner, score extractor or None, exit code on no data or None)
SURFACES: Dict[str, tuple] = {
    # --- CLI
    "cli consensus": (lambda t: _cli(["consensus", t]), _text_score, 3),
    "cli consensus --json": (lambda t: _cli(["consensus", t, "--json"]),
                             _path("consensus", "score"), 3),
    "cli analyze": (lambda t: _cli(["analyze", t]), _text_score, 3),
    "cli analyze --json": (lambda t: _cli(["analyze", t, "--json"]), None, 3),
    "cli analyze --persona": (lambda t: _cli(["analyze", t, "--persona", "buffett"]), None, 3),
    "cli report": (lambda t: _cli(["report", t]), None, 3),
    "cli committee": (lambda t: _cli(["committee", t, "-q", "q"]), _text_score, 3),
    "cli workflow": (lambda t: _cli(["workflow", t, "--steps", "fetch,analyze,consensus,committee"]),
                     _text_score, 3),
    "cli workflow --json": (lambda t: _cli(["workflow", t, "--steps",
                                            "fetch,analyze,consensus,committee", "--json"]),
                            _path("results", "consensus", "score"), 3),
    "cli portfolio --json": (lambda t: _cli(["portfolio", t, "--format", "json"]), None, 0),
    "cli watch": (_watch, None, 0),
    # --- MCP tools (registered on the server, called through call_tool)
    "mcp augur_analyze": (lambda t: _mcp("augur_analyze", ticker=t), None, None),
    "mcp augur_consensus": (lambda t: _mcp("augur_consensus", ticker=t), _text_score, None),
    "mcp augur_debate": (lambda t: _mcp("augur_debate", ticker=t), _text_score, None),
    "mcp augur_committee": (lambda t: _mcp("augur_committee", ticker=t, question="q"),
                            _text_score, None),
    "mcp augur_workflow": (lambda t: _mcp("augur_workflow", ticker=t,
                                          steps="fetch,analyze,consensus,committee"),
                           _text_score, None),
    "mcp augur_run_skill": (lambda t: _mcp_json("augur_run_skill", skill_id="earnings-prep", ticker=t),
                            None, None),
    # --- REST (augur api)
    "rest /api/analyze": (lambda t: _rest("get", f"/api/analyze/{t}"),
                          _path("consensus", "score"), None),
    "rest /api/workflow": (lambda t: _rest("post", "/api/workflow",
                                           json={"ticker": t, "steps": "fetch,analyze,consensus,committee"}),
                           _path("results", "consensus", "score"), None),
    # --- Dashboard
    "dash /api/analyze": (lambda t: _dash_json("get", f"/api/analyze/{t}"),
                          _path("consensus", "score"), None),
    "dash /api/report": (lambda t: _dash_json("get", f"/api/report/{t}"), None, None),
    "dash /api/debate": (lambda t: _dash_json("post", "/api/debate",
                                              json={"ticker": t, "agent_ids": ["buffett", "dalio", "marks"]}),
                         None, None),
    "dash /api/compare": (lambda t: _dash_json("post", "/api/compare",
                                               json={"ticker": t, "agent_ids": ["buffett", "dalio", "marks"]}),
                          None, None),
    "dash opinion buffett": (lambda t: _dash_json("get", f"/api/persona/buffett/opinion?ticker={t}"),
                             None, None),
    "dash opinion dalio": (lambda t: _dash_json("get", f"/api/persona/dalio/opinion?ticker={t}"),
                           None, None),
    "dash persona compare": (lambda t: _dash_json(
        "get", f"/api/persona/compare?persona1=buffett&persona2=dalio&ticker={t}"), None, None),
    "dash /api/committee": (lambda t: _dash_json("post", "/api/committee",
                                                 json={"ticker": t, "question": "q"}),
                            None, None),
    "dash scanner": (lambda t: _dash_json("post", "/api/scanner/run", json={"tickers": [t]}),
                     _path("results", 0, "consensus_score"), None),
    "ws /ws/analyze": (lambda t: _ws(f"/ws/analyze/{t}", None), _ws_consensus_score, None),
    "ws /ws/committee": (lambda t: _ws("/ws/committee", {"ticker": t, "question": "q"}), None, None),
    "ws /ws/workflow": (lambda t: _ws("/ws/workflow", {"ticker": t,
                                                       "steps": "fetch,analyze,consensus,committee"}),
                        None, None),
    # --- Bots (the functions their handlers call)
    "bot telegram consensus": (lambda t: _bot(lambda: __import__(
        "augur.bots.telegram_bot", fromlist=["x"]).consensus_reply(t, {})), _text_score, None),
    "bot telegram ask": (lambda t: _bot(lambda: __import__(
        "augur.bots.telegram_bot", fromlist=["x"]).persona_reply("buffett", t, {})), None, None),
    "bot slack consensus": (lambda t: _bot(lambda: __import__(
        "augur.bots.slack_bot", fromlist=["x"]).consensus_reply_blocks(t, {})), None, None),
    "bot slack ask": (lambda t: _bot(lambda: __import__(
        "augur.bots.slack_bot", fromlist=["x"]).persona_reply_blocks("buffett", t, {})), None, None),
    "bot lark consensus": (lambda t: _bot(lambda: _unbound(
        __import__("augur.bots.lark_bot", fromlist=["x"]).LarkEventBot, "_run_consensus", t, {})),
        _text_score, None),
    "bot lark ask": (lambda t: _bot(lambda: _unbound(
        __import__("augur.bots.lark_bot", fromlist=["x"]).LarkEventBot, "_run_single_agent",
        "buffett", t, {})), None, None),
    "bot wechat consensus": (lambda t: _bot(lambda: _unbound(
        __import__("augur.bots.wechat_bot", fromlist=["x"]).GeWeChatBot, "_run_consensus", t, {})),
        _text_score, None),
    "bot wecom consensus": (lambda t: _bot(lambda: _unbound(
        __import__("augur.bots.wechat_bot", fromlist=["x"]).WeComBot, "_run_consensus", t, {})),
        _text_score, None),
    "bot wechat ask": (lambda t: _bot(lambda: _unbound(
        __import__("augur.bots.wechat_bot", fromlist=["x"]).GeWeChatBot, "_run_single_agent",
        "buffett", t, {})), None, None),
    # --- Skills and scheduled runs
    "skill earnings-prep": (_skill, _path("consensus", "score"), None),
    "cron watchlist": (_cron, _text_score, None),
    "dash watchlist run": (_dash_watchlist, _path("results", 0, "score"), None),
    "cli workflow -a + report from-run": (_from_run, None, 3),
}

IDS = sorted(SURFACES)


# ---------------------------------------------------------------- checks

_PERSONA_SCORE_TEXT = re.compile(r"\b\d{1,2}\.\d\s*/\s*10\b")
_NO_DATA_MARKERS = ("no_data", "no data", "no market data")
_LIST_KEYS = ("agents", "rounds", "opinions", "individual", "personas")


def _persona_ids() -> set:
    from augur.registry import AgentRegistry
    return {a.agent_id for a in AgentRegistry().get_all()}


def _persona_dicts(node: Any, inside: str = ""):
    """Every dict that looks like one persona's reading: it names its
    agent, or it sits under a persona id key ({"buffett": {...}})."""
    if isinstance(node, dict):
        aid = node.get("agent_id") or node.get("agent")
        if ((aid and aid != "consensus") or inside in _persona_ids()) and \
                ("score" in node or "signal" in node):
            yield node
        for k, v in node.items():
            yield from _persona_dicts(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from _persona_dicts(v, inside)


def _strings(out: Out) -> List[str]:
    """All human-readable text: plain output plus every string leaf of the
    structured output (Slack blocks, report markdown, summaries)."""
    leaves = [v for v in _walk(out.data) if isinstance(v, str)]
    return ([out.text] if out.data is None else []) + leaves


def _assert_no_data(sid: str, out: Out, code: Optional[int]) -> None:
    low = out.text.lower()
    assert any(m in low for m in _NO_DATA_MARKERS), f"{sid}: no withheld marker\n{out.text[:600]}"
    assert "n/a (fund)" not in low, f"{sid}: no-data equity labelled as a fund"
    for text in _strings(out):
        assert not _PERSONA_SCORE_TEXT.search(text), f"{sid}: a score is shown\n{text[:800]}"
    readings = [d for d in _persona_dicts(out.data)
                if isinstance(d.get("score"), (int, float))]
    assert not readings, f"{sid}: persona scores on no data: {readings[:2]}"
    assert "the masters are split" not in low and "price: $0.00" not in low, sid
    assert "data source:    unknown" not in low, sid
    if code is not None:
        assert out.code == code, f"{sid}: exit {out.code}, expected {code}\n{out.text[:400]}"


def _abstainer_names() -> List[str]:
    from augur.registry import AgentRegistry

    names = []
    for a in AgentRegistry().get_all():
        if a.agent_id not in FUND_APPLICABLE_PERSONAS:
            names += [a.agent_id, a.name, a.display_name("en")]
    return [n for n in set(names) if n]


_VOTE_RE = (re.compile(r"Bullish (\d+) / Neutral (\d+) / Bearish (\d+)"),
            re.compile(r"(\d+)B / (\d+)N / (\d+)Be"))


_TALLY_KEY = re.compile(r"^(buy|sell|hold|bullish|bearish|neutral)(_count|_votes)?$")


def _is_abstainer(d: dict) -> bool:
    meta = d.get("metadata") if isinstance(d.get("metadata"), dict) else {}
    return bool(d.get("not_applicable") or d.get("abstained") or meta.get("not_applicable")
                or d.get("signal") == "abstain")


def _assert_fund(sid: str, out: Out) -> None:
    n_read = len(FUND_APPLICABLE_PERSONAS)
    # JSON: every abstainer says so at top level; none is counted as a vote.
    for d in _persona_dicts(out.data):
        if _is_abstainer(d):
            assert d.get("not_applicable") or d.get("abstained") or d.get("signal") == "abstain", \
                f"{sid}: abstainer without a top-level flag: {d}"
            assert d.get("score") is None, f"{sid}: abstainer with a score: {d}"
    for node in _walk(out.data):
        if not isinstance(node, dict):
            continue
        if isinstance(node.get("vote"), dict):
            v = node["vote"]
            assert v["bullish"] + v["neutral"] + v["bearish"] <= n_read, f"{sid}: {v}"
        tally = [v for k, v in node.items() if _TALLY_KEY.match(k) and isinstance(v, int)
                 and not isinstance(v, bool)]
        assert sum(tally) <= n_read, f"{sid}: tally counts abstainers: {node}"
    # Text: no abstainer listed with a N/10 score; vote tallies exclude them.
    names = _abstainer_names()
    for text in _strings(out):
        for line in text.splitlines():
            if _PERSONA_SCORE_TEXT.search(line):
                hit = [n for n in names if re.search(rf"(?<![\w]){re.escape(n)}(?![\w])", line)]
                assert not hit, f"{sid}: abstainer scored: {line!r}"
        for rx in _VOTE_RE:
            for m in rx.finditer(text):
                assert sum(int(x) for x in m.groups()) <= n_read, f"{sid}: {m.group(0)}"


def _walk(node):
    yield node
    if isinstance(node, dict):
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


# ---------------------------------------------------------------- tests


@pytest.mark.parametrize("sid", IDS)
def test_no_data_withholds_everywhere(sid, env, monkeypatch):
    _market(monkeypatch, _Boom())
    run, _score, code = SURFACES[sid]
    out = run(NO_DATA)
    _assert_no_data(sid, out, code)
    assert env.recorded == [], f"{sid}: learning record on no data"


@pytest.mark.parametrize("sid", IDS)
def test_bare_and_suffixed_a_share_are_one_security(sid, env, monkeypatch):
    import augur.history as history

    provider = _Provider(CN_EQUITY)
    _market(monkeypatch, provider)
    run, score, _code = SURFACES[sid]
    a = run(RAW_CN)
    monkeypatch.setattr(augur_data, "_cache", {})
    b = run(CANON_CN)
    assert provider.seen and set(provider.seen) == {CANON_CN}, f"{sid}: fetched {set(provider.seen)}"
    if score is not None:
        assert score(a) == pytest.approx(score(b), abs=1e-9), sid
    assert set(env.recorded) <= {CANON_CN}, f"{sid}: learning keys {set(env.recorded)}"
    assert set(env.swept) <= {CANON_CN}, f"{sid}: outcome sweep keys {set(env.swept)}"
    if history.HISTORY_DIR.exists():
        keys = {json.loads(p.read_text())["ticker"] for p in history.HISTORY_DIR.glob("*.json")}
        assert keys <= {CANON_CN}, f"{sid}: history keys {keys}"


@pytest.mark.parametrize("sid", IDS)
def test_fund_abstainers_are_not_readings(sid, env, monkeypatch):
    _market(monkeypatch, _Provider(SPY_FUND))
    run, _score, _code = SURFACES[sid]
    _assert_fund(sid, run(FUND))


# ---------------------------------------------------------------- rule edges


def test_blank_untagged_context_is_no_data_but_one_metric_is_analysed():
    from augur.consensus_display import context_is_blank, context_lacks_analysis_data
    from augur.personas.base import MarketContext
    from augur.registry import DecisionCoordinator

    blank = MarketContext(ticker="X")
    assert context_is_blank(blank) and context_lacks_analysis_data(blank)
    assert DecisionCoordinator().analyze_with_all(blank) == {}
    for metric in ({"price": 10.0}, {"pe": 20.0}, {"rsi": 61.0}, {"etf": {"expense_ratio": 0.01}}):
        ctx = MarketContext(ticker="X", **metric)
        assert not context_lacks_analysis_data(ctx), metric
    # Defaults are not data: rsi 50, beta 1.0, ownership 0 (MCP default args).
    assert context_is_blank(MarketContext(ticker="X", rsi=50, beta_1y=1.0,
                                          institutional_ownership=0.0))
    assert not context_is_blank(None)


def test_unknown_enabled_persona_is_rejected_and_zero_participants_withheld(env):
    from augur.consensus_display import withheld_code
    from augur.mcp_server import _run_workspace_set_tool
    from augur.personas.base import MarketContext
    from augur.registry import DecisionCoordinator

    out = _run_workspace_set_tool(enabled_personas="buffett,not_a_persona")
    assert out.startswith("Error:") and "not_a_persona" in out
    resp = _dash().put("/api/workspace", json={"enabled_personas": ["buffett", "not_a_persona"]})
    assert resp.status_code == 400 and "not_a_persona" in resp.text
    coord = DecisionCoordinator()
    ctx = MarketContext(ticker="AAPL", pe=25.0)
    results = coord.analyze_selected(ctx, ["not_a_persona"])
    assert results == {}
    cons = coord.get_consensus(results, ticker="AAPL", context=ctx)
    assert withheld_code(cons) == "no_personas" and cons.confidence == 0.0


def test_mcp_withheld_kelly_text_names_the_reason(env, monkeypatch):
    pytest.importorskip("mcp")
    _market(monkeypatch, _Provider(CN_EQUITY))
    from augur.consensus_display import withheld_kelly_text
    from augur.personas.base import MarketContext
    from augur.registry import DecisionCoordinator

    cons = DecisionCoordinator().get_consensus({}, ticker="ZZZZQX", context=MarketContext(ticker="ZZZZQX"))
    assert withheld_kelly_text(cons) == "n/a (no data)"


def test_one_persona_run_is_not_a_strong_consensus():
    from augur.disagreement import DisagreementMapBuilder

    dm = DisagreementMapBuilder("600519.SS", "r").build(
        {"buffett": {"signal": "bullish", "score": 7.0, "confidence": 0.8}})
    assert dm.consensus_strength == "n/a"
    assert "Strong consensus" not in dm.summary


def test_surface_modules_do_not_run_personas_themselves():
    """Surfaces go through DecisionCoordinator (analyze_with_all /
    analyze_selected), the one place that applies the no-data rule."""
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "src"
    offenders = []
    for path in list((root / "augur").rglob("*.py")) + list((root / "dashboard").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if rel.startswith(("augur/personas/", "augur/registry.py", "augur/backtest",
                           "augur/timemachine.py")):
            # persona internals, the coordinator, backtests and the time machine
            # (historical contexts; the time machine withholds no-data dates
            # itself and records which fields each persona read)
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\bagent\w*\.analyze\(", line) or re.search(r"\bresp\w*\.analyze\(", line):
                offenders.append(f"{rel}:{n}: {line.strip()}")
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("asked", [RAW_CN, CANON_CN])
def test_report_from_run_one_persona_is_not_strong_consensus(asked, env, monkeypatch):
    """Finding 7 repro: `workflow 600519 -a buffett` then `report from-run`."""
    _market(monkeypatch, _Provider(CN_EQUITY))
    wf = _cli(["workflow", RAW_CN, "-a", "buffett"])
    assert wf.code == 0, wf.text
    run_id = re.search(r"Run ID: (\S+)", wf.text).group(1)
    assert run_id.startswith("run_600519.SS_")
    rep = _cli(["report", "from-run", asked])
    assert rep.code == 0, rep.text
    assert run_id in rep.text, "either spelling finds the run"
    assert "Strong consensus" not in rep.text and "majority" not in rep.text.lower()


@pytest.mark.parametrize("tool", ["augur_committee", "augur_consensus"])
def test_hand_edited_workspace_with_no_known_persona_is_not_a_fund(tool, env, monkeypatch):
    """Finding 3 + 6: a workspace.yaml edited by hand to list only unknown ids
    gave 0 agents and a 0.0 score; the withheld verdict said "n/a (fund)".
    Validation on save cannot catch a hand edit, so the engine withholds."""
    from augur import workspace

    _market(monkeypatch, _Provider(CN_EQUITY))
    path = workspace._workspace_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("enabled_personas: [not_a_persona]\n", encoding="utf-8")
    workspace.reset_workspace_cache()
    try:
        args = {"ticker": RAW_CN, "question": "q"} if tool == "augur_committee" else {"ticker": RAW_CN}
        out = _mcp(tool, **args)
    finally:
        workspace.reset_workspace_cache()
    assert "n/a (fund)" not in out.text
    assert "WITHHELD (no personas)" in out.text and "n/a (no personas)" in out.text
    assert not _PERSONA_SCORE_TEXT.search(out.text)
