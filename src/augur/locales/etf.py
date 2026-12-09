# -*- coding: utf-8 -*-
"""ETF health-check findings (augur.etf.assess_etf / unchecked_items)."""

MESSAGES = {
    "zh": {
        "er_very_high": "费率很高：{er:.2f}%（> {limit:.2f}%）",
        "er_high": "费率偏高：{er:.2f}%（> {limit:.2f}%）",
        "aum_small": "规模过小：${aum_m:.1f}M（< $50M），有清盘风险",
        "premium_large": "溢价偏大：{prem:+.2f}%（|溢价| > {limit:.0f}%）{note}",
        "discount_large": "折价偏大：{prem:+.2f}%（|溢价| > {limit:.0f}%）{note}",
        "nav_date_inferred": "（净值日期为推断）",
        "top10_concentrated": "持仓集中：前十大占 {top10:.1f}%（> {limit:.0f}%）",
        "spread_wide": "买卖价差偏宽：{spread:.2f}%（> {limit:.1f}%）",
        "persistent_premium": "持续溢价：{days:.0f} 个交易日中有 {above:.0f} 天 |溢价| > {limit:.0f}%（{span}，均值 {mean:+.2f}%）",
        "persistent_discount": "持续折价：{days:.0f} 个交易日中有 {above:.0f} 天 |溢价| > {limit:.0f}%（{span}，均值 {mean:+.2f}%）",
        "label_expense_ratio": "费率",
        "label_aum_usd_bn": "规模",
        "label_premium_pct": "溢价折价",
        "label_top10_weight": "持仓集中度",
        "label_spread_pct": "买卖价差",
    },
    "en": {
        "er_very_high": "Very high expense ratio: {er:.2f}% (> {limit:.2f}%)",
        "er_high": "High expense ratio: {er:.2f}% (> {limit:.2f}%)",
        "aum_small": "Small fund: ${aum_m:.1f}M (< $50M), closure risk",
        "premium_large": "Large premium: {prem:+.2f}% (|premium| > {limit:.0f}%){note}",
        "discount_large": "Large discount: {prem:+.2f}% (|premium| > {limit:.0f}%){note}",
        "nav_date_inferred": " (NAV date inferred)",
        "top10_concentrated": "Concentrated: top 10 holdings are {top10:.1f}% (> {limit:.0f}%)",
        "spread_wide": "Wide bid/ask spread: {spread:.2f}% (> {limit:.1f}%)",
        "persistent_premium": "Persistent premium: |premium| > {limit:.0f}% on {above:.0f} of {days:.0f} sessions ({span}, mean {mean:+.2f}%)",
        "persistent_discount": "Persistent discount: |premium| > {limit:.0f}% on {above:.0f} of {days:.0f} sessions ({span}, mean {mean:+.2f}%)",
        "label_expense_ratio": "expense ratio",
        "label_aum_usd_bn": "AUM",
        "label_premium_pct": "premium/discount",
        "label_top10_weight": "concentration",
        "label_spread_pct": "bid/ask spread",
    },
}
