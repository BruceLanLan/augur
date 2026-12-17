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

## v14.5.2：在入口处统一执行

v14.5 的规则散落在各个界面里，机器人、仪表盘的辩论/对比/单人观点、workflow、
技能等入口仍会在无数据时打分。v14.5.2 把规则收到三个入口，界面只负责显示：

1. **取数入口** `augur.context_builder.fetch_or_no_data()`：所有界面都从这里取上下文，
   取数异常也返回带 `data_source="none"` 和 `data_error` 的上下文，不会再出现
   「没有标记的空上下文」。
2. **大师运行入口** `DecisionCoordinator.analyze_with_all()` / `analyze_selected()`：
   上下文缺数据时一位大师都不跑，返回 `{}`。界面不再直接调用 `agent.analyze()`
   （测试会扫描源码检查这一点；回测用历史上下文，不在此列）。
3. **共识入口** `ConsensusEngine.compute()`：先把代码规范化，再判断无数据 / 无参与者。

### 空白上下文也算无数据

没有数据层标记、但所有指标都是默认值的上下文（例如机器人不带指标、取数失败时
旧代码构造的 `MarketContext(ticker=...)`），同样按无数据处理。精确规则
（`consensus_display.context_is_blank()`）：

- `data_source` 为空、`None` 或 `"manual"`（有 `"none"`/`"error"` 标记的走上面的规则，
  数据层真正取到的上下文不适用本条）；
- `MarketContext` 的每个数值字段都等于 0、`None` 或该字段的默认值
  （如 `rsi=50`、`beta_1y=1.0`、`stoch_d=50`）；
- `etf` 字典里没有非零数值。

文字字段（行业、公司名、币种）不算数据。只要有**一个**真实指标（如只传 `--pe 20`），
就照常分析。`context=None`（只给了大师结果，没给上下文）不算空白。
单个大师的 `analyze()` 不受影响，人格基线（含 "empty" 场景）不变。

### 没有参与者：`no_personas`

共识收到零个大师结果时（例如 `enabled_personas` 里只有拼错的 id），不再给出
`score=0.0`，而是不出共识：`withheld_code="no_personas"`，显示
`WITHHELD (no personas)`，凯利仓位显示 `n/a (no personas)`。

- 工作区保存 `enabled_personas` 时校验 id：未知 id（且之前未保存过）直接报错；
  仪表盘 `PUT /api/workspace` 返回 400，MCP `augur_workspace_set` 返回 `Error:`。
- 导入工作区备份（`import_workspace_bundle`）和手改 `workspace.yaml` 不做这项校验
  （备份里可能有本机没有的 YAML 大师）；这种情况下分析按 `no_personas` 不出共识。
- 工作区缓存在 `workspace.yaml` 被其他进程改写后自动重新读取；
  `augur api` 在 `enabled_personas` 变化时重建大师注册表。

### 代码规范化进入引擎和记录

`compute()`、`history.save_analysis()` 和 `RunTracker` 都先把代码规范化，`600519` 与
`600519.SS` 得到同一个行业权重、同一个分数，学习记录、到期结算、历史记录和保存的
运行都以 `600519.SS` 为键。各界面显示和返回的也是规范化后的代码。
按代码查找保存的运行（`report from-run`、earnings-prep 的上一次运行）两边都按规范化
后的代码比较，旧版本以 `600519` 保存的运行也能找到。旧版本以裸代码写入的学习记录
不做迁移，不会与新记录合并。

### 基金弃权不算票

基金上规则不适用的大师在所有界面都显示为「弃权 / 不适用」，没有分数
（JSON 行里 `score` 为 `null`、`signal` 为 `"abstain"`，完整的 `AgentResponse` 导出
加顶层 `not_applicable: true`），也不计入看多/中性/看空的票数，票数另列
「弃权 N」。辩论、对比中只要一方弃权，`agreement` / `score_diff` 为 `null`。

### 各界面行为

| 界面 | 无数据时 |
|---|---|
| `augur analyze` / `consensus` / `report` / `committee` / `analyze --persona` / `analyze --json` | 退出码 3 |
| `augur workflow` | 先输出摘要（或 JSON），再以退出码 3 结束 |
| `augur portfolio` | 继续处理其他代码，该行显示 `WITHHELD`、分数 `--`、仓位 `n/a (no data)`，退出码 0 |
| `augur watch` | 显示 `WITHHELD (no data)`，继续轮询 |
| 任意命令遇到 `no_personas` | 说明写到 stderr，退出码 1 |
| REST / 仪表盘 / WebSocket | `status` 仍为 `"ok"`，带 `consensus_withheld`、`withheld_code`、`withheld_reason`；没有大师行 |
| workflow（CLI/MCP/REST/ws） | `fetch` 结果只有 `data_available: false`、`data_source`、`data_error`，不再给 `$0.00` 价格；共识/委员会仍执行并返回不出共识；溯源 `data_source="none"`、`freshness="unavailable"` |
| Telegram / Slack / 飞书 / 微信 / 企业微信 | 不带指标时与命令行一样去取数；取不到就回复不出结论的原因，不列大师分数 |
| 技能 earnings-prep、cron 自选股、仪表盘自选股 | 不出共识，不写学习记录 |

### 研究报告（`report from-run`）

保存的运行里少于 3 位大师（例如 `workflow -a buffett`）时，分歧图的共识强度为
`n/a`，不再写「Strong consensus（1/1）」或「strong majority」。
`report from-run` 选用哪一次保存的运行，本版本没有改动。

### 未改动

- 大师聊天（`augur.chat`、仪表盘 `/api/chat`）只按问题文字回答，不构造行情上下文、不跑打分，不受本规则影响。ROADMAP 38 里 `personas.py` compare 的部分已按上面的规则修好。
- MCP `augur_fetch` 的输出格式未改。
