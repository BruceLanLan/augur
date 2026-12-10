# -*- coding: utf-8 -*-
"""Duan Yongping persona text (augur.personas.duan_yongping)."""

MESSAGES = {
    "zh": {
        "name": "段永平 (Duan Yongping)",
        "philosophy": "本分|Stop Doing Wrong Things|极度集中|能力圈|长期持有",
        "find_clarity": "商业模式清晰，FCF=${fcf:,.1f}B，可预测盈利",
        "find_clarity_no_fcf": "商业模式清晰：盈利模式可见、估值可理解（FCF未确认为正）",
        "find_moat": "护城河强：毛利率{gm:.0f}%，ROE{roe:.0f}%",
        "find_mgmt": "管理层本分：内部人持股{insider:.1f}%",
        "find_mgmt_no_data": "管理层本分（内部人持股数据缺失）",
        "risk_neg_fcf": "负FCF：商业模式尚未证明可持续",
        "risk_debt": "负债率偏高({debt:.0f}%)，降低长期持续性",
        "risk_pe": "估值偏高(PE={pe:.0f})，安全边际不足",
        "fcf_ok": "✓ 真实现金流",
        "fcf_no": "✗ 尚未产生现金流",
        "verdict_good": " ✓ 正确的事，看准可重仓。",
        "verdict_mid": " ⚠️ 尚有疑虑，先弄清楚。",
        "verdict_bad": " ✗ 有错误，停止是第一位的。",
        "reasoning": """## {name} 分析 — {ticker}

**核心问题：这家公司在做正确的事吗？管理层本分吗？**

**商业模式清晰度: {clarity:.1f}/10**
- FCF: ${fcf:,.1f}B {fcf_note}
- 营业利润率: {op_pct:.1f}%

**护城河质量: {moat:.1f}/10**
- 毛利率: {gross_pct:.1f}% {gm_ok}
- ROE: {roe_pct:.1f}% {roe_ok}

**管理层本分: {mgmt:.1f}/10**
- 内部人持股: {insider}
- 机构持股: {inst}

**长期持续性: {durability:.1f}/10**
- 营收增速: {growth_pct:.1f}%
- 负债率: {debt_pct:.1f}% {debt_ok}

**估值合理性: {valuation:.1f}/10**
- PE: {pe}
- FCF收益率: {fcf_yield}

**综合评分: {total:.1f}/10**
段永平核心判断：{verdict}
""",
    },
    "en": {
        "name": "Duan Yongping",
        "philosophy": "Benfen (doing the right thing)|Stop Doing Wrong Things|Extreme concentration|Circle of competence|Long-term holding",
        "find_clarity": "Clear business model, FCF=${fcf:,.1f}B, predictable earnings",
        "find_clarity_no_fcf": "Clear business model: visible profit model and an understandable valuation (positive FCF not confirmed)",
        "find_moat": "Strong moat: gross margin {gm:.0f}%, ROE {roe:.0f}%",
        "find_mgmt": "Management does the right thing: insider ownership {insider:.1f}%",
        "find_mgmt_no_data": "Management does the right thing (insider ownership data missing)",
        "risk_neg_fcf": "Negative FCF: business model not yet proven sustainable",
        "risk_debt": "High debt ratio ({debt:.0f}%), weakens long-term durability",
        "risk_pe": "Rich valuation (PE={pe:.0f}), insufficient margin of safety",
        "fcf_ok": "✓ real cash flow",
        "fcf_no": "✗ no cash flow yet",
        "verdict_good": " ✓ The right business; once you truly understand it, you can bet big.",
        "verdict_mid": " ⚠️ Doubts remain; figure it out first.",
        "verdict_bad": " ✗ Something is wrong; stopping comes first.",
        "reasoning": """## {name} Analysis - {ticker}

**Core question: Is this company doing the right things? Is management principled?**

**Business clarity: {clarity:.1f}/10**
- FCF: ${fcf:,.1f}B {fcf_note}
- Operating margin: {op_pct:.1f}%

**Moat quality: {moat:.1f}/10**
- Gross margin: {gross_pct:.1f}% {gm_ok}
- ROE: {roe_pct:.1f}% {roe_ok}

**Management integrity: {mgmt:.1f}/10**
- Insider ownership: {insider}
- Institutional ownership: {inst}

**Long-term durability: {durability:.1f}/10**
- Revenue growth: {growth_pct:.1f}%
- Debt ratio: {debt_pct:.1f}% {debt_ok}

**Valuation reasonableness: {valuation:.1f}/10**
- PE: {pe}
- FCF yield: {fcf_yield}

**Overall score: {total:.1f}/10**
Duan Yongping's verdict:{verdict}
""",
    },
}
