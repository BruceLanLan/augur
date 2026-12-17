# -*- coding: utf-8 -*-
"""v15.1 A7 small fixes (soul docs for custom personas, MCP manual metrics,
thesis whitespace, dead code)."""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest


# ---- soul.py: a custom persona never inherits a real investor's document ----

class _FakeAgent:
    def __init__(self, agent_id):
        self.agent_id = agent_id
        self.name = agent_id
        self.scoring_weights = {}

    def get_system_prompt(self):
        return f"custom persona {self.agent_id}"


@pytest.mark.parametrize("pid", ["cathie-wood", "buffett-2", "ray-dalio", "graham.md"])
def test_load_persona_md_only_exact_builtin_ids(pid):
    from augur import soul

    assert soul._load_persona_md(pid) == ""


def test_load_persona_md_builtin_still_loads():
    from augur import soul

    assert soul._load_persona_md("cathie_wood")


def test_custom_persona_soul_has_no_reference_knowledge(monkeypatch):
    from augur import registry, soul

    fake = _FakeAgent("cathie-wood")
    monkeypatch.setattr(registry.AgentRegistry, "get",
                        lambda self, aid: fake if aid == "cathie-wood" else None)
    monkeypatch.setattr(soul, "_build_scoring_section", lambda agent: "rules")
    text = soul.generate_soul("cathie-wood")
    assert "Reference Knowledge" not in text
    assert "custom persona cathie-wood" in text


# ---- MCP: debt_ratio / fcf alone are manual data ----

@pytest.mark.parametrize("kw", [{"debt_ratio": 0.4}, {"fcf": 12.0}])
def test_mcp_debt_ratio_or_fcf_alone_is_manual(monkeypatch, kw):
    from augur import context_builder, mcp_server

    def _no_fetch(*a, **k):
        raise AssertionError("live fetch must not run when manual metrics are given")

    monkeypatch.setattr(context_builder, "fetch_or_no_data", _no_fetch)
    assert mcp_server._has_manual_metrics(**kw)
    ctx = mcp_server._build_context("AAPL", **kw)
    for name, value in kw.items():
        assert getattr(ctx, name) == pytest.approx(value)


def test_mcp_no_metrics_still_fetches(monkeypatch):
    from augur import context_builder, mcp_server

    sentinel = object()
    monkeypatch.setattr(context_builder, "fetch_or_no_data", lambda t, lang: sentinel)
    assert mcp_server._build_context("AAPL") is sentinel


# ---- thesis: whitespace-only statements are rejected (shared validator) ----

@pytest.mark.parametrize("bad", ["", "   ", "\n\t ", None])
def test_validate_thesis_statement_rejects_blank(bad):
    from augur.thesis import validate_thesis_statement

    with pytest.raises(ValueError):
        validate_thesis_statement(bad)


def test_validate_thesis_statement_strips():
    from augur.thesis import validate_thesis_statement

    assert validate_thesis_statement("  AI capex keeps growing ") == "AI capex keeps growing"


def test_journal_create_rejects_blank_statement(tmp_path, monkeypatch):
    from augur import thesis as thesis_mod

    monkeypatch.setattr(thesis_mod, "THESIS_DIR", tmp_path)
    journal = thesis_mod.ThesisJournal()
    with pytest.raises(ValueError):
        journal.create(thesis_mod.Thesis(
            thesis_id="", ticker="AAPL", statement="  ", catalysts=[], risks=[],
            falsification_conditions=[], created_at="", status="active", run_id=""))
    assert journal.list_all() == []


# ---- dashboard: signalLabel escapes once ----

_TEMPLATES = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "templates"
_SIGNAL_PAGES = ("compare.html", "debate.html", "history.html", "stocks.html")


@pytest.mark.parametrize("page", _SIGNAL_PAGES)
def test_signal_label_not_escaped_twice_statically(page):
    html = (_TEMPLATES / page).read_text(encoding="utf-8")
    # signalLabel() is already HTML-escaped: escaping it again, or putting it
    # in textContent / a template that is escaped later, shows &lt; to users.
    assert "escapeHtml(signalLabel(" not in html
    assert "textContent = signalLabel(" not in html
    assert ".replace('{signal}', signalLabel(" not in html


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
@pytest.mark.parametrize("page", _SIGNAL_PAGES)
def test_signal_label_escapes_once(page):
    html = (_TEMPLATES / page).read_text(encoding="utf-8")
    funcs = [re.search(r"function %s\(s\) \{.*?\n\}\n" % name, html, re.S).group(0)
             for name in ("signalText", "signalLabel")]
    script = (
        "function escapeHtml(s) { return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')"
        ".replace(/>/g,'&gt;').replace(/\"/g,'&quot;'); }\n" + "\n".join(funcs) +
        "\nconsole.log(signalText('<b>A&B</b>'));"
        "\nconsole.log(signalLabel('<b>A&B</b>'));"
        "\nconsole.log(signalLabel('Bullish'));"
        "\nconsole.log(JSON.stringify(signalText(null)));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert out.stdout.split("\n")[:4] == ["<b>A&B</b>", "&lt;b&gt;A&amp;B&lt;/b&gt;", "BUY", '""']


def test_valuation_page_reads_rate_labels():
    html = (_TEMPLATES / "valuation.html").read_text(encoding="utf-8")
    assert "wacc_labels" not in html  # deprecated alias, removed in v16
    assert "rate_labels" in html


# ---- i18n.js: no duplicate keys in zh / en; v15.1 missing / English strings ----

_I18N_JS = _TEMPLATES.parent / "static" / "js" / "i18n.js"


def _catalog_entries():
    entries = {}
    lang = None
    for line in _I18N_JS.read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^    (zh|en|ja|ko): \{", line)
        if m:
            lang = m.group(1)
            continue
        if re.match(r"^    \},?\s*$", line):
            lang = None
            continue
        m = re.match(r'^\s*"([^"]+)"\s*:\s*"((?:[^"\\]|\\.)*)"', line)
        if lang and m:
            entries.setdefault(lang, []).append((m.group(1), m.group(2)))
    return entries


@pytest.mark.parametrize("lang", ["zh", "en"])
def test_i18n_no_duplicate_keys(lang):
    keys = [k for k, _ in _catalog_entries()[lang]]
    dups = sorted({k for k in keys if keys.count(k) > 1})
    assert dups == []


def test_i18n_v151_zh_strings():
    zh = dict(_catalog_entries()["zh"])
    en = dict(_catalog_entries()["en"])
    assert zh["home-watchlist-empty"] and en["home-watchlist-empty"]
    assert re.search(r"[\u4e00-\u9fff]", zh["home-watchlist-empty"])
    assert re.search(r"[\u4e00-\u9fff]", zh["backtest-timeline-badge"])
