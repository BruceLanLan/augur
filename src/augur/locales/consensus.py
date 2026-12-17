# -*- coding: utf-8 -*-
"""Consensus engine text (augur.consensus.engine)."""

MESSAGES = {
    "zh": {
        "equity_reasoning": "{n} 位大师的共识{regime_note}",
        # v14.5: regime / industry note appended to the consensus reasoning
        # (was English in zh output).
        "regime_note": "；市场环境：{regime}{industry_note}",
        "industry_note": "；行业：{industry}",
        "regime_BULL_LOW_VOL": "牛市低波动",
        "regime_BULL_HIGH_VOL": "牛市高波动",
        "regime_BEAR_LOW_VOL": "熊市低波动",
        "regime_BEAR_HIGH_VOL": "熊市高波动",
        "regime_SIDEWAYS": "震荡市",
        # Keys of augur.consensus.industry_matrix.classify_industry. zh shows
        # these; en keeps the provider's sector string (industry_label).
        "industry_technology": "科技",
        "industry_financial": "金融",
        "industry_healthcare": "医疗健康",
        "industry_consumer": "消费",
        "industry_energy": "能源",
        "industry_industrials": "工业",
        "industry_materials": "原材料",
        "industry_utilities": "公用事业",
        "industry_real_estate": "房地产",
        "industry_communication": "通信服务",
        "industry_china": "中国市场",
        "fund_reasoning": ("基金共识：适用大师 {n} 位的技术/市场读数（{agents}），{n_abstained} 位弃权；"
                           "不含公司基本面，不给仓位{regime_note}"),
        "crypto_reasoning": ("加密资产共识：适用大师 {n} 位的技术/市场读数（{agents}），{n_abstained} 位弃权"
                             "（没有财报，公司规则不适用）；不给仓位{regime_note}"),
        "withheld_reason": "适用大师 {n} 位（少于 {min_n} 位），不输出共识；{n_rules} 位大师的规则不适用于基金",
        "withheld_reason_crypto": "适用大师 {n} 位（少于 {min_n} 位），不输出共识；{n_rules} 位大师的规则不适用于加密资产",
        "index_reasoning": ("指数共识：适用大师 {n} 位的技术/市场读数（{agents}），{n_abstained} 位弃权"
                            "（指数没有公司财报，公司规则不适用）；不给仓位{regime_note}"),
        "withheld_reason_index": "适用大师 {n} 位（少于 {min_n} 位），不输出共识；{n_rules} 位大师的规则不适用于指数",
        "equity_technical_reasoning": ("技术面半面板共识：适用大师 {n} 位的技术/市场读数（{agents}），{n_abstained} 位弃权"
                                       "（当天没有可核对的时点财报，公司规则不适用）；不给仓位{regime_note}"),
        "withheld_reason_equity_technical": ("适用大师 {n} 位（少于 {min_n} 位），不输出共识；"
                                             "{n_rules} 位大师因没有时点财报弃权"),
        "withheld_missing_data": "，{n_missing} 位因技术指标缺失弃权",
        "withheld_no_data": "取不到 {ticker} 的行情数据，不输出共识（大师们面对的是一组全零指标，不构成判断）",
        "withheld_price_only": "{ticker} 只取到报价，没有基本面和价格历史，不输出共识（大师们只能对着一组零值打分）",
        "withheld_no_personas": "没有大师参与 {ticker} 的分析（启用的大师 ID 无一有效），不输出共识",
        "withheld_no_usable_weight": ("{ticker} 没有一位大师的读数可用（全部出错、非有限值，或覆盖率全为 0），"
                                      "无可加权平均的内容，不输出共识"),
        "no_data_title": "{ticker}：没有可用的行情数据",
        "price_only_title": "{ticker}：只取到报价，没有可分析的数据",
        "price_only_error": "只有报价（没有基本面和价格历史），主数据源可能暂时不可用",
        "no_data_detail": "数据源：{source}；原因：{error}",
        "no_data_hint": "请检查代码是否正确（A 股可写 600519 或 600519.SS，港股 0700.HK），或稍后重试；也可以用 --pe/--roe 等参数手动提供指标。",
        "no_data_report": "无法生成报告：取不到可用的行情数据，所以没有可分析的内容。",
    },
    "en": {
        "equity_reasoning": "Consensus from {n} agents{regime_note}",
        "regime_note": " | Regime: {regime}{industry_note}",
        "industry_note": " | Industry: {industry}",
        "regime_BULL_LOW_VOL": "Bull Low Vol",
        "regime_BULL_HIGH_VOL": "Bull High Vol",
        "regime_BEAR_LOW_VOL": "Bear Low Vol",
        "regime_BEAR_HIGH_VOL": "Bear High Vol",
        "regime_SIDEWAYS": "Sideways",
        "industry_technology": "Technology",
        "industry_financial": "Financials",
        "industry_healthcare": "Healthcare",
        "industry_consumer": "Consumer",
        "industry_energy": "Energy",
        "industry_industrials": "Industrials",
        "industry_materials": "Materials",
        "industry_utilities": "Utilities",
        "industry_real_estate": "Real Estate",
        "industry_communication": "Communication Services",
        "industry_china": "China",
        "fund_reasoning": ("Fund consensus: technical/market readings from {n} applicable personas ({agents}), "
                           "{n_abstained} abstained; no company fundamentals, no position sizing{regime_note}"),
        "crypto_reasoning": ("Crypto consensus: technical/market readings from {n} applicable personas "
                             "({agents}), {n_abstained} abstained (no financial statements, company rules do "
                             "not apply); no position sizing{regime_note}"),
        "withheld_reason": ("Only {n} applicable personas (fewer than {min_n}), no consensus given; "
                            "{n_rules} personas' rules do not apply to funds"),
        "withheld_reason_crypto": ("Only {n} applicable personas (fewer than {min_n}), no consensus given; "
                                   "{n_rules} personas' rules do not apply to crypto"),
        "index_reasoning": ("Index consensus: technical/market readings from {n} applicable personas "
                            "({agents}), {n_abstained} abstained (an index has no financial statements, "
                            "company rules do not apply); no position sizing{regime_note}"),
        "withheld_reason_index": ("Only {n} applicable personas (fewer than {min_n}), no consensus given; "
                                  "{n_rules} personas' rules do not apply to an index"),
        "equity_technical_reasoning": ("Technical half-panel consensus: technical/market readings from {n} "
                                       "applicable personas ({agents}), {n_abstained} abstained (no "
                                       "point-in-time filings that day, company rules do not apply); "
                                       "no position sizing{regime_note}"),
        "withheld_reason_equity_technical": ("Only {n} applicable personas (fewer than {min_n}), no consensus "
                                             "given; {n_rules} personas abstained for lack of point-in-time "
                                             "filings"),
        "withheld_missing_data": "; {n_missing} abstained because technical indicators are missing",
        "withheld_no_data": ("No market data could be fetched for {ticker}, so no consensus is given "
                             "(the personas would only be scoring all-zero metrics)"),
        "withheld_price_only": ("Only a price quote could be fetched for {ticker} (no fundamentals, no "
                                "price history), so no consensus is given (the personas would only be "
                                "scoring zeros)"),
        "withheld_no_personas": ("No persona took part in the analysis of {ticker} (none of the "
                                 "enabled persona ids is valid), so no consensus is given"),
        "withheld_no_usable_weight": ("No persona reading for {ticker} carries any weight (all errored, "
                                      "were non-finite, or had zero coverage), so there is nothing to "
                                      "average and no consensus is given"),
        "no_data_title": "{ticker}: no market data available",
        "price_only_title": "{ticker}: only a price quote, nothing to analyse",
        "price_only_error": ("only a price quote (no fundamentals or price history); the main data "
                             "source may be down"),
        "no_data_detail": "Data source: {source}; reason: {error}",
        "no_data_hint": ("Check the ticker (A-shares: 600519 or 600519.SS; Hong Kong: 0700.HK) or try "
                         "again later; you can also pass metrics by hand with --pe/--roe etc."),
        "no_data_report": "No report: no usable market data could be fetched, so there is nothing to analyse.",
    },
}
