# -*- coding: utf-8 -*-
"""Howard Marks persona text (augur.personas.marks)."""

MESSAGES = {
    "zh": {
        "philosophy": "情绪钟摆|二阶思维|风险定价|困境资产",
        "find_fear": "情绪钟摆偏向恐惧端，历史上的买入良机",
        "find_risk_premium": "风险溢价偏高，市场高估了风险",
        "risk_greed": "情绪钟摆偏向贪婪端，风险未被充分定价",
        "risk_pe": "PE={pe:.1f}偏高，二阶思维提示当心过度乐观",
        "pe_fear": "（恐惧端）",
        "pe_greed": "（贪婪端）",
        "pe_neutral": "（中性）",
        "pe_na": "（PE缺失或为负，不作判断）",
        "risk_danger": "⚠️ 低恐慌+高估值=危险",
        "risk_ok": "✓ 风险溢价合理",
        "verdict_bull": "恐惧端 — 买入区间",
        "verdict_bear": "贪婪端 — 谨慎",
        "verdict_neutral": "中性区间",
        "reasoning": """## {name} Analysis for {ticker}

**情绪钟摆位置: {pendulum}/10**
- PE: {pe:.1f} vs 全市场参考PE {hist_pe}（固定参考值，非本股历史）{pe_tag}
- RSI: {rsi:.1f}

**风险定价: {risk_pricing}/10**
- 波动率代理(IV): {vol_pct:.1f}%
- {risk_tag}

**二阶思维: {second}/10**
- 空头比例: {short_pct:.1f}%
- 机构持股: {inst}
- 距52周高点: {from_high:.1f}%

**困境折价: {distressed}/10**
- P/B: {pb:.2f}
- ROE: {roe_pct:.1f}%

**综合评分: {total:.1f}/10**
钟摆判断：{verdict}
""",
        "where_range": "距52周高点 {dd:.1f}%，RSI {rsi:.0f}",
        "where_rsi": "RSI {rsi:.0f}",
        "fund_find_fear": "{reading}：钟摆偏恐惧端（{where}），逆向看是建设性的",
        "fund_find_vol": "{reading}：20日波动率 {vol:.1f}%，恐慌已计入价格",
        "fund_find_discount": "{reading}：折价 {premium:+.2f}%，市场在低于净值抛售",
        "fund_risk_greed": "{reading}：钟摆偏贪婪端（{where}）",
        "fund_risk_complacent": "{reading}：波动率仅 {vol:.1f}% 且贴近高点，风险可能被低估",
        "fund_risk_premium": "{reading}：溢价 {premium:+.2f}%，买入价高于净值",
        "fund_risk_fee": "{reading}：费率 {er:.2f}%，长期侵蚀回报",
        "fund_neutral": "{reading}：钟摆在中间区域，无明显恐惧或贪婪",
        "unknown": "未知",
        "fund_verdict_bull": "恐惧端 — 逆向买入区间",
        "fund_basis_fund": "依据：仅技术指标、市场状态与 ETF 画像；公司估值规则（PE/PB/ROE）不用于基金。",
        "fund_basis_index": "依据：仅技术指标与市场状态；指数没有公司财报，公司规则不适用。",
        "fund_basis_equity_technical": "依据：仅技术指标与市场状态；当天没有可核对的时点财报，公司规则不适用。",
        "fund_basis_crypto": "依据：仅技术指标与市场状态；加密资产没有公司财报，公司规则不适用。",
        "fund_reasoning": """## {name} {reading_title} for {ticker}


**情绪钟摆: {pendulum}/10**
- 距52周高点: {drawdown}
- RSI: {rsi:.1f}

**风险定价: {risk_pricing}/10**
- 20日波动率: {vol_pct:.1f}%

**二阶思维: {second}/10**
- 溢价/折价: {premium}
- 相对200日均线: {sma200_dev:+.1f}%

**{reading}评分: {score:.1f}/10**
钟摆判断：{verdict}
{basis}
""",
    },
    "en": {
        "philosophy": "Sentiment pendulum|Second-level thinking|Pricing of risk|Distressed assets",
        "find_fear": "Sentiment pendulum leans toward fear: historically a good time to buy",
        "find_risk_premium": "Risk premium is elevated: the market is overpricing risk",
        "risk_greed": "Sentiment pendulum leans toward greed: risk is not adequately priced",
        "risk_pe": "PE={pe:.1f} is high: second-level thinking warns against excess optimism",
        "pe_fear": "(fear end)",
        "pe_greed": "(greed end)",
        "pe_neutral": "(neutral)",
        "pe_na": "(PE missing or negative; no reading)",
        "risk_danger": "⚠️ low fear + high valuation = danger",
        "risk_ok": "✓ risk premium reasonable",
        "verdict_bull": "fear end - buying zone",
        "verdict_bear": "greed end - be cautious",
        "verdict_neutral": "neutral zone",
        "reasoning": """## {name} Analysis for {ticker}

**Pendulum position: {pendulum}/10**
- PE: {pe:.1f} vs market reference PE {hist_pe} (a fixed stand-in, not this stock's history) {pe_tag}
- RSI: {rsi:.1f}

**Pricing of risk: {risk_pricing}/10**
- Volatility proxy (IV): {vol_pct:.1f}%
- {risk_tag}

**Second-level thinking: {second}/10**
- Short interest: {short_pct:.1f}%
- Institutional ownership: {inst}
- From 52-week high: {from_high:.1f}%

**Distressed discount: {distressed}/10**
- P/B: {pb:.2f}
- ROE: {roe_pct:.1f}%

**Overall score: {total:.1f}/10**
Pendulum call: {verdict}
""",
        "where_range": "{dd:.1f}% from 52-week high, RSI {rsi:.0f}",
        "where_rsi": "RSI {rsi:.0f}",
        "fund_find_fear": "{reading}: pendulum leans toward fear ({where}); constructive for a contrarian",
        "fund_find_vol": "{reading}: 20-day volatility {vol:.1f}%, fear is already priced in",
        "fund_find_discount": "{reading}: discount {premium:+.2f}%, the market is selling below NAV",
        "fund_risk_greed": "{reading}: pendulum leans toward greed ({where})",
        "fund_risk_complacent": "{reading}: volatility only {vol:.1f}% near the highs; risk may be underpriced",
        "fund_risk_premium": "{reading}: premium {premium:+.2f}%, buying above NAV",
        "fund_risk_fee": "{reading}: expense ratio {er:.2f}%, erodes long-term returns",
        "fund_neutral": "{reading}: pendulum in the middle, no clear fear or greed",
        "unknown": "unknown",
        "fund_verdict_bull": "fear end - contrarian buying zone",
        "fund_basis_fund": "Basis: technical indicators, market state and the ETF profile only; company valuation rules (PE/PB/ROE) are not applied to funds.",
        "fund_basis_index": "Basis: technical indicators and market state only; an index has no company financials, so company rules do not apply.",
        "fund_basis_equity_technical": "Basis: technical indicators and market state only; no point-in-time filings were public that day, so company rules do not apply.",
        "fund_basis_crypto": "Basis: technical indicators and market state only; a crypto asset has no company financials, so company rules do not apply.",
        "fund_reasoning": """## {name} {reading_title} for {ticker}


**Sentiment pendulum: {pendulum}/10**
- From 52-week high: {drawdown}
- RSI: {rsi:.1f}

**Pricing of risk: {risk_pricing}/10**
- 20-day volatility: {vol_pct:.1f}%

**Second-level thinking: {second}/10**
- Premium/discount: {premium}
- vs 200-day average: {sma200_dev:+.1f}%

**{reading} score: {score:.1f}/10**
Pendulum call: {verdict}
{basis}
""",
    },
}
