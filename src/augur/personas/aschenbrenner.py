# -*- coding: utf-8 -*-
"""
AschenbrennerAgent - Leopold Aschenbrenner AGI超级乐观 / 算力基础设施重注
"""

from augur.personas.base import BaseAgent, MarketContext, AgentResponse, has_word
from augur.consensus_display import fmt_field
from augur.personas.thiel import is_tech_business

# Industry words that tie a non-"Technology" sector to AI / compute
# infrastructure (yfinance puts semiconductors and hardware under Technology,
# but other providers and sector schemes do not always).
_AI_INDUSTRY_WORDS = ("semiconductor", "chip", "gpu", "data center", "cloud",
                      "computer hardware", "electronic components")


def has_ai_sector_evidence(sector: str, industry: str) -> bool:
    """Whether sector/industry support AGI / AI-infrastructure claims.

    Tech, software, internet and Communication Services businesses
    (:func:`augur.personas.thiel.is_tech_business`) plus semiconductor /
    hardware / cloud industries. Size and ROE are not evidence: a large,
    profitable distiller is not an AI company. Keywords match at a word
    start (``has_word``), so "tech" does not match "Biotechnology" (v15).
    """
    if is_tech_business(sector, industry):
        return True
    text = f"{(sector or '').lower()} {(industry or '').lower()}"
    return any(has_word(text, w) for w in _AI_INDUSTRY_WORDS)


class AschenbrennerAgent(BaseAgent):
    """Leopold Aschenbrenner - AGI超级乐观 / 算力基础设施重注"""

    def __init__(self):
        super().__init__(
            agent_id="aschenbrenner",
            name="Leopold Aschenbrenner",
            identity="""AGI投资第一人，前OpenAI研究员。核心论点是AGI将在2027年左右到来，带来超级智能递归自改进，
需要万亿美元级别的算力基础设施投资。大模型训练集群从万卡扩展到百万卡，每个集群投入$1T+、消耗20GW+电力。
这是国家级战略问题（Manhattan Project for AGI），决定了自由世界的未来竞争力。""",
            philosophy=["AGI超级乐观", "算力指数增长", "超级智能递归", "基础设施重注", "国家安全范式"],
            scoring_weights={
                "compute_infrastructure": 0.25,  # 算力投入/资本支出
                "ai_exposure": 0.20,             # AI营收占比/研发强度
                "tam_expansion": 0.20,           # TAM扩张速度
                "vertical_integration": 0.15,    # 垂直整合（芯片→云→应用）
                "moat_reinforcement": 0.10,      # AI是否在强化护城河
                "management_vision": 0.10,       # 管理层对AGI的视野
            },
            thresholds={
                "bullish_threshold": 7.0,
                "bearish_threshold": 4.0,
            },
            biases={
                "tech_optimism": True,
                "compute_bullish": True,
                "infrastructure_focus": True,
                "agi_timeframe_2027": True,
            }
        )

    def analyze(self, context: MarketContext) -> AgentResponse:
        """Aschenbrenner AGI超级乐观分析"""
        factors = {}

        sector = context.sector.lower() if context.sector else ""
        industry = context.industry.lower() if context.industry else ""

        # 1. compute_infrastructure (0-10): 算力基础设施投入
        compute_score = 3  # 基础分
        # 高资本支出行业（半导体、云、硬件）
        compute_keywords = ["semiconductor", "tech", "software", "cloud", "hardware",
                            "data center", "infrastructure", "chip", "gpu"]
        matches = sum(1 for kw in compute_keywords if has_word(sector, kw) or has_word(industry, kw))
        compute_score += min(matches * 1.5, 5)  # 最多+5分

        # 高负债率可能意味着重资本投入
        if context.debt_ratio > 0.40 and (has_word(sector, "tech") or has_word(sector, "semiconductor")):
            compute_score += 1  # 主动负债投入AI基础设施
        # 大市值公司在基础设施投资上更有能力
        if context.market_cap > 500:
            compute_score += 2  # 超大规模玩家
        elif context.market_cap > 100:
            compute_score += 1
        # ROE高说明资本配置效率好
        if context.roe > 0.20:
            compute_score += 1
        factors["compute_infrastructure"] = min(max(compute_score, 0), 10)

        # 2. ai_exposure (0-10): AI营收/研发强度
        ai_score = 3
        # 高研发强度=AI投入
        # 用gross_margins > 60% + tech sector = 高定价权+AI ready
        if context.revenue_growth > 0.50:
            ai_score = 9  # 爆炸性收入增长=AI驱动
        elif context.revenue_growth > 0.30:
            ai_score = 7
        elif context.revenue_growth > 0.15:
            ai_score = 5
        # 高毛利率=AI产品溢价能力
        if context.gross_margins > 0.70:
            ai_score += 1
        elif context.gross_margins > 0.55:
            ai_score += 0.5
        # tech/半导体行业天然AI exposure高
        if has_word(sector, "semiconductor"):
            ai_score += 1
        elif has_word(sector, "software") or has_word(sector, "cloud"):
            ai_score += 1
        factors["ai_exposure"] = min(max(ai_score, 0), 10)

        # 3. tam_expansion (0-10): TAM扩张速度
        tam_score = 5
        # 高PE = 市场定价了TAM扩张（Aschenbrenner认为这是合理的）
        if context.pe > 50:
            tam_score = 8  # 超高PE=TAM在快速膨胀
        elif context.pe > 30:
            tam_score = 6
        elif context.pe < 15:
            tam_score = 3  # 低PE=市场没意识到TAM扩张
        # 收入高速增长=TAM在扩大
        if context.revenue_growth > 0.50:
            tam_score += 2
        elif context.revenue_growth > 0.25:
            tam_score += 1
        # 高PS=市场提前反映未来价值
        if context.ps > 15:
            tam_score += 1
        elif context.ps > 8:
            tam_score += 0.5
        factors["tam_expansion"] = min(max(tam_score, 0), 10)

        # 4. vertical_integration (0-10): 垂直整合能力
        vert_score = 3
        # 识别垂直整合巨头
        vertical_keywords = [
            "software", "cloud", "hardware", "semiconductor", "platform",
            "ecosystem", "internet", "technology"
        ]
        vert_matches = sum(1 for kw in vertical_keywords if has_word(sector, kw) or has_word(industry, kw))
        vert_score += min(vert_matches * 1.5, 4)
        # 超大市值通常伴随垂直整合
        if context.market_cap > 1000:
            vert_score += 3  # 万亿美元俱乐部=垂直整合王者
        elif context.market_cap > 500:
            vert_score += 2
        elif context.market_cap > 100:
            vert_score += 1
        # 高毛利率+高运营利润率=全栈控制力
        if context.gross_margins > 0.60 and context.operating_margins > 0.20:
            vert_score += 1
        factors["vertical_integration"] = min(max(vert_score, 0), 10)

        # 5. moat_reinforcement (0-10): AI强化护城河
        moat_score = 5
        # 高毛利率=护城河在加宽
        if context.gross_margins > 0.70:
            moat_score += 2
        elif context.gross_margins > 0.50:
            moat_score += 1
        # 机构高持仓=市场认可
        if context.institutional_ownership is not None:
            if context.institutional_ownership > 70:
                moat_score += 2  # 机构重仓=护城河得到市场确认
            elif context.institutional_ownership > 50:
                moat_score += 1
        # 高ROE=可持续竞争优势
        if context.roe > 0.30:
            moat_score += 2
        elif context.roe > 0.15:
            moat_score += 1
        # tech天然享有AI带来的护城河
        if has_word(sector, "tech") or has_word(sector, "semiconductor"):
            moat_score += 1
        factors["moat_reinforcement"] = min(max(moat_score, 0), 10)

        # 6. management_vision (0-10): 管理层AGI视野
        vision_score = 5
        # 内部人持仓=管理层信心
        if context.insider_ownership is not None:
            if context.insider_ownership > 20:
                vision_score += 3  # 管理层超级有信心
            elif context.insider_ownership > 10:
                vision_score += 2
            elif context.insider_ownership > 5:
                vision_score += 1
        # 机构信任
        if context.institutional_ownership is not None and context.institutional_ownership > 60:
            vision_score += 2
        # 大市值公司更可能有AGI视野
        if context.market_cap > 500:
            vision_score += 1
        # 高PE可以被理解成"市场相信管理层的AGI叙事"
        if context.pe > 40:
            vision_score += 1
        factors["management_vision"] = min(max(vision_score, 0), 10)


        total_score = sum(factors[k] * self.scoring_weights.get(k, 0) for k in factors)
        total_score = max(0.0, min(10.0, total_score))
        avg_score = sum(factors.values()) / len(factors)
        signal = self._calculate_signal(avg_score)
        confidence = min(0.85, 0.4 + factors["compute_infrastructure"] / 15 + factors["ai_exposure"] / 15)

        key_findings = []
        risks = []
        _ = self.tr(context)

        # 模型适用性：Aschenbrenner框架仅对算力/AI基础设施公司有效
        if factors["compute_infrastructure"] >= 7 and factors["ai_exposure"] >= 5:
            coverage_confidence = 1.0
        elif factors["compute_infrastructure"] >= 5 or factors["ai_exposure"] >= 6:
            coverage_confidence = 0.7
        else:
            coverage_confidence = 0.25

        # AGI-specific findings need sector/industry evidence, not just size +
        # ROE (which alone reach the 0.7 gate: 3 + 1 + 1 = 5). A known non-AI
        # sector takes the low-fit path and its coverage drops to 0.25. With
        # no sector/industry at all (historical replays carry none) the claims
        # are withheld but coverage is left as scored, since the fit is
        # unknown rather than shown to be poor.
        sector_known = bool(sector or industry)
        ai_evidence = has_ai_sector_evidence(context.sector, context.industry)
        if sector_known and not ai_evidence:
            coverage_confidence = 0.25
        is_agi_relevant = coverage_confidence >= 0.7 and ai_evidence

        # 生成发现 —— AGI特有的findings只在框架适用时输出
        if is_agi_relevant:
            if factors["compute_infrastructure"] >= 7:
                key_findings.append(_("find_compute", score=factors['compute_infrastructure']))
            if factors["ai_exposure"] >= 7:
                key_findings.append(_("find_ai", score=factors['ai_exposure']))
            if factors["vertical_integration"] >= 7:
                key_findings.append(_("find_vertical"))
            if factors["tam_expansion"] >= 7:
                key_findings.append(_("find_tam"))
            if factors["management_vision"] >= 7:
                # The text names insider + institutional ownership; market
                # cap and PE alone can also reach 7.
                insider_hi = (context.insider_ownership is not None
                              and context.insider_ownership > 5)
                inst_hi = (context.institutional_ownership is not None
                           and context.institutional_ownership > 60)
                if insider_hi and inst_hi:
                    key_findings.append(_("find_vision"))
                else:
                    basis = []
                    if insider_hi:
                        basis.append(_("vision_insider", pct=context.insider_ownership))
                    if inst_hi:
                        basis.append(_("vision_inst", pct=context.institutional_ownership))
                    if context.market_cap > 500:
                        basis.append(_("vision_mcap"))
                    if context.pe > 40:
                        basis.append(_("vision_pe", pe=context.pe))
                    key_findings.append(_("find_vision_proxy",
                                          basis=_("basis_sep").join(basis)))
            if factors["moat_reinforcement"] >= 7:
                key_findings.append(_("find_moat"))
        elif sector_known or coverage_confidence < 0.7:
            key_findings.append(_("find_low_fit"))
        else:
            key_findings.append(_("find_sector_unknown"))

        # 风险
        if factors["compute_infrastructure"] < 4:
            risks.append(_("risk_compute"))
        # Same predicate as the findings gate (Communication Services /
        # internet count); unknown sector is not asserted to be non-tech.
        if sector_known and not ai_evidence:
            risks.append(_("risk_not_tech"))
        if context.pe > 80:
            risks.append(_("risk_pe", pe=context.pe))
        if context.market_cap < 10:
            risks.append(_("risk_small"))

        if avg_score >= self.thresholds.get('bullish_threshold', 7.0):
            verdict = _("verdict_bull")
        elif avg_score <= self.thresholds.get('bearish_threshold', 4.0):
            verdict = _("verdict_bear")
        else:
            verdict = _("verdict_neutral")
        inst = (f'{context.institutional_ownership:.1f}%'
                if context.institutional_ownership is not None else 'N/A')
        insider = (f'{context.insider_ownership:.1f}%'
                   if context.insider_ownership is not None else 'N/A')
        w = self.scoring_weights
        reasoning = _(
            "reasoning", name=self.display_name(context), ticker=context.ticker,
            compute=factors['compute_infrastructure'], w_compute=w['compute_infrastructure'],
            sector=context.sector, industry=context.industry, mcap=fmt_field(context, 'market_cap', '${:.1f}B'),
            debt=context.debt_ratio*100, roe=context.roe*100,
            ai=factors['ai_exposure'], w_ai=w['ai_exposure'],
            growth=context.revenue_growth*100, gm=context.gross_margins*100,
            op=context.operating_margins*100,
            tam=factors['tam_expansion'], w_tam=w['tam_expansion'],
            pe=context.pe, pe_tag=_("pe_tam") if context.pe > 40 else '', ps=context.ps,
            vertical=factors['vertical_integration'], w_vertical=w['vertical_integration'],
            vert_state=(_("vert_full") if factors['vertical_integration'] >= 7
                        else _("vert_limited")),
            moat=factors['moat_reinforcement'], w_moat=w['moat_reinforcement'],
            inst=inst, vision=factors['management_vision'],
            w_vision=w['management_vision'], insider=insider,
            total=total_score, verdict=verdict,
        )

        return AgentResponse(
            agent_id=self.agent_id,
            agent_name=self.display_name(context),
            signal=signal,
            confidence=confidence,
            score=total_score,
            reasoning=reasoning,
            key_findings=key_findings,
            risks=risks,
            metadata={"factors": factors, "philosophy": self.philosophy},
            coverage_confidence=coverage_confidence,
        )
