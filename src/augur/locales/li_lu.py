# -*- coding: utf-8 -*-
"""Li Lu persona text (augur.personas.li_lu)."""

MESSAGES = {
    "zh": {
        "name": "李录 (Li Lu)",
        "philosophy": "安全边际|能力圈|深度研究|护城河|耐心等待",
        "low_earnings": "盈利指标低",
        "find_discount": "价格显著低于内在价值：{pe_str}，安全边际充足",
        "find_competitive": "竞争地位强：毛利率{gm:.0f}%，ROE{roe:.0f}%",
        "find_finance": "财务稳健：负债率{debt:.0f}%，流动比{current_ratio:.2f}",
        "risk_pe": "估值偏高(PE={pe:.0f})，安全边际不足，与李录偏好相悖",
        "risk_debt": "负债率{debt:.0f}%偏高，财务风险需关注",
        "risk_no_fcf": "无FCF+低ROE，内在价值难以评估",
        "pe_cheap": "✓ 低估",
        "pe_high": "⚠️ 偏高",
        "pb_below_book": "✓ 破净",
        "verdict_good": "✓ 安全边际充足，护城河真实，值得持有。",
        "verdict_mid": "⚠️ 部分条件不满足，等待更好价格。",
        "verdict_bad": "✗ 安全边际不足或护城河存疑。",
        "reasoning": """## {name} 分析 — {ticker}

**核心问题：安全边际足够吗？护城河真实吗？**

**折价于内在价值: {discount:.1f}/10**
- PE: {pe} {pe_note}
- PB: {pb} {pb_note}
- FCF收益率: {fcf_yield}

**竞争地位: {competitive:.1f}/10**
- 毛利率: {gross_pct:.1f}%
- ROE: {roe_pct:.1f}% {roe_ok}

**财务健全: {finance:.1f}/10**
- 负债率: {debt_pct:.1f}% {debt_ok}
- 流动比: {current_ratio:.2f}

**管理层质量: {mgmt:.1f}/10**
- 内部人持股: {insider}

**行业顺风: {tailwinds:.1f}/10**
- 营收增速: {growth_pct:.1f}%

**综合评分: {total:.1f}/10**
李录判断：{verdict}
""",
    },
    "en": {
        "name": "Li Lu",
        "philosophy": "Margin of safety|Circle of competence|Deep research|Economic moat|Patient waiting",
        "low_earnings": "earnings metrics depressed",
        "find_discount": "Price well below intrinsic value: {pe_str}, ample margin of safety",
        "find_competitive": "Strong competitive position: gross margin {gm:.0f}%, ROE {roe:.0f}%",
        "find_finance": "Sound balance sheet: debt ratio {debt:.0f}%, current ratio {current_ratio:.2f}",
        "risk_pe": "Rich valuation (PE={pe:.0f}), insufficient margin of safety, at odds with Li Lu's preference",
        "risk_debt": "Debt ratio of {debt:.0f}% is high; watch financial risk",
        "risk_no_fcf": "No FCF + low ROE, intrinsic value hard to assess",
        "pe_cheap": "✓ undervalued",
        "pe_high": "⚠️ elevated",
        "pb_below_book": "✓ below book value",
        "verdict_good": "✓ Ample margin of safety, real moat, worth holding.",
        "verdict_mid": "⚠️ Some conditions unmet; wait for a better price.",
        "verdict_bad": "✗ Insufficient margin of safety or questionable moat.",
        "reasoning": """## {name} Analysis - {ticker}

**Core question: Is the margin of safety large enough? Is the moat real?**

**Discount to intrinsic value: {discount:.1f}/10**
- PE: {pe} {pe_note}
- PB: {pb} {pb_note}
- FCF yield: {fcf_yield}

**Competitive position: {competitive:.1f}/10**
- Gross margin: {gross_pct:.1f}%
- ROE: {roe_pct:.1f}% {roe_ok}

**Financial soundness: {finance:.1f}/10**
- Debt ratio: {debt_pct:.1f}% {debt_ok}
- Current ratio: {current_ratio:.2f}

**Management quality: {mgmt:.1f}/10**
- Insider ownership: {insider}

**Industry tailwinds: {tailwinds:.1f}/10**
- Revenue growth: {growth_pct:.1f}%

**Overall score: {total:.1f}/10**
Li Lu's verdict: {verdict}
""",
    },
}
