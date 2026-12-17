# -*- coding: utf-8 -*-
"""
augur.report - 深度分析报告生成模块

将18位投资大师（多Agent）的分析结果融合为一份专业的、投行/研究机构级别的
中文Markdown深度分析报告。

设计原则：
  1. **多大师融合** —— 报告综合全部18位大师的独立视角，以"投资委员会"集体
     裁决的中性口吻呈现，绝不偏向任何单一大师。
  2. **专业深度** —— 模块化结构（执行摘要 / 评分总表 / 分流派深度分析 /
     多空辩论 / 分歧焦点 / 财务概览 / 共识与风险矩阵 / 仓位建议 / 免责声明）。
  3. **纯数据格式化** —— 仅基于已有的Agent评分数据与MarketContext，不调用任何
     外部API或LLM。
  4. **单位正确** —— roe/margins/growth/debt_ratio 等为小数（*100 显示为%），
     market_cap/fcf 以十亿美元为单位（自动换算为 $X.XXB / 万亿）。
"""

import math
import re
from datetime import datetime
from typing import Any, Dict, List, Tuple

from augur.consensus_display import round_score, score_fixed, score_text
from augur.i18n import Translator, lang_of
from augur.persona_names import name_of
from augur.personas.base import AgentResponse, MarketContext, SignalType


def _tr(lang: Any = None) -> Translator:
    """Translator for the ``report`` catalog (``lang`` may be a code, a Translator or None)."""
    return Translator(lang, "report")


def _shown(context, name: str) -> bool:
    """Finite and not marked missing by the data source (v15: a field the
    provider did not report is left out instead of printed as its 0 default)."""
    from augur.consensus_display import field_missing

    return _is_finite_number(getattr(context, name, None)) and not field_missing(context, name)


def _is_finite_number(value) -> bool:
    """Return True only for finite, non-NaN numbers (rejects None, NaN, Inf, strings)."""
    if value is None:
        return False
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return math.isfinite(float(value))
    return False


# ============ Agent主题分组（四大投资流派） ============

THEME_GROUPS = {
    "价值投资": {
        "agents": ["buffett", "graham", "munger", "duan_yongping", "li_lu", "dan_bin", "zhang_lei"],
        "description": "价值投资视角，关注安全边际、内在价值、护城河与长期持有",
        "lens": "估值是否便宜、企业质地是否优秀、是否值得长期持有",
    },
    "成长投资": {
        "agents": ["cathie_wood", "fisher", "lynch", "aschenbrenner", "thiel"],
        "description": "成长投资视角，关注创新驱动、颠覆性技术、行业空间与高增长潜力",
        "lens": "增长的持续性、创新护城河、行业天花板与成长定价",
    },
    "风险与宏观": {
        "agents": ["dalio", "soros", "marks", "serenity"],
        "description": "宏观与风险管理视角，关注经济周期、风险溢价、市场情绪与尾部风险",
        "lens": "周期位置、风险收益是否对称、尾部与宏观冲击",
    },
    "技术与量化": {
        "agents": ["arps", "dayu"],
        "description": "技术分析与量化视角，关注价格行为、动量、资金流向与统计规律",
        "lens": "趋势与动量、量价结构、资金流与统计边际",
    },
}


# ============ Agent投资框架描述 ============

AGENT_PHILOSOPHY = {
    "buffett": "护城河+可预测盈利+FCF",
    "graham": "安全边际+净资产折价+低PE",
    "munger": "优质企业+合理价格+长期持有",
    "duan_yongping": "商业模式+管理层+确定性溢价",
    "li_lu": "价值+成长复合+中国市场洞察",
    "dan_bin": "时间玫瑰+消费龙头+长坡厚雪",
    "zhang_lei": "长期结构性价值+产业链研究+护城河演化",
    "cathie_wood": "颠覆性创新+指数型增长+5年愿景",
    "fisher": "成长股投资+管理层评估+行业领导力",
    "lynch": "PEG选股+生活观察+十倍股猎手",
    "aschenbrenner": "AI超级周期+算力增长+技术奇点投资",
    "thiel": "垄断型创新+从0到1+逆向思维",
    "dalio": "全天候配置+宏观周期+风险平价",
    "soros": "反身性理论+宏观趋势+市场情绪博弈",
    "marks": "周期意识+风险控制+逆向投资",
    "serenity": "波动率管理+尾部风险对冲+系统性风控",
    "arps": "技术形态+动量因子+量价分析",
    "dayu": "量化模型+资金流向+统计套利",
}

# Catalog ids for the THEME_GROUPS keys (same order): "theme_<id>", "theme_<id>_desc", "theme_<id>_lens".
_THEME_IDS: Dict[str, str] = dict(zip(THEME_GROUPS, ("value", "growth", "macro", "quant")))
_THEME_BY_ID: Dict[str, str] = {v: k for k, v in _THEME_IDS.items()}


def _width(max_len: int, tr: Translator) -> int:
    """Truncation width: the limits were sized for Chinese; alphabetic text gets twice the room."""
    return max_len if tr.lang == "zh" else max_len * 2


def _theme_agents(theme_id: str) -> List[str]:
    return THEME_GROUPS[_THEME_BY_ID[theme_id]]["agents"]


def _theme_label(theme_name: str, lang: Any = None) -> str:
    """Display name of a THEME_GROUPS key in the report language."""
    tid = _THEME_IDS.get(theme_name)
    return _tr(lang)(f"theme_{tid}") if tid else theme_name


def _philosophy(agent_id: str, lang: Any = None, default: str = "") -> str:
    """AGENT_PHILOSOPHY display text in the report language."""
    if agent_id in AGENT_PHILOSOPHY:
        return _tr(lang)(f"philosophy_{agent_id}")
    return default


# ============ 基础格式化工具 ============

def _format_signal_chinese(signal_value: str, lang: Any = None) -> str:
    """将英文信号转换为中文标签（带emoji）；lang="en" 时为英文标签。"""
    if signal_value in ("bullish", "neutral", "bearish", "error"):
        return _tr(lang)(f"sig_{signal_value}")
    return signal_value


def _format_signal_emoji(signal_value: str) -> str:
    """返回信号对应的纯emoji。"""
    mapping = {
        "bullish": "🟢",
        "neutral": "🟡",
        "bearish": "🔴",
        "error": "⚠️",
    }
    return mapping.get(signal_value, "")


def _fix_floats(text: str) -> str:
    """修复文本中的浮点数显示问题（3.5999999 -> 3.6）。"""
    def _repl(m):
        try:
            return f"{float(m.group(0)):.1f}"
        except ValueError:
            return m.group(0)
    return re.sub(r'\d+\.\d{4,}', _repl, text)


def _strip_markdown(text: str) -> str:
    """去除reasoning中的Markdown标题/加粗/列表符号，便于内联或表格展示。"""
    # 去除 Markdown 标题（## xxx）
    text = re.sub(r'^#{1,6}\s+.*$', '', text, flags=re.MULTILINE)
    # 去除加粗标记
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    # 修复浮点数
    text = _fix_floats(text)
    return text


def _clean_reasoning_for_table(reasoning: str, max_len: int = 80) -> str:
    """清理reasoning文本用于表格显示：移除Markdown标题、换行、多余空白、修复浮点数。"""
    text = _strip_markdown(reasoning or "")
    # 合并换行与多余空白
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\s{2,}', ' ', text)
    # 去除前导项目符号
    text = re.sub(r'^\s*[-•]\s*', '', text)
    text = text.strip()
    # 去除 NUL 字节与其他不可打印控制字符，避免破坏 Markdown 表格
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    if len(text) > max_len:
        text = text[:max_len - 3] + "..."
    # Escape pipe characters to prevent breaking markdown tables
    text = text.replace('|', '\\|')
    return text


def _clean_reasoning_inline(reasoning: str, max_len: int = 500) -> str:
    """清理reasoning用于内联段落展示（保留较长内容）。"""
    text = _strip_markdown(reasoning or "").strip()
    # 去除 NUL 字节与其他不可打印控制字符
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    if len(text) > max_len:
        text = text[:max_len - 3] + "..."
    return text


# ============ 数据聚合工具（实现"18位大师融合"） ============

def _valid_results(results: Dict[str, AgentResponse]) -> Dict[str, AgentResponse]:
    """过滤掉ERROR信号的Agent。"""
    return {k: v for k, v in results.items() if v.signal != SignalType.ERROR}


def _signal_counts(results: Dict[str, AgentResponse]) -> Tuple[int, int, int, int]:
    """统计信号分布，返回 (看多, 中性, 看空, 有效总数)。"""
    valid = _valid_results(results)
    bull = sum(1 for r in valid.values() if r.signal == SignalType.BULLISH)
    bear = sum(1 for r in valid.values() if r.signal == SignalType.BEARISH)
    neut = sum(1 for r in valid.values() if r.signal == SignalType.NEUTRAL)
    return bull, neut, bear, len(valid)


def _score_to_grade(score: float, lang: Any = None) -> Tuple[str, str]:
    """将综合评分映射为评级字母与中文标签。"""
    _ = _tr(lang)
    if score >= 8.5:
        return "A+", _("grade_a_plus")
    if score >= 7.5:
        return "A", _("grade_a")
    if score >= 6.5:
        return "B+", _("grade_b_plus")
    if score >= 5.5:
        return "B", _("grade_b")
    if score >= 4.5:
        return "C", _("grade_c")
    if score >= 3.0:
        return "D", _("grade_d")
    return "E", _("grade_e")


def _consensus_strength(results: Dict[str, AgentResponse], lang: Any = None) -> Tuple[str, float]:
    """评估共识强度：返回 (描述, 多数派占比)。"""
    _ = _tr(lang)
    bull, neut, bear, total = _signal_counts(results)
    if total == 0:
        return _("strength_no_data"), 0.0
    if total < 3:
        return _("strength_small_sample"), max(bull, neut, bear) / total
    majority = max(bull, neut, bear)
    pct = majority / total
    if pct >= 0.7:
        return _("strength_high"), pct
    if pct >= 0.5:
        return _("strength_moderate"), pct
    return _("strength_divided"), pct


def _score_stats(results: Dict[str, AgentResponse]) -> Tuple[float, float, float, float]:
    """返回有效评分的 (最低, 最高, 均值, 标准差)。"""
    scores = [r.score for r in _valid_results(results).values()]
    if not scores:
        return 0.0, 0.0, 0.0, 0.0
    mn, mx = min(scores), max(scores)
    mean = sum(scores) / len(scores)
    var = sum((s - mean) ** 2 for s in scores) / len(scores)
    return mn, mx, mean, var ** 0.5


def _aggregate_items(results: Dict[str, AgentResponse], attr: str,
                     lang: Any = None) -> List[Tuple[str, List[str]]]:
    """聚合所有大师提到的风险/发现，按提及频次降序返回 [(item, [agent_names])]。
    coverage_confidence < 0.5 的 agent 不参与共识 findings 聚合，避免不相关框架污染结论。
    """
    bag: Dict[str, Dict[str, Any]] = {}
    for response in _valid_results(results).values():
        if getattr(response, "coverage_confidence", 1.0) < 0.5:
            continue  # 框架不适用的 agent 不贡献 findings
        for item in getattr(response, attr, []) or []:
            raw = (item or "").strip()
            norm = raw.lower()
            if not norm:
                continue
            entry = bag.setdefault(norm, {"text": raw, "agents": []})
            if not entry["text"]:
                entry["text"] = raw
            entry["agents"].append(name_of(response, lang))
    return sorted(
        ((entry["text"], entry["agents"]) for entry in bag.values()),
        key=lambda x: len(x[1]),
        reverse=True,
    )


def _agent_theme(agent_id: str, lang: Any = None) -> str:
    """返回某个Agent所属的投资流派名称（报告语言）。"""
    for theme, info in THEME_GROUPS.items():
        if agent_id in info["agents"]:
            return _theme_label(theme, lang)
    return _tr(lang)("theme_other")


def _dominant_themes(agent_ids: List[str], lang: Any = None) -> List[str]:
    """返回一组Agent中出现的流派（去重，按出现顺序）。"""
    seen: List[str] = []
    for aid in agent_ids:
        theme = _agent_theme(aid, lang)
        if theme not in seen:
            seen.append(theme)
    return seen


# ============ 报告区段：执行摘要 ============

def _format_executive_summary(
    ticker: str,
    context: MarketContext,
    results: Dict[str, AgentResponse],
    consensus: AgentResponse,
    lang: Any = None,
) -> str:
    """生成执行摘要（投资委员会综合裁决）。

    以中性的"投资委员会"口吻呈现18位大师的集体裁决，融合全部视角，不偏向任一大师。
    """
    _ = _tr(lang if lang is not None else lang_of(context))
    lines: List[str] = []
    lines.append(_("exec_title"))
    lines.append("")

    bull, neut, bear, total = _signal_counts(results)
    grade, grade_label = _score_to_grade(consensus.score, _)
    strength_desc, strength_pct = _consensus_strength(results, _)
    signal_str = _format_signal_chinese(consensus.signal.value, _)

    position_sizing = consensus.metadata.get("position_sizing", {}) or {}
    position_pct = position_sizing.get("position_pct", consensus.metadata.get("position_pct", 0)) or 0

    # —— 综合评级卡 ——
    lines.append(_("rating_card_title"))
    lines.append("")
    lines.append(_("rating_card_header"))
    lines.append("|------|------------|")
    lines.append(_("row_signal", signal=signal_str))
    lines.append(_("row_score_grade_card", score=score_text(consensus.score, consensus.signal), grade=grade, label=grade_label))
    lines.append(_("row_confidence", conf=consensus.confidence))
    lines.append(_("row_strength", desc=strength_desc, pct=strength_pct))
    lines.append(_("row_distribution", bull=bull, neut=neut, bear=bear, total=total))
    lines.append(_("row_position_card", pct=position_pct))
    if _is_finite_number(context.price):
        lines.append(_("row_price", price=_format_price(context)))
    lines.append(_("row_participants", n=len(results)))
    lines.append("")

    # —— 信号分布条 ——
    if total > 0:
        bar = "🟢" * bull + "🟡" * neut + "🔴" * bear
        lines.append(_("signal_bar", bar=bar))
        lines.append("")

    # —— 一句话裁决（融合多空两端 + 关键分歧） ——
    lines.append(_("one_line_title"))
    lines.append("")
    lines.append(_build_verdict_sentence(ticker, results, consensus, grade, grade_label, strength_desc, _))
    lines.append("")

    # —— 委员会综合论述（中性融合口吻） ——
    if consensus.reasoning:
        lines.append(_("committee_title"))
        lines.append("")
        lines.append(_clean_reasoning_inline(consensus.reasoning, max_len=600))
        lines.append("")

    # —— 集体共识要点 ——
    findings = _aggregate_items(results, "key_findings", _.lang)
    if findings:
        lines.append(_("collective_findings"))
        for item, agents in findings[:5]:
            tag = _("mentioned_by", n=len(agents)) if len(agents) > 1 else ""
            lines.append(f"- {item} {tag}".rstrip())
        lines.append("")
    elif consensus.key_findings:
        lines.append(_("key_findings_label"))
        for finding in consensus.key_findings[:5]:
            lines.append(f"- {finding}")
        lines.append("")

    return "\n".join(lines)


def _counted(_, key: str, n: int, **kwargs: Any) -> str:
    """``key`` rendered with count ``n``: the ``<key>_one`` form when ``n`` is 1
    (singular verb in English, same text in Chinese)."""
    return _(f"{key}_one" if n == 1 else key, n=n, **kwargs)


def _build_verdict_sentence(
    ticker: str,
    results: Dict[str, AgentResponse],
    consensus: AgentResponse,
    grade: str,
    grade_label: str,
    strength_desc: str,
    lang: Any = None,
) -> str:
    """构造融合多空两端的一句话裁决。"""
    _ = _tr(lang)
    bull, neut, bear, total = _signal_counts(results)
    valid = _valid_results(results)

    # 看多阵营主导流派
    bull_ids = [k for k, v in valid.items() if v.signal == SignalType.BULLISH]
    bear_ids = [k for k, v in valid.items() if v.signal == SignalType.BEARISH]
    bull_themes = _dominant_themes(bull_ids, _)
    bear_themes = _dominant_themes(bear_ids, _)

    # 最高频风险
    risks = _aggregate_items(results, "risks", _.lang)
    top_risk = risks[0][0] if risks else ""

    sep = _("list_sep")
    parts: List[str] = []
    parts.append(_(
        "verdict_head", ticker=ticker, signal=_format_signal_chinese(consensus.signal.value, _),
        score=score_text(consensus.score, consensus.signal), grade=grade, label=grade_label,
        strength=strength_desc,
    ))

    if bull and (bear or neut):
        bull_theme_str = sep.join(bull_themes[:2]) if bull_themes else _("many_schools")
        if bear:
            bear_theme_str = sep.join(bear_themes[:2]) if bear_themes else _("risk_school")
            parts.append(_("verdict_split_bear",
                           bull_part=_counted(_, "vs_bull", bull, themes=bull_theme_str),
                           bear_part=_counted(_, "vs_bear", bear, themes=bear_theme_str),
                           neut_part=_counted(_, "vs_neut", neut)))
        else:
            parts.append(_("verdict_split_neut",
                           bull_part=_counted(_, "vs_bull", bull, themes=bull_theme_str),
                           rest_part=_counted(_, "vs_rest_neut", neut)))
    elif bull and not bear and not neut:
        parts.append(_("verdict_unanimous_one" if bull == 1 else "verdict_unanimous", bull=bull))
    elif total > 0:
        parts.append(_("verdict_mixed", bull=bull, neut=neut, bear=bear))

    if top_risk:
        parts.append(_("verdict_top_risk", risk=_clean_reasoning_for_table(top_risk, _width(40, _))))

    return _("verdict_join").join(parts)


# ============ 报告区段：18位大师评分总表 ============

def _format_agent_table(results: Dict[str, AgentResponse], lang: Any = None) -> str:
    """生成18位大师评分总表（Markdown格式），含流派与投资框架。"""
    _ = _tr(lang)
    lines: List[str] = []
    lines.append(_("agent_table_header"))
    lines.append("|------|------|------|------|--------|----------|------------|")

    # 按评分降序，ERROR 排最后
    def _sort_key(item):
        return (item[1].signal == SignalType.ERROR, -item[1].score)

    for agent_id, response in sorted(results.items(), key=_sort_key):
        theme = _agent_theme(agent_id, _)
        signal_str = _format_signal_chinese(response.signal.value, _)
        score_str = f"{score_fixed(response.score)}/10"
        confidence_str = f"{response.confidence:.0%}"
        philosophy = _philosophy(agent_id, _, "—")
        reasoning_short = _clean_reasoning_for_table(response.reasoning, _width(60, _))
        lines.append(
            f"| {name_of(response, _.lang)} | {theme} | {signal_str} | {score_str} | "
            f"{confidence_str} | {philosophy} | {reasoning_short} |"
        )

    return "\n".join(lines)


# ============ 报告区段：分流派深度分析 ============

def _format_theme_section(
    theme_name: str, agent_ids: List[str], results: Dict[str, AgentResponse], lang: Any = None,
) -> str:
    """生成主题（流派）分组深度分析区段。theme_name 为 THEME_GROUPS 的键。"""
    _ = _tr(lang)
    lines: List[str] = []
    theme_info = THEME_GROUPS.get(theme_name, {})
    tid = _THEME_IDS.get(theme_name)
    description = _(f"theme_{tid}_desc") if tid else theme_info.get("description", "")
    lens = _(f"theme_{tid}_lens") if tid else theme_info.get("lens", "")

    lines.append(f"### {_theme_label(theme_name, _)}")
    if description:
        lines.append(f"> {description}")
    lines.append("")

    theme_results = {aid: results[aid] for aid in agent_ids if aid in results}

    if not theme_results:
        lines.append(_("theme_empty"))
        lines.append("")
        return "\n".join(lines)

    valid_theme = {k: v for k, v in theme_results.items() if v.signal != SignalType.ERROR}
    if not valid_theme:
        if theme_results:
            lines.append(_("theme_all_failed"))
        else:
            lines.append(_("theme_empty"))
        lines.append("")
        for agent_id, response in theme_results.items():
            if response.signal == SignalType.ERROR:
                lines.append(_("agent_failed", name=name_of(response, _.lang),
                               reason=_clean_reasoning_for_table(response.reasoning, _width(100, _))))
                lines.append("")
        return "\n".join(lines)

    bullish_count = sum(1 for r in valid_theme.values() if r.signal == SignalType.BULLISH)
    bearish_count = sum(1 for r in valid_theme.values() if r.signal == SignalType.BEARISH)
    neutral_count = sum(1 for r in valid_theme.values() if r.signal == SignalType.NEUTRAL)
    avg_score = sum(r.score for r in valid_theme.values()) / len(valid_theme)

    if lens:
        lines.append(_("theme_focus", lens=lens))
        lines.append("")
    lines.append(_("theme_consensus", bull=bullish_count, neut=neutral_count,
                   bear=bearish_count, avg=avg_score))

    # 流派裁决（融合该派内部观点）
    verdict = _theme_verdict(bullish_count, neutral_count, bearish_count, avg_score, _)
    lines.append(_("theme_verdict", verdict=verdict))
    lines.append("")

    for agent_id, response in theme_results.items():
        if response.signal == SignalType.ERROR:
            lines.append(_("agent_failed", name=name_of(response, _.lang),
                           reason=_clean_reasoning_for_table(response.reasoning, _width(100, _))))
            lines.append("")
            continue

        signal_str = _format_signal_chinese(response.signal.value, _)
        lines.append(_("agent_header", name=name_of(response, _.lang), signal=signal_str,
                       score=round_score(response.score), conf=response.confidence))
        lines.append("")

        philosophy = _philosophy(agent_id, _)
        if philosophy:
            lines.append(_("agent_framework", philosophy=philosophy))

        if response.reasoning:
            lines.append(_("agent_core_logic", reasoning=_clean_reasoning_inline(response.reasoning, 500)))

        if response.key_findings:
            lines.append(_("agent_findings"))
            for finding in response.key_findings[:5]:
                lines.append(f"  - {finding}")

        if response.risks:
            lines.append(_("agent_risks"))
            for risk in response.risks[:3]:
                lines.append(f"  - {risk}")

        lines.append("")

    return "\n".join(lines)


def _theme_verdict(bull: int, neut: int, bear: int, avg_score: float, lang: Any = None) -> str:
    """根据流派内部信号分布生成一句裁决。"""
    _ = _tr(lang)
    total = bull + neut + bear
    if total == 0:
        return _("tv_none")
    if bull and not bear:
        if neut:
            return _("tv_positive_mixed_one" if neut == 1 else "tv_positive_mixed", neut=neut)
        return _("tv_bull")
    if bear and not bull:
        return _("tv_bear")
    if bull and bear:
        return _("tv_split", bull=bull, bear=bear)
    return _("tv_neutral")


# ============ 报告区段：多空辩论 ============

def _format_bull_bear_debate(results: Dict[str, AgentResponse], lang: Any = None) -> str:
    """生成多空辩论区段：TOP3看多 vs TOP3看空/最谨慎，对比核心论点。"""
    tr = _tr(lang)
    lines: List[str] = []
    lines.append(tr("debate_title"))
    lines.append("")

    valid_results = _valid_results(results)
    if not valid_results:
        lines.append(tr("debate_empty"))
        lines.append("")
        return "\n".join(lines)

    sorted_by_score = sorted(valid_results.items(), key=lambda x: x[1].score, reverse=True)
    top_bulls = sorted_by_score[:3]

    bearish_agents = [(k, v) for k, v in valid_results.items() if v.signal == SignalType.BEARISH]
    bearish_agents.sort(key=lambda x: x[1].score)
    neutral_agents = [(k, v) for k, v in valid_results.items() if v.signal == SignalType.NEUTRAL]
    neutral_agents.sort(key=lambda x: x[1].score)

    top_bears: List[Tuple[str, AgentResponse]] = []
    top_bears.extend(bearish_agents[:3])
    if len(top_bears) < 3:
        top_bears.extend(neutral_agents[: 3 - len(top_bears)])
    if len(top_bears) < 3:
        used_ids = {k for k, _ in top_bears}
        remaining = [(k, v) for k, v in sorted_by_score if k not in used_ids]
        remaining.reverse()
        for item in remaining:
            if len(top_bears) >= 3:
                break
            top_bears.append(item)

    has_actual_bearish = any(v.signal == SignalType.BEARISH for _, v in top_bears)

    lines.append(tr("debate_bull_side"))
    lines.append("")
    for agent_id, response in top_bulls:
        lines.extend(_debate_block(agent_id, response, side="bull", lang=tr))

    if has_actual_bearish:
        lines.append(tr("debate_bear_side"))
    else:
        lines.append(tr("debate_cautious_side"))
    lines.append("")
    for agent_id, response in top_bears:
        lines.extend(_debate_block(agent_id, response, side="bear", lang=tr))

    # 辩论焦点小结
    if top_bulls and top_bears:
        bull_lead = top_bulls[0][1]
        bear_lead = top_bears[0][1]
        spread = bull_lead.score - bear_lead.score
        lines.append(tr("debate_focus_title"))
        lines.append("")
        lines.append(tr("debate_focus", bull=name_of(bull_lead, tr.lang), bull_score=bull_lead.score,
                        bear=name_of(bear_lead, tr.lang), bear_score=bear_lead.score, spread=spread))
        lines.append("")

    return "\n".join(lines)


def _debate_block(agent_id: str, response: AgentResponse, side: str, lang: Any = None) -> List[str]:
    """生成单个大师在辩论中的论点块。"""
    tr = _tr(lang)
    lines: List[str] = []
    philosophy = _philosophy(agent_id, tr)
    philosophy_str = f" [{philosophy}]" if philosophy else ""
    signal_str = _format_signal_emoji(response.signal.value)
    lines.append(f"**{name_of(response, tr.lang)}**{philosophy_str} {signal_str} {score_fixed(response.score)}/10")
    lines.append(f"- {_clean_reasoning_for_table(response.reasoning, _width(120, tr))}")
    if side == "bull":
        for finding in (response.key_findings or [])[:2]:
            lines.append(tr("debate_argument", text=finding))
    else:
        for risk in (response.risks or [])[:2]:
            lines.append(tr("debate_risk", text=risk))
    lines.append("")
    return lines


# ============ 报告区段：分歧焦点 ============

def _format_disagreement_section(results: Dict[str, AgentResponse], lang: Any = None) -> str:
    """生成分歧焦点区段，展示多空分歧及原因（报告最有价值的部分）。"""
    _ = _tr(lang)
    lines: List[str] = []
    lines.append(_("dis_title"))
    lines.append("")

    valid_results = _valid_results(results)
    if not valid_results:
        lines.append(_("dis_empty"))
        lines.append("")
        return "\n".join(lines)

    bullish_agents = {k: v for k, v in valid_results.items() if v.signal == SignalType.BULLISH}
    bearish_agents = {k: v for k, v in valid_results.items() if v.signal == SignalType.BEARISH}
    neutral_agents = {k: v for k, v in valid_results.items() if v.signal == SignalType.NEUTRAL}

    if not bullish_agents or (not bearish_agents and not neutral_agents):
        lines.append(_("dis_consistent"))
        lines.append("")
        return "\n".join(lines)

    # —— 多空阵营对比 ——
    lines.append(_("camps_title"))
    lines.append("")
    lines.append(_("camps_header"))
    lines.append("|------|----------|----------|----------------|")

    bull_names = sorted(bullish_agents.values(), key=lambda x: x.score, reverse=True)
    bull_rep = ", ".join(name_of(r, _.lang) for r in bull_names[:3])
    bull_theme_str = "/".join(_dominant_themes(list(bullish_agents.keys())[:3], _)) or _("multi_dim")
    lines.append(_("camp_bull", n=len(bullish_agents), rep=bull_rep, themes=bull_theme_str))

    if bearish_agents:
        bear_names = sorted(bearish_agents.values(), key=lambda x: x.score)
        bear_rep = ", ".join(name_of(r, _.lang) for r in bear_names[:3])
        bear_theme_str = "/".join(_dominant_themes(list(bearish_agents.keys())[:3], _)) or _("multi_dim")
        lines.append(_("camp_bear", n=len(bearish_agents), rep=bear_rep, themes=bear_theme_str))

    if neutral_agents:
        neut_names = sorted(neutral_agents.values(), key=lambda x: x.score, reverse=True)
        neut_rep = ", ".join(name_of(r, _.lang) for r in neut_names[:3])
        lines.append(_("camp_neut", n=len(neutral_agents), rep=neut_rep))

    lines.append("")

    # —— 分歧原因 ——
    lines.append(_("reasons_title"))
    lines.append("")

    value_bulls = [v for k, v in bullish_agents.items() if k in _theme_agents("value")]
    growth_bulls = [v for k, v in bullish_agents.items() if k in _theme_agents("growth")]
    risk_bears = [v for k, v in bearish_agents.items() if k in _theme_agents("macro")]

    if len(value_bulls) >= 2 and len(risk_bears) >= 1:
        lines.append(_("reason_value_vs_risk"))
    if len(growth_bulls) >= 2 and len(bearish_agents) >= 1:
        lines.append(_("reason_growth_vs_cons"))

    mn, mx, mean, std = _score_stats(results)
    score_spread = mx - mn
    if score_spread >= 3:
        lines.append(_("spread_large", mx=mx, mn=mn, spread=score_spread, std=std))
    elif score_spread >= 1.5:
        lines.append(_("spread_mid", spread=score_spread, std=std))
    else:
        lines.append(_("spread_small", spread=score_spread))

    if not value_bulls and not growth_bulls and not risk_bears:
        lines.append(_("reason_generic"))

    lines.append("")

    # —— 最大分歧维度 ——
    lines.append(_("contention_title"))
    lines.append("")
    lines.append(_biggest_contention(bullish_agents, bearish_agents, neutral_agents, score_spread, _))
    lines.append("")

    return "\n".join(lines)


def _biggest_contention(bullish, bearish, neutral, score_spread: float, lang: Any = None) -> str:
    """识别并描述最大的分歧维度。"""
    _ = _tr(lang)
    if bullish and bearish:
        return _("contention_valuation")
    if bullish and neutral and not bearish:
        return _("contention_timing")
    if score_spread >= 3:
        return _("contention_framework")
    return _("contention_execution")


# ============ 报告区段：财务概览 ============

def _format_market_cap(value: float, currency: str = "USD", lang: Any = None) -> str:
    """格式化市值/现金流（输入单位：十亿，默认美元）。

    非有限数（NaN/Inf/None）返回 "$N/A"，避免在报告中出现 "$nanM" 等垃圾字符串。
    非美元金额（汇率未知、未换算时）不加 "$"，在数值后标注货币代码。
    """
    usd = (currency or "USD").upper() == "USD"
    if not _is_finite_number(value):
        return "$N/A" if usd else "N/A"
    value = float(value)
    if abs(value) >= 1000:
        body = _tr(lang)("trillion", v=value / 1000)
    elif abs(value) >= 1:
        body = f"{value:.2f}B"
    else:
        body = f"{value * 1000:.0f}M"
    return f"${body}" if usd else f"{body} {currency.upper()}"


def _format_price(context: MarketContext) -> str:
    """股价保持交易货币：美元写 "$123.45"，其他货币写 "380.00 HKD"。"""
    from augur.cli_helpers import trading_currency
    ccy = trading_currency(context)
    if ccy in ("", "USD"):
        return f"${context.price:.2f}"
    return f"{context.price:.2f} {ccy}"


def _amount_label(label: str, context: MarketContext, kind: str) -> Tuple[str, str]:
    """(行标签, 货币)：已换算为美元时标签不变，汇率未知时写 "市值 (HKD)"。"""
    from augur.cli_helpers import amount_currency
    ccy = amount_currency(context, kind)
    return (label if ccy == "USD" else f"{label} ({ccy})"), ccy


def _valuation_comment(pe: float, lang: Any = None) -> str:
    """根据PE给出估值定性评估。非有限数（NaN/Inf/None/<=0）返回空串。"""
    if not _is_finite_number(pe):
        return ""
    pe = float(pe)
    if pe <= 0:
        return ""
    _ = _tr(lang)
    if pe > 40:
        return _("val_high")
    if pe >= 20:
        return _("val_fair_high")
    if pe >= 12:
        return _("val_fair")
    return _("val_low")


def _format_financial_overview(context: MarketContext, lang: Any = None) -> str:
    """生成财务概览区段（单位正确：比率小数*100显示为%，市值十亿换算）。"""
    _ = _tr(lang if lang is not None else lang_of(context))
    lines: List[str] = []
    lines.append(_("fin_title"))
    lines.append("")

    def row(label_key: str, value: str) -> None:
        lines.append(f"| {_(label_key)} | {value} |")

    def table_head() -> None:
        lines.append(_("metric_header"))
        lines.append("|------|------|")

    # —— 估值指标 ——
    lines.append(_("fin_valuation_title"))
    lines.append("")
    table_head()
    if _shown(context, "price"):
        row("lbl_price", _format_price(context))
    if _shown(context, "market_cap"):
        label, ccy = _amount_label(_("lbl_market_cap"), context, "market")
        lines.append(f"| {label} | {_format_market_cap(context.market_cap, ccy, _)} |")
    if _shown(context, "pe"):
        comment = _valuation_comment(context.pe, _)
        comment_str = _("paren", text=comment) if comment else ""
        row("lbl_pe", f"{context.pe:.1f}x{comment_str}")
    if _shown(context, "pb"):
        row("lbl_pb", f"{context.pb:.2f}x")
    if _shown(context, "ps"):
        row("lbl_ps", f"{context.ps:.2f}x")
    lines.append("")

    # —— 盈利能力 ——
    if any(_shown(context, attr) for attr in
           ("roe", "roa", "gross_margins", "operating_margins")):
        lines.append(_("fin_profitability_title"))
        lines.append("")
        table_head()
        if _shown(context, "roe"):
            lines.append(f"| ROE | {context.roe * 100:.1f}% |")
        if _shown(context, "roa"):
            lines.append(f"| ROA | {context.roa * 100:.1f}% |")
        if _shown(context, "gross_margins"):
            row("lbl_gross_margin", f"{context.gross_margins * 100:.1f}%")
        if _shown(context, "operating_margins"):
            row("lbl_operating_margin", f"{context.operating_margins * 100:.1f}%")
        lines.append("")

    # —— 成长性 ——
    if any(_shown(context, attr) for attr in
           ("revenue_growth", "earnings_growth")):
        lines.append(_("fin_growth_title"))
        lines.append("")
        table_head()
        if _shown(context, "revenue_growth"):
            row("lbl_revenue_growth", f"{context.revenue_growth * 100:.1f}%")
        if _shown(context, "earnings_growth"):
            row("lbl_earnings_growth", f"{context.earnings_growth * 100:.1f}%")
        lines.append("")

    # —— 财务健康 ——
    if any(_shown(context, attr) for attr in
           ("debt_ratio", "current_ratio", "fcf")):
        lines.append(_("fin_health_title"))
        lines.append("")
        table_head()
        if _shown(context, "debt_ratio"):
            row("lbl_debt_ratio", f"{context.debt_ratio * 100:.1f}%")
        if _shown(context, "current_ratio"):
            row("lbl_current_ratio", f"{context.current_ratio:.2f}")
        if _shown(context, "fcf"):
            label, ccy = _amount_label(_("lbl_fcf"), context, "financial")
            lines.append(f"| {label} | {_format_market_cap(context.fcf, ccy, _)} |")
        lines.append("")

    # —— 行业定位 ——
    if context.sector or context.industry:
        lines.append(_("fin_industry_title"))
        lines.append("")
        if context.sector:
            lines.append(_("sector_line", v=context.sector))
        if context.industry:
            lines.append(_("industry_line", v=context.industry))
        lines.append("")

    return "\n".join(lines)


# ============ 报告区段：共识与风险矩阵 ============

def _format_risk_matrix(results: Dict[str, AgentResponse], lang: Any = None) -> str:
    """生成共识与风险矩阵区段：汇总所有大师的共识优势与风险，按提及频次排序。"""
    _ = _tr(lang)
    lines: List[str] = []
    lines.append(_("rm_title"))
    lines.append("")

    # —— 共识优势（key_findings 按频次） ——
    findings = _aggregate_items(results, "key_findings", _.lang)
    if findings:
        lines.append(_("rm_strengths_title"))
        lines.append("")
        lines.append(_("rm_strengths_header"))
        lines.append("|----------|----------|--------|")
        for item, agents in findings[:10]:
            item_short = item[:80] + "..." if len(item) > 80 else item
            item_short = item_short.replace('|', '\\|')
            agents_str = ", ".join(agents[:3])
            if len(agents) > 3:
                agents_str += _("agents_more", n=len(agents))
            lines.append(f"| {item_short} | {len(agents)} | {agents_str} |")
        lines.append("")

    # —— 风险矩阵（risks 按频次） ——
    lines.append(_("rm_risks_title"))
    lines.append("")
    risks = _aggregate_items(results, "risks", _.lang)
    if not risks:
        lines.append(_("rm_no_risks"))
        lines.append("")
        return "\n".join(lines)

    lines.append(_("rm_risks_header"))
    lines.append("|----------|----------|--------|")
    for risk, agents in risks[:15]:
        risk_short = risk[:80] + "..." if len(risk) > 80 else risk
        risk_short = risk_short.replace('|', '\\|')
        agents_str = ", ".join(agents[:3])
        if len(agents) > 3:
            agents_str += _("agents_more", n=len(agents))
        lines.append(f"| {risk_short} | {len(agents)} | {agents_str} |")

    lines.append("")
    return "\n".join(lines)


# ============ 报告区段：仓位建议 ============

def _format_position_recommendation(consensus: AgentResponse, lang: Any = None) -> str:
    """生成仓位建议区段（18位大师加权共识 + 仓位公式说明）。"""
    _ = _tr(lang)
    lines: List[str] = []
    lines.append(_("pos_title"))
    lines.append("")
    lines.append(_("pos_note"))
    lines.append("")

    position_sizing = consensus.metadata.get("position_sizing", {}) or {}
    position_pct = position_sizing.get("position_pct", consensus.metadata.get("position_pct", 0)) or 0
    signal_str = _format_signal_chinese(consensus.signal.value, _)
    grade, grade_label = _score_to_grade(consensus.score, _)

    lines.append(_("pos_header"))
    lines.append("|------|------|")
    lines.append(_("row_signal", signal=signal_str))
    lines.append(_("row_score_grade", score=score_text(consensus.score, consensus.signal), grade=grade, label=grade_label))
    lines.append(_("row_confidence", conf=consensus.confidence))
    lines.append(_("row_position", pct=position_pct))
    if position_sizing.get("rationale"):
        lines.append(_("row_rationale", rationale=position_sizing["rationale"]))
    lines.append("")

    # —— 仓位公式说明 ——
    lines.append(_("position_title"))
    lines.append("")
    lines.append(_("position_text"))
    lines.append("")
    if consensus.signal == SignalType.BULLISH:
        lines.append(_("pos_bull_1", pct=position_pct))
        lines.append(_("pos_bull_2", score=score_text(consensus.score, consensus.signal), conf=consensus.confidence))
        lines.append(_("pos_bull_3"))
    elif consensus.signal == SignalType.BEARISH:
        lines.append(_("pos_bear_1"))
        lines.append(_("pos_bear_2"))
    else:
        lines.append(_("pos_neut_1", pct=position_pct))
        lines.append(_("pos_neut_2"))

    lines.append("")
    return "\n".join(lines)


# ============ 基金（ETF）报告 ============

def _format_etf_profile(context: MarketContext, lang: Any = None) -> str:
    """ETF 概况 + 体检（Markdown）。"""
    from augur.etf import assess_etf, unchecked_items

    _ = _tr(lang if lang is not None else lang_of(context))
    p = dict(getattr(context, "etf", None) or {})
    lines: List[str] = [_("etf_title"), "", _("metric_header"), "|------|------|"]
    unknown = _("unknown")

    def num(key):
        v = p.get(key)
        return float(v) if _is_finite_number(v) and not isinstance(v, bool) else None

    def row(label_key: str, value: str) -> None:
        lines.append(f"| {_(label_key)} | {value} |")

    if context.company_name:
        row("lbl_name", context.company_name)
    if p.get("category"):
        row("lbl_category", p["category"])
    if _is_finite_number(context.price) and context.price:
        row("lbl_price", _format_price(context))
    aum = num("aum_usd_bn")
    row("lbl_aum", _format_market_cap(aum, "USD", _) if aum else unknown)
    er = num("expense_ratio")
    row("lbl_expense_ratio", f"{er * 100:.2f}%" if er is not None else unknown)
    yld = num("yield")
    if yld is not None:
        row("lbl_yield", f"{yld * 100:.2f}%")
    nav = num("nav")
    if nav is not None:
        date = p.get("nav_date") or _("nav_date_unknown")
        if p.get("nav_date_inferred"):
            date = _("nav_date_inferred", date=date)
        row("lbl_nav", _("nav_value", nav=nav, date=date))
    prem = num("premium_pct")
    row("lbl_premium", f"{prem:+.2f}%" if prem is not None else unknown)
    top10 = num("top10_weight")
    row("lbl_top10", f"{top10 * 100:.1f}%" if top10 is not None else unknown)
    spread = num("spread_pct")
    if spread is not None:
        row("lbl_spread", f"{spread:.3f}%")
    ppe, ppb = num("portfolio_pe"), num("portfolio_pb")
    if ppe:
        row("lbl_portfolio_pe", f"{ppe:.1f}x")
    if ppb:
        row("lbl_portfolio_pb", f"{ppb:.2f}x")
    lines.append("")

    lines.append(_("etf_check_title"))
    lines.append("")
    findings = assess_etf(p, _.lang)
    if findings:
        lines.extend(f"- ⚠️ {f}" for f in findings)
    else:
        lines.append(_("etf_no_issues"))
    missing = unchecked_items(p, _.lang)
    if missing:
        lines.append(_("etf_unchecked", items=_("list_sep").join(missing)))
    lines.append("")
    lines.append(_("etf_check_note"))
    lines.append("")
    return "\n".join(lines)


def _generate_fund_report(
    ticker: str,
    context: MarketContext,
    results: Dict[str, AgentResponse],
    consensus: AgentResponse,
    lang: Any = None,
) -> str:
    """基金报告：概况 + 体检 + 适用大师读数；不按公司财务评分，不给仓位。"""
    _ = _tr(lang if lang is not None else lang_of(context))
    meta = consensus.metadata or {}
    abstained = [r for r in results.values() if (r.metadata or {}).get("not_applicable")]
    no_data = [r for r in abstained if (r.metadata or {}).get("reason") == "fund_data_missing"]
    no_rules = [r for r in abstained if r not in no_data]
    applicable = {aid: r for aid, r in results.items()
                  if not (r.metadata or {}).get("not_applicable")}
    asset = str(getattr(context, "asset_type", "") or "fund").upper()
    sep = _("list_sep")

    s: List[str] = [
        _("fund_title", ticker=ticker, asset=asset),
        "",
        _("analysis_date", date=datetime.now().strftime(_("date_fmt"))),
        _("fund_method"),
        _("data_source"),
        "",
        "---",
        "",
        _("conclusion_title"),
        "",
    ]
    if meta.get("consensus_withheld"):
        s.append(_("fund_withheld", applicable=len(applicable), no_rules=len(no_rules))
                 + (_("fund_withheld_no_data", n=len(no_data)) if no_data else _("fund_withheld_end")))
    else:
        # Same row labels as the equity report so the dashboard report page
        # can parse the signal and score.
        s.append(_("metric_header"))
        s.append("|------|------|")
        s.append(_("fund_row_signal", signal=_format_signal_chinese(consensus.signal.value, _)))
        s.append(_("fund_row_score", score=score_text(consensus.score, consensus.signal)))
        s.append(_("row_confidence", conf=consensus.confidence))
        s.append("")
        s.append(_("fund_basis", n=len(applicable)))
    s.append("")
    s.append(_("fund_no_position"))
    s.append("")
    s.append("---")
    s.append("")
    s.append(_format_etf_profile(context, _))
    s.append("---")
    s.append("")
    s.append(_("fund_applicable_title", n=len(applicable)))
    s.append("")
    if applicable:
        s.append(_format_agent_table(applicable, _))
        s.append("")
        for r in applicable.values():
            if r.key_findings:
                s.append(_("agent_colon", name=name_of(r, _.lang)))
                s.extend(f"- {f}" for f in r.key_findings[:5])
                s.append("")
    else:
        s.append(_("none_italic"))
        s.append("")
    if no_rules:
        s.append(_("fund_abstain_rules", n=len(no_rules))
                 + sep.join(name_of(r, _.lang) for r in no_rules))
        s.append("")
    if no_data:
        s.append(_("fund_abstain_data", n=len(no_data))
                 + sep.join(name_of(r, _.lang) for r in no_data))
        s.append("")
    s.append("---")
    s.append("")
    s.append(_("disclaimer_title"))
    s.append("")
    s.append(_("fund_disclaimer"))
    s.append("")
    return "\n".join(s)


# ============ 主入口 ============

def _no_data_error(context, lang) -> str:
    from augur.consensus_display import context_is_price_only
    from augur.i18n import t as _t
    error = str(getattr(context, "data_error", "") or "")
    if not error and context_is_price_only(context):
        error = _t("consensus.price_only_error", lang)
    return error or "-"


def generate_report(
    ticker: str,
    context: MarketContext,
    results: Dict[str, AgentResponse],
    consensus: AgentResponse,
) -> str:
    """生成Markdown深度分析报告（融合18位投资大师视角的专业研报）。

    语言取自 ``context.lang``（经 ``augur.i18n.lang_of`` 解析，默认中文）。

    Args:
        ticker: 股票代码
        context: 市场上下文数据
        results: 所有Agent的分析结果 Dict[agent_id, AgentResponse]
        consensus: 共识分析结果

    Returns:
        完整的Markdown格式深度分析报告字符串
    """
    lang = lang_of(context)
    _ = _tr(lang)
    # --- Ticker validation ---
    # Reject tickers with characters outside [A-Za-z0-9.\-] to avoid crashes
    # from non-ASCII or special character input.
    if not re.match(r'^\^?[A-Za-z0-9.\-]{1,15}$', ticker) or ticker[0] in '.-' or ticker[-1] in '.-':
        # Sanitize by stripping invalid characters
        sanitized = re.sub(r'[^A-Za-z0-9.\-]', '', ticker)[:15]
        if not sanitized or sanitized[0] in '.-' or sanitized[-1] in '.-':
            return _("invalid_ticker", ticker=ticker[:30])
        ticker = sanitized

    from augur.consensus_display import WITHHELD_CODE_NO_DATA, withheld_code
    if withheld_code(consensus) == WITHHELD_CODE_NO_DATA:
        # v14.5: no 18-master report scored on all-zero metrics.
        from augur.i18n import t as _t
        return "\n".join([
            _("report_title", ticker=ticker), "",
            _t("consensus.no_data_report", lang), "",
            "- " + _t("consensus.no_data_detail", lang,
                      source=str(getattr(context, "data_source", "") or "none"),
                      error=_no_data_error(context, lang)),
            "- " + _t("consensus.no_data_hint", lang), "",
        ])

    from augur.etf import is_fund
    if is_fund(context) or (consensus.metadata or {}).get("abstained_agents"):
        return _generate_fund_report(ticker, context, results, consensus, lang)

    sections: List[str] = []

    # ============ 标题与元数据 ============
    sections.append(_("report_title", ticker=ticker))
    sections.append("")
    sections.append(_("analysis_date", date=datetime.now().strftime(_("date_fmt"))))
    sections.append(_("equity_method"))
    sections.append(_("data_source"))
    sections.append("")
    sections.append("---")
    sections.append("")

    # ============ 1. 执行摘要（投资委员会综合裁决） ============
    sections.append(_format_executive_summary(ticker, context, results, consensus, lang))
    sections.append("---")
    sections.append("")

    # ============ 2. 18位大师评分总表 ============
    bull, neut, bear, _total = _signal_counts(results)
    sections.append(_("scores_title"))
    sections.append("")
    sections.append(_("scores_distribution", bull=bull, neut=neut, bear=bear))
    sections.append("")
    sections.append(_format_agent_table(results, lang))
    sections.append("")
    sections.append("---")
    sections.append("")

    # ============ 3. 分流派深度分析 ============
    sections.append(_("themes_title"))
    sections.append("")
    sections.append(_("themes_intro"))
    sections.append("")
    for theme_name, theme_info in THEME_GROUPS.items():
        sections.append(_format_theme_section(theme_name, theme_info["agents"], results, lang))
    sections.append("---")
    sections.append("")

    # ============ 4. 多空辩论 ============
    sections.append(_format_bull_bear_debate(results, lang))
    sections.append("---")
    sections.append("")

    # ============ 5. 分歧焦点 ============
    sections.append(_format_disagreement_section(results, lang))
    sections.append("---")
    sections.append("")

    # ============ 6. 财务概览 ============
    sections.append(_format_financial_overview(context, lang))
    sections.append("---")
    sections.append("")

    # ============ 7. 共识与风险矩阵 ============
    sections.append(_format_risk_matrix(results, lang))
    sections.append("---")
    sections.append("")

    # ============ 8. 仓位建议 ============
    sections.append(_format_position_recommendation(consensus, lang))

    # ============ 9. 免责声明 ============
    sections.append("---")
    sections.append("")
    sections.append(_("disclaimer_title"))
    sections.append("")
    sections.append(_("equity_disclaimer"))
    sections.append("")

    return "\n".join(sections)
