# -*- coding: utf-8 -*-
"""Markdown report text (augur.report): headings, labels, verdicts, fund report."""

MESSAGES = {
    "zh": {
        # ---- shared fragments ----
        "list_sep": "、",
        "verdict_join": "",
        "unknown": "未知",
        "date_fmt": "%Y年%m月%d日",
        "paren": "（{text}）",
        "agents_more": " 等{n}位",
        "none_italic": "*无*",
        "agent_colon": "**{name}**：",
        "analysis_date": "> **分析日期**：{date}",
        "data_source": "> **数据来源**：公开市场数据",
        "disclaimer_title": "## 免责声明",
        "metric_header": "| 指标 | 数值 |",
        "row_signal": "| **综合信号** | {signal} |",
        "row_confidence": "| **置信度** | {conf:.0%} |",
        # ---- signals ----
        "sig_bullish": "看多 🟢",
        "sig_neutral": "中性 🟡",
        "sig_bearish": "看空 🔴",
        "sig_error": "错误 ⚠️",
        # ---- grades ----
        "grade_a_plus": "卓越机会",
        "grade_a": "优秀标的",
        "grade_b_plus": "良好（偏积极）",
        "grade_b": "中性（可观察）",
        "grade_c": "中性偏谨慎",
        "grade_d": "谨慎回避",
        "grade_e": "高风险回避",
        # ---- consensus strength ----
        "strength_no_data": "无有效数据",
        "strength_small_sample": "样本不足",
        "strength_high": "高度一致",
        "strength_moderate": "中度共识",
        "strength_divided": "显著分歧",
        # ---- themes (THEME_GROUPS display text) ----
        "theme_value": "价值投资",
        "theme_value_desc": "价值投资视角，关注安全边际、内在价值、护城河与长期持有",
        "theme_value_lens": "估值是否便宜、企业质地是否优秀、是否值得长期持有",
        "theme_growth": "成长投资",
        "theme_growth_desc": "成长投资视角，关注创新驱动、颠覆性技术、行业空间与高增长潜力",
        "theme_growth_lens": "增长的持续性、创新护城河、行业天花板与成长定价",
        "theme_macro": "风险与宏观",
        "theme_macro_desc": "宏观与风险管理视角，关注经济周期、风险溢价、市场情绪与尾部风险",
        "theme_macro_lens": "周期位置、风险收益是否对称、尾部与宏观冲击",
        "theme_quant": "技术与量化",
        "theme_quant_desc": "技术分析与量化视角，关注价格行为、动量、资金流向与统计规律",
        "theme_quant_lens": "趋势与动量、量价结构、资金流与统计边际",
        "theme_other": "其他",
        # ---- AGENT_PHILOSOPHY display text ----
        "philosophy_buffett": "护城河+可预测盈利+FCF",
        "philosophy_graham": "安全边际+净资产折价+低PE",
        "philosophy_munger": "优质企业+合理价格+长期持有",
        "philosophy_duan_yongping": "商业模式+管理层+确定性溢价",
        "philosophy_li_lu": "价值+成长复合+中国市场洞察",
        "philosophy_dan_bin": "时间玫瑰+消费龙头+长坡厚雪",
        "philosophy_zhang_lei": "长期结构性价值+产业链研究+护城河演化",
        "philosophy_cathie_wood": "颠覆性创新+指数型增长+5年愿景",
        "philosophy_fisher": "成长股投资+管理层评估+行业领导力",
        "philosophy_lynch": "PEG选股+生活观察+十倍股猎手",
        "philosophy_aschenbrenner": "AI超级周期+算力增长+技术奇点投资",
        "philosophy_thiel": "垄断型创新+从0到1+逆向思维",
        "philosophy_dalio": "全天候配置+宏观周期+风险平价",
        "philosophy_soros": "反身性理论+宏观趋势+市场情绪博弈",
        "philosophy_marks": "周期意识+风险控制+逆向投资",
        "philosophy_serenity": "波动率管理+尾部风险对冲+系统性风控",
        "philosophy_arps": "技术形态+动量因子+量价分析",
        "philosophy_dayu": "量化模型+资金流向+统计套利",
        # ---- executive summary ----
        "exec_title": "## 投资委员会综合裁决（执行摘要）",
        "rating_card_title": "### 综合评级卡",
        "rating_card_header": "| 维度 | 委员会裁决 |",
        "row_score_grade_card": "| **综合评分** | {score}/10 （评级 {grade} · {label}） |",
        "row_strength": "| **共识强度** | {desc}（{pct:.0%} 大师持多数派观点） |",
        "row_distribution": "| **多空分布** | 🟢看多 {bull} · 🟡中性 {neut} · 🔴看空 {bear}（共 {total} 位有效裁决） |",
        "row_position_card": "| **仓位建议** | {pct:.1f}%（按共识评分与置信度推算） |",
        "row_price": "| **当前价格** | {price} |",
        "row_participants": "| **参与大师** | {n} 位（覆盖价值 / 成长 / 宏观风险 / 技术量化四大流派） |",
        "signal_bar": "**信号分布**：{bar}",
        "one_line_title": "### 一句话裁决",
        "committee_title": "### 委员会综合论述",
        "collective_findings": "**集体共识要点**（按提及大师数排序）：",
        "mentioned_by": "（{n}位提及）",
        "key_findings_label": "**关键发现**：",
        # ---- one-line verdict ----
        "verdict_head": (
            "经18位大师投资委员会综合评议，**{ticker}** 获 **{signal}** "
            "裁决，综合评分 **{score}/10（{grade}级·{label}）**，委员会内部呈"
            "**{strength}**。"
        ),
        "many_schools": "多个流派",
        "risk_school": "风险派",
        "verdict_split_bear": "{bull_part}，{bear_part}，{neut_part}。",
        "verdict_split_neut": "{bull_part}，{rest_part}。",
        # Parts of the two sentences above; ``*_one`` is the form for a count
        # of 1 (identical in Chinese, singular verbs in English).
        "vs_bull": "{n} 位大师（以{themes}为主）看多",
        "vs_bull_one": "{n} 位大师（以{themes}为主）看多",
        "vs_bear": "{n} 位（以{themes}为主）持谨慎态度",
        "vs_bear_one": "{n} 位（以{themes}为主）持谨慎态度",
        "vs_neut": "{n} 位中性观望",
        "vs_neut_one": "{n} 位中性观望",
        "vs_rest_neut": "其余 {n} 位保持中性",
        "vs_rest_neut_one": "其余 {n} 位保持中性",
        "verdict_unanimous": "全部 {bull} 位有效裁决一致看多，分歧极小。",
        "verdict_unanimous_one": "全部 {bull} 位有效裁决一致看多，分歧极小。",
        "verdict_mixed": "看多 {bull} / 中性 {neut} / 看空 {bear}，结论需结合下文分流派逻辑研判。",
        "verdict_top_risk": "委员会最集中的担忧是「{risk}」。",
        # ---- agent table ----
        "agent_table_header": "| 大师 | 流派 | 信号 | 评分 | 置信度 | 投资框架 | 核心一句话 |",
        # ---- theme section ----
        "theme_empty": "*该流派下暂无大师分析结果*",
        "theme_all_failed": "*该流派大师均分析失败，暂无有效评分*",
        "agent_failed": "**{name}**：⚠️ 分析失败 — {reason}",
        "theme_focus": "**关注焦点**：{lens}",
        "theme_consensus": "**流派共识**：🟢看多 {bull} / 🟡中性 {neut} / 🔴看空 {bear} | 平均评分 {avg:.1f}/10",
        "theme_verdict": "**流派裁决**：{verdict}",
        "agent_header": "**{name}** ({signal}, {score:.1f}/10, 置信度 {conf:.0%})",
        "agent_framework": "- **投资框架**：{philosophy}",
        "agent_core_logic": "- **核心逻辑**：{reasoning}",
        "agent_findings": "- **关键发现**：",
        "agent_risks": "- **风险提示**：",
        "tv_none": "本流派暂无有效裁决。",
        "tv_positive_mixed": "本流派整体偏积极，但仍有 {neut} 位保持中性，分歧在于估值与时机。",
        "tv_positive_mixed_one": "本流派整体偏积极，但仍有 {neut} 位保持中性，分歧在于估值与时机。",
        "tv_bull": "本流派内部高度一致看多。",
        "tv_bear": "本流派整体偏谨慎，警示风险大于机会。",
        "tv_split": "本流派内部出现明显对立（{bull} 看多 vs {bear} 看空），是全报告分歧的重要来源。",
        "tv_neutral": "本流派整体中性，倾向观望等待更明确信号。",
        # ---- bull / bear debate ----
        "debate_title": "## 多空辩论",
        "debate_empty": "*暂无有效大师结果，无法生成辩论*",
        "debate_bull_side": "### 🟢 多方论点（最看好的3位大师）",
        "debate_bear_side": "### 🔴 空方论点（最谨慎的3位大师）",
        "debate_cautious_side": "### 🟡 最谨慎方（评分最低的3位大师）",
        "debate_focus_title": "### 辩论焦点",
        "debate_focus": (
            "多方旗手 **{bull}**（{bull_score:.1f}/10）与"
            "谨慎方代表 **{bear}**（{bear_score:.1f}/10）评分相差 "
            "**{spread:.1f}** 分，分歧本质是「成长/质地溢价」与「估值/周期风险」之间的取舍。"
        ),
        "debate_argument": "- 论据：{text}",
        "debate_risk": "- 风险：{text}",
        # ---- disagreement ----
        "dis_title": "## 分歧焦点",
        "dis_empty": "*暂无有效大师结果，无法生成分歧分析*",
        "dis_consistent": "*当前分析结果高度一致，暂无显著分歧*",
        "camps_title": "### 多空阵营对比",
        "camps_header": "| 阵营 | 大师数量 | 代表人物 | 主导流派/态度 |",
        "multi_dim": "多维度",
        "camp_bull": "| 🟢 看多 | {n} | {rep} | {themes}视角看好 |",
        "camp_bear": "| 🔴 看空 | {n} | {rep} | {themes}视角谨慎 |",
        "camp_neut": "| 🟡 中性 | {n} | {rep} | 观望等待更多信号 |",
        "reasons_title": "### 分歧原因",
        "reason_value_vs_risk": "- **价值派 vs 风控派**：价值投资者认为当前估值具备安全边际，而风控派关注周期位置与尾部事件",
        "reason_growth_vs_cons": "- **成长派 vs 保守派**：成长投资者看好未来增长空间与创新前景，保守派认为估值已充分反映预期",
        "spread_large": (
            "- **评分分歧度（极大）**：最高分 {mx:.1f} vs 最低分 {mn:.1f}，分差达 {spread:.1f} 分"
            "（标准差 {std:.1f}），反映投资理念的根本性差异"
        ),
        "spread_mid": (
            "- **评分分歧度（中度）**：分差 {spread:.1f} 分（标准差 {std:.1f}），"
            "主要来自对估值合理性的不同判断"
        ),
        "spread_small": "- **评分分歧度（较小）**：分差仅 {spread:.1f} 分，各派对内在价值的判断较为接近",
        "reason_generic": "- 各大师基于不同投资框架得出了不同结论，体现了多角度分析的价值",
        "contention_title": "### 最大分歧维度",
        "contention_valuation": (
            "**估值合理性**是当前最大分歧点：乐观阵营认为企业质地/成长足以消化当前估值，"
            "谨慎阵营则认为价格已透支预期、安全边际不足。这一分歧决定了仓位是否应当现在建立。"
        ),
        "contention_timing": (
            "**入场时机**是当前最大分歧点：看多方主张当下即可配置，中性方倾向等待更优价格或更明确的"
            "基本面催化，二者对方向判断一致、仅在时机上存在差异。"
        ),
        "contention_framework": "**投资框架差异**导致评分高度离散，不同流派对同一标的给出了截然不同的定价结论。",
        "contention_execution": "各流派结论较为接近，分歧主要体现在仓位力度与持有周期等执行层面。",
        # ---- financial overview ----
        "trillion": "{v:.2f}万亿",
        "val_high": "估值偏高（成长预期已充分定价）",
        "val_fair_high": "估值合理偏高",
        "val_fair": "估值处于合理区间",
        "val_low": "估值偏低（可能存在价值或价值陷阱）",
        "fin_title": "## 财务概览",
        "fin_valuation_title": "### 估值指标",
        "fin_profitability_title": "### 盈利能力",
        "fin_growth_title": "### 成长性",
        "fin_health_title": "### 财务健康",
        "fin_industry_title": "### 行业定位",
        "lbl_price": "当前价格",
        "lbl_market_cap": "市值",
        "lbl_pe": "市盈率 (PE)",
        "lbl_pb": "市净率 (PB)",
        "lbl_ps": "市销率 (PS)",
        "lbl_gross_margin": "毛利率",
        "lbl_operating_margin": "营业利润率",
        "lbl_revenue_growth": "营收增长率",
        "lbl_earnings_growth": "盈利增长率",
        "lbl_debt_ratio": "负债率",
        "lbl_current_ratio": "流动比率",
        "lbl_fcf": "自由现金流",
        "sector_line": "- **所属板块**：{v}",
        "industry_line": "- **细分行业**：{v}",
        # ---- risk matrix ----
        "rm_title": "## 共识与风险矩阵",
        "rm_strengths_title": "### 共识优势（多位大师认同的亮点）",
        "rm_strengths_header": "| 共识要点 | 提及次数 | 提出者 |",
        "rm_risks_title": "### 风险矩阵（按提及频次排序）",
        "rm_no_risks": "*暂无显著风险提示*",
        "rm_risks_header": "| 风险因素 | 提及次数 | 提出者 |",
        # ---- position ----
        "pos_title": "## 仓位建议",
        "pos_note": "> 以下为 **18位大师加权共识建议**，综合多维度投资框架得出的集体决策，非任何单一投资者观点。",
        "pos_header": "| 项目 | 内容 |",
        "row_score_grade": "| **综合评分** | {score}/10（{grade}级·{label}） |",
        "row_position": "| **建议仓位** | {pct:.1f}% |",
        "row_rationale": "| **仓位逻辑** | {rationale} |",
        "position_title": "### 仓位建议怎么算",
        "position_text": (
            "仓位建议 = 0.5 × 优势 × 置信度，优势 = (共识评分 − 5) / 5，上限 20%；"
            "只在共识看多（评分 ≥ 7）时给出，中性、看空和基金为 0；"
            "市场波动大时再乘风险系数（VIX > 30 乘 0.75，VIX > 35 且 beta > 1.5 乘 0.5）。"
            "这是按评分和置信度缩放的经验规则，不是凯利公式（没有胜率和赔率），也未经样本外验证。"
        ),
        "pos_bull_1": "- 看多信号：建议配置 **{pct:.1f}%** 仓位",
        "pos_bull_2": "- 评分 {score}/10 + 置信度 {conf:.0%} → 风险收益可控",
        "pos_bull_3": "- 建议分批建仓（如 4:3:3），并设置基于基本面恶化的减仓信号",
        "pos_bear_1": "- 看空信号：建议 **不建仓** 或 **减仓**",
        "pos_bear_2": "- 等待更明确的入场信号与安全边际",
        "pos_neut_1": "- 中性信号：建议 **观望**（{pct:.1f}%）",
        "pos_neut_2": "- 等待方向明确（估值回落或基本面催化）后再加仓",
        # ---- ETF profile ----
        "etf_title": "## ETF 概况",
        "lbl_name": "名称",
        "lbl_category": "类别",
        "lbl_aum": "规模",
        "lbl_expense_ratio": "费率",
        "lbl_yield": "分红率",
        "lbl_nav": "净值",
        "lbl_premium": "溢价折价",
        "lbl_top10": "前十大占比",
        "lbl_spread": "买卖价差",
        "lbl_portfolio_pe": "成分股加权 PE",
        "lbl_portfolio_pb": "成分股加权 PB",
        "nav_date_unknown": "日期未知",
        "nav_date_inferred": "{date}，按上一交易日推断",
        "nav_value": "{nav:,.4f}（{date}）",
        "etf_check_title": "### ETF 体检",
        "etf_no_issues": "- 未发现问题",
        "etf_unchecked": "- 未检查（缺数据）：{items}",
        "etf_check_note": "> 体检为确定性清单，不参与打分。",
        # ---- fund report ----
        "fund_title": "# {ticker} 基金分析报告（{asset}）",
        "fund_method": "> **分析方法**：ETF 概况与确定性体检；公司财务类大师对基金弃权",
        "conclusion_title": "## 结论",
        "fund_withheld": (
            "**不输出共识信号**：适用大师 {applicable} 位（至少需要 3 位）。"
            "{no_rules} 位大师的规则基于公司财务，不适用于基金"
        ),
        "fund_withheld_no_data": "；{n} 位因技术指标缺失弃权。",
        "fund_withheld_end": "。",
        "fund_row_signal": "| **综合信号** | {signal}（基金共识） |",
        "fund_row_score": "| **综合评分** | {score}/10 |",
        "fund_basis": (
            "共识依据：{n} 位适用大师的技术与市场读数（等权，按数据覆盖度折算），"
            "不含公司基本面；不写入学习记录。"
        ),
        "fund_no_position": "本报告不提供仓位建议。",
        "fund_applicable_title": "## 适用大师读数（{n} 位）",
        "fund_abstain_rules": "**弃权（规则不适用于基金，{n} 位）**：",
        "fund_abstain_data": "**弃权（技术指标缺失，{n} 位）**：",
        "fund_disclaimer": (
            "本报告由规则化分析框架自动生成，各位大师视角均为受其公开投资理念启发的分析框架，"
            "**不代表任何真实人物的观点**。本分析仅供教育与研究用途，不构成投资建议。"
        ),
        # ---- equity report frame ----
        "invalid_ticker": (
            "# 分析报告错误\n\n"
            "> 输入的股票代码 `{ticker}` 无效。"
            "请提供有效的股票代码（仅限英文字母、数字、点号和连字符，最长15字符）。\n"
        ),
        "report_title": "# {ticker} 深度分析报告",
        "equity_method": "> **分析方法**：18位投资大师共识分析框架（多流派融合的投资委员会决策系统）",
        "scores_title": "## 18位大师评分总表",
        "scores_distribution": "信号分布：🟢 看多 {bull} | 🟡 中性 {neut} | 🔴 看空 {bear}",
        "themes_title": "## 分主题深度分析",
        "themes_intro": "> 下文按价值派 / 成长派 / 宏观风险派 / 技术量化派四大流派，分别呈现各派大师的独立逻辑与投资框架。",
        "equity_disclaimer": (
            "本报告由18位投资大师人格化分析框架自动生成，所述各位大师视角均为受其公开投资理念"
            "启发的分析框架，**不代表任何真实人物对本标的的真实观点**。本分析仅供教育与研究用途，"
            "不构成投资建议。所有投资均有风险，请在做出投资决策前咨询合格的财务顾问。"
        ),
    },
    "en": {
        # ---- shared fragments ----
        "list_sep": ", ",
        "verdict_join": " ",
        "unknown": "Unknown",
        "date_fmt": "%Y-%m-%d",
        "paren": " ({text})",
        "agents_more": " ({n} total)",
        "none_italic": "*None*",
        "agent_colon": "**{name}**:",
        "analysis_date": "> **Analysis date**: {date}",
        "data_source": "> **Data source**: public market data",
        "disclaimer_title": "## Disclaimer",
        "metric_header": "| Metric | Value |",
        "row_signal": "| **Overall Signal** | {signal} |",
        "row_confidence": "| **Confidence** | {conf:.0%} |",
        # ---- signals ----
        "sig_bullish": "Bullish 🟢",
        "sig_neutral": "Neutral 🟡",
        "sig_bearish": "Bearish 🔴",
        "sig_error": "Error ⚠️",
        # ---- grades ----
        "grade_a_plus": "Exceptional opportunity",
        "grade_a": "High-quality name",
        "grade_b_plus": "Good, leaning positive",
        "grade_b": "Neutral, worth watching",
        "grade_c": "Neutral, leaning cautious",
        "grade_d": "Cautious, avoid",
        "grade_e": "High risk, avoid",
        # ---- consensus strength ----
        "strength_no_data": "No valid data",
        "strength_small_sample": "Sample too small",
        "strength_high": "Strong consensus",
        "strength_moderate": "Moderate consensus",
        "strength_divided": "Significant disagreement",
        # ---- themes ----
        "theme_value": "Value Investing",
        "theme_value_desc": "The value lens: margin of safety, intrinsic value, moats and long-term holding",
        "theme_value_lens": "Is the valuation cheap, is the business high quality, is it worth holding for the long term",
        "theme_growth": "Growth Investing",
        "theme_growth_desc": "The growth lens: innovation, disruptive technology, market runway and high-growth potential",
        "theme_growth_lens": "Durability of growth, innovation moats, industry ceiling and how growth is priced",
        "theme_macro": "Risk & Macro",
        "theme_macro_desc": "The macro and risk-management lens: economic cycles, risk premia, market sentiment and tail risk",
        "theme_macro_lens": "Cycle position, whether risk/reward is symmetric, tail and macro shocks",
        "theme_quant": "Technical & Quant",
        "theme_quant_desc": "The technical and quantitative lens: price action, momentum, fund flows and statistical patterns",
        "theme_quant_lens": "Trend and momentum, price-volume structure, fund flows and statistical edge",
        "theme_other": "Other",
        # ---- AGENT_PHILOSOPHY display text ----
        "philosophy_buffett": "Moat + predictable earnings + FCF",
        "philosophy_graham": "Margin of safety + discount to book + low P/E",
        "philosophy_munger": "Great business + fair price + long-term holding",
        "philosophy_duan_yongping": "Business model + management + certainty premium",
        "philosophy_li_lu": "Value + compounding growth + China market insight",
        "philosophy_dan_bin": "Rose of time + consumer leaders + long slope, thick snow",
        "philosophy_zhang_lei": "Long-term structural value + value-chain research + moat evolution",
        "philosophy_cathie_wood": "Disruptive innovation + exponential growth + 5-year vision",
        "philosophy_fisher": "Growth stock investing + management assessment + industry leadership",
        "philosophy_lynch": "PEG stock picking + everyday observation + 10-bagger hunting",
        "philosophy_aschenbrenner": "AI supercycle + compute growth + technological singularity",
        "philosophy_thiel": "Monopoly innovation + zero to one + contrarian thinking",
        "philosophy_dalio": "All Weather allocation + macro cycles + risk parity",
        "philosophy_soros": "Reflexivity + macro trends + market sentiment",
        "philosophy_marks": "Cycle awareness + risk control + contrarian investing",
        "philosophy_serenity": "Volatility management + tail-risk hedging + systemic risk control",
        "philosophy_arps": "Chart patterns + momentum factors + price-volume analysis",
        "philosophy_dayu": "Quant models + fund flows + statistical arbitrage",
        # ---- executive summary ----
        "exec_title": "## Investment Committee Verdict (Executive Summary)",
        "rating_card_title": "### Rating Card",
        "rating_card_header": "| Dimension | Committee Verdict |",
        "row_score_grade_card": "| **Overall Score** | {score}/10 (grade {grade} · {label}) |",
        "row_strength": "| **Consensus Strength** | {desc} ({pct:.0%} of masters hold the majority view) |",
        "row_distribution": "| **Signal Split** | 🟢Bullish {bull} · 🟡Neutral {neut} · 🔴Bearish {bear} ({total} valid verdicts) |",
        "row_position_card": "| **Position Size** | {pct:.1f}% (from consensus score and confidence) |",
        "row_price": "| **Current Price** | {price} |",
        "row_participants": "| **Participating Masters** | {n} (covering four schools: value / growth / macro & risk / technical & quant) |",
        "signal_bar": "**Signal distribution**: {bar}",
        "one_line_title": "### One-Line Verdict",
        "committee_title": "### Committee Discussion",
        "collective_findings": "**Collective consensus points** (sorted by how many masters cite them):",
        "mentioned_by": "(cited by {n})",
        "key_findings_label": "**Key findings**:",
        # ---- one-line verdict ----
        "verdict_head": (
            "After review by the 18-master investment committee, **{ticker}** receives a **{signal}** "
            "verdict with an overall score of **{score}/10 (grade {grade} · {label})**; "
            "committee alignment: **{strength}**."
        ),
        "many_schools": "multiple schools",
        "risk_school": "risk-focused schools",
        "verdict_split_bear": "{bull_part}, {bear_part}, and {neut_part}.",
        "verdict_split_neut": "{bull_part}; {rest_part}.",
        "vs_bull": "{n} masters (mainly {themes}) are bullish",
        "vs_bull_one": "{n} master (mainly {themes}) is bullish",
        "vs_bear": "{n} (mainly {themes}) are cautious",
        "vs_bear_one": "{n} (mainly {themes}) is cautious",
        "vs_neut": "{n} are neutral",
        "vs_neut_one": "{n} is neutral",
        "vs_rest_neut": "the remaining {n} stay neutral",
        "vs_rest_neut_one": "the remaining {n} stays neutral",
        "verdict_unanimous": "All {bull} valid verdicts are bullish; disagreement is minimal.",
        "verdict_unanimous_one": "The {bull} valid verdict is bullish.",
        "verdict_mixed": "Bullish {bull} / Neutral {neut} / Bearish {bear}; weigh the conclusion against the per-school reasoning below.",
        "verdict_top_risk": "The committee's most common concern: \"{risk}\".",
        # ---- agent table ----
        "agent_table_header": "| Master | School | Signal | Score | Confidence | Framework | Core Thesis |",
        # ---- theme section ----
        "theme_empty": "*No master results for this school yet*",
        "theme_all_failed": "*Every master in this school failed; no valid scores*",
        "agent_failed": "**{name}**: ⚠️ Analysis failed — {reason}",
        "theme_focus": "**Focus**: {lens}",
        "theme_consensus": "**School consensus**: 🟢Bullish {bull} / 🟡Neutral {neut} / 🔴Bearish {bear} | Average score {avg:.1f}/10",
        "theme_verdict": "**School verdict**: {verdict}",
        "agent_header": "**{name}** ({signal}, {score:.1f}/10, confidence {conf:.0%})",
        "agent_framework": "- **Framework**: {philosophy}",
        "agent_core_logic": "- **Core logic**: {reasoning}",
        "agent_findings": "- **Key findings**:",
        "agent_risks": "- **Risks**:",
        "tv_none": "No valid verdicts from this school.",
        "tv_positive_mixed": "This school leans positive overall, but {neut} remain neutral; the disagreement is over valuation and timing.",
        "tv_positive_mixed_one": "This school leans positive overall, but {neut} remains neutral; the disagreement is over valuation and timing.",
        "tv_bull": "This school is unanimously bullish.",
        "tv_bear": "This school leans cautious overall, warning that risks outweigh opportunities.",
        "tv_split": "This school is clearly split ({bull} bullish vs {bear} bearish), a major source of disagreement in this report.",
        "tv_neutral": "This school is neutral overall and prefers to wait for clearer signals.",
        # ---- bull / bear debate ----
        "debate_title": "## Bull vs Bear Debate",
        "debate_empty": "*No valid master results; cannot build the debate*",
        "debate_bull_side": "### 🟢 Bull Case (3 most positive masters)",
        "debate_bear_side": "### 🔴 Bear Case (3 most cautious masters)",
        "debate_cautious_side": "### 🟡 Most Cautious (3 lowest-scoring masters)",
        "debate_focus_title": "### Crux of the Debate",
        "debate_focus": (
            "Lead bull **{bull}** ({bull_score:.1f}/10) and lead skeptic **{bear}** "
            "({bear_score:.1f}/10) are **{spread:.1f}** points apart; at heart the disagreement is a "
            "trade-off between the \"growth/quality premium\" and \"valuation/cycle risk\"."
        ),
        "debate_argument": "- Argument: {text}",
        "debate_risk": "- Risk: {text}",
        # ---- disagreement ----
        "dis_title": "## Points of Disagreement",
        "dis_empty": "*No valid master results; cannot analyse disagreement*",
        "dis_consistent": "*The results are highly consistent; no significant disagreement*",
        "camps_title": "### Bull vs Bear Camps",
        "camps_header": "| Camp | Masters | Representatives | Leading Schools / Stance |",
        "multi_dim": "Multi-factor",
        "camp_bull": "| 🟢 Bullish | {n} | {rep} | Positive ({themes} view) |",
        "camp_bear": "| 🔴 Bearish | {n} | {rep} | Cautious ({themes} view) |",
        "camp_neut": "| 🟡 Neutral | {n} | {rep} | Waiting for more signals |",
        "reasons_title": "### Why They Disagree",
        "reason_value_vs_risk": "- **Value vs risk control**: value investors see a margin of safety at the current valuation, while the risk-control camp focuses on cycle position and tail events",
        "reason_growth_vs_cons": "- **Growth vs conservative**: growth investors like the runway for future growth and innovation, while conservatives think the valuation already prices in expectations",
        "spread_large": (
            "- **Score dispersion (very high)**: high {mx:.1f} vs low {mn:.1f}, a spread of {spread:.1f} points "
            "(std dev {std:.1f}), reflecting fundamentally different investment philosophies"
        ),
        "spread_mid": (
            "- **Score dispersion (moderate)**: a spread of {spread:.1f} points (std dev {std:.1f}), "
            "mainly from differing views on whether the valuation is reasonable"
        ),
        "spread_small": "- **Score dispersion (low)**: a spread of only {spread:.1f} points; the schools broadly agree on intrinsic value",
        "reason_generic": "- The masters reach different conclusions from different investment frameworks, which is the point of a multi-angle analysis",
        "contention_title": "### Biggest Point of Contention",
        "contention_valuation": (
            "**Valuation** is the biggest point of contention: the optimists think business quality/growth "
            "can absorb the current valuation, while the cautious camp thinks the price already discounts "
            "too much and the margin of safety is thin. This decides whether to build a position now."
        ),
        "contention_timing": (
            "**Entry timing** is the biggest point of contention: the bulls would allocate now, while the "
            "neutral camp prefers to wait for a better price or a clearer fundamental catalyst; they agree "
            "on direction and differ only on timing."
        ),
        "contention_framework": "**Differences in investment framework** spread the scores widely; different schools price the same name very differently.",
        "contention_execution": "The schools broadly agree; differences are mainly in execution, such as position size and holding period.",
        # ---- financial overview ----
        "trillion": "{v:.2f}T",
        "val_high": "Rich valuation (growth expectations fully priced in)",
        "val_fair_high": "Fair to somewhat rich valuation",
        "val_fair": "Valuation in a reasonable range",
        "val_low": "Low valuation (possible value, or a value trap)",
        "fin_title": "## Financial Overview",
        "fin_valuation_title": "### Valuation",
        "fin_profitability_title": "### Profitability",
        "fin_growth_title": "### Growth",
        "fin_health_title": "### Financial Health",
        "fin_industry_title": "### Industry Position",
        "lbl_price": "Current price",
        "lbl_market_cap": "Market cap",
        "lbl_pe": "P/E",
        "lbl_pb": "P/B",
        "lbl_ps": "P/S",
        "lbl_gross_margin": "Gross margin",
        "lbl_operating_margin": "Operating margin",
        "lbl_revenue_growth": "Revenue growth",
        "lbl_earnings_growth": "Earnings growth",
        "lbl_debt_ratio": "Debt ratio",
        "lbl_current_ratio": "Current ratio",
        "lbl_fcf": "Free cash flow",
        "sector_line": "- **Sector**: {v}",
        "industry_line": "- **Industry**: {v}",
        # ---- risk matrix ----
        "rm_title": "## Consensus & Risk Matrix",
        "rm_strengths_title": "### Consensus Strengths (highlights several masters agree on)",
        "rm_strengths_header": "| Consensus Point | Mentions | Raised By |",
        "rm_risks_title": "### Risk Matrix (by number of mentions)",
        "rm_no_risks": "*No significant risks flagged*",
        "rm_risks_header": "| Risk Factor | Mentions | Raised By |",
        # ---- position ----
        "pos_title": "## Position Recommendation",
        "pos_note": "> The following is the **18-master weighted consensus recommendation**: a collective decision drawn from multiple investment frameworks, not the view of any single investor.",
        "pos_header": "| Item | Detail |",
        "row_score_grade": "| **Overall Score** | {score}/10 (grade {grade} · {label}) |",
        "row_position": "| **Suggested Position** | {pct:.1f}% |",
        "row_rationale": "| **Position Rationale** | {rationale} |",
        "position_title": "### How the Position Size Is Computed",
        "position_text": (
            "Position size = 0.5 × edge × confidence, with edge = (consensus score − 5) / 5, capped at 20%; "
            "given only for a bullish consensus (score ≥ 7), 0 for neutral, bearish and funds; "
            "in volatile markets it is multiplied by a risk factor (0.75 when VIX > 30, 0.5 when "
            "VIX > 35 and beta > 1.5). "
            "It is a heuristic scaled by score and confidence, not the Kelly criterion (there is no win "
            "probability or payoff ratio), and it has not been validated out of sample."
        ),
        "pos_bull_1": "- Bullish signal: allocate **{pct:.1f}%**",
        "pos_bull_2": "- Score {score}/10 + confidence {conf:.0%} → risk/reward is manageable",
        "pos_bull_3": "- Build the position in tranches (e.g. 4:3:3) and set trim triggers tied to fundamental deterioration",
        "pos_bear_1": "- Bearish signal: **do not open** a position, or **reduce** it",
        "pos_bear_2": "- Wait for a clearer entry signal and a margin of safety",
        "pos_neut_1": "- Neutral signal: **wait and see** ({pct:.1f}%)",
        "pos_neut_2": "- Add only once the direction is clear (a valuation pullback or a fundamental catalyst)",
        # ---- ETF profile ----
        "etf_title": "## ETF Overview",
        "lbl_name": "Name",
        "lbl_category": "Category",
        "lbl_aum": "AUM",
        "lbl_expense_ratio": "Expense ratio",
        "lbl_yield": "Yield",
        "lbl_nav": "NAV",
        "lbl_premium": "Premium/discount",
        "lbl_top10": "Top-10 weight",
        "lbl_spread": "Bid-ask spread",
        "lbl_portfolio_pe": "Holdings-weighted P/E",
        "lbl_portfolio_pb": "Holdings-weighted P/B",
        "nav_date_unknown": "date unknown",
        "nav_date_inferred": "{date}, inferred from the previous trading day",
        "nav_value": "{nav:,.4f} ({date})",
        "etf_check_title": "### ETF Health Check",
        "etf_no_issues": "- No issues found",
        "etf_unchecked": "- Not checked (missing data): {items}",
        "etf_check_note": "> The health check is a deterministic checklist and does not affect the score.",
        # ---- fund report ----
        "fund_title": "# {ticker} Fund Analysis Report ({asset})",
        "fund_method": "> **Method**: ETF overview and deterministic health check; company-financials masters abstain on funds",
        "conclusion_title": "## Conclusion",
        "fund_withheld": (
            "**No consensus signal**: {applicable} applicable masters (at least 3 required). "
            "{no_rules} masters' rules are built on company financials and do not apply to funds"
        ),
        "fund_withheld_no_data": "; {n} abstained because technical indicators are missing.",
        "fund_withheld_end": ".",
        "fund_row_signal": "| **Overall Signal** | {signal} (fund consensus) |",
        "fund_row_score": "| **Overall Score** | {score}/10 |",
        "fund_basis": (
            "Consensus basis: technical and market readings from {n} applicable masters (equal-weighted, "
            "scaled by data coverage), excluding company fundamentals; not written to the learning log."
        ),
        "fund_no_position": "This report does not give a position recommendation.",
        "fund_applicable_title": "## Applicable Master Readings ({n})",
        "fund_abstain_rules": "**Abstained (rules do not apply to funds, {n})**: ",
        "fund_abstain_data": "**Abstained (technical indicators missing, {n})**: ",
        "fund_disclaimer": (
            "This report is generated automatically by a rule-based analysis framework. Each master's "
            "perspective is an analysis framework inspired by that investor's public philosophy and "
            "**does not represent the views of any real person**. For education and research only; "
            "not investment advice."
        ),
        # ---- equity report frame ----
        "invalid_ticker": (
            "# Report Error\n\n"
            "> The ticker `{ticker}` is invalid. "
            "Please provide a valid ticker (letters, digits, dots and hyphens only, up to 15 characters).\n"
        ),
        "report_title": "# {ticker} In-Depth Analysis Report",
        "equity_method": "> **Method**: 18-master consensus framework (a multi-school investment committee decision system)",
        "scores_title": "## 18-Master Scoring Table",
        "scores_distribution": "Signal distribution: 🟢 Bullish {bull} | 🟡 Neutral {neut} | 🔴 Bearish {bear}",
        "themes_title": "## In-Depth Analysis by School",
        "themes_intro": "> Below, each master's independent reasoning and framework is presented by school: value / growth / macro & risk / technical & quant.",
        "equity_disclaimer": (
            "This report is generated automatically by the 18-master persona analysis framework. Each "
            "master's perspective is an analysis framework inspired by that investor's public philosophy "
            "and **does not represent any real person's actual view of this security**. For education and "
            "research only; not investment advice. All investing carries risk; consult a qualified "
            "financial adviser before making investment decisions."
        ),
    },
}
