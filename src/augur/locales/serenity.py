# -*- coding: utf-8 -*-
"""Serenity (@aleabitoreddit) persona text (augur.personas.serenity)."""

MESSAGES = {
    "zh": {
        "philosophy": ("供应链卡脖子逆向工程(Chokepoint Theory)"
                       "|Own Compute - 拥有算力是逃离底层唯一机会"
                       "|自下而上(Bottom-Up)而非自上而下(Top-Down)"
                       "|IV Expansion期权策略"
                       "|华尔街制度性盲区套利"
                       "|对抗性AI论证(Red Team)"),
        "find_chokepoint": "🔗 卡脖子位置确认: 物理不可替代的供应链垄断者（评分:{score}/10）",
        "find_iv": "📈 IV Expansion机会: 动量向上+催化剂窗口（评分:{score}/10）",
        "find_ai": "⚡ AI算力直接受益: NeoCloud级增速验证（评分:{score}/10）",
        "find_ai_partial": "⚡ AI算力需求评分较高: 收入增速{growth:.0f}%，未达NeoCloud级（>100%）（评分:{score}/10）",
        "find_iv_partial": "📈 IV Expansion候选: 价格动量偏强，但MACD尚未转向上（评分:{score}/10）",
        "find_geo": "🌍 地缘催化剂: CHIPS法案/出口管制/风险折价消除（评分:{score}/10）",
        "find_health": "🛡️ 财务健康: 低负债高现金，流动性风险可控（评分:{score}/10）",
        "find_not_applicable": "⚠️ Serenity框架对该公司适用性低（非AI供应链/半导体行业），评分仅供参考",
        "find_sector_unknown": "⚠️ 行业信息缺失，无法判断是否属于AI供应链/半导体，供应链相关结论不予输出",
        "risk_no_chokepoint": "非供应链卡脖子位置，缺乏物理不可替代性逻辑",
        "risk_iv_crush": "动量走弱或IV过高，IV crush风险大",
        "risk_liquidity": "高负债或高回撤，流动性踩踏风险",
        "risk_not_ai": "非AI供应链相关行业，Chokepoint Theory框架适用性低",
        "risk_rsi": "RSI={rsi:.0f}严重超买，散户已蜂拥，踩踏风险极高",
        "risk_ps": "PS={ps:.1f}过高，卡脖子溢价可能已被充分定价",
        "gm_monopoly": "(垄断级定价权)",
        "gm_strong": "(强定价权)",
        "choke_yes": "物理不可替代的供应链垄断者",
        "choke_no": "非卡脖子位置",
        "choke_maybe": "潜在瓶颈，需验证替代方案",
        "rsi_healthy": "(健康动量)",
        "rsi_overbought": "(超买=IV crush风险)",
        "macd_up": "动量向上",
        "macd_down": "动量向下",
        "rev_neocloud": "(NeoCloud级爆发)",
        "rev_rpi": "(RPI级增速)",
        "ai_direct": "GPU算力溢出直接受益",
        "ai_indirect": "间接受益",
        "ai_low": "关联度低",
        "geo_high": "高(半导体/国防/稀土)",
        "geo_mid": "中",
        "geo_low": "低",
        "yes": "是",
        "tbd": "待观察",
        "debt_vln": "(VLN级: 近零负债)",
        "dd_ok": "可控",
        "dd_warn": "需警惕流动性踩踏",
        "verdict_bull": "🚀 Full send - 物理不可替代的卡脖子+IV expansion窗口+地缘催化",
        "verdict_bear": "⚠️ No edge - 非卡脖子位置或已被市场充分定价",
        "verdict_watch": "⏳ Watching - 需验证物理替代方案威胁或等待催化剂窗口",
        "reasoning": """## {name} Chokepoint Analysis for {ticker}

**卡脖子识别: {scb}/10** (权重{w_scb:.0%})
- 行业: {sector} / {industry}
- 毛利率: {gm_pct:.1f}% {gm_tag}
- 卡脖子判断: {choke}

**IV Expansion + 动量: {iv}/10** (权重{w_iv:.0%})
- RSI(14): {rsi:.1f} {rsi_tag}
- MACD vs Signal: {macd}
- 现价 / 52周高点: {vs_high:.1f}%

**AI算力需求/NeoCloud: {ai}/10** (权重{w_ai:.0%})
- 收入增速: {rev_pct:.1f}% {rev_tag}
- 行业: {sector}
- AI受益判断: {ai_tag}

**地缘催化剂: {geo}/10** (权重{w_geo:.0%})
- 地缘敏感度: {geo_tag}
- CHIPS法案/出口管制受益: {chips}

**风险管理: {risk}/10** (权重{w_risk:.0%})
- 负债率: {debt_pct:.1f}% {debt_tag}
- 回撤承受: {dd_tag}

**综合评分: {total:.1f}/10**
**Chokepoint Verdict: {verdict}**
""",
    },
    "en": {
        "philosophy": ("Supply-chain chokepoint reverse engineering (Chokepoint Theory)"
                       "|Own Compute - owning compute is the only way out of the underclass"
                       "|Bottom-up, not top-down"
                       "|IV-expansion options strategy"
                       "|Arbitraging Wall Street's institutional blind spots"
                       "|Adversarial AI argumentation (Red Team)"),
        "find_chokepoint": "🔗 Chokepoint confirmed: physically irreplaceable supply-chain monopolist (score: {score}/10)",
        "find_iv": "📈 IV-expansion setup: momentum turning up + catalyst window (score: {score}/10)",
        "find_ai": "⚡ Direct AI-compute beneficiary: NeoCloud-grade growth confirmed (score: {score}/10)",
        "find_ai_partial": "⚡ High AI-compute-demand score: revenue growth {growth:.0f}%, below NeoCloud grade (>100%) (score: {score}/10)",
        "find_iv_partial": "📈 IV-expansion candidate: price momentum firm but MACD has not turned up (score: {score}/10)",
        "find_geo": "🌍 Geopolitical catalyst: CHIPS Act / export controls / risk-discount removal (score: {score}/10)",
        "find_health": "🛡️ Financially healthy: low debt, ample cash, liquidity risk contained (score: {score}/10)",
        "find_not_applicable": "⚠️ The Serenity framework fits this company poorly (not AI supply chain / semiconductors); treat the score as indicative only",
        "find_sector_unknown": "⚠️ Sector / industry unknown, so AI-supply-chain fit cannot be judged; supply-chain findings withheld",
        "risk_no_chokepoint": "Not a supply-chain chokepoint; no physical-irreplaceability thesis",
        "risk_iv_crush": "Momentum fading or IV already high; significant IV-crush risk",
        "risk_liquidity": "High debt or deep drawdown; risk of a liquidity stampede",
        "risk_not_ai": "Not an AI-supply-chain industry; Chokepoint Theory applies poorly",
        "risk_rsi": "RSI={rsi:.0f} severely overbought; retail has piled in, stampede risk is very high",
        "risk_ps": "PS={ps:.1f} too high; the chokepoint premium may already be fully priced",
        "gm_monopoly": "(monopoly-grade pricing power)",
        "gm_strong": "(strong pricing power)",
        "choke_yes": "physically irreplaceable supply-chain monopolist",
        "choke_no": "not a chokepoint",
        "choke_maybe": "potential bottleneck; substitutes need checking",
        "rsi_healthy": "(healthy momentum)",
        "rsi_overbought": "(overbought = IV-crush risk)",
        "macd_up": "momentum up",
        "macd_down": "momentum down",
        "rev_neocloud": "(NeoCloud-grade surge)",
        "rev_rpi": "(RPI-grade growth)",
        "ai_direct": "direct beneficiary of GPU-compute spillover",
        "ai_indirect": "indirect beneficiary",
        "ai_low": "weak linkage",
        "geo_high": "high (semiconductors/defense/rare earths)",
        "geo_mid": "medium",
        "geo_low": "low",
        "yes": "yes",
        "tbd": "to be seen",
        "debt_vln": "(VLN-grade: near-zero debt)",
        "dd_ok": "manageable",
        "dd_warn": "watch for a liquidity stampede",
        "verdict_bull": "🚀 Full send - irreplaceable chokepoint + IV-expansion window + geopolitical catalyst",
        "verdict_bear": "⚠️ No edge - not a chokepoint, or already fully priced by the market",
        "verdict_watch": "⏳ Watching - need to rule out physical substitutes or wait for the catalyst window",
        "reasoning": """## {name} Chokepoint Analysis for {ticker}

**Chokepoint identification: {scb}/10** (weight {w_scb:.0%})
- Industry: {sector} / {industry}
- Gross margin: {gm_pct:.1f}% {gm_tag}
- Chokepoint call: {choke}

**IV Expansion + momentum: {iv}/10** (weight {w_iv:.0%})
- RSI(14): {rsi:.1f} {rsi_tag}
- MACD vs Signal: {macd}
- Price as % of 52-week high: {vs_high:.1f}%

**AI compute demand / NeoCloud: {ai}/10** (weight {w_ai:.0%})
- Revenue growth: {rev_pct:.1f}% {rev_tag}
- Sector: {sector}
- AI exposure: {ai_tag}

**Geopolitical catalyst: {geo}/10** (weight {w_geo:.0%})
- Geopolitical sensitivity: {geo_tag}
- CHIPS Act / export-control beneficiary: {chips}

**Risk management: {risk}/10** (weight {w_risk:.0%})
- Debt ratio: {debt_pct:.1f}% {debt_tag}
- Drawdown tolerance: {dd_tag}

**Overall score: {total:.1f}/10**
**Chokepoint Verdict: {verdict}**
""",
    },
}
