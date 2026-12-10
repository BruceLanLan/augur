# -*- coding: utf-8 -*-
"""Peter Thiel persona text (augur.personas.thiel)."""

MESSAGES = {
    "zh": {
        "philosophy": '从0到1垄断|逆向思维|技术驱动|创始人偏好|长期持有',
        "find_monopoly": "👑 垄断型企业特征显著，定价权强（评分:{score}/10）",
        "find_contrarian": "🔥 逆向时机成熟，市场忽略了这个机会（评分:{score}/10）",
        "find_founder": "👨‍💼 创始人高度commit，内部人持仓强劲（评分:{score}/10）",
        "find_founder_proxy": "👨‍💼 创始人质量评分高（综合毛利、增长、行业、负债等代理指标；内部人持仓未达15%或缺失）（评分:{score}/10）",
        "find_tech_moat": "🛡️ 技术护城河深厚，难以被复制（评分:{score}/10）",
        "find_long_term": "📡 长期押注价值高，商业模式可持续（评分:{score}/10）",
        "risk_no_monopoly": "竞争环境激烈，缺乏垄断特征——Thiel只会投垄断型企业",
        "risk_crowded": "市场已经过度关注此标的，缺乏逆向投资机会",
        "risk_founder": "创始人参与度低或管理层缺乏独特性，不符合Thiel标准",
        "risk_weak_moat": "技术护城河薄弱，容易被复制——不是从0到1的生意",
        "risk_consensus": "高PE+低增长=市场已经定价了长期故事，Thiel不喜欢已经在共识中的标的",
        "risk_not_tech": "非科技行业，Thiel框架最佳适用场景是科技/垄断型企业",
        "gm_monopoly": "👑 垄断定价权",
        "pe_ignored": "📉 被忽略",
        "pe_hot": "📈 过热",
        "insider_bet": "👨‍💼 强力下注",
        "fcf_pos": "正向 ✓",
        "fcf_neg": "负向 ✗",
        "verdict_bull": "🚀 垄断型企业！从0到1的创新，值得重仓",
        "verdict_bear": "⚠️ 这更像从1到n的复制生意",
        "verdict_neutral": "⏳ 需要更多垄断信号——你相信什么别人不相信的真相？",
        "reasoning": """## {name} Analysis for {ticker}

**垄断能力: {monopoly}/10** (权重{w_monopoly:.0%})
- 毛利率: {gm:.1f}% {gm_tag}
- 运营利润率: {op:.1f}%
- ROE: {roe:.1f}%
- 行业: {sector} / {industry}

**逆向时机: {contrarian}/10** (权重{w_contrarian:.0%})
- PE: {pe:.1f} {pe_tag}
- PS: {ps:.1f}
- 机构持仓: {inst}
- 内部人持仓: {insider}

**创始人质量: {founder}/10** (权重{w_founder:.0%})
- 内部人持仓: {insider} {insider_tag}
- 毛利率+增长: {gm:.1f}% / {growth:.1f}%
- 负债率: {debt:.1f}%

**技术护城河: {tech}/10** (权重{w_tech:.0%})
- 收入增速: {growth:.1f}%
- 毛利率: {gm:.1f}%
- FCF: {fcf_state}

**长期押注: {long_term}/10** (权重{w_long:.0%})
- 收入增速: {growth:.1f}%
- 毛利率: {gm:.1f}%
- 市值: ${mcap:.1f}B

**综合评分: {total:.1f}/10**
**Peter Thiel从0到1框架结论：{verdict}**""",
    },
    "en": {
        "philosophy": 'Zero-to-one monopolies|Contrarian thinking|Technology-driven|Founder preference|Long-term holding',
        "find_monopoly": "👑 Clear monopoly traits with strong pricing power (score: {score}/10)",
        "find_contrarian": "🔥 Contrarian timing is ripe; the market is overlooking this (score: {score}/10)",
        "find_founder": "👨‍💼 Founders are fully committed, strong insider ownership (score: {score}/10)",
        "find_founder_proxy": "👨‍💼 High founder-quality score (from margin, growth, sector and leverage proxies; insider ownership below 15% or unknown) (score: {score}/10)",
        "find_tech_moat": "🛡️ Deep technology moat that is hard to copy (score: {score}/10)",
        "find_long_term": "📡 High long-term bet value, sustainable business model (score: {score}/10)",
        "risk_no_monopoly": "Fierce competition and no monopoly traits; Thiel only invests in monopolies",
        "risk_crowded": "The market is already crowded into this name; no contrarian opportunity",
        "risk_founder": "Low founder involvement or undifferentiated management; fails Thiel's bar",
        "risk_weak_moat": "Thin technology moat, easy to copy; not a zero-to-one business",
        "risk_consensus": "High PE + low growth = the long-term story is already priced in; Thiel avoids consensus names",
        "risk_not_tech": "Not a tech business; Thiel's framework fits tech / monopoly companies best",
        "gm_monopoly": "👑 monopoly pricing power",
        "pe_ignored": "📉 overlooked",
        "pe_hot": "📈 overheated",
        "insider_bet": "👨‍💼 big insider bet",
        "fcf_pos": "positive ✓",
        "fcf_neg": "negative ✗",
        "verdict_bull": "🚀 A monopoly! Zero-to-one innovation worth a concentrated bet",
        "verdict_bear": "⚠️ This looks more like a one-to-n copycat business",
        "verdict_neutral": "⏳ Needs more monopoly signals. What important truth do you believe that few agree with?",
        "reasoning": """## {name} Analysis for {ticker}

**Monopoly power: {monopoly}/10** (weight {w_monopoly:.0%})
- Gross margin: {gm:.1f}% {gm_tag}
- Operating margin: {op:.1f}%
- ROE: {roe:.1f}%
- Sector: {sector} / {industry}

**Contrarian timing: {contrarian}/10** (weight {w_contrarian:.0%})
- PE: {pe:.1f} {pe_tag}
- PS: {ps:.1f}
- Institutional ownership: {inst}
- Insider ownership: {insider}

**Founder quality: {founder}/10** (weight {w_founder:.0%})
- Insider ownership: {insider} {insider_tag}
- Gross margin + growth: {gm:.1f}% / {growth:.1f}%
- Debt ratio: {debt:.1f}%

**Technology moat: {tech}/10** (weight {w_tech:.0%})
- Revenue growth: {growth:.1f}%
- Gross margin: {gm:.1f}%
- FCF: {fcf_state}

**Long-term bet: {long_term}/10** (weight {w_long:.0%})
- Revenue growth: {growth:.1f}%
- Gross margin: {gm:.1f}%
- Market cap: ${mcap:.1f}B

**Overall score: {total:.1f}/10**
**Peter Thiel zero-to-one verdict: {verdict}**""",
    },
}
