# -*- coding: utf-8 -*-
"""
DuanYongpingAgent - 段永平 本分·做正确的事
"""

from typing import Dict
from augur.personas.base import BaseAgent, MarketContext, AgentResponse, has_word


class DuanYongpingAgent(BaseAgent):
    """段永平 - 本分·停止错误·极度集中"""

    def __init__(self):
        super().__init__(
            agent_id="duan_yongping",
            name="段永平 (Duan Yongping)",
            identity="""步步高创始人，极度集中的长期价值投资者。
                        核心哲学：本分（做正确的事）、Stop Doing Wrong Things、
                        看准后用能动用的钱全部投进去。只投自己真正理解的企业。""",
            philosophy=["本分", "Stop Doing Wrong Things", "极度集中", "能力圈", "长期持有"],
            scoring_weights={
                "business_clarity": 0.25,      # 商业模式清晰度
                "moat_quality": 0.30,           # 护城河质量
                "management_integrity": 0.20,   # 管理层本分/诚信
                "long_term_durability": 0.15,   # 长期持续性
                "valuation_reasonableness": 0.10, # 估值合理性
            },
            thresholds={
                "bullish_threshold": 7.0,
                "bearish_threshold": 4.0,
                "gross_margin_min": 0.35,
                "roe_min": 0.15,
                "debt_ratio_max": 0.60,
                "pe_max": 35,
            },
            biases={
                "prefers_consumer_tech": True,
                "avoids_complexity": True,
                "extreme_concentration": True,
                "very_long_hold": True,
            }
        )

    def analyze(self, context: MarketContext) -> AgentResponse:
        factors = {}

        sector = (context.sector or "").lower()

        # 1. 商业模式清晰度 (0-10)
        # 段永平核心：能否用1-2句话解释这门生意
        clarity_score = 5.0
        if context.revenue > 0 and context.gross_margins > 0:
            clarity_score += 1.5  # 有可见的盈利模式
        if context.fcf > 0:
            clarity_score += 2.0  # 产生真实现金流
        if context.pe > 0 and context.pe < 80:
            clarity_score += 1.0  # 估值可理解
        # 惩罚：负FCF + 高亏损 = 商业模式不清晰
        if context.fcf < 0 and context.revenue_growth < 0.20:
            clarity_score -= 2.5
        if context.operating_margins < -0.10:
            clarity_score -= 1.5
        factors["business_clarity"] = max(0, min(clarity_score, 10))

        # 2. 护城河质量 (0-10)
        # 段永平偏好：消费电子生态、品牌溢价、强转换成本
        moat_score = 4.0
        if context.gross_margins > 0.35:
            moat_score += 1.5
        if context.gross_margins > 0.50:
            moat_score += 1.5
        if context.roe > 0.20:
            moat_score += 2.0
        elif context.roe > 0.15:
            moat_score += 1.0
        if context.operating_margins > 0.20:
            moat_score += 1.5
        # 消费科技/苹果型企业加分
        if has_word(sector, "consumer") or has_word(sector, "technology") or has_word(sector, "software"):
            moat_score += 0.5
        # 高负债扣分（护城河真实但财务脆弱）
        if context.debt_ratio > 0.70:
            moat_score -= 1.5
        factors["moat_quality"] = max(0, min(moat_score, 10))

        # 3. 管理层本分/诚信 (0-10)
        # 段永平高度重视：管理层是否在做正确的事
        mgmt_score = 5.0
        if context.insider_ownership is not None:
            if context.insider_ownership > 10:
                mgmt_score += 2.0  # 内部人持股高 = 利益一致
            if context.insider_ownership > 25:
                mgmt_score += 1.0
        if context.institutional_ownership is not None and context.institutional_ownership > 50:
            mgmt_score += 1.5  # 机构认可
        # FCF转化率：衡量管理层资本配置能力
        if context.fcf > 0 and context.revenue > 0:
            fcf_margin = context.fcf / context.revenue
            if fcf_margin > 0.15:
                mgmt_score += 1.0
        factors["management_integrity"] = max(0, min(mgmt_score, 10))

        # 4. 长期持续性 (0-10)
        # 10年后这家公司仍然存在且更强大吗？
        durability_score = 5.0
        if context.revenue_growth > 0.10:
            durability_score += 1.5
        if context.revenue_growth > 0.20:
            durability_score += 1.0
        if context.debt_ratio < 0.40:
            durability_score += 1.5  # 低负债 = 能扛周期
        elif context.debt_ratio > 0.70:
            durability_score -= 2.0
        if context.current_ratio > 1.5:
            durability_score += 1.0
        # 高利润率 = 有护城河 = 能持续
        if context.gross_margins > 0.45 and context.operating_margins > 0.15:
            durability_score += 1.0
        factors["long_term_durability"] = max(0, min(durability_score, 10))

        # 5. 估值合理性 (0-10)
        # 段永平：不需要最低价，但要合理；宁可多付一点买最好的
        val_score = 5.0
        pe_max = self.thresholds.get("pe_max", 35)
        if context.pe > 0:
            if context.pe < pe_max * 0.6:
                val_score += 3.0  # 明显低估
            elif context.pe < pe_max:
                val_score += 1.5  # 合理
            elif context.pe < pe_max * 1.5:
                val_score -= 0.5  # 略贵但可接受（优质公司）
            else:
                val_score -= 2.5  # 明显高估
        if context.fcf > 0 and context.market_cap > 0:
            fcf_yield = context.fcf / context.market_cap
            if fcf_yield > 0.04:
                val_score += 1.5
            elif fcf_yield > 0.02:
                val_score += 0.5
        factors["valuation_reasonableness"] = max(0, min(val_score, 10))

        # 综合评分
        total_score = sum(
            factors[k] * self.scoring_weights[k]
            for k in factors
        )
        total_score = max(0.0, min(10.0, total_score))
        avg_score = sum(factors.values()) / len(factors)
        signal = self._calculate_signal(avg_score)
        confidence = min(0.90, 0.45 + factors["moat_quality"] / 20 + factors["business_clarity"] / 40)

        reasoning = self._generate_reasoning(context, factors, total_score)

        key_findings = []
        risks = []

        _ = self.tr(context)
        if factors["business_clarity"] >= 7:
            # FCF is in billions USD; with no positive FCF the score can still
            # reach 7 (revenue + margins + PE), so do not print "FCF=0".
            key_findings.append(_("find_clarity", fcf=context.fcf) if context.fcf > 0
                                else _("find_clarity_no_fcf"))
        if factors["moat_quality"] >= 7:
            key_findings.append(_("find_moat", gm=context.gross_margins*100, roe=context.roe*100))
        if factors["management_integrity"] >= 7:
            if context.insider_ownership is not None:
                key_findings.append(_("find_mgmt", insider=context.insider_ownership))
            else:
                key_findings.append(_("find_mgmt_no_data"))
        if context.fcf < 0:
            risks.append(_("risk_neg_fcf"))
        if context.debt_ratio > 0.60:
            risks.append(_("risk_debt", debt=context.debt_ratio*100))
        if context.pe > 50:
            risks.append(_("risk_pe", pe=context.pe))

        # 模型适用性：段永平框架需要清晰的盈利模式
        if context.fcf > 0 and context.gross_margins > 0.30:
            coverage_confidence = 1.0
        elif context.revenue > 0 and context.gross_margins > 0:
            coverage_confidence = 0.75
        else:
            coverage_confidence = 0.4  # 无法判断商业模式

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

    def _generate_reasoning(self, context: MarketContext, factors: Dict, total_score: float) -> str:
        _ = self.tr(context)
        pe_str = f"{context.pe:.1f}" if context.pe and context.pe > 0 else "N/A"
        gross_pct = context.gross_margins * 100 if context.gross_margins else 0
        roe_pct = context.roe * 100 if context.roe else 0
        insider = (f'{context.insider_ownership:.1f}%'
                   if context.insider_ownership is not None else 'N/A')
        inst = (f'{context.institutional_ownership:.1f}%'
                if context.institutional_ownership is not None else 'N/A')
        fcf_yield = (f"{context.fcf/context.market_cap*100:.2f}%"
                     if context.fcf and context.market_cap else "N/A")
        if total_score >= 7:
            verdict = _("verdict_good")
        elif total_score >= 5:
            verdict = _("verdict_mid")
        else:
            verdict = _("verdict_bad")

        return _(
            "reasoning", name=self.display_name(context), ticker=context.ticker,
            clarity=factors['business_clarity'], fcf=context.fcf,
            fcf_note=_("fcf_ok") if context.fcf > 0 else _("fcf_no"),
            op_pct=context.operating_margins*100,
            moat=factors['moat_quality'], gross_pct=gross_pct,
            gm_ok='✓' if context.gross_margins > 0.35 else '✗',
            roe_pct=roe_pct, roe_ok='✓' if context.roe > 0.15 else '✗',
            mgmt=factors['management_integrity'], insider=insider, inst=inst,
            durability=factors['long_term_durability'],
            growth_pct=context.revenue_growth*100, debt_pct=context.debt_ratio*100,
            debt_ok='✓' if context.debt_ratio < 0.50 else '⚠️',
            valuation=factors['valuation_reasonableness'], pe=pe_str, fcf_yield=fcf_yield,
            total=total_score, verdict=verdict,
        )
