# -*- coding: utf-8 -*-
"""Peter Lynch persona text (augur.personas.lynch)."""

MESSAGES = {
    "zh": {
        "philosophy": "PEG比率|盈利增长|业务可理解性|十倍股",
        "find_revenue": "收入增长强劲({rev:.0f}%, bar>{bar:.0f}%)",
        "find_leverage": "盈利增长超过收入增长（正向经营杠杆）",
        "find_peg": "PEG合理({peg:.2f}, ≤{peg_max})",
        "rev_strong": "✓ 强劲",
        "reasoning": """## {name} Analysis for {ticker}

**成长性: {growth}/10**
- 收入增长: {rev_pct:.1f}% {rev_tag}
- 盈利增长: {earn_pct:.1f}%
- 毛利率: {gm_pct:.1f}%

**PEG合理性: {peg_score}/10**
- PE: {pe}
- PEG: {peg} {peg_ok}

**业务质量: {quality}/10**
- 营业利润率: {op_pct:.1f}%
- ROE: {roe_pct:.1f}%

**可理解性: {understand}/10**
- 市值: {mcap:.1f}B
- 行业: {industry}

**综合评分: {total:.1f}/10**
投资哲学：{philosophy}
""",
    },
    "en": {
        "philosophy": "PEG ratio|Earnings growth|Understandable business|10-baggers",
        "find_revenue": "Strong revenue growth ({rev:.0f}%, bar>{bar:.0f}%)",
        "find_leverage": "Earnings growing faster than revenue (positive operating leverage)",
        "find_peg": "Reasonable PEG ({peg:.2f}, <={peg_max})",
        "rev_strong": "✓ strong",
        "reasoning": """## {name} Analysis for {ticker}

**Growth: {growth}/10**
- Revenue growth: {rev_pct:.1f}% {rev_tag}
- Earnings growth: {earn_pct:.1f}%
- Gross margin: {gm_pct:.1f}%

**PEG: {peg_score}/10**
- PE: {pe}
- PEG: {peg} {peg_ok}

**Business quality: {quality}/10**
- Operating margin: {op_pct:.1f}%
- ROE: {roe_pct:.1f}%

**Understandability: {understand}/10**
- Market cap: {mcap:.1f}B
- Industry: {industry}

**Overall score: {total:.1f}/10**
Philosophy: {philosophy}
""",
    },
}
