# -*- coding: utf-8 -*-
"""Display names of the built-in personas per output language (v15).

zh output shows every built-in master by a Chinese name (the persona cards'
``cn_name``); other languages keep the localized ``display_name``. This is a
display-time mapping by ``agent_id``: ``AgentResponse.agent_name``, JSON
fields and the names inside persona reasoning (``display_name("zh")``, pinned
by tests/test_i18n.py) are not changed. Used by the CLI tables, the report
markdown, MCP text and the dashboard (``routes/personas.localized_agent_name``).
"""

from __future__ import annotations

from typing import Any, Optional

#: zh display names of the built-in personas (same as the dashboard cards).
ZH_NAMES = {
    "buffett": "沃伦·巴菲特",
    "graham": "本杰明·格雷厄姆",
    "munger": "查理·芒格",
    "fisher": "菲利普·费雪",
    "lynch": "彼得·林奇",
    "cathie_wood": "凯瑟琳·伍德",
    "aschenbrenner": "利奥波德·阿申布伦纳",
    "thiel": "彼得·蒂尔",
    "dalio": "瑞·达利欧",
    "soros": "乔治·索罗斯",
    "marks": "霍华德·马克斯",
    "serenity": "Serenity",
    "arps": "ARPS 加密/黄金",
    "dayu": "大宇",
    "duan_yongping": "段永平",
    "zhang_lei": "张磊",
    "li_lu": "李录",
    "dan_bin": "但斌",
}

#: en names, used when a caller has no localized fallback.
EN_NAMES = {
    "buffett": "Warren Buffett", "graham": "Benjamin Graham", "munger": "Charlie Munger",
    "fisher": "Philip Fisher", "lynch": "Peter Lynch", "cathie_wood": "Cathie Wood",
    "aschenbrenner": "Leopold Aschenbrenner", "thiel": "Peter Thiel", "dalio": "Ray Dalio",
    "soros": "George Soros", "marks": "Howard Marks", "serenity": "Serenity",
    "arps": "ARPS Crypto/Gold", "dayu": "Dayu", "duan_yongping": "Duan Yongping",
    "zhang_lei": "Zhang Lei", "li_lu": "Li Lu", "dan_bin": "Dan Bin",
}


def localized_agent_name(agent_id: str, lang: Optional[str], fallback: str = "") -> str:
    """Name of persona ``agent_id`` for output in ``lang``.

    zh: the Chinese name for built-in personas. Other languages: ``fallback``
    (callers pass ``AgentResponse.agent_name`` or ``agent.display_name(lang)``,
    already localized), else the English name. Custom (YAML) personas keep
    ``fallback``.
    """
    from augur.i18n import lang_of
    if agent_id not in ZH_NAMES:
        return fallback or agent_id or ""
    if lang_of(lang) == "zh":
        return ZH_NAMES[agent_id]
    return fallback or EN_NAMES.get(agent_id) or agent_id


def name_of(obj: Any, lang: Optional[str]) -> str:
    """``localized_agent_name`` for an ``AgentResponse`` / agent / dict."""
    if isinstance(obj, dict):
        aid, fallback = obj.get("agent_id", ""), obj.get("agent_name") or obj.get("name") or ""
    else:
        aid = getattr(obj, "agent_id", "") or ""
        fallback = getattr(obj, "agent_name", None) or getattr(obj, "name", "") or ""
    return localized_agent_name(aid, lang, fallback)
