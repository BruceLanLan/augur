# -*- coding: utf-8 -*-
"""Philip Fisher persona text (augur.personas.fisher)."""

MESSAGES = {
    "zh": {
        "philosophy": "Scuttlebutt|管理层质量|利润率持续性|长期持有",
        "find_gm": "毛利率{gm:.0f}%，强定价权和客户忠诚",
        "find_roe": "ROE={roe:.0f}%，管理层资本配置能力突出(>{roe_min:.0f}%)",
        "risk_slow_growth": "收入增速仅{growth:.0f}%，成长持续性存疑",
        "risk_low_margin": "毛利率偏低，定价权不足，非Fisher理想标的",
        "roe_excellent": "✓ 优秀",
        "roe_average": "一般",
        "debt_conservative": "✓ 保守",
        "debt_high": "偏高",
        "gm_pricing_power": "✓ 强定价权",
        "fcf_positive": "正向 ✓",
        "fcf_negative": "负向 ✗",
        "verdict_good": "值得长期持有20年",
        "verdict_mid": "尚不达标，持续观察",
        "verdict_bad": "不符合成长股质地要求",
        "reasoning": """## {name} Analysis for {ticker}

**Scuttlebutt信号: {scuttlebutt}/10**
- 毛利率(客户忠诚代理): {gm_pct:.1f}% {gm_ok}
- 收入增速稳定性: {growth_pct:.1f}%

**管理层质量: {mgmt}/10**
- ROE: {roe_pct:.1f}% {roe_note}
- 负债率: {debt_pct:.1f}% {debt_note}

**销售组织力: {sales}/10**
- 收入增速: {growth_pct:.1f}%
- 营业利润率: {op_pct:.1f}%

**利润率持续性: {margin}/10**
- 毛利率: {gm_pct:.1f}% {gm_note}
- 营业利润率: {op_pct:.1f}%

**成长持续性: {durability}/10**
- 盈利增速: {earnings_pct:.1f}%
- FCF: {fcf_note}

**综合评分: {total:.1f}/10**
Fisher结论：{verdict}
""",
    },
    "en": {
        "philosophy": "Scuttlebutt|Management quality|Margin sustainability|Long-term holding",
        "find_gm": "Gross margin {gm:.0f}%, strong pricing power and customer loyalty",
        "find_roe": "ROE={roe:.0f}%, outstanding capital allocation by management (>{roe_min:.0f}%)",
        "risk_slow_growth": "Revenue growth only {growth:.0f}%, growth durability in doubt",
        "risk_low_margin": "Low gross margin, weak pricing power; not an ideal Fisher stock",
        "roe_excellent": "✓ excellent",
        "roe_average": "average",
        "debt_conservative": "✓ conservative",
        "debt_high": "elevated",
        "gm_pricing_power": "✓ strong pricing power",
        "fcf_positive": "positive ✓",
        "fcf_negative": "negative ✗",
        "verdict_good": "Worth holding for 20 years",
        "verdict_mid": "Not there yet; keep watching",
        "verdict_bad": "Does not meet the quality bar for a growth stock",
        "reasoning": """## {name} Analysis for {ticker}

**Scuttlebutt signals: {scuttlebutt}/10**
- Gross margin (customer-loyalty proxy): {gm_pct:.1f}% {gm_ok}
- Revenue growth stability: {growth_pct:.1f}%

**Management quality: {mgmt}/10**
- ROE: {roe_pct:.1f}% {roe_note}
- Debt ratio: {debt_pct:.1f}% {debt_note}

**Sales organization: {sales}/10**
- Revenue growth: {growth_pct:.1f}%
- Operating margin: {op_pct:.1f}%

**Margin sustainability: {margin}/10**
- Gross margin: {gm_pct:.1f}% {gm_note}
- Operating margin: {op_pct:.1f}%

**Growth durability: {durability}/10**
- Earnings growth: {earnings_pct:.1f}%
- FCF: {fcf_note}

**Overall score: {total:.1f}/10**
Fisher's conclusion: {verdict}
""",
    },
}
