# -*- coding: utf-8 -*-
"""Dayu (BTCdayu) persona text (augur.personas.dayu)."""

MESSAGES = {
    "zh": {
        "name": "大宇 (BTCdayu)",
        "philosophy": "看准+重仓|信息优势|情绪判断|稳定币研究|三线程理论",
        "momentum_ok": "✓ 健康动量",
        "momentum_weak": "✗ 动量偏弱",
        "info_strong": "优势明显",
        "info_weak": "信息不足",
        "decide_go": "看准",
        "decide_wait": "观望",
        "mind_heavy": "可重仓",
        "mind_light": "轻仓参与",
        "find_momentum": "动量强劲(RSI={rsi:.0f}, 涨跌{chg:+.1f}%)",
        "find_info_edge": "信息差空间大：低机构覆盖/高增长/小市值",
        "find_conviction": "🏆 看准+重仓信号：动量强且风险可控，适合重点参与",
        "risk_vol": "⚠️ 超高波动({vol:.0f}%)，大宇建议：只拿归零不心痛的小仓位",
        "risk_chase": "🔥 追高风险警告：动量极高但回撤/波动过大",
        "risk_drawdown": "📉 回撤已达{dd:.0f}%，大宇原则：不抄底，等右侧确认",
        "risk_overheat": "🔄 全员看多/RSI过热 → 大宇逆向思维：分批止盈",
        "risk_no_volume": "缺少成交量数据 — 大宇无法判断动量真实性",
        "reasoning": """## {name} Analysis for {ticker}

**动量+情绪: {momentum:.1f}/10**
- 涨跌幅: {change} | RSI: {rsi} | 市值: {mc}
- {momentum_flag}

**信息优势: {info:.1f}/10**
- PE: {pe} | 营收增速: {rev_growth}
- 机构持股: {inst}

**仓位风险: {risk:.1f}/10**
- 20日波动: {vol}
- 最大回撤: {max_dd}
- 建议高风险仓位: ≤{pos}%（大宇10%原则）

**叙事时机: {narrative:.1f}/10**
**币圈估值: {crypto_val:.1f}/10**
**稳定币信号: {stablecoin:.1f}/10**

**综合评分: {total:.1f}/10**
**三线程建议:**
- 🌀 信息轮: {info_wheel}
- ⚙️ 决策轮: {decision_wheel}
- ❤️ 心态轮: {mind_wheel}

投资哲学：看准+重仓 · 信息优势 · 情绪判断
""",
    },
    "en": {
        "name": "Dayu (BTCdayu)",
        "philosophy": ("High conviction, heavy position|Information edge|Sentiment reading"
                       "|Stablecoin research|Three-thread theory"),
        "momentum_ok": "✓ healthy momentum",
        "momentum_weak": "✗ weak momentum",
        "info_strong": "clear edge",
        "info_weak": "insufficient information",
        "decide_go": "conviction",
        "decide_wait": "wait and see",
        "mind_heavy": "can size up",
        "mind_light": "small position only",
        "find_momentum": "Strong momentum (RSI={rsi:.0f}, change {chg:+.1f}%)",
        "find_info_edge": "Large information gap: low institutional coverage / high growth / small cap",
        "find_conviction": "🏆 Conviction + heavy-position signal: strong momentum with controlled risk, worth a focused position",
        "risk_vol": "⚠️ Extreme volatility ({vol:.0f}%); Dayu's rule: only a small position you can afford to lose entirely",
        "risk_chase": "🔥 Chasing warning: momentum is extreme but drawdown/volatility is too high",
        "risk_drawdown": "📉 Drawdown has reached {dd:.0f}%; Dayu's rule: don't bottom-fish, wait for right-side confirmation",
        "risk_overheat": "🔄 Everyone is bullish / RSI overheated -> Dayu's contrarian move: take profits in stages",
        "risk_no_volume": "Missing volume data - Dayu cannot judge whether the momentum is real",
        "reasoning": """## {name} Analysis for {ticker}

**Momentum + sentiment: {momentum:.1f}/10**
- Change: {change} | RSI: {rsi} | Market cap: {mc}
- {momentum_flag}

**Information edge: {info:.1f}/10**
- PE: {pe} | Revenue growth: {rev_growth}
- Institutional ownership: {inst}

**Position risk: {risk:.1f}/10**
- 20-day volatility: {vol}
- Max drawdown: {max_dd}
- Suggested high-risk allocation: <={pos}% (Dayu's 10% rule)

**Narrative timing: {narrative:.1f}/10**
**Crypto-style valuation: {crypto_val:.1f}/10**
**Stablecoin signal: {stablecoin:.1f}/10**

**Overall score: {total:.1f}/10**
**Three-thread view:**
- 🌀 Information: {info_wheel}
- ⚙️ Decision: {decision_wheel}
- ❤️ Mindset: {mind_wheel}

Philosophy: High conviction, heavy position · Information edge · Sentiment reading
""",
    },
}
