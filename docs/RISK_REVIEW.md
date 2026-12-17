# `augur risk-review`：10-K 风险因素对比

🇨🇳 中文 | 🇺🇸 [English](en/RISK_REVIEW.md) | 🇯🇵 [日本語](ja/RISK_REVIEW.md) | 🇰🇷 [한국어](ko/RISK_REVIEW.md)

`augur risk-review TICKER` 从 SEC EDGAR 读取最近两份 10-K 的 Item 1A（Risk Factors），逐条配对，列出新增、改写（Modified）、措辞升级和删除的风险。全部是规则，不调用模型。需要设置 `AUGUR_EDGAR_CONTACT_EMAIL`；`--json` 输出机器可读结果。

## 配对与切分

- 每条风险（标题 + 正文）与上一年最相似的一条一对一配对；改写过的风险只在 “Modified” 下出现一次，并给出文字相似度，不会拆成一条新增加一条删除。
- 风险标题优先按 10-K HTML 的样式（粗体 / 粗斜体 / 下划线）识别，没有样式的文件按段落切分。两年样式不同时，两年都改用段落规则，输出会说明用了哪种切分（JSON：`segmentation_mode`）。

## 严重度（v15 重新校准）

严重度只看申报文件**怎么措辞**，不衡量风险的实际影响。按从重到轻的顺序匹配，命中第一档即停：

| 档位 | 触发措辞 | 说明 |
|---|---|---|
| `critical` | going concern、substantial doubt、existential、威胁公司 survival / viability / existence / ability to continue、投资者可能损失全部或部分投资、对公司本身的 severe / catastrophic effect | 只留给“公司自身存续受威胁”的措辞。在 37 家美国大型申报公司的最新 10-K 上实测，没有一家用这类措辞，所以它们没有 critical 风险 |
| `high` | material / significant / substantial adverse（含 materially and adversely 等变体），以及 severe / serious 的 adverse、harm、damage、impact | 各种“重大不利影响”样板句一视同仁 |
| `medium` | 其他 adverse、negative effect / impact、harm | |
| `low` | 以上都没有 | |

v15 之前，任何出现 “critical” / “severe” / “catastrophic” / “could materially adversely” 的风险都记为 critical：上述 37 家公司的 1,026 条风险里有 176 条 critical，大多来自 “critical to”、“critical infrastructure”、“critical accounting”、“severe weather”、“catastrophic events” 这类与严重度无关的用词；而同样是样板句的 “could have a material adverse effect” 反而被记为 low。

**迁移**：v15 起 critical 数量会大幅下降、high 数量上升。保存过旧结果并按 critical 数量做判断的脚本需要重跑 `augur risk-review`，并把“重大不利”类判断改看 `high`。

## 类别

类别（market / operational / financial / legal / competitive / regulatory）同样按关键词判断，按整词匹配（“sec” 不会匹配 “security”）；都不命中时记为 operational。
