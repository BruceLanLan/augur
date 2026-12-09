# -*- coding: utf-8 -*-
"""Cathie Wood persona text (augur.personas.cathie_wood)."""

MESSAGES = {
    "zh": {
        "philosophy": '破坏式创新|Wright定律|S曲线|5年视野',
        "find_disruptive": "核心破坏性技术属性强（行业:{sector}）",
        "find_growth": "收入增速{growth:.0f}%，S曲线快速扩张期",
        "risk_not_core": "行业属性非ARK核心覆盖范围，破坏性有限",
        "risk_ps": "PS={ps:.1f}偏高，高增长预期已充分定价",
        "gm_premium": "✓ 技术溢价",
        "stage_early": "🚀 S曲线早期快速扩张",
        "stage_accel": "📈 成长加速中",
        "stage_mature": "📊 成熟稳定",
        "verdict_bull": "重仓颠覆者，5年视野",
        "verdict_bear": "创新叙事不足，观望",
        "verdict_neutral": "中性，等待S曲线加速",
        "reasoning": """## {name} Analysis for {ticker}

**破坏性技术评分: {disruption}/10**
- 行业: {sector} / {industry}
- 毛利率: {gm:.1f}% {gm_tag}

**ARK框架 (5年年化>15%可能性): {ark}/10**
- 当前收入增速: {growth:.1f}%
- Wright定律5年目标价估算: ${target:.0f} {upside}

**创新扩散曲线: {diffusion}/10**
- {stage}

**市场空间TAM: {tam}/10**
- PS: {ps:.1f}
- 市值: {mcap:.1f}B

**技术风险: {tech_risk}/10**
- 毛利率: {gm:.1f}%
- 负债率: {debt:.1f}%

**综合评分: {total:.1f}/10**
破坏式创新结论：{verdict}
""",
    },
    "en": {
        "philosophy": "Disruptive innovation|Wright's law|S-curves|5-year horizon",
        "find_disruptive": "Strong disruptive-technology profile (sector: {sector})",
        "find_growth": "Revenue growth {growth:.0f}%, in the rapid-expansion phase of the S-curve",
        "risk_not_core": "Sector is outside ARK's core innovation platforms; limited disruption potential",
        "risk_ps": "PS={ps:.1f} is elevated; high-growth expectations already priced in",
        "gm_premium": "✓ technology premium",
        "stage_early": "🚀 Early S-curve, rapid expansion",
        "stage_accel": "📈 Growth accelerating",
        "stage_mature": "📊 Mature and stable",
        "verdict_bull": "Back the disruptor with conviction, 5-year horizon",
        "verdict_bear": "Innovation story too thin, stay on the sidelines",
        "verdict_neutral": "Neutral, wait for the S-curve to accelerate",
        "reasoning": """## {name} Analysis for {ticker}

**Disruptive technology: {disruption}/10**
- Sector: {sector} / {industry}
- Gross margin: {gm:.1f}% {gm_tag}

**ARK framework (odds of >15% annualized over 5 years): {ark}/10**
- Current revenue growth: {growth:.1f}%
- Wright's Law 5-year price target: ${target:.0f} {upside}

**Innovation diffusion curve: {diffusion}/10**
- {stage}

**Market size (TAM): {tam}/10**
- PS: {ps:.1f}
- Market cap: {mcap:.1f}B

**Technology risk: {tech_risk}/10**
- Gross margin: {gm:.1f}%
- Debt ratio: {debt:.1f}%

**Overall score: {total:.1f}/10**
Disruptive-innovation view: {verdict}
""",
    },
}
