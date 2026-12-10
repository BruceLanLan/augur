# -*- coding: utf-8 -*-
"""v14.2: custom YAML personas use the context's real units, and a YAML
persona shadowed by a built-in with the same id is reported."""

import logging
import shutil
from pathlib import Path

import pytest
from click.testing import CliRunner

from augur.persona_loader import _compute_factor, load_persona_yaml
from augur.personas.base import MarketContext

_CUSTOM = Path(__file__).resolve().parents[1] / "personas" / "examples"


def _factor(persona_file, factor, **ctx):
    agent = load_persona_yaml(_CUSTOM / persona_file)
    return _compute_factor(agent._factor_defs[factor], MarketContext(ticker="X", **ctx))


class TestYamlUnits:
    def test_dayu_small_cap_is_billions(self):
        # market_cap is billions USD: $0.5B is small, $3.2T is large, missing is neither
        small = _factor("da-yu.yaml", "information_edge", market_cap=0.5)
        mid = _factor("da-yu.yaml", "information_edge", market_cap=20.0)
        large = _factor("da-yu.yaml", "information_edge", market_cap=3200.0)
        missing = _factor("da-yu.yaml", "information_edge", market_cap=0.0)
        assert small == mid + 2
        assert large == mid - 2
        assert missing == mid

    def test_dayu_growth_and_debt_are_fractions(self):
        kw = dict(pe=20.0, price_vs_52w_low=50.0)  # keep other rules quiet (factor caps at 10)
        hot = _factor("da-yu.yaml", "narrative_timing", revenue_growth=0.6, **kw)
        flat = _factor("da-yu.yaml", "narrative_timing", revenue_growth=0.05, **kw)
        assert hot == flat + 4  # > 0.50 (+3) and > 0.20 (+1)
        levered = _factor("da-yu.yaml", "valuation_crypto", debt_ratio=0.8)
        normal = _factor("da-yu.yaml", "valuation_crypto", debt_ratio=0.4)
        assert levered == normal - 1

    def test_dayu_short_interest_is_a_fraction(self):
        crowded = _factor("da-yu.yaml", "risk_capital", short_interest=0.25)
        normal = _factor("da-yu.yaml", "risk_capital", short_interest=0.05)
        assert crowded == normal - 1

    def test_thiel_units(self):
        small = _factor("thiel.yaml", "contrarian_timing", market_cap=2.0)
        mid = _factor("thiel.yaml", "contrarian_timing", market_cap=30.0)
        large = _factor("thiel.yaml", "contrarian_timing", market_cap=300.0)
        assert small == mid + 2 and large == mid - 1
        low_debt = _factor("thiel.yaml", "founder_quality", debt_ratio=0.1)
        mid_debt = _factor("thiel.yaml", "founder_quality", debt_ratio=0.4)
        high_debt = _factor("thiel.yaml", "founder_quality", debt_ratio=0.7)
        assert low_debt == mid_debt + 1 and high_debt == mid_debt - 1

    @pytest.mark.parametrize("name", ["da-yu.yaml", "thiel.yaml"])
    def test_no_raw_dollar_or_percent_thresholds_left(self, name):
        text = (_CUSTOM / name).read_text(encoding="utf-8")
        assert "000000000" not in text
        for field in ("revenue_growth", "debt_ratio", "short_interest"):
            for op in (">", "<"):
                for n in ("10", "20", "30", "50", "60", "70"):
                    assert f'{field} {op} {n}"' not in text and f"{field} {op} {n} " not in text


@pytest.fixture
def custom_dir(tmp_path, monkeypatch):
    import augur.registry as reg
    d = tmp_path / "personas" / "custom"
    d.mkdir(parents=True)
    monkeypatch.setattr(reg, "_custom_persona_dir", lambda: d)
    monkeypatch.setattr(reg, "_warned_shadowed", set())
    return d


def _write_yaml(d, name, agent_id):
    (d / name).write_text(
        f"agent_id: {agent_id}\nname: Test {agent_id}\n"
        "scoring_weights: {a: 1.0}\nfactors:\n  a: {base: 5, rules: []}\n",
        encoding="utf-8")


class TestShadowing:
    def test_shadowed_yaml_is_recorded_and_logged_once(self, custom_dir, caplog):
        from augur.registry import AgentRegistry
        _write_yaml(custom_dir, "dayu.yaml", "dayu")
        _write_yaml(custom_dir, "mine.yaml", "my_custom")
        with caplog.at_level(logging.INFO, logger="augur.registry"):
            r1 = AgentRegistry()
            r2 = AgentRegistry()
        assert r1.shadowed_yaml == [("dayu", "dayu.yaml")] == r2.shadowed_yaml
        warnings = [m for m in caplog.messages if "same id" in m]
        assert len(warnings) == 1 and "dayu (dayu.yaml)" in warnings[0]
        # the non-shadowed one loads; the built-in dayu is kept
        assert r1.get("my_custom") is not None
        assert type(r1.get("dayu")).__name__ == "DayuAgent"

    def test_shadowed_yaml_personas_reads_ids_only(self, custom_dir, monkeypatch):
        from augur import registry as reg
        _write_yaml(custom_dir, "thiel.yaml", "thiel")
        assert reg.shadowed_yaml_personas() == [("thiel", "thiel.yaml")]
        assert "thiel (thiel.yaml)" in reg.shadowed_yaml_note()
        # a profile that does not load the built-in thiel: nothing is shadowed
        monkeypatch.setattr("augur.workspace.get_enabled_personas", lambda: ["buffett"])
        assert reg.shadowed_yaml_personas() == []
        assert reg.shadowed_yaml_note() == ""

    def test_no_custom_dir(self, monkeypatch):
        from augur import registry as reg
        monkeypatch.setattr(reg, "_custom_persona_dir", lambda: None)
        assert reg.shadowed_yaml_personas() == []

    def test_cli_lists_show_shadowed(self, custom_dir):
        from augur.cli import main
        _write_yaml(custom_dir, "dayu.yaml", "dayu")
        out = CliRunner().invoke(main, ["list-personas"]).output
        assert "Not loaded (a built-in persona has the same id): dayu (dayu.yaml)" in out
        res = CliRunner().invoke(main, ["skill", "profiles"])
        assert "dayu (dayu.yaml)" in res.output

    def test_shipped_examples_are_not_auto_loaded(self):
        # v14.5: the example YAMLs moved to personas/examples/, so a fresh
        # checkout no longer ends every `list-personas` with a shadowing note.
        from augur import registry as reg
        assert (_CUSTOM / "da-yu.yaml").exists() and (_CUSTOM / "thiel.yaml").exists()
        custom_dir = reg._custom_persona_dir()
        assert custom_dir is None or custom_dir.resolve() != _CUSTOM.resolve()
        repo_custom = _CUSTOM.parent / "custom"
        assert not list(repo_custom.glob("*.yaml")) if repo_custom.exists() else True


def test_copying_a_shipped_yaml_under_a_new_id_loads_it(custom_dir):
    from augur.registry import AgentRegistry
    text = (_CUSTOM / "thiel.yaml").read_text(encoding="utf-8")
    (custom_dir / "thiel2.yaml").write_text(text.replace("agent_id: thiel", "agent_id: thiel_yaml"),
                                            encoding="utf-8")
    shutil.copy(_CUSTOM / "da-yu.yaml", custom_dir / "da-yu.yaml")
    r = AgentRegistry()
    assert r.get("thiel_yaml") is not None
    assert r.shadowed_yaml == [("dayu", "da-yu.yaml")]
