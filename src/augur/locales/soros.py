# -*- coding: utf-8 -*-
"""George Soros persona text (augur.personas.soros)."""

MESSAGES = {
    "zh": {
        "philosophy": "反身性|市场偏见|趋势加速|自我颠覆",
        "find_growth": "收入增速{rev:.0f}%，趋势强化阶段",
        "risk_rsi": "RSI={rsi:.0f}，超买信号，趋势自我颠覆风险",
        "find_pe": "PE={pe:.1f}，市场乐观偏见强烈，反身性趋势形成中",
        "pe_bias": "（高估值=强烈偏见）",
        "rev_reinforcing": "✓ 强化中",
        "macd_golden": "金叉",
        "macd_dead": "死叉",
        "rsi_overbought": "⚠️ 超买",
        "rsi_oversold": "⚠️ 超卖",
        "rsi_neutral": "中性",
        "verdict_bull": "趋势仍在自我强化",
        "verdict_bear": "接近自我颠覆拐点",
        "verdict_neutral": "趋势中性",
        "reasoning": """## {name} Analysis for {ticker}

**市场偏见强度: {bias:.1f}/10**
- PE: {pe:.1f} {pe_tag}
- 20日波动率: {vol_pct:.1f}%

**趋势强化阶段: {reinforce:.1f}/10**
- 收入增速: {rev_pct:.1f}% {rev_tag}
- MACD: {macd_tag}

**拐点条件: {inflection:.1f}/10**
- RSI: {rsi:.1f} {rsi_tag}
- 距52周高点: {from_high:.1f}%

**流动性条件: {liquidity:.1f}/10**
- 市值: {mcap}
- Beta: {beta}

**退出信号: {exit:.1f}/10**
- MACD柱: {hist:.3f}

**综合评分: {total:.1f}/10**
反身性判断：{verdict}
""",
        "fund_find_trend_up": "{reading}：价格在50/200日均线上方且均线多头排列，趋势在自我强化",
        "fund_risk_trend_down": "{reading}：价格在50/200日均线下方且均线空头排列，下行趋势在自我强化",
        "fund_risk_trend_weak": "{reading}：价格跌破中长期均线或MACD死叉，趋势在走弱",
        "fund_risk_accel_down": "{reading}：MACD柱为负且价格在20日均线下方，下行动能在加速",
        "fund_find_accel_up": "{reading}：MACD柱为正且价格在20日均线上方，上行动能在加速",
        "fund_risk_rsi": "{reading}：RSI={rsi:.0f}，超买，趋势有自我颠覆风险",
        "fund_find_rsi": "{reading}：RSI={rsi:.0f}，超卖，悲观偏见可能过度",
        "fund_risk_premium": "{reading}：溢价 {premium:+.2f}%，人群在高于净值追入",
        "fund_mixed": "{reading}：趋势信号混杂，未见明确的自我强化",
        "unknown": "未知",
        "fund_verdict_bear": "趋势向下或接近自我颠覆",
        "ma_bull": "多头排列",
        "ma_bear": "空头排列",
        "fund_basis_fund": "依据：仅技术指标、市场状态与 ETF 画像；公司规则（PE、收入增速、市值）不用于基金。",
        "fund_basis_index": "依据：仅技术指标与市场状态；指数没有公司财报，公司规则不适用。",
        "fund_basis_equity_technical": "依据：仅技术指标与市场状态；当天没有可核对的时点财报，公司规则不适用。",
        "fund_basis_crypto": "依据：仅技术指标与市场状态；加密资产没有公司财报，公司规则不适用。",
        "fund_reasoning": """## {name} {reading_title} for {ticker}


**趋势强化: {trend}/10**
- 价格 vs SMA50: {sma50_ok}，价格 vs SMA200: {sma200_ok}
- SMA50 vs SMA200: {ma_tag}
- MACD: {macd_tag}

**动能加速: {accel}/10**
- MACD柱: {hist:.3f}

**拐点条件: {inflection}/10**
- RSI: {rsi:.1f}，距52周高点: {from_high:.1f}%

**退出信号: {exit}/10**
- 溢价/折价: {premium}

**{reading}评分: {score:.1f}/10**
反身性判断：{verdict}
{basis}
""",
    },
    "en": {
        "philosophy": "Reflexivity|Market bias|Trend acceleration|Self-defeating reversal",
        "find_growth": "Revenue growth {rev:.0f}%: the trend is in its self-reinforcing phase",
        "risk_rsi": "RSI={rsi:.0f}: overbought, risk of a self-defeating reversal",
        "find_pe": "PE={pe:.1f}: strong optimistic market bias, a reflexive trend is forming",
        "pe_bias": "(high valuation = strong bias)",
        "rev_reinforcing": "✓ reinforcing",
        "macd_golden": "golden cross",
        "macd_dead": "death cross",
        "rsi_overbought": "⚠️ overbought",
        "rsi_oversold": "⚠️ oversold",
        "rsi_neutral": "neutral",
        "verdict_bull": "the trend is still self-reinforcing",
        "verdict_bear": "near a self-defeating turning point",
        "verdict_neutral": "trend neutral",
        "reasoning": """## {name} Analysis for {ticker}

**Market bias strength: {bias:.1f}/10**
- PE: {pe:.1f} {pe_tag}
- 20-day volatility: {vol_pct:.1f}%

**Trend reinforcement: {reinforce:.1f}/10**
- Revenue growth: {rev_pct:.1f}% {rev_tag}
- MACD: {macd_tag}

**Inflection conditions: {inflection:.1f}/10**
- RSI: {rsi:.1f} {rsi_tag}
- From 52-week high: {from_high:.1f}%

**Liquidity conditions: {liquidity:.1f}/10**
- Market cap: {mcap}
- Beta: {beta}

**Exit signal: {exit:.1f}/10**
- MACD histogram: {hist:.3f}

**Overall score: {total:.1f}/10**
Reflexivity call: {verdict}
""",
        "fund_find_trend_up": "{reading}: price above the 50/200-day averages with a bullish alignment; the trend is self-reinforcing",
        "fund_risk_trend_down": "{reading}: price below the 50/200-day averages with a bearish alignment; the downtrend is self-reinforcing",
        "fund_risk_trend_weak": "{reading}: price broke below its medium/long-term averages or MACD crossed down; the trend is weakening",
        "fund_risk_accel_down": "{reading}: negative MACD histogram with price below the 20-day average; downside momentum is accelerating",
        "fund_find_accel_up": "{reading}: positive MACD histogram with price above the 20-day average; upside momentum is accelerating",
        "fund_risk_rsi": "{reading}: RSI={rsi:.0f}, overbought; risk of a self-defeating reversal",
        "fund_find_rsi": "{reading}: RSI={rsi:.0f}, oversold; pessimistic bias may be overdone",
        "fund_risk_premium": "{reading}: premium {premium:+.2f}%, the crowd is buying above NAV",
        "fund_mixed": "{reading}: mixed trend signals, no clear self-reinforcement",
        "unknown": "unknown",
        "fund_verdict_bear": "the trend is down or near a self-defeating reversal",
        "ma_bull": "bullish alignment",
        "ma_bear": "bearish alignment",
        "fund_basis_fund": "Basis: technical indicators, market state and the ETF profile only; company rules (PE, revenue growth, market cap) are not applied to funds.",
        "fund_basis_index": "Basis: technical indicators and market state only; an index has no company financials, so company rules do not apply.",
        "fund_basis_equity_technical": "Basis: technical indicators and market state only; no point-in-time filings were public that day, so company rules do not apply.",
        "fund_basis_crypto": "Basis: technical indicators and market state only; a crypto asset has no company financials, so company rules do not apply.",
        "fund_reasoning": """## {name} {reading_title} for {ticker}


**Trend reinforcement: {trend}/10**
- Price vs SMA50: {sma50_ok}, Price vs SMA200: {sma200_ok}
- SMA50 vs SMA200: {ma_tag}
- MACD: {macd_tag}

**Momentum acceleration: {accel}/10**
- MACD histogram: {hist:.3f}

**Inflection conditions: {inflection}/10**
- RSI: {rsi:.1f}, from 52-week high: {from_high:.1f}%

**Exit signal: {exit}/10**
- Premium/discount: {premium}

**{reading} score: {score:.1f}/10**
Reflexivity call: {verdict}
{basis}
""",
    },
}
