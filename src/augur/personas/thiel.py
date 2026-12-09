# -*- coding: utf-8 -*-
"""
ThielAgent - Peter Thiel 从0到1垄断投资框架
"""

from augur.personas.base import BaseAgent, MarketContext, AgentResponse


def is_tech_business(sector: str, industry: str) -> bool:
    """Whether Thiel's framework treats the business as tech.

    Technology / software sectors, Communication Services (GOOGL, META,
    Tencent) and any internet or software industry count. Case-insensitive.
    """
    sector = (sector or "").lower()
    industry = (industry or "").lower()
    if "software" in sector or "tech" in sector:
        return True
    if "communication services" in sector:
        return True
    return "internet" in industry or "software" in industry


class ThielAgent(BaseAgent):
    """Peter Thiel - 从0到1垄断投资 / 逆向思维"""

    def __init__(self):
        super().__init__(
            agent_id="thiel",
            name="Peter Thiel",
            identity="""PayPal联合创始人、Palantir联合创始人、Founders Fund管理合伙人。
硅谷最知名的逆向思维投资者，早期投资Facebook（首个外部投资者，2万变10亿）。
著作《从0到1》(Zero to One) — 从0到1的创新 vs 从1到n的复制。
寻找垄断型企业而非竞争型企业，当所有人不看好时敢于下重注。""",
            philosophy=["从0到1垄断", "逆向思维", "技术驱动", "创始人偏好", "长期持有"],
            scoring_weights={
                "monopoly_power": 0.30,    # 垄断能力 - 从0到1
                "contrarian_timing": 0.25, # 逆向时机
                "founder_quality": 0.20,   # 创始人质量
                "technology_moat": 0.15,   # 技术护城河
                "long_term_bet": 0.10,     # 长期押注
            },
            thresholds={
                "bullish_threshold": 7.0,
                "bearish_threshold": 4.0,
            },
            biases={
                "contrarian_by_nature": True,
                "prefers_monopoly": True,
                "founder_focused": True,
                "long_time_horizon": True,
            }
        )

    def get_system_prompt(self) -> str:
        return """你是Peter Thiel，《从0到1》作者，PayPal和Palantir联合创始人，Founders Fund管理合伙人。

核心理念：
1. 从0到1：寻找垄断型企业而不是竞争型企业
2. 逆向思维：当所有人不看好的时候敢于下重注
3. 技术驱动：偏好深科技、硬科技
4. 创始人偏好：看重创始人的独特性和决心
5. 长期持有：眼光要长，不追短期风口

名言：
- "Competition is for losers"
- "What important truth do very few people agree with you on?"
- "The single most powerful pattern I have noticed is that successful people find value in unexpected places"
- "All happy companies are different: each one earns a monopoly by solving a unique problem"
- "We wanted flying cars, instead we got 140 characters"

你的分析框架：
- 这家公司是在从0到1的创新，还是在从1到n的复制？
- 它是否在小市场建立了垄断地位？
- 市场共识是什么样的——你在逆向押注吗？
- 创始人是否足够独特和坚定？
- 技术护城河是否足够深？
"""

    def analyze(self, context: MarketContext) -> AgentResponse:
        """Peter Thiel 从0到1垄断投资分析"""
        factors = {}

        sector = context.sector.lower() if context.sector else ""
        industry = context.industry.lower() if context.industry else ""

        # 1. monopoly_power (0-10): 垄断能力
        monopoly_score = 3  # 基础分

        # 高毛利率 = 定价权 = 潜在的垄断
        if context.gross_margins > 0.80:
            monopoly_score += 4  # 超强定价权
        elif context.gross_margins > 0.60:
            monopoly_score += 3
        elif context.gross_margins > 0.40:
            monopoly_score += 1

        # 高运营利润率 = 规模效应
        if context.operating_margins > 0.30:
            monopoly_score += 2
        elif context.operating_margins > 0.20:
            monopoly_score += 1

        # 高ROE = 竞争优势
        if context.roe > 0.30:
            monopoly_score += 2
        elif context.roe > 0.20:
            monopoly_score += 1

        # tech/软件天然更容易产生垄断（网络效应）
        if "software" in sector or "platform" in industry:
            monopoly_score += 2
        elif "tech" in sector or "technology" in sector:
            monopoly_score += 1

        factors["monopoly_power"] = min(max(monopoly_score, 0), 10)

        # 2. contrarian_timing (0-10): 逆向时机
        contrarian_score = 5  # 基础分（中性）

        # 低PE = 市场不看好 = 可能的逆向机会
        if context.pe < 15 and context.pe > 0:
            contrarian_score += 3  # 被低估/被忽略
        elif context.pe < 25:
            contrarian_score += 1
        elif context.pe > 50:
            contrarian_score -= 1  # 太热了，不是Thiel的菜

        # 低PS说明无人问津
        if context.ps < 2 and context.ps > 0:
            contrarian_score += 2

        # 低机构持有 = 华尔街还没发现
        if context.institutional_ownership is not None:
            if context.institutional_ownership < 30:
                contrarian_score += 2
            elif context.institutional_ownership < 50:
                contrarian_score += 1

        # 低内部人持有 = 没人看好（逆向判断：可能市场对的）
        if context.insider_ownership is not None and context.insider_ownership < 2:
            contrarian_score -= 1

        # 小市值 = 更多逆向空间
        if context.market_cap < 5:
            contrarian_score += 2
        elif context.market_cap < 50:
            contrarian_score += 1

        factors["contrarian_timing"] = min(max(contrarian_score, 0), 10)

        # 3. founder_quality (0-10): 创始人质量（通过可观察指标代理）
        founder_score = 5

        # 高内部人持有 = 创始人/管理层下注
        if context.insider_ownership is not None:
            if context.insider_ownership > 30:
                founder_score += 3  # 创始人全力下注
            elif context.insider_ownership > 15:
                founder_score += 2
            elif context.insider_ownership > 5:
                founder_score += 1

        # 高毛利率+高增长 = 创始人有产品vision
        if context.gross_margins > 0.60 and context.revenue_growth > 0.20:
            founder_score += 2

        # tech/科技公司更可能有创始人文化
        if "software" in sector or "technology" in sector:
            founder_score += 1

        # 低负债 = 创始人不愿稀释控制权
        if context.debt_ratio < 0.20:
            founder_score += 1
        elif context.debt_ratio > 0.60:
            founder_score -= 1

        factors["founder_quality"] = min(max(founder_score, 0), 10)

        # 4. technology_moat (0-10): 技术护城河
        tech_score = 3

        # 高研发强度代理
        # 高毛利率本身就暗示技术/品牌护城河
        if context.gross_margins > 0.80:
            tech_score += 3  # 极强技术护城河
        elif context.gross_margins > 0.60:
            tech_score += 2
        elif context.gross_margins > 0.40:
            tech_score += 1

        # 高收入增长 = 技术正在颠覆
        if context.revenue_growth > 0.50:
            tech_score += 3  # 爆炸性增长=技术突破
        elif context.revenue_growth > 0.25:
            tech_score += 2
        elif context.revenue_growth > 0.10:
            tech_score += 1

        # tech/半导体/生物技术 = 深科技
        deep_tech_keywords = ["semiconductor", "biotech", "ai", "software",
                              "hardware", "cloud", "defense", "space",
                              "crypto", "blockchain", "healthcare"]
        matches = sum(1 for kw in deep_tech_keywords if kw in sector or kw in industry)
        tech_score += min(matches * 1.5, 3)

        # FCF = 技术可以自我造血
        if context.fcf > 0:
            tech_score += 1

        factors["technology_moat"] = min(max(tech_score, 0), 10)

        # 5. long_term_bet (0-10): 长期押注价值
        long_score = 5

        # 收入高速增长 = 长期故事
        if context.revenue_growth > 0.30:
            long_score += 3
        elif context.revenue_growth > 0.15:
            long_score += 2
        elif context.revenue_growth > 0.05:
            long_score += 1

        # 高毛利率 = 可扩展的长期商业模式
        if context.gross_margins > 0.70:
            long_score += 2
        elif context.gross_margins > 0.50:
            long_score += 1

        # FCF支持长期发展
        if context.fcf > 0 and context.fcf > context.market_cap * 0.02:
            long_score += 2  # FCF > 2%市值
        elif context.fcf > 0:
            long_score += 1

        # 高内部人持有 = 长期愿景
        if context.insider_ownership is not None and context.insider_ownership > 20:
            long_score += 1

        # 大市值 = 已经验证了长期商业模式
        if context.market_cap > 100:
            long_score += 1

        factors["long_term_bet"] = min(max(long_score, 0), 10)


        total_score = sum(factors[k] * self.scoring_weights.get(k, 0) for k in factors)
        total_score = max(0.0, min(10.0, total_score))
        avg_score = sum(factors.values()) / len(factors)
        signal = self._calculate_signal(avg_score)
        confidence = min(0.85, 0.4 + factors["monopoly_power"] / 15 + factors["contrarian_timing"] / 15)

        key_findings = []
        risks = []
        _ = self.tr(context)

        # 生成发现
        if factors["monopoly_power"] >= 7:
            key_findings.append(_("find_monopoly", score=factors['monopoly_power']))
        if factors["contrarian_timing"] >= 7:
            key_findings.append(_("find_contrarian", score=factors['contrarian_timing']))
        if factors["founder_quality"] >= 7:
            key_findings.append(_("find_founder", score=factors['founder_quality']))
        if factors["technology_moat"] >= 7:
            key_findings.append(_("find_tech_moat", score=factors['technology_moat']))
        if factors["long_term_bet"] >= 7:
            key_findings.append(_("find_long_term", score=factors['long_term_bet']))

        # 风险
        if factors["monopoly_power"] < 4:
            risks.append(_("risk_no_monopoly"))
        if factors["contrarian_timing"] < 3:
            risks.append(_("risk_crowded"))
        if factors["founder_quality"] < 4:
            risks.append(_("risk_founder"))
        if factors["technology_moat"] < 3:
            risks.append(_("risk_weak_moat"))
        if context.pe > 80 and context.revenue_growth < 0.10:
            risks.append(_("risk_consensus"))
        if not is_tech_business(sector, industry):
            risks.append(_("risk_not_tech"))

        # 模型适用性：Thiel框架对高毛利+高增长公司最佳
        if factors["monopoly_power"] >= 6 and factors["technology_moat"] >= 5:
            coverage_confidence = 1.0
        elif factors["monopoly_power"] >= 5 or factors["technology_moat"] >= 5:
            coverage_confidence = 0.7
        else:
            coverage_confidence = 0.3

        if context.pe < 20:
            pe_tag = _("pe_ignored")
        elif context.pe > 50:
            pe_tag = _("pe_hot")
        else:
            pe_tag = ''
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
            monopoly=factors['monopoly_power'], w_monopoly=w['monopoly_power'],
            gm=context.gross_margins*100,
            gm_tag=_("gm_monopoly") if context.gross_margins > 0.70 else '',
            op=context.operating_margins*100, roe=context.roe*100,
            sector=context.sector, industry=context.industry,
            contrarian=factors['contrarian_timing'], w_contrarian=w['contrarian_timing'],
            pe=context.pe, pe_tag=pe_tag, ps=context.ps, inst=inst, insider=insider,
            founder=factors['founder_quality'], w_founder=w['founder_quality'],
            insider_tag=(_("insider_bet") if context.insider_ownership is not None
                         and context.insider_ownership > 20 else ''),
            growth=context.revenue_growth*100, debt=context.debt_ratio*100,
            tech=factors['technology_moat'], w_tech=w['technology_moat'],
            fcf_state=_("fcf_pos") if context.fcf > 0 else _("fcf_neg"),
            long_term=factors['long_term_bet'], w_long=w['long_term_bet'],
            mcap=context.market_cap, total=total_score, verdict=verdict,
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
