"""Persona list, detail, opinion, and custom-persona CRUD routes.

Extracted from dashboard/app.py (router split R4).
Mounts via: app.include_router(personas_router)
"""

import logging
import re
import yaml
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from augur.config import get_config
from augur.consensus_display import persona_abstained, persona_row
from dashboard.deps import get_registry, request_lang
import dashboard.deps as _deps

logger = logging.getLogger(__name__)

router = APIRouter()


# ---- Persona enrichment metadata ----

# v14.5: arps / serenity names match the personas (ARPS is a crypto/gold
# framework, not a person; Serenity is a handle), since these names are now
# also the agent_name of dashboard API responses.
PERSONA_ENRICHMENT = {
    "buffett": {"cn_name": "沃伦·巴菲特", "en_name": "Warren Buffett", "school": "value", "core_principles": ["护城河决定长期价值", "只买看得懂的生意", "别人恐惧时贪婪"], "core_principles_en": ['The moat decides long-term value', 'Only buy businesses you understand', 'Be greedy when others are fearful'], "holdings": ["BRK.B", "AAPL", "KO", "AXP"]},
    "graham": {"cn_name": "本杰明·格雷厄姆", "en_name": "Benjamin Graham", "school": "value", "core_principles": ["安全边际是投资的基石", "市场先生情绪无常", "买入低于净资产的股票"], "core_principles_en": ['Margin of safety is the cornerstone of investing', "Mr. Market's moods are fickle", 'Buy stocks below net asset value'], "holdings": ["GEICO", "BRK.B"]},
    "munger": {"cn_name": "查理·芒格", "en_name": "Charlie Munger", "school": "value", "core_principles": ["多元思维模型", "用合理价格买优质企业", "避免愚蠢比追求聪明更重要"], "core_principles_en": ['A latticework of mental models', 'Buy great businesses at fair prices', 'Avoiding stupidity beats seeking brilliance'], "holdings": ["BRK.B", "COST", "BAC"]},
    "fisher": {"cn_name": "菲利普·费雪", "en_name": "Philip Fisher", "school": "growth", "core_principles": ["成长股的真正价值在管理层", "闲聊法深入调研", "长期持有优质成长股"], "core_principles_en": ["A growth stock's real value is its management", 'Scuttlebutt research', 'Hold great growth stocks for the long term'], "holdings": ["MOTOROLA", "TXN"]},
    "lynch": {"cn_name": "彼得·林奇", "en_name": "Peter Lynch", "school": "growth", "core_principles": ["在生活中发现十倍股", "PEG是成长股估值核心", "分散但集中于了解的领域"], "core_principles_en": ['Find ten-baggers in everyday life', 'PEG is the core of growth valuation', 'Diversify, but within what you know'], "holdings": ["SBUX", "FNM"]},
    "cathie_wood": {"cn_name": "凯瑟琳·伍德", "en_name": "Cathie Wood", "school": "growth", "core_principles": ["颠覆性创新创造指数级增长", "5年投资视野", "拥抱波动性"], "core_principles_en": ['Disruptive innovation compounds exponentially', 'A 5-year investment horizon', 'Embrace volatility'], "holdings": ["TSLA", "COIN", "ROKU", "SQ"]},
    "aschenbrenner": {"cn_name": "利奥波德·阿申布伦纳", "en_name": "Leopold Aschenbrenner", "school": "growth", "core_principles": ["AI超级周期即将到来", "算力是新石油", "AGI将重塑所有行业"], "core_principles_en": ['The AI super-cycle is coming', 'Compute is the new oil', 'AGI will reshape every industry'], "holdings": ["NVDA", "MSFT", "GOOGL"]},
    "thiel": {"cn_name": "彼得·蒂尔", "en_name": "Peter Thiel", "school": "growth", "core_principles": ["垄断企业才有真正价值", "从0到1比从1到N更重要", "逆向思维发现秘密"], "core_principles_en": ['Only monopolies capture real value', 'Zero to one beats one to n', 'Contrarian thinking uncovers secrets'], "holdings": ["PLTR", "META", "TSLA"]},
    "dalio": {"cn_name": "瑞·达利欧", "en_name": "Ray Dalio", "school": "macro", "core_principles": ["理解债务周期驱动一切", "全天候组合应对不确定性", "激进透明与原则决策"], "core_principles_en": ['The debt cycle drives everything', 'An all-weather portfolio for uncertainty', 'Radical transparency and principled decisions'], "holdings": ["SPY", "GLD", "TLT"]},
    "soros": {"cn_name": "乔治·索罗斯", "en_name": "George Soros", "school": "macro", "core_principles": ["反身性：认知影响现实", "先开枪后瞄准", "发现市场错误定价"], "core_principles_en": ['Reflexivity: perception shapes reality', 'Invest first, investigate later', 'Find mispricings in the market'], "holdings": ["MACRO_BETS"]},
    "marks": {"cn_name": "霍华德·马克斯", "en_name": "Howard Marks", "school": "macro", "core_principles": ["周期是投资中最确定的事", "风险来自过高的价格", "逆向投资需要勇气"], "core_principles_en": ['Cycles are the most certain thing in investing', 'Risk comes from paying too much', 'Contrarian investing takes courage'], "holdings": ["OAK", "HY_BONDS"]},
    "serenity": {"cn_name": "Serenity", "en_name": "Serenity", "school": "quant", "core_principles": ["波动率是可以管理的风险", "尾部风险对冲保护本金", "系统化消除情绪干扰"], "core_principles_en": ['Volatility is a manageable risk', 'Hedge tail risk to protect capital', 'Systematically remove emotion'], "holdings": ["VIX_HEDGE", "OPTIONS"]},
    "arps": {"cn_name": "ARPS 加密/黄金", "en_name": "ARPS Crypto/Gold", "school": "quant", "core_principles": ["价格包含一切信息", "趋势是你的朋友", "量价背离是最强信号"], "core_principles_en": ['Price reflects all information', 'The trend is your friend', 'Price-volume divergence is the strongest signal'], "holdings": ["TECH_MOMENTUM"]},
    "dayu": {"cn_name": "大宇", "en_name": "Dayu", "school": "quant", "core_principles": ["量化模型消除主观偏见", "资金流向揭示主力意图", "统计套利寻找确定性"], "core_principles_en": ['Quant models remove subjective bias', "Fund flows reveal the big players' intent", 'Statistical arbitrage seeks certainty'], "holdings": ["A_SHARES"]},
    "duan_yongping": {"cn_name": "段永平", "en_name": "Duan Yongping", "school": "china", "core_principles": ["做对的事，停止做错的事", "商业模式比什么都重要", "极度集中持仓"], "core_principles_en": ['Do the right things, stop doing the wrong ones', 'The business model matters most', 'Extremely concentrated holdings'], "holdings": ["AAPL", "PDD", "BABA"]},
    "zhang_lei": {"cn_name": "张磊", "en_name": "Zhang Lei", "school": "china", "core_principles": ["长期结构性价值创造", "研究驱动投资", "与伟大企业共同成长"], "core_principles_en": ['Long-term structural value creation', 'Research-driven investing', 'Grow together with great companies'], "holdings": ["PDD", "JD", "BYD"]},
    "li_lu": {"cn_name": "李录", "en_name": "Li Lu", "school": "china", "core_principles": ["价值投资在中国同样适用", "理解文明的演化", "集中投资少数确定机会"], "core_principles_en": ['Value investing works in China too', 'Understand the evolution of civilisation', 'Concentrate on a few high-certainty bets'], "holdings": ["BRK.B", "BYD", "BABA"]},
    "dan_bin": {"cn_name": "但斌", "en_name": "Dan Bin", "school": "china", "core_principles": ["时间的玫瑰：长期主义", "消费龙头是最佳赛道", "长坡厚雪复利惊人"], "core_principles_en": ['The rose of time: long-termism', 'Consumer leaders are the best track', 'Long slopes and thick snow compound'], "holdings": ["600519.SS", "AAPL", "MOUTAI"]},
}


def localized_agent_name(agent_id: str, lang: Optional[str], fallback: str = "") -> str:
    """Display name of a persona for an API response in ``lang``.

    zh: built-in personas use ``cn_name`` from the enrichment table above
    (the names the persona cards show), since ``display_name("zh")`` keeps
    the persona's original (often English) name for the pinned zh reasoning.
    Other languages: ``fallback`` -- callers pass ``AgentResponse.agent_name``
    or ``agent.display_name(lang)``, which is already localized -- else
    ``en_name``. Custom (YAML) personas keep ``fallback``. ``agent_id`` is
    never changed; persona reasoning text is not touched.
    """
    from augur.i18n import lang_of
    enrichment = PERSONA_ENRICHMENT.get(agent_id or "")
    if not enrichment:
        return fallback or agent_id or ""
    if lang_of(lang) == "zh":
        return enrichment.get("cn_name") or fallback or agent_id
    return fallback or enrichment.get("en_name") or agent_id


def localize_agent_dicts(items: List[Dict], lang: Optional[str]) -> List[Dict]:
    """Set ``agent_name`` of each ``{agent_id, agent_name, ...}`` dict in place."""
    for d in items:
        if isinstance(d, dict) and d.get("agent_id"):
            d["agent_name"] = localized_agent_name(d["agent_id"], lang, d.get("agent_name", ""))
    return items


def _persona_meta(lang: str = "zh") -> List[Dict]:
    """Persona cards for server-rendered pages; ``lang`` = page language
    (``request_lang``). zh keeps the original Chinese fields."""
    from augur.i18n import resolve_lang, t
    lang = resolve_lang(lang)
    zh = lang == "zh"
    registry = get_registry()
    config = get_config()
    per_agent = config.get("per_agent", {})
    default_model = config.get("defaults", {}).get("model", "")
    custom_dir = Path(__file__).parent.parent.parent / "personas" / "custom"
    meta = []
    for agent in registry.get_all():
        chinese_investors = {"duan_yongping", "zhang_lei", "li_lu", "dan_bin", "dayu"}
        country = t("dashboard.country_china", lang) if agent.agent_id in chinese_investors else ""
        enrichment = PERSONA_ENRICHMENT.get(agent.agent_id, {})
        is_custom = (custom_dir / f"{agent.agent_id}.yaml").exists()
        philosophy = agent.philosophy_text(lang) if hasattr(agent, "philosophy_text") else agent.philosophy
        identity = agent.identity_text(lang) if hasattr(agent, "identity_text") else agent.identity
        en_name = enrichment.get("en_name", agent.name)
        meta.append({
            "id": agent.agent_id,
            "agent_id": agent.agent_id,
            "name": agent.name if zh else agent.display_name(lang),
            # cn_name is the name shown first on cards: English in an English UI.
            "cn_name": enrichment.get("cn_name", agent.name) if zh else en_name,
            "en_name": en_name,
            "school": enrichment.get("school", "value"),
            "core_principles": enrichment.get(
                "core_principles" if zh else "core_principles_en",
                philosophy[:3] if philosophy else []),
            "holdings": enrichment.get("holdings", []),
            "style": " · ".join(philosophy[:2]) if philosophy else "",
            "description": identity.strip().replace("\n", " ").replace("  ", " "),
            "scenarios": philosophy,
            "scoring_weights": agent.scoring_weights if agent.scoring_weights else {},
            "weight": (f"{list(agent.scoring_weights.values())[0]:.0%}" if agent.scoring_weights
                       else t("dashboard.weight_equal", lang)),
            "status": t("dashboard.status_registered", lang),
            "country": country,
            "is_chinese": agent.agent_id in chinese_investors,
            "chip_name": (
                enrichment.get("en_name", agent.name)
                if agent.agent_id in chinese_investors
                else enrichment.get("en_name", agent.name).split()[-1]
            ),
            "is_custom": is_custom,
            "quote": philosophy[0] if philosophy else t("dashboard.default_quote", lang),
            "model": per_agent.get(agent.agent_id, default_model),
        })
    return meta


# ---- Request models ----

class CustomPersonaBody(BaseModel):
    """Request body for custom persona creation."""
    yaml_content: str
    agent_id: str


# ---- Routes ----

def _persona_dict(agent, lang: str) -> Dict:
    """``agent.to_dict()`` with name / identity / philosophy in ``lang``."""
    d = agent.to_dict()
    if lang != "zh":
        if hasattr(agent, "display_name"):
            d["name"] = agent.display_name(lang)
        if hasattr(agent, "identity_text"):
            d["identity"] = agent.identity_text(lang)
        if hasattr(agent, "philosophy_text"):
            d["philosophy"] = agent.philosophy_text(lang)
    return d


@router.get("/api/personas", summary="获取所有投资人列表")
async def list_personas(request: Request, lang: str = ""):
    """返回所有投资人人格列表"""
    lang = request_lang(request, lang)
    registry = get_registry()
    return {
        "status": "ok",
        "count": len(registry.get_all()),
        "personas": [_persona_dict(agent, lang) for agent in registry.get_all()],
        "lang": lang,
    }


@router.get("/api/persona/compare", summary="对比两位投资大师对同一标的的观点")
def compare_personas(persona1: str, persona2: str, ticker: str, lang: str = ""):
    """
    对比两位投资大师对同一标的的分析观点。

    同步 def：fetch_market_context 同步调用 yfinance，async def 会阻塞事件循环。
    """
    if not re.match(r'^[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.")

    registry = get_registry()
    agent1 = registry.get(persona1)
    agent2 = registry.get(persona2)

    if not agent1:
        raise HTTPException(status_code=404, detail=f"Persona '{persona1}' not found")
    if not agent2:
        raise HTTPException(status_code=404, detail=f"Persona '{persona2}' not found")

    from augur.context_builder import fetch_or_no_data
    ctx = fetch_or_no_data(ticker, lang)

    try:
        results = _deps.get_coordinator().analyze_selected(ctx, [persona1, persona2])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")
    if not results:
        # v14.5.2: no data -> no persona reading to compare.
        return _withheld_persona_payload(ctx, persona1=persona1, persona2=persona2)
    resp1, resp2 = results.get(persona1), results.get(persona2)
    if resp1 is None or resp2 is None:
        missing = persona1 if resp1 is None else persona2
        raise HTTPException(status_code=500, detail=f"Analysis failed for {missing}")

    enrichment1 = PERSONA_ENRICHMENT.get(persona1, {})
    enrichment2 = PERSONA_ENRICHMENT.get(persona2, {})

    def _build_result(agent_id, agent, resp, enrichment):
        row = persona_row(resp)
        return {
            "agent_id": agent_id,
            "agent_name": (enrichment.get("cn_name", agent.name) if ctx.lang == "zh"
                           else enrichment.get("en_name", resp.agent_name)),
            "en_name": enrichment.get("en_name", agent.name),
            "school": enrichment.get("school", ""),
            "signal": row["signal"],
            "score": None if row["score"] is None else round(row["score"], 1),
            "confidence": None if row["confidence"] is None else round(row["confidence"], 2),
            "not_applicable": row["not_applicable"],
            "reasoning": resp.reasoning,
            "key_findings": resp.key_findings,
            "risks": resp.risks if hasattr(resp, "risks") else [],
        }

    both_read = not (persona_abstained(resp1) or persona_abstained(resp2))
    return {
        "status": "ok",
        "ticker": ctx.ticker,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "persona1": _build_result(persona1, agent1, resp1, enrichment1),
        "persona2": _build_result(persona2, agent2, resp2, enrichment2),
        # An abstention (rules not applicable to a fund) is not a stance.
        "agreement": (resp1.signal == resp2.signal) if both_read else None,
        "score_diff": round(abs(resp1.score - resp2.score), 1) if both_read else None,
        "consensus_withheld": False,
        "lang": ctx.lang,
    }


def _row_fields(response) -> dict:
    """signal / score / confidence / not_applicable of one persona: an
    abstainer (fund) has signal "abstain" and no score, never neutral 5.0."""
    row = persona_row(response)
    return {
        "signal": row["signal"],
        "score": None if row["score"] is None else round(row["score"], 1),
        "confidence": None if row["confidence"] is None else round(row["confidence"], 2),
        "not_applicable": row["not_applicable"],
        **({"abstain_reason": row["abstain_reason"]} if row["not_applicable"] else {}),
    }


def _withheld_persona_payload(ctx, **extra) -> dict:
    """Answer of a persona endpoint when the ticker has no data (v14.5.2):
    the withheld code and reason, no persona signal or score."""
    from augur.consensus_display import withheld_fields
    consensus = _deps.get_coordinator().get_consensus({}, ticker=ctx.ticker, context=ctx)
    return {
        "status": "ok",
        "ticker": ctx.ticker,
        **extra,
        "signal": "withheld",
        "score": None,
        "confidence": None,
        "reasoning": consensus.reasoning,
        "key_findings": [],
        "risks": [],
        **withheld_fields(consensus, ctx),
        "lang": ctx.lang,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


@router.get("/api/persona/{agent_id}", summary="获取单个投资人详情")
async def get_persona(agent_id: str, request: Request, lang: str = ""):
    """获取单个投资人的详细信息"""
    agent = get_registry().get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Persona '{agent_id}' not found")
    lang = request_lang(request, lang)
    return {**_persona_dict(agent, lang), "lang": lang}


@router.get("/api/persona/{agent_id}/opinion", summary="获取单个投资人对标的的分析观点")
def get_persona_opinion(agent_id: str, ticker: str, question: Optional[str] = None,
                        lang: str = ""):
    """
    使用单个投资大师分析指定标的，返回其独立观点。

    同步 def：fetch_market_context 同步调用 yfinance，async def 会阻塞事件循环。
    """
    if not re.match(r'^[A-Za-z0-9.\-]{1,15}$', ticker):
        raise HTTPException(status_code=400, detail="Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens.")

    if question is not None and len(question) > 500:
        raise HTTPException(status_code=400, detail="Question too long (max 500 characters).")

    agent = get_registry().get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Persona '{agent_id}' not found")

    from augur.context_builder import fetch_or_no_data
    ctx = fetch_or_no_data(ticker, lang)

    try:
        results = _deps.get_coordinator().analyze_selected(ctx, [agent_id])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")
    if agent_id not in results:
        return _withheld_persona_payload(ctx, agent_id=agent_id, agent_name=agent.name,
                                         question=question)
    response = results[agent_id]

    enrichment = PERSONA_ENRICHMENT.get(agent_id, {})

    return {
        "status": "ok",
        "agent_id": agent_id,
        "agent_name": (enrichment.get("cn_name", agent.name) if ctx.lang == "zh"
                       else enrichment.get("en_name", response.agent_name)),
        "ticker": ctx.ticker,
        **_row_fields(response),
        "consensus_withheld": False,
        "reasoning": response.reasoning,
        "key_findings": response.key_findings,
        "risks": response.risks if hasattr(response, "risks") else [],
        "question": question,
        "lang": ctx.lang,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


@router.post("/api/custom-persona", summary="创建自定义投资人")
async def api_create_custom_persona(body: CustomPersonaBody):
    """保存自定义 Persona YAML 到 personas/custom/"""
    if not re.match(r'^[a-z0-9_-]+$', body.agent_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid agent_id: only lowercase letters, digits, hyphens, and underscores are allowed",
        )
    if len(body.agent_id) > 50:
        raise HTTPException(status_code=400, detail="agent_id too long (max 50 characters)")
    if '..' in body.agent_id:
        raise HTTPException(status_code=400, detail="agent_id contains invalid characters")
    try:
        yaml.safe_load(body.yaml_content)
    except yaml.YAMLError as e:
        raise HTTPException(status_code=400, detail=f"Invalid YAML content: {e}")
    custom_dir = Path(__file__).parent.parent.parent / "personas" / "custom"
    custom_dir.mkdir(parents=True, exist_ok=True)
    filepath = custom_dir / f"{body.agent_id}.yaml"
    filepath.write_text(body.yaml_content, encoding="utf-8")

    try:
        from augur.persona_loader import load_persona_yaml
        new_agent = load_persona_yaml(str(filepath))
        with _deps._singleton_init_lock:
            if _deps._registry is not None and new_agent.agent_id not in {a.agent_id for a in _deps._registry.get_all()}:
                _deps._registry.register(new_agent)
                _deps._coordinator = None
    except Exception:
        pass

    return {"status": "ok", "path": str(filepath), "hot_loaded": True}


@router.get("/api/custom-personas", summary="列出所有自定义投资人")
async def api_list_custom_personas():
    """列出 personas/custom/ 目录下的所有自定义投资人"""
    custom_dir = Path(__file__).parent.parent.parent / "personas" / "custom"
    custom_dir.mkdir(parents=True, exist_ok=True)
    personas = []
    for fp in sorted(custom_dir.glob("*.yaml")):
        try:
            data = yaml.safe_load(fp.read_text(encoding="utf-8")) or {}
            personas.append({
                "agent_id": data.get("agent_id", fp.stem),
                "name": data.get("name", fp.stem),
                "filepath": str(fp),
            })
        except Exception:
            personas.append({
                "agent_id": fp.stem,
                "name": fp.stem,
                "filepath": str(fp),
            })
    return {"status": "ok", "personas": personas}


@router.delete("/api/custom-persona/{agent_id}", summary="删除自定义投资人")
async def api_delete_custom_persona(agent_id: str, request: Request, lang: str = ""):
    """删除 personas/custom/ 下的自定义投资人 YAML 并从注册表注销"""
    if not re.match(r'^[a-z0-9_-]+$', agent_id):
        raise HTTPException(status_code=400, detail="Invalid agent_id format")
    custom_dir = Path(__file__).parent.parent.parent / "personas" / "custom"
    filepath = custom_dir / f"{agent_id}.yaml"
    if not filepath.exists():
        raise HTTPException(status_code=404, detail=f"Custom persona '{agent_id}' not found")
    filepath.unlink()
    with _deps._singleton_init_lock:
        if _deps._registry is not None:
            try:
                _deps._registry.unregister(agent_id)
                _deps._coordinator = None
            except Exception:
                pass
    from augur.i18n import t
    return {"status": "ok", "agent_id": agent_id, "message": t("dashboard.deleted", request_lang(request, lang))}


@router.put("/api/custom-persona/{agent_id}", summary="更新自定义投资人")
async def api_update_custom_persona(agent_id: str, body: CustomPersonaBody):
    """更新已有的自定义投资人 YAML，热重载"""
    if not re.match(r'^[a-z0-9_-]+$', agent_id):
        raise HTTPException(status_code=400, detail="Invalid agent_id format")
    custom_dir = Path(__file__).parent.parent.parent / "personas" / "custom"
    filepath = custom_dir / f"{agent_id}.yaml"
    if not filepath.exists():
        raise HTTPException(status_code=404, detail=f"Custom persona '{agent_id}' not found")
    try:
        yaml.safe_load(body.yaml_content)
    except yaml.YAMLError as e:
        raise HTTPException(status_code=400, detail=f"Invalid YAML content: {e}")
    filepath.write_text(body.yaml_content, encoding="utf-8")
    try:
        from augur.persona_loader import load_persona_yaml
        new_agent = load_persona_yaml(str(filepath))
        with _deps._singleton_init_lock:
            if _deps._registry is not None:
                try:
                    _deps._registry.unregister(agent_id)
                except Exception:
                    pass
                _deps._registry.register(new_agent)
                _deps._coordinator = None
    except Exception:
        pass
    return {"status": "ok", "agent_id": agent_id, "path": str(filepath), "hot_loaded": True}
