# 取不到数据时不给结论（v14.5）

以前所有数据源都失败（网络中断、yfinance 限流、代码不存在）时，augur 会拿一组
全零指标让 18 位大师打分，照常输出「NEUTRAL 4.6/10、置信度 57%」、看多要点和
几百行报告。v14.5 起，数据层标记为无数据的上下文一律**不出共识**，并明确说明原因。

## 判定规则

只看数据层打的标记，不看指标是否为零：

| `data_source` | 含义 |
|---|---|
| `"none"` | 所有数据源都失败（附 `data_error` 说明每个源的失败原因） |
| `"error"` | 代码本身不合法，没有去取数据 |

另一种情况是**只有报价**：yfinance 不可用时会退到 stooq，stooq 只返回价格、成交量和
当日涨跌，基本面和技术指标（PE、PB、ROE、市值、SMA20/50 等）全部是默认值。数据层
取回的非基金上下文如果只有报价，同样不出共识（`metadata["data_quality"]="price_only"`），
`augur fetch` 照常显示价格、其余字段显示 `n/a`，退出码 0。基金不适用这条（基金本来
就没有公司基本面，由基金弃权规则处理）。

手动传入指标（`--pe`、`?pe=`、MCP 参数）构造的上下文没有这个标记，照常分析。
`augur committee` 和 cron 自选股在取数失败但用户给了覆盖指标时，按手动数据分析。
失败的取数结果不进 3 分钟缓存，重试会真的重新去取。

## 共识引擎

`ConsensusEngine.compute()` 遇到无数据上下文，返回与基金「不出共识」相同的契约：
`score=5.0`（占位）、`confidence=0`、`metadata["consensus_withheld"]=True`，
另加：

| 字段 | 值 |
|---|---|
| `metadata["withheld_code"]` | `"no_data"`（基金人数不足时为 `"fund_too_few_applicable"`） |
| `metadata["withheld_reason"]` | 本地化的说明文字（中/英） |
| `metadata["data_source"]` / `metadata["data_error"]` | 数据层的标记与原因 |
| `metadata["data_quality"]` | `"none"`（无数据）或 `"price_only"`（只有报价） |
| `metadata["position_pct"]` | `0.0` |

不跑加权、风控否决、仓位计算，不写学习记录（旧预测的到期结算照常进行）。
`key_findings`、`risks` 为空。`augur.consensus_display.display_signal()` 显示
`WITHHELD (no data)`。2026-12 之前保存的记录没有 `withheld_code`，
`withheld_code()` 按基金处理。

`withheld_code` 是给程序判断的稳定值；`withheld_reason` 始终是给人看的文字。

## 命令行退出码

`augur analyze` / `consensus` / `report` / `fetch` / `committee`：

| 退出码 | 含义 |
|---|---|
| 0 | 正常 |
| 1 | 命令失败（参数无效、依赖缺失、分析异常等） |
| 2 | click 的用法错误 |
| **3** | **取不到行情数据，不出结论**（`augur.cli_helpers.NO_DATA_EXIT_CODE`） |

退出前打印「没有可用的行情数据」、数据源与原因、以及建议（检查代码 / 稍后重试 /
手动传指标）。加 `--json` 时 stdout 仍输出可解析的 JSON（`consensus_withheld`、
`withheld_code`、`data_source`、`data_error`），说明文字走 stderr。
`augur fetch` 不再把 RSI 50.0、MACD 0.0000 这类默认值当数据显示：无数据时全部为
`n/a`；有报价但没有价格历史（SMA 为 0）时 RSI / MACD 显示 `n/a`。

## REST API

`GET /api/analyze/{ticker}`、`GET /api/report/{ticker}`、`POST /api/report/{ticker}`
以及 `augur.api` 的 `/api/analyze` 新增顶层字段（原有字段不变，`status` 仍为 `"ok"`）：

| 字段 | 说明 |
|---|---|
| `consensus_withheld` | 布尔，始终存在 |
| `withheld_code` | 仅在不出共识时出现：`"no_data"` 或 `"fund_too_few_applicable"` |
| `withheld_reason` | 仅在不出共识时出现：本地化说明文字 |
| `data_error` | 数据层给出的失败原因（如有） |

`data_source` 改为实际命中的数据源（`"yfinance"`、`"stooq"` 等），取不到时为
`"none"` / `"error"`；以前只要取数函数没抛异常就写 `"yfinance"`。取数函数抛异常
的路径仍返回 `"fallback"`（兼容旧客户端），但共识同样不出。
`provenance.freshness` 在无数据时为 `"unavailable"`。

无数据时 `/api/report` 的 `report` 是一段简短说明，不再是基于全零指标的完整报告。

`POST /api/committee`、`/ws/committee` 的 verdict，`/api/batch-analyze` 的每一项，
以及 workflow 的 consensus 结果也带 `withheld_code`。

`GET /api/fetch/{ticker}`：`source` 为实际数据源（无数据时 `"none"`），新增
`data_available`（布尔）和 `data_error`。

## MCP

`augur_analyze`、`augur_consensus`、`augur_debate`、`augur_committee`、
`augur_fetch` 在无数据时返回说明文字和 `Signal: WITHHELD (no data)`，不再给出
基于全零指标的分析。

## 代码规范化

数据层把裸 6 位 A 股 / 场内基金代码补上 Yahoo 后缀：60/68/90/51/56/58 开头 →
`.SS`，00/30/20/15/16 开头 → `.SZ`。北交所（4/8/92 开头）Yahoo 没有行情，保持原样。
港股代码按 Yahoo 习惯补足 4 位：`00700.HK`、`700.HK` → `0700.HK`。
返回的上下文 `ticker` 为规范化后的代码，命令行与 API 用它记录历史和学习样本。
