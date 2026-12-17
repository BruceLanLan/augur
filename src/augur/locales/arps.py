# -*- coding: utf-8 -*-
"""ARPS Crypto/Gold persona text (augur.personas.arps)."""

MESSAGES = {
    "zh": {
        "philosophy": "实际利率|法币贬值|避险需求|链上先行指标",
        "find_macro": "宏观避险需求高，实际利率压力大，黄金/Crypto受益环境",
        "find_momentum": "技术动量强，MACD金叉+价格在均线上方",
        "find_momentum_partial": "技术动量强：{conds}",
        "fund_find_momentum_partial": "{reading}：技术动量强：{conds}",
        "cond_macd_golden": "MACD金叉",
        "cond_above_sma20": "价格在20日均线上方",
        "cond_above_sma50": "价格在50日均线上方",
        "cond_rsi_healthy": "RSI {rsi:.0f} 处于健康上行区间",
        "cond_hist_pos": "MACD柱为正",
        "cond_sep": "、",
        "risk_liquidity": "市值偏小或波动率极高，流动性风险不可忽视",
        "risk_beta": "Beta={beta:.2f}，与风险资产高度相关，避险属性弱",
        "beta_low": "✓ 低相关",
        "beta_risk": "⚠️ 风险资产属性",
        "hedge_high": "✓ 避险需求高环境",
        "hedge_normal": "⚠️ 避险需求一般",
        "indep_yes": "（接近独立资产类别）",
        "indep_no": "（与权益相关性高）",
        "macd_golden": "金叉 ✓",
        "macd_dead": "死叉 ✗",
        "mcap_ok": "✓ 充足",
        "mcap_low": "⚠️ 偏低",
        "verdict_bull": "适合配置，避险+动量双确认",
        "verdict_bear": "需谨慎，流动性或宏观支撑不足",
        "verdict_neutral": "中性，等待更清晰信号",
        "reasoning": """## {name} Analysis for {ticker}

**宏观背景(实际利率代理): {macro}/10**
- Beta: {beta} {beta_tag}
- 波动率(IV代理): {iv}
- {hedge_tag}

**相对估值(独立性): {rel_val}/10**
- Beta: {beta} {indep_tag}

**动量信号: {momentum}/10**
- MACD: {macd_tag}
- RSI: {rsi:.1f}
- 价格 vs SMA20: {sma20_ok}
- 价格 vs SMA50: {sma50_ok}

**流动性风险: {liquidity}/10**
- 市值: {mcap} {mcap_tag}
- 波动率: {iv}

**综合评分: {total:.1f}/10**
ARPS结论：{verdict}
""",
        "fund_find_momentum": "{reading}：技术动量强，MACD金叉且价格在短中期均线上方",
        "fund_risk_momentum": "{reading}：技术动量弱，MACD死叉且价格在短中期均线下方",
        "fund_find_trend": "{reading}：价格在200日均线上方，长期趋势向上",
        "fund_risk_trend": "{reading}：价格在200日均线下方，长期趋势向下",
        "fund_risk_vol": "{reading}：20日波动率 {vol:.1f}%，极高波动",
        "fund_risk_liquidity": "{reading}：规模小、成交清淡或价差偏宽，流动性风险不可忽视",
        "fund_neutral": "{reading}：动量与趋势信号中性",
        "unknown": "未知",
        "fund_verdict_bull": "趋势配置条件具备",
        "fund_verdict_bear": "趋势或流动性不支持配置",
        "fund_basis_fund": "依据：仅技术指标、市场状态与 ETF 画像；不使用公司市值，基金数据无 beta，不做避险属性判断。",
        "fund_basis_index": "依据：仅技术指标与市场状态；指数没有公司财报，公司规则不适用。",
        "fund_basis_equity_technical": "依据：仅技术指标与市场状态；当天没有可核对的时点财报，公司规则不适用。",
        "fund_basis_crypto": "依据：仅技术指标与市场状态；加密资产没有公司财报，公司规则不适用。",
        "fund_reasoning": """## {name} {reading_title} for {ticker}


**动量信号: {momentum}/10**
- MACD: {macd_tag}，RSI: {rsi:.1f}
- 价格 vs SMA20: {sma20_ok}，价格 vs SMA50: {sma50_ok}

**长期趋势: {long_trend}/10**
- 价格 vs SMA200: {sma200_ok}，SMA50 vs SMA200: {cross_ok}

**波动率环境: {vol_regime}/10**
- 20日波动率: {vol_pct:.1f}%

**{asset}流动性: {liquidity}/10**
- 规模: {aum}，日均成交额: {dv}，买卖价差: {spread}

**{reading}评分: {score:.1f}/10**
ARPS结论：{verdict}
{basis}
""",
    },
    "en": {
        "philosophy": "Real interest rates|Fiat debasement|Safe-haven demand|On-chain leading indicators",
        "find_macro": "Strong safe-haven demand and real-rate pressure: a supportive backdrop for gold/crypto",
        "find_momentum": "Strong technical momentum: MACD golden cross with price above its moving averages",
        "find_momentum_partial": "Strong technical momentum: {conds}",
        "fund_find_momentum_partial": "{reading}: strong technical momentum: {conds}",
        "cond_macd_golden": "MACD golden cross",
        "cond_above_sma20": "price above its 20-day average",
        "cond_above_sma50": "price above its 50-day average",
        "cond_rsi_healthy": "RSI {rsi:.0f} in the healthy rising range",
        "cond_hist_pos": "MACD histogram positive",
        "cond_sep": ", ",
        "risk_liquidity": "Small market cap or extreme volatility: liquidity risk is material",
        "risk_beta": "Beta={beta:.2f}: highly correlated with risk assets, weak safe-haven profile",
        "beta_low": "✓ low correlation",
        "beta_risk": "⚠️ risk-asset behavior",
        "hedge_high": "✓ strong safe-haven demand",
        "hedge_normal": "⚠️ ordinary safe-haven demand",
        "indep_yes": "(close to an independent asset class)",
        "indep_no": "(highly correlated with equities)",
        "macd_golden": "golden cross ✓",
        "macd_dead": "death cross ✗",
        "mcap_ok": "✓ ample",
        "mcap_low": "⚠️ low",
        "verdict_bull": "Suitable to allocate: safe-haven demand and momentum both confirm",
        "verdict_bear": "Be cautious: insufficient liquidity or macro support",
        "verdict_neutral": "Neutral, wait for a clearer signal",
        "reasoning": """## {name} Analysis for {ticker}

**Macro backdrop (real-rate proxy): {macro}/10**
- Beta: {beta} {beta_tag}
- Volatility (IV proxy): {iv}
- {hedge_tag}

**Relative valuation (independence): {rel_val}/10**
- Beta: {beta} {indep_tag}

**Momentum: {momentum}/10**
- MACD: {macd_tag}
- RSI: {rsi:.1f}
- Price vs SMA20: {sma20_ok}
- Price vs SMA50: {sma50_ok}

**Liquidity risk: {liquidity}/10**
- Market cap: {mcap} {mcap_tag}
- Volatility: {iv}

**Overall score: {total:.1f}/10**
ARPS verdict: {verdict}
""",
        "fund_find_momentum": "{reading}: strong technical momentum, MACD golden cross with price above its short- and medium-term averages",
        "fund_risk_momentum": "{reading}: weak technical momentum, MACD death cross with price below its short- and medium-term averages",
        "fund_find_trend": "{reading}: price above the 200-day average, long-term trend up",
        "fund_risk_trend": "{reading}: price below the 200-day average, long-term trend down",
        "fund_risk_vol": "{reading}: 20-day volatility {vol:.1f}%, extremely high",
        "fund_risk_liquidity": "{reading}: small AUM, thin trading or wide spread; liquidity risk is material",
        "fund_neutral": "{reading}: momentum and trend signals are neutral",
        "unknown": "unknown",
        "fund_verdict_bull": "Conditions support a trend allocation",
        "fund_verdict_bear": "Trend or liquidity does not support an allocation",
        "fund_basis_fund": "Basis: technical indicators, market state and the ETF profile only; company market cap is not used, and fund data has no beta, so no safe-haven judgement is made.",
        "fund_basis_index": "Basis: technical indicators and market state only; an index has no company financials, so company rules do not apply.",
        "fund_basis_equity_technical": "Basis: technical indicators and market state only; no point-in-time filings were public that day, so company rules do not apply.",
        "fund_basis_crypto": "Basis: technical indicators and market state only; a crypto asset has no company financials, so company rules do not apply.",
        "fund_reasoning": """## {name} {reading_title} for {ticker}


**Momentum: {momentum}/10**
- MACD: {macd_tag}, RSI: {rsi:.1f}
- Price vs SMA20: {sma20_ok}, Price vs SMA50: {sma50_ok}

**Long-term trend: {long_trend}/10**
- Price vs SMA200: {sma200_ok}, SMA50 vs SMA200: {cross_ok}

**Volatility regime: {vol_regime}/10**
- 20-day volatility: {vol_pct:.1f}%

**{asset} liquidity: {liquidity}/10**
- AUM: {aum}, avg daily dollar volume: {dv}, bid-ask spread: {spread}

**{reading} score: {score:.1f}/10**
ARPS verdict: {verdict}
{basis}
""",
    },
}
