# -*- coding: utf-8 -*-
"""
DalioAgent - Ray Dalio 全球宏观/风险平价
"""

from augur.personas.base import BaseAgent, MarketContext, AgentResponse, has_word


class DalioAgent(BaseAgent):
    """Ray Dalio - 全球宏观/风险平价"""

    def __init__(self):
        super().__init__(
            agent_id="dalio",
            name="Ray Dalio",
            identity="""全球宏观投资大师，强调资产分散、风险平价、周期分析、
                        杠杆套利。偏好通过衍生品对冲风险。""",
            philosophy=["风险平价", "全球宏观", "周期分析", "分散化"],
            scoring_weights={
                "macro_outlook":  0.30,   # 宏观趋势代理
                "trend_strength": 0.25,   # 技术趋势强度
                "risk_adjusted":  0.25,   # 波动率调整
                "momentum":       0.20,   # 价格动量
            },
            thresholds={
                "bullish_threshold": 7.0,
                "bearish_threshold": 4.0,
            },
            biases={
                "macro_driven": True,
                "hedging_orientation": True,
                "all_weather": True,
            }
        )

    def analyze(self, context: MarketContext) -> AgentResponse:
        """Dalio风格分析 - 简化为技术指标+趋势"""
        bullish_th = self.thresholds.get("bullish_threshold", 7.0)
        bearish_th = self.thresholds.get("bearish_threshold", 4.0)
        factors = {}

        # 行业专属权重调整（Dalio偏好分散化，但对流动性敏感）
        sector = context.sector.lower() if context.sector else ""
        if has_word(sector, "util") or has_word(sector, "reit") or has_word(sector, "real estate"):
            stability_multiplier = 1.3   # 稳定板块：Dalio偏好
        elif has_word(sector, "tech") or has_word(sector, "software"):
            stability_multiplier = 0.85  # 科技：高波动需折扣
        elif has_word(sector, "energy") or has_word(sector, "material") or has_word(sector, "commodity"):
            stability_multiplier = 1.1   # 大宗：宏观驱动，Dalio擅长
        elif has_word(sector, "financ") or has_word(sector, "bank"):
            stability_multiplier = 0.9   # 金融：周期性强
        else:
            stability_multiplier = 1.0

        # 1. 宏观趋势 - 用价格位置代理
        macro_score = 5
        if context.price_vs_52w_high < -20:  # 距高点跌超20%
            macro_score += 3  # 宏观过度悲观
        elif context.price_vs_52w_high > -10:  # 距高点不到10%
            macro_score -= 2  # 充分定价
        if context.rsi < 30:
            macro_score += 2  # 超卖
        elif context.rsi > 70:
            macro_score -= 2  # 超买
        factors["macro_outlook"] = min(max(macro_score, 0), 10)

        # 2. 趋势强度
        trend_score = 5
        if context.macd > context.macd_signal:
            trend_score += 3
        if context.price > context.sma20:
            trend_score += 2
        if context.price > context.sma50:
            trend_score += 2
        else:
            trend_score -= 2
        factors["trend_strength"] = min(max(trend_score, 0), 10)

        # 3. 风险调整 - ATR作为波动率代理
        risk_score = 5
        if context.atr > 0 and context.price > 0:
            atr_pct = context.atr / context.price * 100
            # 阈值按真 True Range ATR（v14.1）重校，保持旧近似 <2% / >5% 的触发率
            # （65.4% / 3.1%）：见 docs/research/ATR_RECALIBRATION_2026-11.md
            if atr_pct < 3.75:
                risk_score += 3  # 低波动
            elif atr_pct > 9.25:
                risk_score -= 3  # 高波动
        factors["risk_adjusted"] = min(max(risk_score * stability_multiplier, 0), 10)

        # 4. 趋势动量
        momentum_score = 5
        if context.macd_histogram > 0:
            momentum_score += 3
        # stoch_k is None when it could not be computed (no daily high/low,
        # short history): no adjustment rather than a fake neutral 50.
        if context.stoch_k is not None:
            if context.stoch_k < 30:
                momentum_score += 2  # 超卖反弹可能
            elif context.stoch_k > 70:
                momentum_score -= 2  # 超买回调风险
        factors["momentum"] = min(max(momentum_score, 0), 10)

        # 加权综合评分
        total_score = sum(factors[k] * self.scoring_weights.get(k, 0.25) for k in factors)
        total_score = max(0.0, min(10.0, total_score))
        signal = self._calculate_signal(total_score)
        confidence = 0.5 + (factors["trend_strength"] - 5) / 20

        _ = self.tr(context)
        if context.rsi > 70:
            rsi_state = _("rsi_overbought")
        elif context.rsi < 30:
            rsi_state = _("rsi_oversold")
        else:
            rsi_state = _("rsi_neutral")
        if total_score >= bullish_th:
            verdict = _("verdict_bull")
        elif total_score <= bearish_th:
            verdict = _("verdict_bear")
        else:
            verdict = _("verdict_neutral")
        reasoning = _(
            "reasoning", name=self.display_name(context), ticker=context.ticker,
            macro=factors['macro_outlook'], vs_high=context.price_vs_52w_high,
            rsi=context.rsi, rsi_state=rsi_state,
            trend=factors['trend_strength'], macd=context.macd,
            macd_state=_("macd_golden") if context.macd > context.macd_signal else _("macd_death"),
            sma20_ok='✓' if context.price > context.sma20 else '✗',
            sma50_ok='✓' if context.price > context.sma50 else '✗',
            risk=factors['risk_adjusted'], atr=context.atr,
            atr_pct=f"{context.atr/context.price*100:.2f}%" if context.price else "N/A",
            momentum=factors['momentum'],
            stoch_k=(f"{context.stoch_k:.1f}" if context.stoch_k is not None
                     else _("stoch_na")),
            total=total_score, verdict=verdict,
            philosophy=' + '.join(self.philosophy_text(context)[:2]),
        )

        key_findings = []
        risks = []

        if factors["trend_strength"] >= 7:
            key_findings.append(_("find_uptrend"))
        if factors["macro_outlook"] >= 7:
            key_findings.append(_("find_macro"))
        if context.macd_histogram > 0:
            key_findings.append(_("find_macd_hist"))

        # 模型适用性：Dalio宏观+技术框架，技术指标越完整覆盖度越高
        if context.rsi > 0 and context.macd != 0 and context.sma50 > 0:
            coverage_confidence = 0.9
        elif context.rsi > 0 or context.sma50 > 0:
            coverage_confidence = 0.7
        else:
            coverage_confidence = 0.5  # 无技术指标，仅宏观层面有效

        return AgentResponse(
            agent_id=self.agent_id,
            agent_name=self.display_name(context),
            signal=signal,
            confidence=min(0.90, confidence),
            score=total_score,
            reasoning=reasoning,
            key_findings=key_findings,
            risks=risks,
            metadata={"factors": factors, "philosophy": self.philosophy},
            coverage_confidence=coverage_confidence,
        )
