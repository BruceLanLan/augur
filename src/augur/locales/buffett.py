# -*- coding: utf-8 -*-
"""Warren Buffett persona text (augur.personas.buffett)."""

MESSAGES = {
    "zh": {
        "philosophy": "护城河|owner earnings|安全边际|优质管理层",
        "find_moat": "护城河强大：毛利率{gm:.0f}%, ROE{roe:.0f}%",
        "find_valuation": "估值吸引：PE {pe:.1f}",
        "risk_debt": "负债率偏高({debt:.0f}%)",
        "risk_pe": "估值极高(PE={pe:.0f})",
        "reasoning": """## {name} Analysis for {ticker}

**护城河 (Moat): {moat}/10**
- 毛利率: {gross_pct:.1f}% {gm_ok}
- 营业利润率: {op_pct:.1f}%
- ROE: {roe_pct:.1f}% {roe_ok}

**盈利可预测性: {earnings}/10**
**财务实力: {finance}/10**
- 负债率: {debt_pct:.1f}% {debt_ok}
- 流动比率: {current_ratio:.2f}

**管理质量: {mgmt}/10**
- 机构持股: {inst}

**估值: {valuation}/10**
- PE: {pe}
- FCF收益率: {fcf_yield}

**综合评分: {total:.1f}/10**
投资哲学：{philosophy}
""",
    },
    "en": {
        "philosophy": "Economic moat|Owner earnings|Margin of safety|Quality management",
        "find_moat": "Wide moat: gross margin {gm:.0f}%, ROE {roe:.0f}%",
        "find_valuation": "Attractive valuation: PE {pe:.1f}",
        "risk_debt": "High debt ratio ({debt:.0f}%)",
        "risk_pe": "Extreme valuation (PE={pe:.0f})",
        "reasoning": """## {name} Analysis for {ticker}

**Moat: {moat}/10**
- Gross margin: {gross_pct:.1f}% {gm_ok}
- Operating margin: {op_pct:.1f}%
- ROE: {roe_pct:.1f}% {roe_ok}

**Earnings predictability: {earnings}/10**
**Financial strength: {finance}/10**
- Debt ratio: {debt_pct:.1f}% {debt_ok}
- Current ratio: {current_ratio:.2f}

**Management quality: {mgmt}/10**
- Institutional ownership: {inst}

**Valuation: {valuation}/10**
- PE: {pe}
- FCF yield: {fcf_yield}

**Overall score: {total:.1f}/10**
Philosophy: {philosophy}
""",
    },
}
