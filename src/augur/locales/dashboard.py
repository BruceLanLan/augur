# -*- coding: utf-8 -*-
"""Dashboard server-side text: messages and labels in JSON responses and
server-rendered persona cards (src/dashboard/routes). The language comes from
``dashboard.deps.request_lang``."""

MESSAGES = {
    "zh": {
        # persona cards (routes/personas.py _persona_meta)
        "country_china": "\U0001f1e8\U0001f1f3 中国",
        "weight_equal": "均等",
        "status_registered": "已注册",
        "default_quote": "投资，就是投未来。",
        "deleted": "已删除",
        # notifications (v15.1): legacy settings file still on disk
        "notifications_legacy_file": "发现旧版通知配置文件（安装目录下的 config/notifications.yaml，可能含 bot token）。设置已复制到数据目录，请删除旧文件；具体路径见服务日志。",
        # watchlist
        "watchlist_read_failed": "自选股文件读取失败: {error}",
        "no_write_permission": "无写入权限: {error}",
        "watchlist_write_failed": "写入自选股失败: {error}",
        "watchlist_add_failed": "添加自选股失败: {error}",
        "watchlist_removed": "已从自选股移除",
        "watchlist_empty": "自选股列表为空",
        # history
        "history_read_failed": "历史记录读取失败: {error}",
        "history_clear_failed": "清除历史记录失败: {error}",
        "history_cleared": "已清除 {count} 条记录",
        # compare / debate
        "need_2_to_5": "需要2-5个投资人",
        # optimizer / portfolio risk (v15: no invented returns)
        "optimize_no_data": "取不到行情数据，无法优化：{tickers}。不会用编造的收益率代替。",
        "optimize_short_overlap": "这些股票共同的交易日只有 {days} 天（至少需要 {need} 天），无法估计收益和协方差。",
        "portfolio_risk_no_data": "取不到行情数据，无法计算风险分解：{tickers}。不会用编造的收益率代替。",
        "valuation_rate_le_growth": "折现率（{rate}）必须大于永续增长率（{growth}），否则终值无意义。",
        "valuation_bad_shares": "股本必须为正数。",
        "valuation_net_debt_fcfe": "net_debt 只适用于 method=fcff。FCFE（默认）由自由现金流（经营现金流 − 资本开支，已付利息）直接得到股权价值，不再扣减净负债。",
        "valuation_bad_years": "第一阶段年数至少为 1。",
        "need_2_to_4": "需要2-4个投资人",
        "duplicate_personas": "投资人不能重复",
        "debate_reply_prefix": "[对前者观点的回应] ",
        "debate_bullish": "辩论结束: {n}/{total} 位投资人看多 {ticker}。",
        "debate_bearish": "辩论结束: {n}/{total} 位投资人看空 {ticker}。",
        "debate_split": "辩论结束: 投资人对 {ticker} 分歧较大，建议多维度分析。",
        "committee_default_question": "分析 {ticker}",
        # chat
        "chat_empty": "消息不能为空",
        "chat_too_long": "消息过长（最多2000字符）",
        "chat_unavailable": "聊天服务暂时不可用: {error}",
        # /api/datasources coverage labels
        "ds_cov_yfinance": "行情+基本面+技术指标",
        "ds_cov_finnhub": "基本面+分析师评级",
        "ds_cov_alphavantage": "基本面 OVERVIEW",
        "ds_cov_stooq_retired": "已退役（端点 404）",
    },
    "en": {
        "country_china": "\U0001f1e8\U0001f1f3 China",
        "weight_equal": "Equal",
        "status_registered": "Registered",
        "default_quote": "To invest is to invest in the future.",
        "deleted": "Deleted",
        # notifications (v15.1): legacy settings file still on disk
        "notifications_legacy_file": "An old notification settings file was found (config/notifications.yaml in the install directory; it may contain bot tokens). The settings were copied to the data directory; please delete the old file. The server log shows its path.",
        "watchlist_read_failed": "Could not read the watchlist file: {error}",
        "no_write_permission": "No write permission: {error}",
        "watchlist_write_failed": "Could not write the watchlist: {error}",
        "watchlist_add_failed": "Could not add to the watchlist: {error}",
        "watchlist_removed": "Removed from the watchlist",
        "watchlist_empty": "The watchlist is empty",
        "history_read_failed": "Could not read history: {error}",
        "history_clear_failed": "Could not clear history: {error}",
        "history_cleared": "Cleared {count} records",
        "need_2_to_5": "Choose 2-5 masters",
        # optimizer / portfolio risk (v15: no invented returns)
        "optimize_no_data": "No market data, cannot optimize: {tickers}. Returns are never invented to fill the gap.",
        "optimize_short_overlap": "These tickers share only {days} trading days (need at least {need}); returns and covariance cannot be estimated.",
        "portfolio_risk_no_data": "No market data, cannot decompose risk: {tickers}. Returns are never invented to fill the gap.",
        "valuation_rate_le_growth": "Discount rate ({rate}) must be greater than terminal growth ({growth}); the terminal value is meaningless otherwise.",
        "valuation_bad_shares": "Shares outstanding must be positive.",
        "valuation_net_debt_fcfe": "net_debt applies only to method=fcff. FCFE (the default) values equity directly from free cash flow (operating cash flow - capex, after interest), so debt is not subtracted again.",
        "valuation_bad_years": "Stage-1 years must be at least 1.",
        "need_2_to_4": "Choose 2-4 masters",
        "duplicate_personas": "Each master can only be chosen once",
        "debate_reply_prefix": "[Responding to the previous view] ",
        "debate_bullish": "Debate over: {n}/{total} masters are bullish on {ticker}.",
        "debate_bearish": "Debate over: {n}/{total} masters are bearish on {ticker}.",
        "debate_split": "Debate over: the masters are split on {ticker}; look at it from several angles.",
        "committee_default_question": "Analyze {ticker}",
        "chat_empty": "The message cannot be empty",
        "chat_too_long": "The message is too long (2000 characters max)",
        "chat_unavailable": "The chat service is temporarily unavailable: {error}",
        "ds_cov_yfinance": "Quotes + fundamentals + technicals",
        "ds_cov_finnhub": "Fundamentals + analyst ratings",
        "ds_cov_alphavantage": "Fundamentals (OVERVIEW)",
        "ds_cov_stooq_retired": "Retired (endpoint answers 404)",
    },
}
