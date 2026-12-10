# -*- coding: utf-8 -*-
"""Zhang Lei persona text (augur.personas.zhang_lei)."""

MESSAGES = {
    "zh": {
        "name": "张磊 (Zhang Lei)",
        "philosophy": "长期结构性机会|研究驱动|创造价值|做时间的朋友|赛道优先",
        "find_structural": "结构性机会明确：营收增速{growth:.0f}%，处于高增长赛道",
        "find_business_model": "商业模式优质：毛利率{gm:.0f}%，FCF正向",
        "find_business_model_no_fcf": "商业模式优质：毛利率{gm:.0f}%（FCF未确认为正）",
        "find_mgmt": "管理层卓越：创始人持股{insider:.1f}%，ROE{roe:.0f}%",
        "find_mgmt_no_data": "管理层卓越：ROE{roe:.0f}%（内部人持股数据缺失）",
        "risk_slow_growth": "增速不足，结构性机会可能已过峰值",
        "risk_loss_low_growth": "亏损+低增速组合，商业模式有效性存疑",
        "risk_valuation": "估值过高，即使在长期成长框架下安全边际不足",
        "growth_high": "✓ 高成长",
        "verdict_good": "✓ 值得做时间的朋友。",
        "verdict_mid": "⚠️ 赛道对但需等更好价格。",
        "verdict_bad": "✗ 赛道不够大或护城河不够宽。",
        "reasoning": """## {name} 分析 — {ticker}

**核心问题：这是10年级别的结构性机会吗？**

**结构性机会: {structural:.1f}/10**
- 营收增速: {growth_pct:.1f}% {growth_note}
- 市值规模: ${market_cap:.1f}B

**商业模式质量: {business:.1f}/10**
- 毛利率: {gross_pct:.1f}%
- 营业利润率: {op_pct:.1f}%
- FCF: ${fcf:,.1f}B {fcf_ok}

**管理层卓越度: {mgmt:.1f}/10**
- 内部人持股: {insider}
- ROE: {roe_pct:.1f}%

**竞争护城河: {moat:.1f}/10**

**估值公平性: {valuation:.1f}/10**
- PE: {pe}

**综合评分: {total:.1f}/10**
高瓴判断：{verdict}
""",
    },
    "en": {
        "name": "Zhang Lei",
        "philosophy": "Long-term structural opportunities|Research-driven|Value creation|Be a friend of time|Sector first",
        "find_structural": "Clear structural opportunity: revenue growth {growth:.0f}%, in a high-growth sector",
        "find_business_model": "High-quality business model: gross margin {gm:.0f}%, positive FCF",
        "find_business_model_no_fcf": "High-quality business model: gross margin {gm:.0f}% (positive FCF not confirmed)",
        "find_mgmt": "Excellent management: founder ownership {insider:.1f}%, ROE {roe:.0f}%",
        "find_mgmt_no_data": "Excellent management: ROE {roe:.0f}% (insider ownership data missing)",
        "risk_slow_growth": "Growth too slow; the structural opportunity may have peaked",
        "risk_loss_low_growth": "Losses plus slow growth; business model viability in question",
        "risk_valuation": "Valuation too high; insufficient margin of safety even on a long-term growth view",
        "growth_high": "✓ high growth",
        "verdict_good": "✓ Worth being a friend of time with.",
        "verdict_mid": "⚠️ Right sector, but wait for a better price.",
        "verdict_bad": "✗ Sector not big enough or moat not wide enough.",
        "reasoning": """## {name} Analysis - {ticker}

**Core question: Is this a decade-scale structural opportunity?**

**Structural opportunity: {structural:.1f}/10**
- Revenue growth: {growth_pct:.1f}% {growth_note}
- Market cap: ${market_cap:.1f}B

**Business model quality: {business:.1f}/10**
- Gross margin: {gross_pct:.1f}%
- Operating margin: {op_pct:.1f}%
- FCF: ${fcf:,.1f}B {fcf_ok}

**Management excellence: {mgmt:.1f}/10**
- Insider ownership: {insider}
- ROE: {roe_pct:.1f}%

**Competitive moat: {moat:.1f}/10**

**Valuation fairness: {valuation:.1f}/10**
- PE: {pe}

**Overall score: {total:.1f}/10**
Hillhouse verdict: {verdict}
""",
    },
}
