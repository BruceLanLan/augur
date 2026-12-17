# DCF 估值的口径（v15）

`augur valuation` 和 `augur.valuation` 是一个两阶段 DCF：先按第一阶段增长率
预测 5 年现金流，再用 Gordon 公式算终值，全部折现到今天。v15 起明确规定
**现金流口径和折现率必须配对**，不再混用。

## 为什么要改

v14 及以前：`augur valuation AAPL` 从数据源取 `freeCashflow`，按 WACC 折现得到
"企业价值"，再减去净负债（总债务 − 现金）得到股权价值。

问题在于 yfinance 的 `freeCashflow` 是**杠杆自由现金流**（levered FCF，
已经付完利息），属于股东的现金流。拿它按 WACC 折现再减净负债，相当于债权人
的那部分被扣了两次：一次在现金流里（利息已付），一次在净负债里。

数据层（`MarketContext`）里没有利息支出字段，无法把杠杆 FCF 还原成无杠杆
FCF（FCF + 税后利息）。所以默认口径改为 FCFE。

## 两种口径

| `--method` | 现金流 | 折现率 | 股权价值 | 现金流来源 |
|---|---|---|---|---|
| `fcfe`（默认） | 已付利息的 FCF（10-K 经营现金流 − 资本开支，或数据源的 FCF），近似股权自由现金流 | 股权成本（`--discount-rate`，旧名 `--wacc` 仍可用） | 折现值本身，不再减净负债 | 可自动从数据源取 |
| `fcff` | 无杠杆 FCF（FCFF） | WACC | 企业价值 − 净负债 | **必须**用 `--fcf` 手动给出，不自动填 |

- `fcfe` 模式下传 `--net-debt` 会报错（退出码 1）：这个口径不需要净负债，
  静默忽略会让人以为它起了作用。
- `fcff` 模式下 `--net-debt` 不传时按 总债务 − 现金 自动填；取不到就报错，
  不再按 0 处理。
- 默认折现率 10%。股权成本可以用 CAPM 估：`rf + β × ERP`
  （`augur.valuation.compute_wacc` 会顺带算出 `cost_of_equity`）。

`augur.valuation.DCFInputs` 本身不区分口径：它把 `free_cash_flow` 按 `wacc`
折现并减去 `net_debt`。FCFE 口径请传 `net_debt=0`，并把股权成本填进 `wacc` 字段。

## 输入检查

以下输入没有有意义的答案，v15 起直接报错（`augur.valuation.DCFInputError`，
是 `ValueError` 的子类）：

- 折现率 ≤ 永续增长率（默认 2.5%）。v14 时 `--wacc 0.025` 抛
  `decimal.DivisionByZero`，`--wacc 0.02` 给出负的公允价值。
- 折现率 ≤ −100%、股本 ≤ 0、第一阶段年数 < 1。

命令行：打印 `Error: ...`，退出码 1。
Dashboard `POST /api/valuation/sensitivity`：基准情形无效时返回 400（中英文说明）；
网格里折现率 ≤ 增长率的格子仍然留空。

## Dashboard 估值实验室（v15.0.1）

估值实验室页面和 `POST /api/valuation/sensitivity` 与命令行同一口径：

- 页面有“口径”选择：FCFE（默认）/ FCFF。FCFE 下不显示净负债输入，结果只给
  股权价值；FCFF 下才出现净负债输入，结果给企业价值、净负债和股权价值。
- 输入框叫“折现率”，下方提示当前口径下它的含义（FCFE：股权成本；FCFF：WACC）；
  敏感性表的行是折现率。
- API 新增 `method`（`fcfe` / `fcff`；不传时，`net_debt` 非零按 `fcff`，否则 `fcfe`）、`discount_rate`、`rate_min` / `rate_max`；
  响应新增 `method`、`base`（`fair_value_per_share`、`equity_value`，FCFF 另有
  `enterprise_value`、`net_debt`）、`rate_labels`，每行有 `rate`，`params` 里有
  `discount_rate` 和 `rate_range`。
- 明确传 `method=fcfe` 又传非零 `net_debt` 返回 400（与命令行 `--net-debt` 报错一致）。

**迁移**：`wacc`、`wacc_min`、`wacc_max`（请求）和 `wacc_labels`、行里的 `wacc`、
`params.wacc`、`params.wacc_range`（响应）保留为弃用别名，v16 删除。以前传
`net_debt`、不传 `method` 的请求按 FCFF 计算，结果与 v15.0.0 相同（v15.0.0 总是减净负债）；
建议改为明确传 `method: "fcff"`，并确认现金流是无杠杆的 FCFF。

## 其他修正

- `DCFOutput.sensitivity` 的网格是基准折现率 / 永续增长率各 ±2 个百分点、
  步长 0.5 个百分点（9 × 9）。v14 误写成 ±2.0（即 ±200 个百分点），
  键名是 `wacc_-1.9000` 这样的值。
- `reverse_dcf()`（由市价反推第一阶段增长率）改用**相对**容差（默认目标值的
  1e-9）；以前用绝对 1e-9 美元，公司量级下永远达不到。按文档字符串，
  以下情况返回 `None`：FCF ≤ 0、目标价值 ≤ 0、目标超出增长率
  [−99%, +200%] 能给出的范围、迭代次数内没有收敛。输入本身无效时抛 `DCFInputError`。

## AAPL 前后对比

> v15.0.1 起，自动填充的 FCF 改为最近一份 10-K 的“经营现金流 − 资本开支”
> （AAPL FY2026 为 1360.6 亿美元），不再用 yfinance 的 levered FCF（1057 亿，
> Yahoo 自己的估算，见 [data-sources.md](data-sources.md)），所以下表的绝对数是
> v15.0.0 的；FCFE 与旧口径之间的差额（重复扣掉的净负债）这一结论不变。

> v15.1 起，CLI 输出的 `Free Cash Flow` 行写明数字的来源：
> `operating cash flow - capex, latest 10-K`（EDGAR）、`provider free cash flow`
> （数据源自己的 FCF，EDGAR 没算出或该公司没有 10-K）或 `as given`（`--fcf`）。
> 经营现金流 − 资本开支已经付过利息，但没有加回净借款，严格说不是
> "levered FCF"，只是 FCFE 的近似，所以不再写 levered。
> 以非美元申报 10-K 的公司（例如 Imperial Oil 以加元申报），EDGAR 的金额和每股
> 字段（FCF、营收、P/E、P/B、P/S）不再当美元用，保留数据源按汇率换算后的值，
> `Data source` 行注明 `10-K in CAD`；比率类字段（ROE、利润率、负债率等）与币种
> 无关，仍取 EDGAR。

2026-12-17 实时数据（FCF 1057 亿美元、股本 145.3 亿股、净负债 378 亿美元、
折现率 10%、第一阶段增长 8%）：

| 版本 | 每股公允价值 |
|---|---|
| v14（杠杆 FCF 按 WACC 折现，再减净负债） | $122.47 |
| v15 默认 FCFE（不减净负债） | $125.07 |

差额就是被重复扣掉的净负债（378 亿 ÷ 145.3 亿股 ≈ $2.60）。净负债为负
（净现金）的公司，v14 反而会把现金加回去，方向相反。
