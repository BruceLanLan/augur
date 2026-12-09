# -*- coding: utf-8 -*-
"""Benjamin Graham persona text (augur.personas.graham)."""

MESSAGES = {
    "zh": {
        "philosophy": "安全边际|清算价值|低PE|资产负债表强度",
        "find_pe": "PE偏低({pe:.1f})，符合Graham标准(≤{pe_max})",
        "find_pb": "PB偏低({pb:.2f})，资产价值被低估(≤{pb_max})",
        "find_current_ratio": "流动比率优秀({cr:.1f})",
        "risk_debt": "负债率偏高({debt:.0f}%)",
        "pe_ok": "✓ 达标",
        "pe_bad": "✗ 偏高",
        "pb_ok": "✓ 达标",
        "debt_ok": "✓ 低负债",
        "debt_bad": "✗ 偏高",
        "reasoning": """## {name} Analysis for {ticker}

**估值: {valuation}/10**
- PE: {pe} {pe_flag}
- PS: {ps}

**安全边际: {mos}/10**
- P/B: {pb} {pb_flag}

**资产负债表: {bs}/10**
- 流动比率: {cr} {cr_flag}
- 速动比率: {qr}
- 负债率: {debt_pct:.1f}% {debt_flag}

**盈利稳定性: {earn}/10**
- 收入增长: {rev_growth:.1f}%
- 盈利增长: {earn_growth:.1f}%

**综合评分: {total:.1f}/10**
投资哲学：{philosophy}
""",
    },
    "en": {
        "philosophy": "Margin of safety|Liquidation value|Low PE|Balance-sheet strength",
        "find_pe": "Low PE ({pe:.1f}), meets Graham's test (<={pe_max})",
        "find_pb": "Low PB ({pb:.2f}), assets undervalued (<={pb_max})",
        "find_current_ratio": "Strong current ratio ({cr:.1f})",
        "risk_debt": "High debt ratio ({debt:.0f}%)",
        "pe_ok": "✓ passes",
        "pe_bad": "✗ too high",
        "pb_ok": "✓ passes",
        "debt_ok": "✓ low leverage",
        "debt_bad": "✗ too high",
        "reasoning": """## {name} Analysis for {ticker}

**Valuation: {valuation}/10**
- PE: {pe} {pe_flag}
- PS: {ps}

**Margin of safety: {mos}/10**
- P/B: {pb} {pb_flag}

**Balance sheet: {bs}/10**
- Current ratio: {cr} {cr_flag}
- Quick ratio: {qr}
- Debt ratio: {debt_pct:.1f}% {debt_flag}

**Earnings stability: {earn}/10**
- Revenue growth: {rev_growth:.1f}%
- Earnings growth: {earn_growth:.1f}%

**Overall score: {total:.1f}/10**
Philosophy: {philosophy}
""",
    },
}
