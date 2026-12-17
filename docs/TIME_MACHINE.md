# 时光机（v15）

`augur timemachine` 回到过去某一天 D：只用 D 当天已经公开的数据（D 及之前的日线、
D 当天或之前申报的最近一份 10-K），让**今天的** 18 条大师规则和**今天的**共识引擎读一遍，
再把 D 之后 1、3、6、12 个月实际发生了什么摆在旁边。

它回答的是“今天的规则作用于当天可得的数据会怎么看”，**不是** augur 当年说过什么。
单个例子不说明规则有效，所以这里没有胜率、IC 或“命中”判定。

## 用法

```
augur timemachine MSFT --date 2024-12-02
augur timemachine MSFT --date 2024-12-02 --compare 2025-12-01
augur timemachine SPY --date 2025-06-02 --json
augur timemachine 600519.SS --date 2025-06-03 --lang en
augur timemachine AAPL --date 2024-12-02 --benchmark QQQ
augur timemachine AAPL --date 2024-01-02 --compare 2025-01-02 --strip
```

| 参数 | 说明 |
|---|---|
| `--date YYYY-MM-DD` | 回到哪一天。不是交易日时取此前最后一个交易日，输出同时给 `requested_date` 和 `as_of` |
| `--compare YYYY-MM-DD` | 对比日。缺省时对比“今天（时点口径）”：用同一套回放管线读最新一根 K 线，**不是** `augur analyze` 的实时结果 |
| `--benchmark` | 基准，缺省见下文 |
| `--strip` | （v15.0.1）共识随时间：`--date` 当天和之后每月第一个交易日的共识，到 `--compare`（缺省为最新收盘）为止，与 `GET /api/timemachine/{ticker}/strip` 相同；没有可用行情时退出码 3 |
| `--json` | 输出 `augur.timemachine/1` JSON（加 `--strip` 时为 `augur.timemachine.strip/1`） |
| `--lang zh\|en` | 输出语言；也可用 `augur --lang en timemachine ...` 或 `AUGUR_LANG` |

退出码：0 正常（含“不出结论、只给价格和事后表现”的情形）；1 代码或日期不合法、日期在未来（与其他命令的退出码规则一致，见 [NO_DATA.md](NO_DATA.md)）；
3 当天没有行情，或数据源暂时取不到。

MCP 工具：`augur_timemachine(ticker, date, compare="", benchmark="", lang="", structured=False)`，
返回与 CLI 相同的文本，`structured=True` 时返回 JSON。
REST：`GET /api/timemachine/{ticker}?date=&compare=&benchmark=&lang=`，返回 JSON；
参数不合法（含缺少 `date`）时返回 400，限流时返回 429，两个时光机接口（含 `/strip`）的错误体都是
`{"error": <code>, "detail": <说明>}`（`code` 为 `invalid_ticker` / `invalid_date` /
`future_date` / `rate_limited`）。代码接受 `^GSPC` 这类指数符号；指数和加密资产（`BTC-USD`）
走技术面路径（覆盖 `fund_technical`，标签写明“指数”/“加密资产”），公司类大师不适用，不查 SEC。

Dashboard：页面 `/timemachine`（侧栏“研究”分组），输入代码、日期和可选的对比日；
支持 `/timemachine?ticker=MSFT&date=2024-12-02&compare=2025-12-01` 直接打开。
页面下方的“共识随时间”来自 `GET /api/timemachine/{ticker}/strip?from=&to=`
（`augur.timemachine.strip/1`，点的字段为 `date`、`coverage`、`consensus_signal`、`consensus_score`、`withheld`）：`from` 当天和之后每月第一个交易日的共识（最多 60 个点，超出按月抽稀），
外加拆股调整后的收盘价序列。每个点与单独查询那一天的结果相同（同一套上下文和默认权重）；
市场环境用一次 VIX/SPY 区间下载、按 `fetch_macro_features` 同样的 95 天窗口逐点计算。
只画共识，不标对错，不出现任何汇总命中率。不出结论的标的（A 股、港股个股等）只显示价格、原因和事后表现。

## 输出包括什么

1. D 当天的**实际成交价**（未复权、未做拆股调整）；
2. 覆盖范围标签（见下表）、所用 10-K 的期末日和首次申报日；
3. 共识和 18 位大师的信号、分数；每位大师列出“少看了”哪些字段（当天没有数据、而它的规则会读的字段）；
4. “当天看不到的数据”清单；
5. 事后表现：1、3、6、12 个月的个股收益、基准收益和超额收益，未到期的写“YYYY-MM-DD 后揭晓”；
6. 对比栏：从 D 到对比日，哪些大师的信号变了、分数变了多少；
7. 固定脚注：今天的规则作用于当天可得的数据，不是 augur 当年的输出。

## 覆盖范围

| 代码 | 条件 | 显示 |
|---|---|---|
| `full` | 个股，D 当天已有 10-K | 完整面板 |
| `partial` | 有 10-K，但 pe、市值、ROE、毛利率至少一项算不出 | 照常显示，标出缺哪些字段；读这些字段的大师标“读数不完整” |
| `fund_technical` | ETF / 基金 | 适用的 4 位大师 + 基金共识（不足 3 位不给） |
| `withheld_no_pit_fundamentals` | 个股，D 当天没有可核对的 10-K：A 股、港股、20-F/40-F 外国发行人、还没有首份 10-K 的新股 | **只**显示价格和事后表现，不显示任何大师读数 |
| `fetch_failed` | SEC 或行情暂时取不到 | 稍后重试，退出码 3 |
| `withheld_no_data` | 取不到 D 当天或之前的行情（代码不存在、D 早于上市） | 退出码 3 |

A 股、港股个股没有 SEC 申报，不会发任何 SEC 请求。已退市或改名的代码不在支持范围内。

## 价格和收益的口径

- **只用收盘价**：盘中（当天交易还没收盘）时，行情源返回的最后一根日线是盘中价，不是收盘价。
  时光机按行情元数据里当前交易时段的收盘时间判断，把这根未完成的日线去掉：“今天”取上一个交易日的收盘，
  请求今天时 `as_of` 是上一个交易日，JSON 顶层 `intraday_excluded` 给出被去掉的日期（否则为 `null`），
  文本输出写明“盘中价不算收盘价”。取不到元数据时保留最后一根日线。
- **展示价**：D 当天的收盘成交价。yfinance 的未复权价已做过拆股调整，时光机再乘回 D 之后的所有拆股比例。
- **估值**：传给 SEC 年报计算的也是这个成交价，所以 pe、pb、市值是 D 当天的口径。
- **技术指标**：用含分红复权的日线计算，再整体缩放到 D 当天的成交价。统一缩放不改变 RSI 和各种比值，
  均线和价格处在同一个口径，不会因为混用复权价和成交价造成假突破。
- **事后收益**：含分红的总收益（复权收盘价）。指数（`^GSPC`、`000001.SS`，作为标的或基准）是价格指数，
  它的收益**不含分红**：JSON 的 `return_basis` / `benchmark_basis` 写明 `price return`，`price_only`
  列出这些代码，CLI 与页面都会注明（v15）。目标日 = D + n 个日历月（月末截断，如 1 月 31 日 + 1 个月 = 2 月底），
  不是交易日时取此前最后一根 K 线；个股和基准用同一组目标日。目标日晚于最新一根 K 线时为 pending，
  只给揭晓日期，不给 0，也不给部分收益。超额收益 = 个股收益 − 基准收益。

基准：美股和美股 ETF 用 SPY；A 股（个股或 ETF）用 510300.SS（人民币计价，不做汇率换算）；
港股用 2800.HK；标的本身就是基准时不算超额收益。

## as-of 模式做了什么、没做什么

共识引擎的 `as_of` 模式（`ConsensusEngine.compute(..., as_of=True)`）：

- 只用随包附带的**默认权重**：不用训练过的行业矩阵、全局权重、rolling-IC 和学习权重，
  也不用数据目录里用户自己的相关性矩阵；`AUGUR_FORCE_LEARNED` / `AUGUR_FORCE_RIC` 在这里不起作用；
- 不加新闻情绪，不做实时行业抓取，不给仓位建议，不跑 meta-model；
- 不写学习记录，也不结算旧预测；
- 市场环境（VIX/SPY）按 D 当天取。取不到时按默认处理，输出里 `regime` 为空，文本写“取不到”。

时光机本身也不写 history、outcome、records。唯一会落盘的是原有的 SEC EDGAR 读缓存
（`edgar_cache/`），与 `augur analyze` 共用。

## 字段可得性

JSON 的 `field_availability` 给出每个字段在 D 当天的状态：

| 状态 | 含义 | 字段 |
|---|---|---|
| `available` | 严格时点可得 | 价格、涨跌、RSI/MACD/均线/ATR/波动率/随机指标、成交量；10-K 算出的 pe、pb、ROE、毛利率、营业利润率、营收和利润增速、负债率、市值 |
| `approx` | 时点可得，口径与实时分析不同 | SMA200、52 周高低（复权日线、最近 252 根）；年报推导的 FCF、流动比率、营收、市销率、ROA、速动比率（v15；没有存货标签时速动比率记为 missing） |
| `current_profile` | 不是时点数据 | 行业：用**当前**的分类，不是当时的分类 |
| `missing` | 当天没有免费的历史数据，或 10-K 里算不出 | 机构/内部人持股、做空比例、beta、最大回撤、公司简介、ETF 概况；以及算不出的年报字段 |

算不出的年报字段在上下文里仍是 0（改成空值会让多数大师的规则报错），但可得性标为 `missing`，
并出现在相应大师的“少看了”一栏。

## 与实时分析的差异

时光机里的“今天”和 `augur analyze` 不放在同一张表里比较：实时分析会用 yfinance 的 TTM 数据补上
SEC 年报算不出的字段，也有持股比例，两者口径不同。要看今天的实时分析，请用 `augur analyze`。

## JSON（`augur.timemachine/1`）

顶层键：`schema`、`augur_version`、`ticker`、`lang`、`currency`、`asset_type`、`requested_date`、
`as_of`、`intraday_excluded`、`coverage`、`coverage_label`、`missing_key_fields`、`price_traded`、`price_basis`、
`rules_note`、`sec_filing`、`sector`、`industry`、`field_availability`、`consensus`
（`signal`、`score`、`confidence`、`withheld`、`withheld_reason`、`regime`、`weights_basis`、`industry`）、
`personas`（每位：`name`、`signal`、`score`、`confidence`、`applicable`、`fields_missing`、`reading_incomplete`）、
`outcomes`（`benchmark`、`benchmark_unavailable`、`return_basis`、`horizons`；某个期限为 `{"status":"pending","available_on":…}`，行情中断时为 `{"status":"no_data","last_bar":…}`）、`compare`（对比日的同一组字段，外加 `kind`、`flips`、`score_delta`）、
`timing`。比例一律是小数（0.05 = 5%）。不出结论时 `consensus` 为 `null`、`personas` 为空。

## 已知限制

- 时光机按申报日过滤重述值，并对 SEC 年报字段做拆股修正（股本用流通股数，不用含库存股的已发行股数）；这些修正在 v14.5.2
  就已进入回放管线，时光机发布时已包含（见 [SPLIT_ADJUSTED_FUNDAMENTALS.md](SPLIT_ADJUSTED_FUNDAMENTALS.md)）。
  取不到拆股历史时，pe、pb、市值不计算（记为 0，可得性标为 `missing`）。
- 首次查询一只美股公司要先下载 SEC 代码表（拿到 CIK）、再下载 companyfacts，后者要用前者的结果，只能先后进行；
  冷启动时间主要取决于到 sec.gov 的网络：本机 v15.0.1 实测 7.7 到 9.4 秒，网络差的时段 13 到 40 秒
  （AAPL 一次分段计时：代码表 3.0 秒、companyfacts 3.6 秒，合计 7.8 秒中的 6.7 秒），≤8 秒的目标在网络差时达不到；同一进程再查其他日期通常 0.5 到 1 秒，
  日期早于此前查过的所有日期时要重新下载行情，约 2 秒。v15.0.1 起，基金（如 SPY，按行情里的品种类型判断）
  不再下载 companyfacts，也不等 SEC 代码表（冷启动 5.8–17 秒 → 1.9–3.2 秒）；港股、A 股不出读数，也不再取当天市场环境。
- A 股、港股的“技术面半面板”不在 v15 范围内。
