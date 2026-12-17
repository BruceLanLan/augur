# -*- coding: utf-8 -*-
"""v15.0.1: runtime data ships inside the package, so a wheel install has it.

agent_correlation.json (the diversity penalty) and the persona knowledge
documents (augur soul) used to live only in the repo (feedback/,
docs/knowledge/personas/), so pip installs silently ran without them.
"""

import fnmatch
import json
import re
from pathlib import Path

import augur

ROOT = Path(__file__).resolve().parents[1]
PKG = Path(augur.__file__).resolve().parent


def _augur_package_data_globs():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r"^augur = \[(.*?)\]", text, re.M)
    assert m, "no augur package-data entry"
    return [g.strip().strip('"') for g in m.group(1).split(",")]


def _shipped(rel: str) -> bool:
    return any(fnmatch.fnmatch(rel, g) for g in _augur_package_data_globs())


def test_feedback_resolver_finds_the_package_copy(monkeypatch, tmp_path):
    from augur.consensus import paths
    # no repo feedback/ (as in a wheel install), empty user dir
    monkeypatch.setattr(paths, "FEEDBACK_DIR", tmp_path / "no-repo")
    monkeypatch.setattr(paths, "USER_FEEDBACK_DIR", tmp_path / "user")
    p = paths.feedback_path("agent_correlation.json")
    assert p.exists() and p.resolve().is_relative_to(PKG)
    data = paths.load_feedback_json("agent_correlation.json")
    assert data.get("pairwise") or data.get("correlations") or len(data) > 2
    assert paths.shipped_feedback_path("agent_correlation.json") == p
    assert _shipped(str(p.resolve().relative_to(PKG)))


def test_engine_loads_correlations_without_the_repo(monkeypatch, tmp_path):
    from augur.consensus import engine, paths
    monkeypatch.setattr(paths, "FEEDBACK_DIR", tmp_path / "no-repo")
    assert engine._shipped_feedback_json("agent_correlation.json")


def test_persona_docs_ship_in_the_package(monkeypatch, tmp_path):
    from augur import soul
    monkeypatch.chdir(tmp_path)
    d = soul._find_personas_dir()
    assert d is not None and d.resolve().is_relative_to(PKG)
    for name in set(soul._PERSONA_MD_MAP.values()):
        f = d / name
        assert f.exists(), name
        assert _shipped(str(f.resolve().relative_to(PKG))), name
    assert "Buffett" in soul._load_persona_md("buffett") or "巴菲特" in soul._load_persona_md("buffett")


def test_no_stale_repo_copies():
    """One source of truth: the files are not also kept at the old paths."""
    assert not (ROOT / "feedback" / "agent_correlation.json").exists()
    assert not list((ROOT / "docs" / "knowledge" / "personas").glob("buffett.md"))
    json.loads((PKG / "resources" / "feedback" / "agent_correlation.json").read_text(encoding="utf-8"))
