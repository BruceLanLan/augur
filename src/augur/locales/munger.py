# -*- coding: utf-8 -*-
"""Charlie Munger persona text (augur.personas.munger)."""

MESSAGES = {
    "zh": {
        "philosophy": "逆向投资|心理学误判|Lollapalooza|超级选择性",
        "oversold": "✓ 超卖",
        "low_inst": "低持股",
        "find_contrarian": "深度逆向机会",
        "find_drawdown": "距高点跌超30%，可能过度悲观",
        "reasoning": """## {name} Analysis for {ticker}

**逆向程度: {contra}/10**
- 距52周高点: {vs_high:.1f}% {oversold}
- 机构持股: {inst} {low_inst}
- RSI: {rsi:.1f}

**心理因素: {psych}/10**
- ATR/价格: {atr_pct}
- 距52周低点: {vs_low:.1f}%

**选择严格性: {rigor}/10**
- ROE: {roe_pct:.1f}% {roe_ok}
- PEG: {peg}

**护城河持久性: {moat}/10**
- 毛利率: {gm_pct:.1f}%
- 负债率: {debt_pct:.1f}%

**综合评分: {total:.1f}/10**
投资哲学：{philosophy}
""",
    },
    "en": {
        "philosophy": "Contrarian investing|Psychology of misjudgment|Lollapalooza|Extreme selectivity",
        "oversold": "✓ oversold",
        "low_inst": "low ownership",
        "find_contrarian": "Deep contrarian opportunity",
        "find_drawdown": "Down more than 30% from the high; pessimism may be overdone",
        "reasoning": """## {name} Analysis for {ticker}

**Contrarian setup: {contra}/10**
- From 52-week high: {vs_high:.1f}% {oversold}
- Institutional ownership: {inst} {low_inst}
- RSI: {rsi:.1f}

**Psychology: {psych}/10**
- ATR/price: {atr_pct}
- From 52-week low: {vs_low:.1f}%

**Selection rigor: {rigor}/10**
- ROE: {roe_pct:.1f}% {roe_ok}
- PEG: {peg}

**Moat durability: {moat}/10**
- Gross margin: {gm_pct:.1f}%
- Debt ratio: {debt_pct:.1f}%

**Overall score: {total:.1f}/10**
Philosophy: {philosophy}
""",
    },
}
