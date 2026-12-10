# -*- coding: utf-8 -*-
"""Ray Dalio persona text (augur.personas.dalio)."""

MESSAGES = {
    "zh": {
        "philosophy": "风险平价|全球宏观|周期分析|分散化",
        "rsi_overbought": "超买",
        "rsi_oversold": "超卖",
        "rsi_neutral": "中性",
        "macd_golden": "✓ 金叉",
        "macd_death": "✗ 死叉",
        "stoch_na": "N/A（数据不足无法计算，未计入评分）",
        "verdict_bull": "宏观顺风，可增配",
        "verdict_bear": "宏观逆风，降风险敞口",
        "verdict_neutral": "中性，维持分散",
        "find_uptrend": "上升趋势确认",
        "find_macro": "宏观环境有利",
        "find_macd_hist": "MACD柱状图为正，动能向上",
        "reasoning": """## {name} Analysis for {ticker}

**宏观前景: {macro}/10**
- 距52周高点: {vs_high:.1f}%
- RSI: {rsi:.1f} {rsi_state}

**趋势强度: {trend}/10**
- MACD: {macd:.2f} {macd_state}
- 价格 vs SMA20: {sma20_ok}
- 价格 vs SMA50: {sma50_ok}

**风险调整: {risk}/10**
- ATR: {atr:.2f}
- ATR/价格: {atr_pct}

**动量: {momentum}/10**
- Stochastic K: {stoch_k}

**综合评分: {total:.1f}/10**
宏观/风险平价结论：{verdict}
投资哲学：{philosophy}
""",
    },
    "en": {
        "philosophy": "Risk parity|Global macro|Cycle analysis|Diversification",
        "rsi_overbought": "overbought",
        "rsi_oversold": "oversold",
        "rsi_neutral": "neutral",
        "macd_golden": "✓ golden cross",
        "macd_death": "✗ death cross",
        "stoch_na": "N/A (not enough data to compute; not scored)",
        "verdict_bull": "Macro tailwind, add exposure",
        "verdict_bear": "Macro headwind, reduce risk exposure",
        "verdict_neutral": "Neutral, stay diversified",
        "find_uptrend": "Uptrend confirmed",
        "find_macro": "Favorable macro backdrop",
        "find_macd_hist": "MACD histogram positive, momentum turning up",
        "reasoning": """## {name} Analysis for {ticker}

**Macro outlook: {macro}/10**
- Distance from 52-week high: {vs_high:.1f}%
- RSI: {rsi:.1f} {rsi_state}

**Trend strength: {trend}/10**
- MACD: {macd:.2f} {macd_state}
- Price vs SMA20: {sma20_ok}
- Price vs SMA50: {sma50_ok}

**Risk-adjusted: {risk}/10**
- ATR: {atr:.2f}
- ATR/price: {atr_pct}

**Momentum: {momentum}/10**
- Stochastic K: {stoch_k}

**Overall score: {total:.1f}/10**
Macro / risk-parity view: {verdict}
Philosophy: {philosophy}
""",
    },
}
