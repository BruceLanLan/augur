# -*- coding: utf-8 -*-
"""
SerenityAgent - Serenity (@aleabitoreddit) 供应链卡脖子逆向工程交易

基于真实X/Twitter数据:
- 352K+ followers, 30K+ paid subscribers
- 核心方法论: Bottom-Up Supply Chain Reverse Engineering (Chokepoint Theory)
- 核心标的: $AXTI, $RPI, $SIVE, Soitec, $VLN, $NBIS, $AAOI, $EWY
- 期权策略: IV Expansion
- 地缘叠加: 半导体供应链物理与地缘政治地图
"""

from augur.personas.base import BaseAgent, MarketContext, AgentResponse, has_word


class SerenityAgent(BaseAgent):
    """Serenity (@aleabitoreddit) - 供应链卡脖子逆向工程交易"""

    def __init__(self):
        super().__init__(
            agent_id="serenity",
            name="Serenity",
            identity="""Reddit WSB传奇交易者(AleaBito)转X平台，352K+粉丝，30K+付费订阅者。
前RISC-V基金会成员，前AI研究科学家，Nature论文作者。
核心方法论: 自下而上供应链逆向工程(Chokepoint Theory)。
从GPU集群出发层层解构，找到物理不可替代、华尔街无覆盖的微型股卡脖子垄断者。
核心覆盖: 硅光子CPO($SIVE/Soitec/FOCI)、光互联($AAOI/$AXTI)、NeoCloud($NBIS/$CIFR/$IREN)。
利用IV expansion在催化剂前布局期权获取超额收益。""",
            philosophy=[
                "供应链卡脖子逆向工程(Chokepoint Theory)",
                "Own Compute - 拥有算力是逃离底层唯一机会",
                "自下而上(Bottom-Up)而非自上而下(Top-Down)",
                "IV Expansion期权策略",
                "华尔街制度性盲区套利",
                "对抗性AI论证(Red Team)",
            ],
            scoring_weights={
                "supply_chain_bottleneck": 0.30,  # 卡脖子识别
                "options_iv_momentum": 0.25,      # IV expansion + 动量
                "ai_compute_demand": 0.20,        # AI算力需求/NeoCloud
                "geopolitical_catalyst": 0.15,    # 地缘催化剂
                "risk_sizing": 0.10,              # 风险仓位管理
            },
            thresholds={
                "bullish_threshold": 7.0,
                "bearish_threshold": 4.0,
            },
            biases={
                "bottom_up_reverse_engineering": True,
                "small_cap_chokepoint": True,
                "iv_expansion_options": True,
                "geopolitical_overlay": True,
                "anti_consensus": True,
            }
        )

    def analyze(self, context: MarketContext) -> AgentResponse:
        """Serenity 供应链卡脖子逆向工程分析"""
        factors = {}

        sector = context.sector.lower() if context.sector else ""
        industry = context.industry.lower() if context.industry else ""

        # 1. supply_chain_bottleneck (0-10): 卡脖子识别
        # 核心: 物理不可替代 + 市值小 + 华尔街无覆盖
        scb_score = 5  # 基础分

        # 半导体/光子学/材料行业天然优势
        chokepoint_keywords = ["semiconductor", "photonics", "optical", "laser",
                               "substrate", "epitax", "wafer", "crystal",
                               "rare earth", "magnet", "chemical"]
        infra_keywords = ["data center", "cloud", "networking", "interconnect",
                          "fiber", "optic"]
        semi_keywords = ["chip", "gpu", "memory", "foundry", "equipment",
                         "packaging", "hbm"]

        choke_matches = sum(1 for kw in chokepoint_keywords if has_word(sector, kw) or has_word(industry, kw))
        infra_matches = sum(1 for kw in infra_keywords if has_word(sector, kw) or has_word(industry, kw))
        semi_matches = sum(1 for kw in semi_keywords if has_word(sector, kw) or has_word(industry, kw))

        scb_score += min(choke_matches * 2, 4)
        scb_score += min(infra_matches * 1.5, 3)
        scb_score += min(semi_matches * 1, 2)

        # 高毛利率 = 定价权/垄断位置 (Serenity loves 63%+ gross margins like VLN/NVDA)
        if context.gross_margins > 0.63:
            scb_score += 2  # NVDA/VLN级毛利 = 卡脖子确认
        elif context.gross_margins > 0.50:
            scb_score += 1

        # 小市值加分 (Serenity偏好<$1B的隐形垄断者)
        if hasattr(context, 'market_cap') and context.market_cap:
            if context.market_cap < 1:
                scb_score += 2  # 微型股 = 研究真空
            elif context.market_cap < 5:
                scb_score += 1

        # 非相关行业扣分
        if not any(has_word(sector, kw) or has_word(industry, kw) for kw in
                   chokepoint_keywords + infra_keywords + semi_keywords +
                   ["tech", "hardware", "robot", "energy", "defense"]):
            scb_score -= 4

        factors["supply_chain_bottleneck"] = min(max(scb_score, 0), 10)

        # 2. options_iv_momentum (0-10): IV Expansion + 动量信号
        iv_score = 5  # 基础分

        # RSI: Serenity偏好有动量但未过热
        rsi = context.rsi
        if 50 <= rsi <= 70:
            iv_score += 2  # 健康上升动量
        elif 40 <= rsi < 50:
            iv_score += 1  # 即将启动
        elif rsi > 80:
            iv_score -= 2  # 散户已蜂拥 = IV高位 = crush风险
        elif rsi > 70:
            iv_score -= 1  # IV可能已高

        # MACD动量确认
        if context.macd > context.macd_signal:
            iv_score += 2
        else:
            iv_score -= 1

        # 价格接近52周高点 = 突破模式(Serenity likes momentum)
        if (1.0 + context.price_vs_52w_high / 100) > 0.90:
            iv_score += 1
        elif (1.0 + context.price_vs_52w_high / 100) < 0.60:
            iv_score -= 1  # 深度回调，可能是底部机会但IV不确定

        factors["options_iv_momentum"] = min(max(iv_score, 0), 10)

        # 3. ai_compute_demand (0-10): AI算力需求 / NeoCloud溢出
        ai_score = 5  # 基础分

        # 高收入增速 = AI需求验证 (RPI 58%, NeoCloud 7-14x)
        if context.revenue_growth > 1.0:
            ai_score += 4  # NeoCloud级爆发(>100%)
        elif context.revenue_growth > 0.50:
            ai_score += 3  # RPI级增速(55-58%)
        elif context.revenue_growth > 0.30:
            ai_score += 2
        elif context.revenue_growth > 0.15:
            ai_score += 1
        elif context.revenue_growth < 0:
            ai_score -= 2

        # 行业相关性
        ai_related = ["semiconductor", "data center", "cloud", "gpu", "optical",
                      "networking", "photonics", "ai", "compute"]
        if any(has_word(sector, kw) or has_word(industry, kw) for kw in ai_related):
            ai_score += 2
        elif has_word(sector, "tech") or has_word(sector, "hardware"):
            ai_score += 1

        factors["ai_compute_demand"] = min(max(ai_score, 0), 10)

        # 4. geopolitical_catalyst (0-10): 地缘催化剂
        geo_score = 5  # 基础分

        # 半导体/国防/稀土受地缘催化
        geo_sensitive = ["semiconductor", "defense", "rare earth", "nuclear",
                         "aerospace", "chip", "optical", "laser"]
        geo_matches = sum(1 for kw in geo_sensitive if has_word(sector, kw) or has_word(industry, kw))
        geo_score += min(geo_matches * 1.5, 3)

        # 非美国市场标的(欧/台/韩/日)有地缘折价消除空间
        # 目前通过行业关键词间接判断
        intl_keywords = ["european", "taiwan", "korea", "japan", "sweden", "france"]
        if any(has_word(industry, kw) for kw in intl_keywords):
            geo_score += 2  # 国际卡脖子标的，地缘折价消除潜力

        # 高增速 + 半导体 = CHIPS法案受益潜力
        if context.revenue_growth > 0.30 and has_word(sector, "semiconductor"):
            geo_score += 1

        factors["geopolitical_catalyst"] = min(max(geo_score, 0), 10)

        # 5. risk_sizing (0-10): 风险仓位管理
        risk_score = 5  # 基础分

        # 现金充裕/低负债 = 安全 (VLN: $93.5M cash, zero debt)
        if context.debt_ratio < 0.20:
            risk_score += 3  # VLN级: 零负债 + 巨额现金
        elif context.debt_ratio < 0.40:
            risk_score += 2
        elif context.debt_ratio < 0.60:
            risk_score += 1
        elif context.debt_ratio > 0.80:
            risk_score -= 2

        # 回撤风险 (Serenity能承受15-25%单日回撤)
        if context.max_drawdown:
            max_dd = abs(context.max_drawdown)
            if max_dd < 0.25:
                risk_score += 2
            elif max_dd < 0.40:
                risk_score += 1
            elif max_dd > 0.60:
                risk_score -= 2

        # RSI极端值 = 流动性踩踏风险
        if context.rsi > 85:
            risk_score -= 2  # 散户蜂拥，踩踏风险极高
        elif context.rsi < 20:
            risk_score -= 1  # 恐慌抛售中

        factors["risk_sizing"] = min(max(risk_score, 0), 10)

        # 计算总分
        total_score = sum(factors[k] * self.scoring_weights.get(k, 0) for k in factors)
        total_score = max(0.0, min(10.0, total_score))
        avg_score = sum(factors.values()) / len(factors)
        signal = self._calculate_signal(avg_score)
        confidence = min(0.85, 0.4 + factors["supply_chain_bottleneck"] / 15 + factors["options_iv_momentum"] / 15)

        key_findings = []
        risks = []

        # 模型适用性
        if factors["supply_chain_bottleneck"] >= 7 and factors["ai_compute_demand"] >= 5:
            coverage_confidence = 1.0
        elif factors["supply_chain_bottleneck"] >= 5 or factors["ai_compute_demand"] >= 6:
            coverage_confidence = 0.7
        else:
            coverage_confidence = 0.25

        # Supply-chain / AI claims need sector or industry evidence (the same
        # keyword families the score uses; "biotechnology" is not "tech").
        # Revenue growth alone lifts ai_compute_demand to 7 and passes the
        # 0.7 gate for any fast grower. A known unrelated sector takes the
        # not-applicable path with coverage 0.25; with no sector/industry at
        # all (historical replays) the claims are withheld but coverage is
        # left as scored.
        # v15: whole-word matching (has_word), like the score above; the
        # substring test matched "oil" in "Toilet" and needed a special case
        # for "biotechnology".
        sector_known = bool(sector or industry)
        sector_evidence = any(has_word(sector, kw) or has_word(industry, kw) for kw in
                              chokepoint_keywords + infra_keywords + semi_keywords +
                              ["tech", "hardware", "robot", "energy", "defense"])
        if sector_known and not sector_evidence:
            coverage_confidence = 0.25
        is_chokepoint_relevant = coverage_confidence >= 0.7 and sector_evidence

        _ = self.tr(context)
        # 生成发现 —— 供应链特有findings只在框架适用时输出
        if is_chokepoint_relevant:
            if factors["supply_chain_bottleneck"] >= 7:
                key_findings.append(_("find_chokepoint", score=factors['supply_chain_bottleneck']))
            if factors["options_iv_momentum"] >= 7:
                # RSI + 52-week proximity reach 7 without MACD turning up.
                iv_key = "find_iv" if context.macd > context.macd_signal else "find_iv_partial"
                key_findings.append(_(iv_key, score=factors['options_iv_momentum']))
            if factors["ai_compute_demand"] >= 7:
                # "NeoCloud-grade" means > 100% revenue growth (the +4 tier);
                # 15% growth in a tech sector also reaches 7.
                if context.revenue_growth > 1.0:
                    key_findings.append(_("find_ai", score=factors['ai_compute_demand']))
                else:
                    key_findings.append(_("find_ai_partial", score=factors['ai_compute_demand'],
                                          growth=context.revenue_growth * 100))
            if factors["geopolitical_catalyst"] >= 7:
                key_findings.append(_("find_geo", score=factors['geopolitical_catalyst']))
            if factors["risk_sizing"] >= 7:
                key_findings.append(_("find_health", score=factors['risk_sizing']))
        elif sector_known or coverage_confidence < 0.7:
            key_findings.append(_("find_not_applicable"))
        else:
            key_findings.append(_("find_sector_unknown"))

        # 风险
        if factors["supply_chain_bottleneck"] < 4:
            risks.append(_("risk_no_chokepoint"))
        if factors["options_iv_momentum"] < 4:
            risks.append(_("risk_iv_crush"))
        if factors["risk_sizing"] < 4:
            risks.append(_("risk_liquidity"))
        # Same sector evidence as the findings gate, so a company is not both
        # given chokepoint findings and told the theory applies poorly.
        if sector_known and not sector_evidence:
            risks.append(_("risk_not_ai"))
        if context.rsi > 80:
            risks.append(_("risk_rsi", rsi=context.rsi))
        if context.ps > 25:
            risks.append(_("risk_ps", ps=context.ps))

        scb, iv = factors['supply_chain_bottleneck'], factors['options_iv_momentum']
        ai, geo = factors['ai_compute_demand'], factors['geopolitical_catalyst']
        rsk, w = factors['risk_sizing'], self.scoring_weights
        gm, rsi, rg = context.gross_margins, context.rsi, context.revenue_growth
        if avg_score >= self.thresholds.get('bullish_threshold', 7.0):
            verdict = _("verdict_bull")
        elif avg_score <= self.thresholds.get('bearish_threshold', 4.0):
            verdict = _("verdict_bear")
        else:
            verdict = _("verdict_watch")
        reasoning = _(
            "reasoning", name=self.display_name(context), ticker=context.ticker,
            scb=scb, w_scb=w['supply_chain_bottleneck'],
            sector=context.sector, industry=context.industry, gm_pct=gm*100,
            gm_tag=_("gm_monopoly") if gm > 0.63 else _("gm_strong") if gm > 0.50 else '',
            choke=(_("choke_yes") if scb >= 7 else _("choke_no") if scb < 4
                   else _("choke_maybe")),
            iv=iv, w_iv=w['options_iv_momentum'], rsi=rsi,
            rsi_tag=(_("rsi_healthy") if 50 <= rsi <= 70
                     else _("rsi_overbought") if rsi > 80 else ''),
            macd=_("macd_up") if context.macd > context.macd_signal else _("macd_down"),
            vs_high=(1.0 + context.price_vs_52w_high / 100)*100,
            ai=ai, w_ai=w['ai_compute_demand'], rev_pct=rg*100,
            rev_tag=_("rev_neocloud") if rg > 1.0 else _("rev_rpi") if rg > 0.50 else '',
            ai_tag=_("ai_direct") if ai >= 7 else _("ai_indirect") if ai >= 5 else _("ai_low"),
            geo=geo, w_geo=w['geopolitical_catalyst'],
            geo_tag=_("geo_high") if geo >= 7 else _("geo_mid") if geo >= 5 else _("geo_low"),
            chips=_("yes") if rg > 0.30 and has_word(sector, "semiconductor") else _("tbd"),
            risk=rsk, w_risk=w['risk_sizing'], debt_pct=context.debt_ratio*100,
            debt_tag=_("debt_vln") if context.debt_ratio < 0.20 else '',
            dd_tag=_("dd_ok") if rsk >= 6 else _("dd_warn"),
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
