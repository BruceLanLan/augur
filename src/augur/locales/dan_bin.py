# -*- coding: utf-8 -*-
"""Dan Bin persona text (augur.personas.dan_bin)."""

MESSAGES = {
    "zh": {
        "name": "但斌 (Dan Bin)",
        "philosophy": "时代β|品牌护城河|消费升级|长期持有|不要和伟大的公司分开",
        "find_brand": "品牌护城河强：毛利率{gm:.0f}%，ROE{roe:.0f}%",
        "find_pricing": "定价权强：高毛利+增速组合，消费者愿意付溢价",
        "find_growth": "高质量成长：营收增速{growth:.0f}%且FCF正向",
        "find_growth_no_fcf": "成长性强：营收增速{growth:.0f}%（FCF未确认为正）",
        "risk_low_margin": "毛利率过低，缺乏品牌护城河，非但斌偏好标的",
        "risk_pe": "估值过高(PE={pe:.0f})，即使是好公司也超出合理范围",
        "risk_commodity": "商品属性强，缺乏品牌定价权，不在但斌核心框架内",
        "gm_premium": "✓ 品牌溢价明显",
        "gm_no_premium": "✗ 无明显品牌溢价",
        "verdict_good": "✓ 伟大公司，不要和它分开太早。",
        "verdict_mid": "⚠️ 有品牌但需等更好价格。",
        "verdict_bad": "✗ 缺乏品牌护城河或赛道不对。",
        "reasoning": """## {name} 分析 — {ticker}

**核心问题：这是值得享受时代β的伟大公司吗？**

**品牌护城河: {brand:.1f}/10**
- 毛利率: {gross_pct:.1f}% {gm_note}
- ROE: {roe_pct:.1f}% {roe_ok}

**定价权: {pricing:.1f}/10**
- 营业利润率: {op_pct:.1f}%

**成长特许权: {growth:.1f}/10**
- 营收增速: {growth_pct:.1f}%
- 盈利增速: {earnings_pct:.1f}%
- FCF: ${fcf:,.1f}B {fcf_ok}

**中国结构性主题: {china:.1f}/10**
- 机构持股: {inst}

**估值可接受度: {valuation:.1f}/10**
- PE: {pe}

**综合评分: {total:.1f}/10**
但斌判断：{verdict}
""",
    },
    "en": {
        "name": "Dan Bin",
        "philosophy": "Riding the era's beta|Brand moat|Consumption upgrade|Long-term holding|Never part with great companies",
        "find_brand": "Strong brand moat: gross margin {gm:.0f}%, ROE {roe:.0f}%",
        "find_pricing": "Strong pricing power: high margins plus growth, consumers willing to pay a premium",
        "find_growth": "High-quality growth: revenue growth {growth:.0f}% with positive FCF",
        "find_growth_no_fcf": "Strong growth: revenue growth {growth:.0f}% (positive FCF not confirmed)",
        "risk_low_margin": "Gross margin too low, no brand moat; not a Dan Bin-style name",
        "risk_pe": "Valuation too high (PE={pe:.0f}); beyond a reasonable range even for a great company",
        "risk_commodity": "Commodity-like business without brand pricing power; outside Dan Bin's core framework",
        "gm_premium": "✓ clear brand premium",
        "gm_no_premium": "✗ no clear brand premium",
        "verdict_good": "✓ A great company; don't part with it too early.",
        "verdict_mid": "⚠️ Has a brand, but wait for a better price.",
        "verdict_bad": "✗ Lacks a brand moat or is in the wrong sector.",
        "reasoning": """## {name} Analysis - {ticker}

**Core question: Is this a great company worth riding the era's beta with?**

**Brand moat: {brand:.1f}/10**
- Gross margin: {gross_pct:.1f}% {gm_note}
- ROE: {roe_pct:.1f}% {roe_ok}

**Pricing power: {pricing:.1f}/10**
- Operating margin: {op_pct:.1f}%

**Growth franchise: {growth:.1f}/10**
- Revenue growth: {growth_pct:.1f}%
- Earnings growth: {earnings_pct:.1f}%
- FCF: ${fcf:,.1f}B {fcf_ok}

**China structural theme: {china:.1f}/10**
- Institutional ownership: {inst}

**Valuation acceptability: {valuation:.1f}/10**
- PE: {pe}

**Overall score: {total:.1f}/10**
Dan Bin's verdict: {verdict}
""",
    },
}
