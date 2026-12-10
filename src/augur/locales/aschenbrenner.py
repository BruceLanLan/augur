# -*- coding: utf-8 -*-
"""Leopold Aschenbrenner persona text (augur.personas.aschenbrenner)."""

MESSAGES = {
    "zh": {
        "philosophy": 'AGI超级乐观|算力指数增长|超级智能递归|基础设施重注|国家安全范式',
        "find_compute": "🚀 算力基础设施投资力度强，百万卡集群候选者（评分:{score}/10）",
        "find_ai": "⚡ AI营收高速增长，AGI商业化路径清晰（评分:{score}/10）",
        "find_vertical": "🔗 垂直整合度高，芯片→云→应用全栈控制",
        "find_tam": "📈 TAM在快速扩张，市场定价了AGI的未来空间",
        "find_vision": "👁️ 管理层高持仓+机构信任，AGI愿景清晰",
        "find_moat": "🛡️ AI正在强化护城河，竞争优势在扩大",
        "find_low_fit": "⚠️ Aschenbrenner框架对该公司适用性低（非AI/算力基础设施行业），评分仅供参考",
        "find_sector_unknown": "⚠️ 行业信息缺失，无法判断是否属于AI/算力基础设施，AGI相关结论不予输出",
        "find_vision_proxy": "👁️ 管理层AGI视野评分高（依据：{basis}）",
        "vision_insider": "内部人持股{pct:.1f}%",
        "vision_inst": "机构持股{pct:.1f}%",
        "vision_mcap": "超大市值",
        "vision_pe": "PE {pe:.0f}",
        "basis_sep": "、",
        "risk_compute": "算力投入不足，可能被AGI浪潮甩在后面",
        "risk_not_tech": "非科技行业，AGI基础设施主题暴露不足",
        "risk_pe": "PE={pe:.1f}极高，即使AGI乐观也要考虑估值风险",
        "risk_small": "市值偏小，在万亿美元AGI竞赛中缺乏资源",
        "pe_tam": "📈 TAM快速扩张",
        "vert_full": "🔗 全栈控制",
        "vert_limited": "垂直整合度有限",
        "verdict_bull": "🚀 重仓AGI基础设施，这是本世纪的曼哈顿计划",
        "verdict_bear": "⚠️ 需要更多AI基础设施投入信号",
        "verdict_neutral": "⏳ 中性，等待算力投入加速信号",
        "reasoning": """## {name} Analysis for {ticker}

**算力基础设施: {compute}/10** (权重{w_compute:.0%})
- 行业: {sector} / {industry}
- 市值: ${mcap:.1f}B
- 负债率: {debt:.1f}%
- ROE: {roe:.1f}%

**AI营收研发强度: {ai}/10** (权重{w_ai:.0%})
- 收入增速: {growth:.1f}%
- 毛利率: {gm:.1f}%
- 运营利润率: {op:.1f}%

**TAM扩张速度: {tam}/10** (权重{w_tam:.0%})
- PE: {pe:.1f} {pe_tag}
- PS: {ps:.1f}
- 收入增速: {growth:.1f}%

**垂直整合: {vertical}/10** (权重{w_vertical:.0%})
- {vert_state}

**AI强化护城河: {moat}/10** (权重{w_moat:.0%})
- 毛利率: {gm:.1f}%
- ROE: {roe:.1f}%
- 机构持仓: {inst}

**管理层AGI视野: {vision}/10** (权重{w_vision:.0%})
- 内部人持仓: {insider}
- 机构持仓: {inst}

**综合评分: {total:.1f}/10**
**AGI超级乐观框架结论：{verdict}**
""",
    },
    "en": {
        "philosophy": 'AGI super-optimism|Exponential compute growth|Recursive superintelligence|Heavy infrastructure bets|National-security paradigm',
        "find_compute": "🚀 Heavy compute-infrastructure investment, a candidate for million-GPU clusters (score: {score}/10)",
        "find_ai": "⚡ Fast-growing AI revenue with a clear path to AGI monetization (score: {score}/10)",
        "find_vertical": "🔗 Highly vertically integrated: full-stack control from chips to cloud to apps",
        "find_tam": "📈 TAM expanding fast; the market is pricing in AGI's future upside",
        "find_vision": "👁️ High insider ownership + institutional trust; clear AGI vision",
        "find_moat": "🛡️ AI is reinforcing the moat; competitive advantage is widening",
        "find_low_fit": "⚠️ The Aschenbrenner framework fits this company poorly (not AI / compute infrastructure); treat the score as reference only",
        "find_sector_unknown": "⚠️ Sector / industry unknown, so AI / compute-infrastructure fit cannot be judged; AGI-specific findings withheld",
        "find_vision_proxy": "👁️ High management AGI-vision score (based on: {basis})",
        "vision_insider": "insider ownership {pct:.1f}%",
        "vision_inst": "institutional ownership {pct:.1f}%",
        "vision_mcap": "mega-cap size",
        "vision_pe": "PE {pe:.0f}",
        "basis_sep": ", ",
        "risk_compute": "Insufficient compute investment; risks being left behind by the AGI wave",
        "risk_not_tech": "Not a tech business; little exposure to the AGI infrastructure theme",
        "risk_pe": "PE={pe:.1f} is extreme; even an AGI bull has to weigh valuation risk",
        "risk_small": "Market cap is small; lacks the resources for the trillion-dollar AGI race",
        "pe_tam": "📈 TAM expanding fast",
        "vert_full": "🔗 Full-stack control",
        "vert_limited": "Limited vertical integration",
        "verdict_bull": "🚀 Load up on AGI infrastructure: this is the Manhattan Project of our century",
        "verdict_bear": "⚠️ Needs more signs of AI infrastructure investment",
        "verdict_neutral": "⏳ Neutral, waiting for compute investment to accelerate",
        "reasoning": """## {name} Analysis for {ticker}

**Compute infrastructure: {compute}/10** (weight {w_compute:.0%})
- Sector: {sector} / {industry}
- Market cap: ${mcap:.1f}B
- Debt ratio: {debt:.1f}%
- ROE: {roe:.1f}%

**AI revenue / R&D intensity: {ai}/10** (weight {w_ai:.0%})
- Revenue growth: {growth:.1f}%
- Gross margin: {gm:.1f}%
- Operating margin: {op:.1f}%

**TAM expansion: {tam}/10** (weight {w_tam:.0%})
- PE: {pe:.1f} {pe_tag}
- PS: {ps:.1f}
- Revenue growth: {growth:.1f}%

**Vertical integration: {vertical}/10** (weight {w_vertical:.0%})
- {vert_state}

**AI-reinforced moat: {moat}/10** (weight {w_moat:.0%})
- Gross margin: {gm:.1f}%
- ROE: {roe:.1f}%
- Institutional ownership: {inst}

**Management AGI vision: {vision}/10** (weight {w_vision:.0%})
- Insider ownership: {insider}
- Institutional ownership: {inst}

**Overall score: {total:.1f}/10**
**AGI super-bull verdict: {verdict}**
""",
    },
}
