# -*- coding: utf-8 -*-
"""v15.0.1: the OpenClaw guide's skill / MCP tool counts and install path
match the repository (it claimed 19 skills under skills/; there are 20 under
src/skills/)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _skill_dirs():
    return sorted(p.name for p in (ROOT / "src" / "skills").glob("augur-*") if (p / "SKILL.md").is_file())


def _mcp_tool_count():
    src = (ROOT / "src" / "augur" / "mcp_server.py").read_text(encoding="utf-8")
    return len(re.findall(r"^    def augur_\w+\(", src, re.M))


def test_openclaw_guide_counts_match_repo():
    n_skills, n_tools = len(_skill_dirs()), _mcp_tool_count()
    zh = (ROOT / "docs" / "openclaw-setup-guide.md").read_text(encoding="utf-8")
    en = (ROOT / "docs" / "en" / "openclaw-setup-guide.md").read_text(encoding="utf-8")
    assert f"{n_tools} 个工具和 {n_skills} 个技能" in zh
    assert f"{n_tools} MCP tools and {n_skills} skills" in en
    for doc in (zh, en):
        assert "for d in src/skills/augur-*" in doc
        assert "for d in skills/augur-*" not in doc
        for name in _skill_dirs():
            assert f"`{name}`" in doc, name
