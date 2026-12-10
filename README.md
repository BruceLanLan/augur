🇨🇳 中文 | [🇺🇸 English](README_EN.md) | [🇯🇵 日本語](README_JA.md)

<div align="center">

<img src="docs/images/zh/hero-banner.png" alt="Augur 横幅插画：像素风猫头鹰与书房（装饰图，图中数字为虚构）" width="100%">

# 🦉 Augur

**在本机运行的投资研究工具：18 位投资大师的规则化打分，加上可以事后复查的研究记录。**

[![v14.5.0](https://img.shields.io/badge/v14.5.0-No_data%2C_no_verdict-ff6b35?style=for-the-badge)](CHANGELOG.md)
[![Tests](https://img.shields.io/github/actions/workflow/status/BruceLanLan/augur/tests.yml?branch=main&label=tests&style=for-the-badge)](https://github.com/BruceLanLan/augur/actions/workflows/tests.yml)
[![18 大师](https://img.shields.io/badge/18-投资大师-gold?style=for-the-badge)](#-18-位投资大师)
[![MCP](https://img.shields.io/badge/MCP-1.x_%2F_2.x-orange?style=for-the-badge)](#-接入-claude--agent)
[![Local-First](https://img.shields.io/badge/Local--First_🔒-blue?style=for-the-badge)](#-数据与隐私)
[![MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

</div>

Augur 用 18 套按公开投资理念写成的确定性规则（下文称"大师"）分析股票，汇总成共识信号和 Kelly 仓位建议。每次运行连同证据来源存成不可变的记录，几个月后你仍能查到当时知道什么、后来什么变了、大师们在哪些事实上有分歧。打分不调用大模型，数据保存在本机。

**v14 的主要变化是 ETF 原生分析。** Augur 现在能识别 ETF，输出 ETF 概况（规模、费率、净值、溢价折价等）和体检清单，不再把基金当成公司打分。规则依赖公司财务数据的大师会对基金弃权；v14.1 起 Dalio、Marks、Soros、ARPS 这 4 位用技术面和行情给出基金读数，合成一个不带仓位建议的"基金共识"，技术指标缺失时不出共识。v14 还把 RSI 改为 Wilder 平滑、ATR 改用真实波幅，并把非美元标的的金额换算成美元。**v14.2 新增：大师分析可以输出英文**（`augur --lang en` 或 `AUGUR_LANG=en`），ETF 有了溢价折价历史和总回报，`augur risk-review` 能认出改写过的风险。**v14.3 新增：回测开始算钱**——把回放的共识信号拿去交易，和买入持有比较收益、回撤和夏普；如实的结果是按默认规则跟着共识交易跑输了买入持有（见下文）。**v14.4 新增：对大师信号的一次预注册检验**——把大师读数变成仓位的 4 种方法在样本外都没有胜过买入持有，见 [大师信号能赚钱吗？](#大师信号能赚钱吗一次预注册检验v144)。**v14.5 新增：取不到数据就不给结论**——代码打错、网络中断时不再拿全零指标照常打分，而是明确说没有数据（`WITHHELD (no data)`，退出码 3），见 [取不到数据就不给结论](#取不到数据就不给结论v145)。详见 [v14 新功能](#-v14-新功能)。

试一下（需要 Python 3.10+）：

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[data]"
augur analyze AAPL     # 18 位大师各自的判断、共识与 Kelly 仓位
augur consensus SPY    # ETF：基金共识、ETF 概况、体检清单、哪些大师适用
```

> ⚠️ **仅供学习研究，不构成投资建议。** 大师是对公开投资理念的规则化模拟，不代表本人观点。所有分数、Kelly 仓位和估值都取决于数据质量和模型假设。
>
> **大师信号能赚钱吗？** v14.4 的一次预注册检验没有发现证据表明按大师读数交易能胜过简单地持有股票（[结果](#大师信号能赚钱吗一次预注册检验v144)）。请把大师们当作研究视角和检查清单，而不是交易信号。

**目录**：[为什么不一样](#-为什么-augur-不一样) · [安装与上手](#-安装与上手) · [v14 新功能](#-v14-新功能) · [Augur 怎么用大模型](#-augur-怎么用大模型) · [财报研究流程](#-财报研究流程) · [18 位大师](#-18-位投资大师) · [Dashboard](#-dashboard) · [接入 Claude / Agent](#-接入-claude--agent) · [CLI 速查](#-cli-速查) · [功能成熟度](#-功能成熟度与已知限制) · [升级说明](#-升级说明) · [数据与隐私](#-数据与隐私) · [开发](#-开发) · [文档](#-文档) · [更新日志](#-更新日志)

---

## 🤔 为什么 Augur 不一样

大多数 AI 荐股工具让大模型直接给出答案。Augur 的分析不调用大模型，给你的是可以复查的研究记录。

| | 大模型荐股工具 | Augur |
|---|---|---|
| 结论怎么来 | 大模型生成，同一个问题每次可能不同 | 规则打分，同样的输入得到同样的分数，可以回测 |
| 给你什么 | 一段"一方面……另一方面……" | 18 位大师的独立判断，以及他们在哪里一致、在哪里分歧 |
| 数据从哪来 | 不清楚 | 每条证据带来源、业务时点、可得时点和获取时点 |
| 缺失数据 | 静默填 0 | 标为 `missing`，依赖该字段的大师弃权（`abstain`）并说明原因 |
| 三个月后回头看 | 不记得上次说了什么 | 每次运行存为不可变的 RunBundle，可以导出、比较和复查 |
| 数据在哪 | 云端 | 本地 `~/.augur`（可用 `AUGUR_DATA_DIR` 修改），无遥测 |

---

## 🚀 安装与上手

需要 Python 3.10+。

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[data]"            # 核心 + yfinance 实时数据
# 可选：pip install -e ".[data,mcp]"  MCP server
#       pip install -e ".[export]"    PDF 导出

# SEC EDGAR 要求请求里带真实联系邮箱（用于美股财报数据）
export AUGUR_EDGAR_CONTACT_EMAIL="you@example.com"
# 大师分析文字默认中文；需要英文时：
# export AUGUR_LANG=en
```

打开 Dashboard：

```bash
augur serve --open                 # http://localhost:8000，⌘K 打开命令面板
```

常用命令：

```bash
augur analyze AAPL                 # 18 位大师同时分析 + 加权共识 + Kelly 仓位
augur --lang en analyze AAPL       # 同上，大师分析文字输出英文
augur fetch SPY                    # ETF：ETF 概况（规模、费率、净值、溢价折价）+ 体检清单
augur consensus SPY                # ETF：4 位大师的基金共识（无仓位）；技术指标缺失、适用不足 3 位时不给共识
augur workflow AAPL                # 多步分析，保存 RunBundle，末尾打印 Run ID
augur report from-run AAPL         # 基于最近一次运行生成报告：共识、分歧图、来源信息
augur export AAPL --format md      # 导出最近一次运行（md / json / evidence-pack / pdf）
augur committee AAPL --preset value -q "护城河是在变宽还是变窄？"
augur valuation AAPL               # 两阶段 DCF，自动取 FCF、股本和净负债并注明来源
augur skill run earnings-prep AAPL # 内置研究 Skill：财报前 dossier（共 4 个，见下文）
augur watchlist add AAPL           # 加入自选
augur earnings --backfill          # 从 SEC 8-K 回填自选股的财报日期（需联网）
augur cycle                        # 自选股的财报周期：谁准备好了、缺什么、下一步做什么
```

除 `augur earnings --backfill` 外，上面的命令都在 CI 的离线冒烟测试里从全新安装跑过。取不到行情时（代码不存在、网络中断），命令显示 `WITHHELD (no data)` 和失败原因，以退出码 3 结束，不给分数（v14.5）。没有网络时，`augur analyze NVDA --pe 60 --roe 0.45` 可以手动传入指标，`augur backtest AAPL --demo` 使用离线合成数据，`augur cycle` 只读本地状态。

**英文输出**：大师的要点、理由和风险，共识说明，ETF 体检结论和 `augur report` 默认是中文。在任何命令前加全局选项 `--lang en`（`augur --lang en consensus SPY`），或设置一次 `AUGUR_LANG=en`（写进 shell 配置，或 MCP 服务、cron 任务的 `env`），之后的命令都输出英文；`--lang` 优先于 `AUGUR_LANG`，都不设时仍是中文。CLI 自身的标签一直是英文（v14.3 起 `augur backtest` 的 IC 摘要和 `list-personas` 也随 `--lang`），JSON 输出带 `lang` 字段。

<img src="docs/images/screenshots/v14/cli-analyze.png" alt="augur --lang en analyze AAPL" width="100%">

`augur --lang en analyze AAPL`（2026-12-09 实时数据）：自动取实时数据，18 位大师各自打分后汇总成共识信号、分数、置信度和 Kelly 仓位（中性共识的仓位为 0），再列出要点和多空中性各有哪些大师。要点直接取自大师规则的输出；截图加了 `--lang en`，所以是英文，不加时为中文。

---

## ✨ v14 新功能

### 取不到数据就不给结论（v14.5）

以前所有数据源都失败时（代码打错、网络中断、yfinance 限流），augur 会拿一组全零的指标让 18 位大师照常打分：`augur consensus ZZZZQX` 输出"NEUTRAL 4.6/10、置信度 57%"，还带着看多要点；Dashboard 显示"数据源：yfinance 实时"和 HOLD 4.6；`augur report` 打印 757 行大师给零分的报告。v14.5 起，数据层标记为没有数据的上下文**一律不出共识**：

```bash
augur --lang en consensus ZZZZQX ; echo $?    # WITHHELD (no data)，退出码 3
```

<img src="docs/images/screenshots/v14/cli-no-data.png" alt="augur --lang en consensus ZZZZQX：WITHHELD (no data)，退出码 3" width="100%">

`augur --lang en consensus ZZZZQX`（2026-12-10 实跑）：yfinance 和 stooq 都返回 404，共识显示 `WITHHELD (no data)`，分数 `--`、仓位 n/a，下面写明数据源、每个数据源的失败原因和建议，退出码 3。

- **命令行**：`analyze`、`consensus`、`report`、`fetch`、`committee` 同样处理；`--json` 时 stdout 仍是可解析的 JSON（`consensus_withheld`、`withheld_code`、`data_source`、`data_error`）。`augur fetch` 不再把 RSI 50.0、MACD 0.0000 这类默认值当数据显示，改为 `n/a`。
- **只有报价也不给结论**：yfinance 不可用时退到 stooq，只有价格、成交量和涨跌，基本面和技术指标全是默认值，同样不出共识（基金不受这条影响）。
- **接口与 MCP**：`/api/analyze`、`/api/report` 多了 `consensus_withheld`、`withheld_code`（`no_data` 或 `fund_too_few_applicable`）、`withheld_reason`、`data_error`；`data_source` 是实际命中的数据源（取不到时为 `none`），以前只要没抛异常就写 `yfinance`。MCP 工具同样说明没有数据。
- 不写学习记录；失败的取数结果不进缓存，重试会真的重新去取；手动传入指标（`--pe` 等）时照常分析。完整说明见 [docs/NO_DATA.md](docs/NO_DATA.md)。

<img src="docs/images/screenshots/v14/dashboard-no-data.png" alt="Dashboard 股票页：ZZZZQX 没有行情数据的红色横幅" width="100%">

Dashboard 股票页（`/stocks?ticker=ZZZZQX`，英文界面，2026-12-10）：红色横幅写明没有行情数据和原因；共识卡显示 WITHHELD 和 `--`，没有仓位、没有大师评分、没有"实时数据"徽标，也不生成深度报告。

v14.5 的其他变化：

- **回测资金算到最新一天**：v14.4 为了给 60 日远期收益留位置，把整段回放截在最新K线前 60 个交易日，资金模拟也停在约三个月前。现在 IC 窗口不变，资金窗口取最近 `--days` 个信号一直算到最新一天，两个窗口都会打印；`--days` 按交易日计；年化按市场（美股 252、A 股 242、港股 247）。**所以回测资金数字全部变了**，新数字见下文 [回测](#回测跟着信号交易能赚多少v143)。回测页显示最近 50 条信号，"胜率"卡片改名为"大师平均命中率"（它本来就是大师命中率的平均），不起作用的仓位下拉框已删除。
- **大师只说真的事**：Dalio 的随机指标 %K 以前恒为占位值 50，照常打印、照常计分，现在由K线算出快速 %K(14)，算不出时显示 N/A；ARPS 只列出成立的动量条件；Aschenbrenner、Serenity 讲 AGI / AI 需要行业证据，非 AI 行业走低适配路径（覆盖度 0.25）；Thiel、张磊、但斌、段永平（FCF 带单位）、Marks（PE 25 标为固定参考值）、Lynch 的要点不再说条件推不出的话。v14.4 的预注册研究是用占位 %K 算的，没有重跑，文中加了注记。
- **共识可复现**：汇总前按大师 ID 排序，同样输入总是同样分数（以前可能在 6.3 和 6.4 之间跳），部分分数和要点顺序会和 v14.4 不同。
- **代码写法**：裸 6 位 A 股 / 场内基金代码自动补后缀（`600519` → `600519.SS`，`159915` → `159915.SZ`）；港股 `00700.HK`、`700.HK` → `0700.HK`。
- **`augur risk-review` 两年对齐**：两年 10-K 切分方式不同时都按段落规则重新切分，避免切法不同造成假的"修改"；重新切分后一年不到另一年一半时各自保留原切分并注明。探查过的 32 份真实申报里没有遇到样式混用，效果来自模拟。分类关键词改为整词匹配，约 18% 的分类标签会变。
- **Dashboard**：界面语言只有一个来源（cookie > localStorage > 浏览器语言），侧栏按钮在中英之间切换；股票页全部本地化；本机访问不再被 `/api` 限流（`AUGUR_RATE_LIMIT_LOOPBACK=1` 恢复）；主题按钮不再挡住导航；中文接口的大师名和共识理由都是中文。
- **命令行**：不再刷 yfinance 的 pandas 警告；`augur portfolio` 对基金显示 n/a、写明按 $100,000 计算（`--capital` 可改）；自带的示例 YAML 大师移到 `personas/examples/`（不自动加载），`augur list-personas` 末尾不再出现"未加载"提示。

### 大师信号能赚钱吗？一次预注册检验（v14.4）

v14.3 发现按默认规则跟着共识交易跑输了买入持有。v14.4 接着问：有没有一种诚实的方法把大师们的读数变成仓位，并且比简单基准做得更好？研究方案——4 条规则（默认的 `majority`，以及把平均分、净票数、"平均分 × 一致度"换成仓位比例的 `mean_score`、`net_vote`、`agreement`）、2 个对照（买入持有、SMA200 趋势）、样本、窗口和通过标准——在评估任何规则之前单独提交，结果在之后的提交里追加。样本是项目已有的 37 只美股代码表（实际 36 只：XOM 当时没有回放记录，被剔除、不替换），另有 4 只 ETF 单独报告；样本外为 2024-01-03 至 2026-09-01（668 个交易日）；区间用平稳块自助法，并对 4 条规则做 Bonferroni 校正。

**结论：没有一条规则通过，默认仍是 `majority`。** 样本外，36 只股票等权组合：

| 规则 / 对照 | 夏普 | 总收益 | 最大回撤 | 平均仓位 |
|---|---|---|---|---|
| `majority`（默认） | 1.05 | +4.1% | −1.5% | 3.4% |
| `mean_score` | 1.42 | +11.2% | −3.5% | 15.6% |
| `net_vote` | 1.21 | +4.7% | −1.4% | 6.5% |
| `agreement` | 1.47 | +5.8% | −1.9% | 8.5% |
| 买入持有 | 1.63 | +79.8% | −18.7% | 100% |
| SMA200 趋势 | 1.42 | +39.2% | −13.5% | 70.7% |

四条规则对买入持有的夏普差点估计全部为负（−0.16 到 −0.57），对 SMA200 在 −0.37 到 +0.05 之间，所有区间都跨过 0；1.05–1.47 的夏普对应的是 3–16% 的平均仓位。也就是说，没有证据表明大师读数作为择时信号能多带来什么，但这不等于证明它没用：区间很宽，窗口基本是一段上涨行情，代码表也有幸存者偏差。**请把大师们当作研究视角和检查清单，而不是交易信号。** 完整方案与结果：[SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md)（数字见 [signal_study_2026-12.json](docs/research/signal_study_2026-12.json)）。

<img src="docs/images/screenshots/v14/signal-study.png" alt="预注册信号研究：样本外结果表与夏普差区间" width="100%">

研究图由提交的结果 JSON 生成（英文）：样本外结果表，以及每条规则相对买入持有、相对 SMA200 趋势的夏普差和 98.75% 区间。

想在某只股票上自己核对，回测可以用 `--rule` 换规则（CLI、`/api/backtest/run?rule=`、Dashboard 回测页的"信号规则"下拉框）；v14.4 时默认 `majority` 的数字与 v14.3 相同（v14.5 起资金窗口移到最新一天，数字随之变化，见下文）：

```bash
augur backtest MSFT --days 365 --rule mean_score         # 分数仓位，多一行"平均仓位"
```

v14.4 的其他变化：

- **英文界面补齐**：创建大师页和 Hermes 接入页也有了英文，26 个 Dashboard 页面在英文下都由测试保证不出现中文；`/api/backtest/run` 的 `summary` 跟随语言。
- **`augur risk-review` 读申报文件的样式**：风险标题按 10-K 的粗体 / 斜体 / 下划线识别，没有样式时按段落。最新 10-K 的风险条数：AAPL 29 → 28，MSFT 21 → 26，NVDA 31 → 24，JPM 61 → 43，KO 41 → 42，GOOGL 2 → 28。
- **SEC 前身实体**：XOM 的代码现在映射到一家还没有 10-K 的新控股公司；现在会找到前身 Exxon Mobil Corp（CIK 34088）并在输出里写明，XOM 重新有了基本面、回测和 risk-review（20 条风险，9 条修改）。见[数据源文档](docs/data-sources.md)第十节。
- SEC 的 JSON 数据改用压缩传输（AAPL companyfacts 3.86 MB → 0.28 MB）；CLI 回测只打印一次共识 IC。

### 回测：跟着信号交易能赚多少（v14.3）

`augur backtest` 以前只给 IC 和命中率。v14.3 起把回放出来的共识信号拿去"交易"：t 日收盘出信号、t+1 开盘成交；看多满仓、中性空仓、看空默认空仓（`--bearish short` 改为做空）；每单位换手扣 `--cost-bps`（默认 5）。结果和同期买入持有并排比较：总收益、年化收益、波动、夏普（`--risk-free` 可设无风险利率）、带日期的最大回撤、持仓时间和交易次数。少于 60 个交易日标为样本不足；回放没有信号时策略指标为空并写明原因。方法和局限见 [BACKTEST_METRICS.md](docs/BACKTEST_METRICS.md)。

```bash
augur backtest MSFT --days 365                           # 默认：5 bps，看空=空仓
augur backtest MSFT --days 365 --cost-bps 10 --bearish short --risk-free 0.04
augur backtest MSFT --days 365 --agents                  # 再列出每位大师单独跟随的结果
augur backtest MSFT --days 365 --rule mean_score         # v14.4：换一条分数仓位规则（见上文）
augur backtest SPY --days 365 --json                     # 完整结果（小数，含资金曲线）
```

**如实说结果：按默认规则跟着共识交易，按总收益算，试过的每个标的都跑输了买入持有。** 2026-12-10 用 v14.5 实跑 365 个交易日（默认设置；资金窗口：美股 2025-06-27 至 2026-12-09，510300.SS 2025-06-10 至 2026-12-10，2800.HK 2025-06-18 至 2026-12-10）：

| 标的 | 跟随共识 | 买入持有 |
|---|---|---|
| MSFT | −12.44%（夏普 −0.71，最大回撤 −16.70%，持仓 16.7% 的天数） | −6.79%（夏普 −0.01，最大回撤 −34.50%） |
| SPY | −3.75%（−0.43，−7.19%） | +18.99%（0.93，−11.46%） |
| QQQ | −1.94%（−0.13，−11.45%） | +19.28%（0.68，−19.91%） |
| 510300.SS | +4.66%（0.43，−11.74%） | +8.05%（0.39，−22.24%） |
| 2800.HK | −5.47%（−0.52，−11.86%） | −0.69%（0.06，−18.97%） |
| AAPL | 0%（365 天全是中性，从未持仓） | +75.36%（1.72，−13.80%） |

股票的共识是 18 位大师的等权多数票，多数大师多数日子是中性，策略大部分时间空仓。在买入持有上涨的标的上它错过了上涨；在 MSFT、2800.HK 这样买入持有下跌的标的上，它亏得反而更多。跟随共识的回撤都更浅，510300.SS 的夏普略高（0.43 对 0.39），但总收益都更低。MSFT、SPY、AAPL 的买入持有与 yfinance 直接计算一致（首个信号后的第一个开盘价到最后一个收盘价）。这是对现有信号的计量，不是推荐的交易方法。v14.4 用预注册研究试了别的规则（见上文），没有一条更好。v14.3、v14.4 时 README 里的数字（例如 MSFT +11.3% 对 +32.4%）是资金窗口截在约三个月前的结果。

<img src="docs/images/screenshots/v14/backtest-cli.png" alt="augur --lang en backtest MSFT --days 365" width="100%">

`augur --lang en backtest MSFT --days 365`（2026-12-10 实时数据，v14.5）：上面是各大师的 IC 和命中率，下面是跟随共识与买入持有的对比。资金窗口 2025-06-27 至 2026-12-09（最近 365 个信号，算到最新一天），IC 窗口 2025-04-02 至 2026-09-15（需要完整的远期收益，结束在最新K线前 60 个交易日）。总收益 −12.44% 对 −6.79%，夏普 −0.71 对 −0.01，最大回撤 −16.70% 对 −34.50%，持仓时间 16.71%，超额收益 −5.66%。

<img src="docs/images/screenshots/v14/backtest-page.png" alt="Dashboard 回测页：SPY 365 天资金曲线" width="100%">

Dashboard 回测页（`/backtest`，SPY，365 天，英文界面，2026-12-10，v14.5）：橙线是跟随共识，灰线是买入持有；上方卡片并排给出年化收益（−2.6% 对 12.8%）、最大回撤（−7.2% 对 −11.5%）、夏普（−0.43 对 0.93）和大师平均命中率（以前标为"胜率"，其实是大师 20 日命中率的平均，不是策略的胜率），下方是指标表。

- **ETF** 只用技术面回放，规则和实盘的基金共识相同（Dalio、Marks、Soros、ARPS 按覆盖率加权，不足 3 位不出共识、按空仓处理），不查 SEC，SPY 一年几秒钟跑完。ETF 画像（溢价、价差、规模）没有历史，不纳入回放。
- **没有 SEC 年报的股票**（港股、A 股，例如 0700.HK、600519.SS）只查一次就返回 `no_signals`（原因 `no_sec_annual_report`），只给买入持有，不编造基本面。
- **同版本的修复**：大宇的当日涨跌阈值改按小数（2% / 5% / 10% / 20%，以前从不触发）；`augur risk-review` 正确定位 NVDA、MSFT、JPM 的 Item 1A（NVDA 79 → 31 条，MSFT 3 → 21，JPM 由报错变为 61），下载 SEC 文件改用压缩，`risk-review MSFT` 从约 190 秒降到 6–10 秒。
- **英文覆盖其余部分**：大师对话人设与系统提示词、聊天提示词、Dashboard 各页与实时通道、机器人自己的文字（`AUGUR_<BOT>_LANG`）。见 [docs/I18N.md](docs/I18N.md)。

### 大师分析可以输出英文（v14.2）

- `augur --lang en <命令>` 或 `AUGUR_LANG=en` 把分析文字切成英文：18 位大师（含基金读数）的要点、理由和风险，共识与弃权说明，ETF 体检结论，`augur report` 的 Markdown 报告，以及 JSON 元数据里的理念标签。中文名的大师在英文里写作 Dan Bin、Li Lu、Duan Yongping、Zhang Lei、Dayu (BTCdayu)。
- MCP 工具 `augur_analyze`、`augur_consensus`、`augur_debate`、`augur_committee` 接受 `lang`；Dashboard 会带上界面语言（日文、韩文界面回落到英文）。两者都不设时输出中文，与 v14.1 逐字节相同。
- v14.3 补齐了大师对话用的人设和系统提示词、聊天机器人自身的文字（`AUGUR_<BOT>_LANG`）、对话模型的提示词和 Dashboard 的实时通道与各页面。v14.4 补齐了创建大师页和 Hermes 接入页，26 个 Dashboard 页面都有英文。仍是中文的：机器人的中文命令别名、Hermes 人设提示词、接口文档摘要。原理和新增语言的方法见 [docs/I18N.md](docs/I18N.md)。

### ETF 原生分析

<img src="docs/images/screenshots/v14/etf-consensus.png" alt="augur --lang en consensus SPY" width="100%">

`augur --lang en consensus SPY` 的输出（2026-12-09 实时数据）：基金共识为 NEUTRAL 5.8/10、置信度 48%，18 位中 4 位适用，Kelly 仓位为 n/a；下面是带总回报（今年以来、1 年、3 年和 5 年年化）的 ETF 概况、体检清单、4 位适用大师的读数（英文）和 14 位弃权的大师。

- **怎么识别 ETF**：yfinance 的 `quoteType` 为 ETF 或 MUTUALFUND，或者是 A 股基金代码（上交所 51 / 56 / 58 开头，深交所 15 开头）。`fetch`、`analyze`、`consensus`、`report` 对基金输出 ETF 概况，不再输出公司基本面。
- **ETF 概况**：规模（美元）、费率、分红率、类别、净值和净值日期、溢价折价（用净值日期当天的收盘价计算）、前十大持仓占比、买卖价差、成分股 PE。
- **体检清单**：费率高于 0.50% 或 1.00%、规模低于 5000 万美元（有清盘风险）、溢价折价绝对值超过 1%、前十大占比超过 50%、买卖价差超过 0.5% 时提示。缺数据无法检查的项列为"未检查"，不猜。
- **大师弃权**：规则读取公司财务数据的大师对基金返回"不适用"，不打分。哪些大师适用由一个测试决定：在 ETF 上改动公司字段，分数跟着变的大师就不适用。v14.0 只有 Dalio 适用；v14.1 起 Marks、Soros、ARPS 也有了基金读法，只看技术面、行情和 ETF 概况（相对 50 / 200 日均线、52 周区间、RSI、MACD、20 日波动率），共 4 位适用。
- **基金共识**：适用的大师至少 3 位时输出"基金共识"：等权，按数据覆盖率打折，不用为股票调过的行业权重、学习权重和新闻情绪调整；不给 Kelly 仓位，也不写入学习记录。价格、均线或 MACD 缺失时（例如只手填了价格），这几位以"技术指标缺失"弃权，共识为 WITHHELD，输出里分开列出"规则不适用"和"技术指标缺失"两类弃权。
- **数据来源和限制**：美股和港股 ETF 的净值来自 yfinance，不带日期，Augur 按最新一根 K 线的前一个交易日推断，并标注"推断"。A 股 ETF 的单位净值和真实净值日期来自新浪公开行情接口；免费数据源没有 A 股 ETF 的规模、费率和持仓，这几项显示为"未检查"。
- **溢价历史与总回报（v14.2）**：A 股 ETF 用东方财富的净值历史和同一天的收盘价对比，约 58 个交易日（平均值、最大偏离、偏离超过 1% 的天数；处理了分红和拆分），体检清单会标出持续溢价 / 折价（至少 20 个交易日里一半以上偏离超过 1%；2026-12-09 实跑 QDII ETF 513100.SS 平均溢价 +16.8%，58 天全部超过 1%）。美股、港股 ETF 显示来自 Yahoo 的总回报（今年以来、1 年、3 年 / 5 年年化）。没有跟踪误差，美股、港股 ETF 也没有净值历史。

<img src="docs/images/screenshots/v14/etf-premium-history.png" alt="augur --lang en fetch 510300.SS" width="100%">

`augur --lang en fetch 510300.SS`（2026-12-09）：A 股 ETF 有净值、净值日期和溢价折价，`Premium 58d` 一行汇总溢价历史（平均 −0.05%、最大 |0.54|%、没有一天超过 1%，2026-09-09..2026-12-07）；规模、费率和前十大占比显示为 `unknown`，体检清单把相关项列为 `Not checked (no data)`。

<img src="docs/images/screenshots/v14/dashboard-etf-card.png" alt="Dashboard 股票页的 ETF 卡片" width="100%">

Dashboard 股票页（`/stocks`，SPY，英文界面，2026-12-09）对 ETF 显示 ETF 概况卡片，v14.2 起多了总回报一行；共识卡片标为 Fund Consensus（中文界面为"基金共识"），仓位为 n/a，下方说明是几位大师的读数、不含公司基本面；评分卡里 4 位适用的大师和 14 位弃权（N/A）的大师都用英文名显示。

### 正确性修复

- **RSI 改为 Wilder 平滑**（与 TA-Lib 一致）。此前只看最近 14 个变化。读 RSI 的大师（arps、dalio、marks、munger、soros、serenity、dayu 和示例 `da-yu.yaml`，v14.5 起在 `personas/examples/`）分数会变。
- **非美元标的的金额换算成美元**：市值、FCF、营收等按汇率换算。腾讯（0700.HK）的市值此前被读成 $3,097.6B，现在约为 $397.5B。拿不到汇率时不换算，输出标明原币种。
- **大师规则**：大宇的波动率规则此前单位错误，从未触发；Thiel 和共识引擎的行业加权现在把 Communication Services（GOOGL、META、腾讯）算作科技；中性共识的仓位为 0。
- **输出**：`--json` 时 stdout 只有 JSON，进度提示改走 stderr；Dashboard 恐惧贪婪指数重新校准（VIX 28 显示为 Fear）；回测页不再用命中率推算收益、回撤和夏普，改为显示"未计量"（v14.3 起改为模拟交易的实测值，见上文）。

另外，README 新增了 [Augur 怎么用大模型](#-augur-怎么用大模型) 一节；`[llm]` extra 不再安装用不到的 `anthropic`；MCP 工具 `augur_configure` 弃用。完整列表见 [CHANGELOG](CHANGELOG.md)，升级影响见 [升级说明](#-升级说明)。

---

## 🧠 Augur 怎么用大模型

打分不用大模型，解读可以交给大模型。有三种用法：

| 模式 | 谁在思考 | 需要 API key 吗 | 怎么用 |
|---|---|---|---|
| 默认：确定性规则 | 18 位大师的规则和共识引擎 | 不需要 | `augur analyze` / `consensus` / `workflow` / Dashboard；手动传入指标时可以离线运行 |
| MCP / Skill：宿主 Agent 负责解读 | 你正在用的 Agent（如 Claude Code、Claude Desktop、Hermes）调用 Augur 的工具拿到分数和证据，再用它自己的模型解读 | 由宿主负责，Augur 不需要 | `claude mcp add augur -- augur-mcp`，或在 Claude Desktop 里配置 `augur-mcp`（见 [接入 Claude / Agent](#-接入-claude--agent)） |
| 可选：自带 key 的大师聊天 | 你配置的 OpenAI 兼容接口 | 需要 `OPENAI_API_KEY` | `pip install -e ".[llm]"`，设置 `OPENAI_API_KEY`，可选 `OPENAI_BASE_URL` 和 `AUGUR_CHAT_MODEL`（默认 `gpt-4o`）；用于 `augur chat` 和 Dashboard 的 `/chat`。不配置时聊天返回模板回复 |

还有一项默认关闭的付费功能：设置 `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1` 后，`augur guidance` 会用同一个 OpenAI 兼容接口从 10-K / 10-Q 中抽取管理层展望。

---

## 📖 财报研究流程

下面按实际使用顺序走一遍：加自选、回填财报日期、跑财报周期、查看研究产物。截图来自 AAPL、MSFT、NVDA 的真实数据（实时行情和 SEC EDGAR），终端截图只截取了输出的主要部分。

### 加入自选，回填财报日期

```bash
augur watchlist add AAPL
augur watchlist add MSFT
augur watchlist add NVDA
augur earnings --backfill
```

自选列表是财报周期的输入，`augur earnings`、`augur cycle` 和 Dashboard 的财报队列都从这里读取股票。

<img src="docs/images/screenshots/v13/earnings-backfill.png" alt="augur earnings --backfill" width="100%">

`augur earnings --backfill` 从 SEC 8-K（Item 2.02，业绩公告）读取每只自选股过去的财报日期，再按最近几次的发布间隔估算下一次，标为 `estimated`，不会标成"已确认"。你手工写进财报日历的条目不会被覆盖。需要联网并设置 `AUGUR_EDGAR_CONTACT_EMAIL`；用 `-t AAPL` 可以只回填指定股票。

### 一条命令跑完财报周期

<img src="docs/images/screenshots/v13/cycle.png" alt="augur cycle" width="100%">

`augur cycle` 对未来 N 天（默认 30 天，用 `--days` 修改）内要发财报的每只自选股，依次给出 dossier 是否就绪、dossier 内容、最近两次运行之间的变化和投资论文的变化，最后汇总 `ready X/Y` 和每只股票的下一步。它只读本地已保存的状态，不联网；缺什么会直接写出来，并给出补齐的命令。

### 研究产物

`augur dossier AAPL` 生成财报前 dossier，`augur report from-run AAPL` 基于最近一次运行生成研究报告，`augur skill run` 运行内置的研究 Skill。下面 `skill run earnings-prep` 和 `report from-run` 两张截图拍摄于 v14；`filing-delta`、`risk-review`、`eval personas` 三张拍摄于 v11，其中的数值和个别措辞来自旧版本，`risk-review` 那张还没有 v14.2 新增的“修改”一节。

<img src="docs/images/screenshots/v14/skill-earnings-prep.png" alt="augur skill run earnings-prep AAPL" width="100%">

`augur skill run earnings-prep AAPL`：18 位大师的共识，分歧点逐条引用证据 ID，没有证据支撑的分歧单独标为 "evidence gap"，并与上一次运行对比。下次财报日期取自本地财报日历，注明是 `confirmed` 还是 `estimated`；日历里没有时直接说明。执行前会检查每一步要用的能力、网络域名和本地资源是否在清单里声明过，有一项不通过就不执行。每次执行存为 RunBundle。

<img src="docs/images/screenshots/v11/skill-filing-delta.png" alt="augur skill run filing-delta AAPL" width="100%">

`augur skill run filing-delta AAPL`：自动取最近两份 10-K 的 XBRL 数据，列出变化不小于 5% 的项目。另外两个内置 Skill 是 `debt-covenant-review`（杠杆与利息覆盖率）和 `insider-cluster-review`（Form 4 内部人集中交易），详见 [Skill 使用指南](docs/skills-guide.md)。

<img src="docs/images/screenshots/v14/research-report.png" alt="augur report from-run AAPL" width="100%">

`augur report from-run AAPL`（先用 `augur workflow AAPL` 保存一次运行）：多空投票、大师在哪些维度上分歧（每条引用证据 ID，并写出什么事实能消除分歧）、大师一致的地方、缺证据的分歧，以及运行 ID、代码版本、步骤状态和证据覆盖率。

<img src="docs/images/screenshots/v11/risk-review.png" alt="augur risk-review AAPL" width="100%">

`augur risk-review AAPL`：对比最近两份 10-K 的风险因素章节，列出新增、删除、修改和措辞升级的风险。v14.2 起按全文配对，改写过的风险只在“修改”里列一次并注明与去年文字的相似度，章节引言段不再算作风险（AAPL 最近两份 10-K：新增 1、删除 0、修改 21、未变 7）。

<img src="docs/images/screenshots/v11/eval-personas.png" alt="augur eval personas AAPL" width="100%">

`augur eval personas AAPL`：基于 `augur backtest` 生成的历史记录，逐个去掉一位大师，看共识 IC 变好还是变差；分数恒定、没有信息量的大师单独列出。远期收益逐日重叠，置信区间偏乐观，只能用于筛查，不能直接当作权重。`augur eval factors` 给出每位大师的分数作为因子时的 IC 和 t 检验。

---

## 🎭 18 位投资大师

每位大师是对一种公开投资理念的规则化实现，覆盖价值、成长、宏观和中国市场。理由和要点默认用中文输出，加 `augur --lang en` 或设置 `AUGUR_LANG=en` 时输出英文（v14.2 起）。

| 流派 | 大师 |
|------|------|
| 🏦 经典价值 | Warren Buffett · Benjamin Graham · Charlie Munger · Philip Fisher |
| 🚀 成长创新 | Peter Lynch · Cathie Wood · Peter Thiel · Leopold Aschenbrenner |
| 🌍 宏观周期 | Ray Dalio · George Soros · Howard Marks · ARPS（加密 / 黄金） |
| 🇨🇳 中国价值 | 段永平 · 张磊 · 李录 · 但斌 · 大宇 |
| ⚙️ 特殊策略 | Serenity（AI 算力供应链） |

共识引擎按置信度、数据覆盖度和行业相关性加权，给出信号、分数、置信度和 Kelly 仓位建议。`augur list-personas` 列出全部大师 ID。

<img src="docs/images/screenshots/personas-hd2d.png" alt="Dashboard 大师页（英文界面）" width="100%">

Dashboard 大师页（`/personas`，英文界面，2026-12-10）：v14.3 起对比表单、流派筛选和卡片上的大师理念都是英文。

---

## 📊 Dashboard

`augur serve --open` 启动并打开 http://localhost:8000。侧边栏分为研究、大师、工具、系统四组。

| 页面 | 路径 | 功能 |
|---|---|---|
| 首页 | `/` | 行情和大师概览 |
| 股票分析 | `/stocks` | 输入代码，18 位大师同时分析；ETF 显示 ETF 概况卡片 |
| 大师 / 委员会 / 辩论 / 对比 | `/personas` · `/committee` · `/debate` · `/compare` | 大师一览、预设委员会、多轮辩论、五维雷达图 |
| 财报队列 / 记分卡 | `/earnings` · `/scorecard` | 财报事件和 dossier 缺项、财报后记分卡 |
| Thesis Journal / 研究收件箱 | `/thesis` · `/inbox` | 投资论文、证伪条件、决策日志；待处理事件 |
| 估值实验室 | `/valuation` | 两阶段 DCF 和敏感度网格 |
| 历史回测 | `/backtest` | 回放信号的 IC 排行，跟随共识与买入持有的资金曲线和指标（v14.3）；信号规则下拉框（v14.4）；资金曲线算到最新一天，IC 窗口与资金窗口分开显示（v14.5） |
| 历史 / 组合 / 自选 / 设置 | `/history` · `/portfolio` · `/watchlist` · `/settings` | 运行历史、Kelly 配置、定时分析、布局和大师子集 |

<img src="docs/images/screenshots/v14/dashboard-home.png" alt="Dashboard 首页" width="100%">

<details>
<summary>更多页面截图：财报队列、记分卡、Thesis Journal、估值实验室</summary>

<img src="docs/images/screenshots/v13/dashboard-earnings-queue.png" alt="财报队列页面" width="100%">

`/earnings`：财报队列，与 `augur earnings` 读同一份自选和财报日历。每只股票列出 dossier 还缺哪些项，以及补齐每一项的命令；估算的日期标为 `estimated`。

<img src="docs/images/screenshots/v13/dashboard-scorecard.png" alt="财报后记分卡页面" width="100%">

`/scorecard`：财报后记分卡，对照财报前后两次运行各回答了哪些研究问题。数据不够时显示 `unavailable` 和原因。目前 Dashboard 还没有地方保存"财报前 / 财报后"的运行配对，所以页面上还生成不了完整的记分卡；命令行的 `augur scorecard` 可以用。

<img src="docs/images/screenshots/v13/dashboard-thesis-journal.png" alt="Thesis Journal 页面" width="100%">

`/thesis`：记录投资论文的催化剂、风险和证伪条件，旁边是待回答的研究问题和决策日志。研究问题保存在本地，`augur dossier` 也能读到。截图里的内容是手工录入的示例。

<img src="docs/images/screenshots/v13/dashboard-valuation-lab.png" alt="估值实验室页面" width="100%">

`/valuation`：两阶段 DCF，修改输入后即时重算，给出牛市、基准、熊市三种情景和概率加权的公允价值，下方是 WACC × 永续增长率的敏感度网格。截图里的参数是示例输入。

</details>

---

## 🔌 接入 Claude / Agent

MCP server 提供 14 个工具（包括运行内置 Skill 的 `augur_run_skill`）、7 个研究 prompt 和 5 类只读资源（`augur://evidence/{id}`、`augur://runs/{id}`、`augur://thesis/{id}`、`augur://decisions/{id}`、`augur://ledger/{ticker}/{quarter}`），在 `mcp` 1.x 和 2.x 下都用真实的 stdio 会话验证过。

```bash
pip install -e ".[data,mcp]"
claude mcp add augur -- augur-mcp   # Claude Code：注册为 stdio MCP 服务器
```

Claude Desktop 配置示例：

```json
{
  "mcpServers": {
    "augur": { "command": "augur-mcp", "env": { "AUGUR_EDGAR_CONTACT_EMAIL": "you@example.com" } }
  }
}
```

分析、共识、辩论、委员会四个工具接受 `asset_type` 参数（`equity` / `etf` / `fund`，留空自动识别）。另外有 Hermes / OpenClaw 技能包（`src/skills/`，见 [docs/hermes-setup-guide.md](docs/hermes-setup-guide.md)），以及 Telegram、Slack、飞书和微信机器人。完整说明见 [docs/agent-integration-guide.md](docs/agent-integration-guide.md)。

---

## 💻 CLI 速查

```bash
# 分析
augur analyze AAPL [--persona buffett] [--json]
augur --lang en analyze AAPL                    # 任何命令：分析文字输出英文（或 AUGUR_LANG=en）
augur consensus SPY · augur fetch 510300.SS · augur report SPY   # ETF 同样适用
augur workflow TSLA --steps fetch,analyze,consensus,committee,debate,sentiment
augur committee NVDA --agents buffett,munger,dalio
augur batch AAPL MSFT NVDA

# 研究产物
augur report from-run AAPL [--format json]      # 共识 + 分歧图 + 来源与耗时
augur export AAPL --format md|json|evidence-pack|pdf [-o 路径] [--run-id ...]
augur records verify-pack pack.zip              # 校验证据包每个文件的 SHA-256
augur dossier AAPL                              # 财报前 dossier
augur valuation AAPL [--fcf 100e9 --shares 15e9 --growth 0.08 --wacc 0.10]
augur risk-review AAPL                          # 最近两份 10-K 的风险因素变化
augur records ledger AAPL                       # 最近两次运行之间变了什么
augur thesis-delta AAPL                         # 有效的投资论文对照最近两次运行（离线）
augur scorecard AAPL [--pre RUN --post RUN]     # 财报后记分卡
augur cycle [--days 30] [--format markdown]     # 自选股的财报周期
augur filing-delta AAPL --new q3.json --prev q2.json

# 内置研究 Skill（执行前检查权限，结果存为 RunBundle）
augur skill list · augur skill show filing-delta
augur skill run earnings-prep|filing-delta|debt-covenant-review|insider-cluster-review AAPL

# 评估（基于 augur backtest 生成的记录）
augur backtest MSFT --days 365 [--demo]        # IC + 跟随共识 vs 买入持有的收益、回撤、夏普
augur backtest MSFT --cost-bps 10 --bearish short --risk-free 0.04 [--agents] [--json]
augur backtest MSFT --rule mean_score           # 仓位规则：majority（默认）/ mean_score / net_vote / agreement（v14.4 研究：都没胜过买入持有）
augur eval ic
augur eval personas AAPL [--horizon 20]         # 共识 IC、命中率、逐个去掉大师的边际贡献
augur eval factors AAPL                         # 每位大师分数作为因子的 IC、t 值、p 值

# 研究记录
augur records decisions list|resolve|report     # 决策结果与胜率
augur records comments add|list|resolve         # 对运行、论文、决策、证据的评论
augur records citations report|list|accept|reject|fixed   # 引用纠错队列
augur records audit [--action ...]              # 审计日志
augur records prune-funds [--apply]             # 从学习记录中删除 v14 之前的 ETF 预测（默认只演练）

# 数据
augur fetch AAPL · augur sentiment AAPL · augur insider AAPL · augur doctor
augur earnings --days 30 · augur earnings --backfill

# 监控与服务
augur watchlist add AAPL · augur watchlist show · augur watchlist watch AAPL NVDA --interval 60
augur cron run · augur cron start
augur serve [--port 8000] · augur mcp-server · augur skill profiles · augur skill compat
```

`augur --help` 列出全部 38 个顶层命令（pip 安装时不显示 `augur update`，为 37 个）。v12.2 起命令按组归类（`watchlist` / `cron` / `report` / `records` / `eval` / `skill`）。旧的平铺写法（如 `watchlist-add`、`research-report`、`ic-report`、`ledger`）在 v14 中仍然可用，执行时会在 stderr 提示新写法。`augur report AAPL` 等同于 `augur report run AAPL`。

<img src="docs/images/screenshots/v13/cli-help.png" alt="augur --help" width="100%">

---

## 🧭 功能成熟度与已知限制

如实标注，避免把"有代码"当成"能用"。

| 状态 | 范围 |
|---|---|
| 稳定 | 18 位大师的分析与共识、上面列出的命令行研究流程、Dashboard 主要页面、MCP server、RunBundle 与导出、数据源链（yfinance，SEC EDGAR 覆盖美股财报字段） |
| 可用，有明确边界 | ETF 分析：4 位大师给基金读数，基金共识等权、不给仓位、不写学习记录；A 股 ETF 有净值、溢价折价和约 58 天的溢价历史，但没有规模、费率和持仓；美股、港股 ETF 有总回报，没有净值历史；没有跟踪误差。<br>`augur backtest` 的资金指标：默认的股票共识是 18 位大师的等权多数票，多数日子是中性，策略大多空仓；`--rule` 另有三种分数仓位规则，v14.4 的预注册研究里四种规则在样本外都没有胜过买入持有（这是计量，不是交易信号）；股票只覆盖有 SEC 年报的公司，ETF 只用技术面回放；成本只有固定 bps；按市场年化（美股 252、A 股 242、港股 247，港股的天数尚未对照交易所日历核实）；资金窗口算到最新一天，IC 窗口结束在最新K线前 60 个交易日。<br>英文（`--lang en`）：26 个 Dashboard 页面都有英文；机器人中文命令别名、Hermes 人设提示词和接口文档摘要仍是中文；日文、韩文回落到英文。<br>内置 Skill（4 个）：只运行内置清单；债务约束默认用参考阈值，不是信贷协议条款。<br>分歧图：按大师的分维度评分推导并引用证据，维度到指标的映射是固定表。<br>`augur risk-review`：按文本相似度配对；风险标题按 10-K 的粗体 / 斜体 / 下划线样式识别（没有样式时按段落）；两年的切分方式不一致时按段落规则重新对齐（v14.5，真实申报里还没遇到过，效果来自模拟）；中文输出大部分仍是英文；INTC、MCD、IBM、MRK、NKE 几乎找不到风险。<br>取不到数据：所有数据源失败或只有报价时不出共识、退出码 3（v14.5）；但 `stoch_d` 仍是占位值，beta 1.0、IV 20% 的默认值、当缺失处理的 0（`$0.0B`、`PE 0.0`）仍会被当成数据打印。<br>`augur eval`：单只股票的时间序列 IC，远期收益重叠，显著性偏乐观，只用于筛查。<br>`augur guidance`：需要 `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1`，会调用付费大模型。<br>PDF 导出：需要 `[export]`。 |
| 实验（默认关闭） | rolling-IC 动态权重（`AUGUR_FORCE_RIC=1`）、学习权重（`AUGUR_FORCE_LEARNED=1`）。两者都还没有通过预注册的样本外验证 |
| 只有代码、没有入口 | `augur.experimental` 下的会计质量、资本配置、辩论引擎（Dashboard 的 `/debate` 用的是另一套实现）、相对估值、组合风险。有单元测试，但 CLI、Dashboard 和 MCP 都没有调用，可以当库用，不算产品功能 |
| 尚未计量 | 运行记录里的 token 用量（目前只记录耗时） |

---

## 🔄 升级说明

### 从 v14.4 升级到 v14.5

命令用法不变，`augur portfolio` 多了 `--capital`。需要注意的变化：

| 变化 | 影响与处理 |
|---|---|
| 取不到数据时不给结论，**退出码 3** | `analyze` / `consensus` / `report` / `fetch` / `committee` 在所有数据源失败或只有报价时显示 `WITHHELD (no data)` 并以 3 结束；只判断 0 / 非 0 的脚本请单独处理 3。接口多了 `consensus_withheld`、`withheld_code`、`withheld_reason`、`data_error`，`data_source` 是实际数据源（取不到时为 `none`）。见 [docs/NO_DATA.md](docs/NO_DATA.md) |
| 回测资金窗口算到最新一天 | 每个标的的资金数字都变了，默认 `majority` 也一样；IC 窗口不变。接口多了 `ic_window`、`pnl_window`、`metrics.avg_master_hit_rate`，`win_rate` 是弃用别名，`strategy=` 仍接受但不起作用；A 股、港股的年化改为 242 / 247 天 |
| 共识按大师 ID 排序；Dalio 读真实 %K；多位大师的要点改写 | 部分共识分数、要点顺序和 Dalio 的分数与 v14.4 不同；保存过旧分数做对比时请注意 |
| 代码规范化 | `600519` 记作 `600519.SS`，`00700.HK` 记作 `0700.HK`；历史和学习记录用规范化后的代码 |
| 示例 YAML 大师移到 `personas/examples/` | 如果你依赖过自带的 `personas/custom/da-yu.yaml` / `thiel.yaml`，它们现在不自动加载；复制回 `personas/custom/` 时请换一个不和内置大师重名的 `agent_id` |
| 本机访问不再被 `/api` 限流 | 经反向代理的请求仍限流；要让本机也限流，设 `AUGUR_RATE_LIMIT_LOOPBACK=1` |
| `risk-review` 分类关键词整词匹配，两年切分对齐 | 约 18% 的风险分类标签会变；JSON 多了 `segmentation_mode` 等字段；存过旧结果的脚本要重跑 |

### 从 v14.3 升级到 v14.4

命令用法不变，`augur backtest` 多了 `--rule`。需要注意的变化：

| 变化 | 影响与处理 |
|---|---|
| 回测默认规则不变 | `majority` 的数字与 v14.3 相同；只有用了 `--rule` 才不同 |
| CLI 回测不再单独打印 `Consensus IC (20d):` 一行 | 上面的 IC 摘要里已经有共识 IC；按这一行取值的脚本请改读 `--json` |
| `/api/backtest/run` 的 `summary` 跟随语言 | `?lang=en`、英文界面的 cookie 或 `AUGUR_LANG=en` 时为英文；响应多了 `lang` 和 `metrics.avg_position`，`pnl` 多了 `rule`，用了前身实体时有 `sec_entity` |
| `risk-review` 按申报文件的样式找风险标题 | 风险条数又变了一次（例如 MSFT 21 → 26，JPM 61 → 43）；存过旧结果的脚本要重跑 |
| XOM 解析到 SEC 前身实体 | XOM 重新有基本面、回测和 risk-review，输出里写明申报实体 |

### 从 v14.2 升级到 v14.3

命令用法不变，`augur backtest` 只是多了参数。需要注意的变化：

| 变化 | 影响与处理 |
|---|---|
| 回测的收益、回撤、夏普改为模拟交易的实测值 | 回测页和 `/api/backtest/run` 的 `metrics` 不再是 `null`（只有完全没有信号时才是）；完整结果在 `pnl` 里，数值是小数 |
| 弃权的大师不再在回测里留下中性 5.0 的记录 | ETF 和常弃权的大师，回测记录数、IC 和 `augur eval` 的输入会变；要和旧数字比较就重跑 |
| 大宇的当日涨跌阈值按小数（2% / 5% / 10% / 20%） | 涨跌超过 2% 的日子大宇的分数会变，实时共识随之略变 |
| `risk-review` 重新定位 Item 1A | NVDA、MSFT、JPM 等的风险条数和以前不同；存过旧结果的脚本要重跑 |
| 机器人文字可切英文 | 默认仍是中文；`AUGUR_<BOT>_LANG=en` 只切换机器人自己的文字，webhook / cron 模式下大师分析仍按 `AUGUR_LANG`，全英文设 `AUGUR_LANG=en` |
| Dashboard 写 cookie `augur_lang` | 切换界面语言后，服务端渲染的文字刷新一次就跟着切换 |

### 从 v14.1 升级到 v14.2

命令用法不变；不加 `--lang`、不设 `AUGUR_LANG` 时分析文字也不变。需要注意的变化：

| 变化 | 影响与处理 |
|---|---|
| 实时数据填了 `change_pct`（小数，以前一律是 0） | 大宇在实时运行里的数据覆盖率从 0.7 升到 1.0，在实时共识里的权重略升；`augur watchlist watch` 显示真实的当日涨跌 |
| `risk-review` 配对改写过的风险 | `unchanged_risks` 现在只数文本相似度 ≥ 0.95 的风险，改写过的在新的 `modified_risks` 里 |
| ETF 溢价历史与总回报 | ETF 概况的 `source` 可能是 `yfinance+sina+eastmoney`；A 股 ETF 每次获取最多多 3 个东方财富请求（缓存 6 小时），美股、港股基金多 1 个 Yahoo 请求 |
| v14 之前的 ETF 学习记录 | 可选：`augur records prune-funds` 先显示会删什么；停掉 Dashboard 和 cron 后加 `--apply`（会先备份） |

### 从 v14.0 升级到 v14.1

命令用法不变。需要注意的变化：

| 变化 | 影响与处理 |
|---|---|
| ETF 有了真实的基金共识 | 多数 ETF 现在有信号和分数（不给仓位）；解析输出的脚本不要再假定 ETF 一律 WITHHELD。自选盯盘和 `augur cron` 的提醒对 ETF 也可能触发，不出共识时不会提醒 |
| ATR 改用真实波幅，阈值重校 | Munger（>3% → >5.75%）和 Dalio（<2 / >5 → <3.75 / >9.25）在个别标的上的分数会变，整体触发率不变。见 [ATR 重校说明](docs/research/ATR_RECALIBRATION_2026-11.md) |
| 回测与实盘同口径 | 回测和分市况 IC 的数字和旧版本对不上；在意可比性的话升级后重跑基线 |
| 收盘后预测按下一交易日收盘入场 | 只影响新写入的学习记录 |

### 从 v13 升级到 v14

命令用法不变，但有些分数和输出会变：

| 变化 | 影响与处理 |
|---|---|
| RSI 改为 Wilder 平滑 | arps、dalio、marks、munger、soros、serenity、dayu 和自定义 `da-yu.yaml` 的分数会变，RSI 在 30 / 70 附近的标的变化最明显。如果你保存了 v13 的分数做对比，请注意这一项 |
| 大宇的波动率规则开始生效 | 仓位风险维度相对 v13 的变化：20 日波动率低于 15% 不变，15–25% 减 1，25–40% 减 2，40–60% 减 3，高于 60% 减 4；该维度占大宇总分的 20% |
| 非美元标的的金额按美元计 | 港股、A 股以及财报货币不是美元的标的（如部分 ADR）：`market_cap`、`fcf`、`revenue` 等是十亿美元，价格仍是交易货币。自己读取 `MarketContext` 的代码请注意单位 |
| Communication Services 算作科技 | Thiel 和共识引擎的行业加权对 GOOGL、META、腾讯等的判断会变 |
| 中性共识的仓位为 0 | 此前 `analyze` 会给出 0.6% 这样的小仓位 |
| ETF 不再给 18 位大师的共识 | 输出 ETF 概况、体检清单和适用大师的读数，v14.0 的共识为 WITHHELD（v14.1 起 4 位适用大师给出基金共识）。基金的 `pe` / `pb` 为 0，成分股口径的值在 `etf` 字典里。以前把 ETF 当股票分析得到的结果不要再沿用 |
| `--json` 时进度提示改走 stderr | stdout 只有 JSON。从 stdout 解析提示文字的脚本请改读 stderr |
| `[llm]` 不再安装 `anthropic`；MCP `augur_configure` 弃用 | 代码从未用到它们。自定义代码需要 `anthropic` 时请自行安装 |
| Dashboard 回测接口的收益、回撤、夏普为 `null` | 此前是用命中率推算的，不是实测值 |

学习数据的 schema 仍是 2，不会作废。按旧 RSI 记下的待结算预测照常结算。v14 之前分析 ETF 时写入的学习记录还留在原处，会给相关大师的准确率混入少量噪声；v14.2 起可以用 `augur records prune-funds` 清理。

### 从更早版本升级

依次完成各版本的迁移步骤，要点如下：

- **v13**：需要 Python 3.10+；五个没有产品入口的模块移到 `augur.experimental.<同名>`（如 `augur.accounting` → `augur.experimental.accounting`）；删除兼容转发模块 `augur.coordinator`、`augur.skill_spec`、`augur.mcp_entry`。
- **v12**：学习权重文件升级为 schema 2，首次加载时 v11 记下的结算结果作废（待结算的预测保留）；命令分组，旧的平铺写法仍可用。
- **v11**：见 [docs/RELEASE_NOTES_v11.md](docs/RELEASE_NOTES_v11.md)，包括 `Optional` 持股字段、默认关闭的动态权重、默认只监听 `127.0.0.1` 等。

每一版的完整说明见 [CHANGELOG.md](CHANGELOG.md)。

---

## 🔒 数据与隐私

- 所有状态保存在本地数据目录（默认 `~/.augur`，用 `AUGUR_DATA_DIR` 修改）。没有遥测；默认单用户、无需注册（可用 `AUGUR_MULTI_USER=1` 开启多用户模式）。
- 会发出的网络请求：行情、基本面和汇率（yfinance、SEC EDGAR）；A 股 ETF 净值（新浪行情 `hq.sinajs.cn`）和净值历史（东方财富 `api.fund.eastmoney.com`）；可选的大模型调用（只在你设置了 `OPENAI_API_KEY` 并使用聊天或 guidance 抽取时）；Dashboard 页面从 jsDelivr CDN 加载 Chart.js。
- Dashboard 默认只监听本机。需要对外开放时先设置 `AUGUR_API_TOKEN`，详见 [docs/self-hosted-guide.md](docs/self-hosted-guide.md)。

主要环境变量：

| 变量 | 作用 |
|---|---|
| `AUGUR_DATA_DIR` | 数据目录 |
| `AUGUR_EDGAR_CONTACT_EMAIL` | SEC EDGAR 要求的联系邮箱（未设置时使用占位值并告警） |
| `AUGUR_API_TOKEN` / `AUGUR_MULTI_USER` | Dashboard `/api/*` 鉴权 |
| `AUGUR_CORS_ORIGINS` | 允许的跨域来源 |
| `AUGUR_FORCE_RIC` / `AUGUR_FORCE_LEARNED` | 打开实验性的动态权重 |
| `AUGUR_LANG` | 大师分析文字的语言：`zh`（默认）或 `en`；`augur --lang` 优先 |
| `AUGUR_<BOT>_LANG` | 单个机器人自身文字的语言（`AUGUR_TELEGRAM_LANG`、`AUGUR_SLACK_LANG`、`AUGUR_LARK_LANG`、`AUGUR_WECHAT_LANG`、`AUGUR_WECOM_LANG`）；没有时用 `AUGUR_LANG`，默认中文 |
| `AUGUR_SKIP_MACRO_FETCH` | 跳过 VIX / SPY 宏观数据拉取（离线或 CI） |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | 启用基于大模型的 guidance 抽取（付费，使用下面的 OpenAI 兼容接口） |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | 可选：大师聊天和 guidance 抽取用的 OpenAI 兼容接口（需要 `[llm]`；不设地址时使用 OpenAI 官方） |
| `AUGUR_CHAT_MODEL` / `AUGUR_CHAT_MAXTOK` | 可选：聊天用的模型名（默认 `gpt-4o`）和最大输出 token（默认 1024） |

---

## 🔧 开发

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,data,mcp]" "ruff>=0.16,<0.17" build

make verify     # 全量测试 + ruff + 构建 wheel / sdist 并输出 sha256
make lint       # ruff（规则集固定为 E4/E7/E9/F）
make test-wheel # 在全新虚拟环境里安装构建产物并做冒烟检查
```

- 测试使用独立的临时 `AUGUR_DATA_DIR`，不会写入你的 `~/.augur`，在完全断网的环境下也能全部通过。
- CI：`Tests` 在 Python 3.10 / 3.11 / 3.12 上跑全量测试；`Hermetic Smoke` 分别从 wheel 和 sdist 全新安装，跑 ruff、pip-audit 和上面列出的 README 命令。
- 贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 📚 文档

| 文档 | 内容 |
|---|---|
| [docs/ROADMAP.md](docs/ROADMAP.md) | 路线图：当前阶段、每一步的验证点、v14 之后的候选与待决事项 |
| [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md) | 面向用户的更新说明 |
| [CHANGELOG.md](CHANGELOG.md) | 每个版本的完整变更 |
| [docs/data-sources.md](docs/data-sources.md) | 数据源与字段来源 |
| [docs/I18N.md](docs/I18N.md) | 分析文字的多语言实现，以及如何新增一种语言 |
| [docs/NO_DATA.md](docs/NO_DATA.md) | v14.5 取不到数据时不给结论：判定规则、退出码 3、接口字段、代码规范化 |
| [docs/research/SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) | v14.4 预注册研究：大师读数能否变成仓位——方案、结果与局限 |
| [docs/schema-reference.md](docs/schema-reference.md) | EvidenceItem / Claim / StepResult / RunBundle / SkillSpec |
| [docs/api-reference-v11.md](docs/api-reference-v11.md) | Python API / REST / MCP |
| [docs/examples.md](docs/examples.md) | 实战示例 |
| [docs/self-hosted-guide.md](docs/self-hosted-guide.md) | Docker / systemd / 反向代理 / 鉴权 |
| [docs/reviews/](docs/reviews/) | 项目评审记录 |
| [docs/INDEX.md](docs/INDEX.md) | 全部文档索引 |

---

## 📝 更新日志

<details open>
<summary><strong>v14.5.0 — 取不到数据就不给结论 (current)</strong></summary>

- 所有数据源失败或只有报价时，共识显示 `WITHHELD (no data)`，命令行退出码 3，接口返回 `consensus_withheld` / `withheld_code` / 真实的 `data_source`，Dashboard 显示红色横幅；不写学习记录，失败不缓存。
- 回测资金算到最新一天（IC 窗口不变），`--days` 按交易日，按市场年化；回测页最近 50 条信号、"大师平均命中率"、删除仓位下拉框。
- 大师要点只说成立的条件（Dalio 真实 %K 等）；共识按大师 ID 排序可复现；A 股 / 港股代码规范化。
- `risk-review` 两年切分对齐、分类整词匹配；Dashboard 语言单一来源、股票页本地化、本机不限流；示例 YAML 移到 `personas/examples/`。

</details>

<details>
<summary><strong>v14.4.0 — 对大师信号的一次预注册检验</strong></summary>

- 预注册研究在 36 只美股的样本外（2024-01-03 至 2026-09-01）检验了把大师读数变成仓位的 4 种方法：没有一种通过，对买入持有的夏普差点估计全部为负，默认仍是 `majority`。请把大师们当作研究视角，而不是交易信号。
- `augur backtest --rule`（CLI、接口、Dashboard）：`majority`（默认，不变）、`mean_score`、`net_vote`、`agreement`。
- 创建大师页和 Hermes 接入页有了英文（26 个页面全部覆盖）；回测接口的摘要跟随语言。
- `risk-review` 按申报文件样式找风险标题；SEC 前身实体（XOM）；EDGAR 的 JSON 改用压缩。

</details>

<details>
<summary><strong>v14.3.0 — 回测开始算钱、大宇单位、risk-review Item 1A、其余部分的英文</strong></summary>

- 回测把回放的共识信号拿去交易（t+1 开盘成交、按换手扣成本），和买入持有比较收益、回撤、夏普；新参数 `--cost-bps`、`--bearish`、`--risk-free`、`--agents`、`--json`；Dashboard 回测页有资金曲线。按默认规则跟着共识交易，试过的标的全部跑输买入持有。
- ETF 只用技术面回放（同实盘基金共识规则）；没有 SEC 年报的股票直接返回 `no_signals`；弃权的大师不再留 5.0 记录。
- 大宇的当日涨跌单位修正；`risk-review` 正确定位 NVDA、MSFT、JPM 的 Item 1A，SEC 下载改用压缩。
- 英文覆盖大师对话人设、聊天提示词、Dashboard 各页与实时通道、机器人文字（`AUGUR_<BOT>_LANG`）。

</details>

<details>
<summary><strong>v14.2.0 — 大师分析可输出英文、ETF 溢价历史、risk-review 识别改写</strong></summary>

- 英文输出：`augur --lang en`、`AUGUR_LANG=en`、MCP 的 `lang` 和 Dashboard 的界面语言会把 18 位大师的分析、共识说明、ETF 体检结论和 `augur report` 切成英文；默认仍是中文，输出不变。
- ETF：A 股溢价折价历史和持续溢价体检；美股、港股基金的总回报。
- `augur risk-review` 把改写的风险列为“修改”；新增 `augur records prune-funds`；实时 `change_pct`；回测回放有 52 周与 200 日字段；行情上下文带 VIX / 市况。

</details>

<details>
<summary><strong>v14.1.0 — ETF 的真实基金共识、不再把占位的 5.0 当分数、真实波幅 ATR</strong></summary>

- 基金共识：Marks、Soros、ARPS 加上 Dalio 共 4 位大师给 ETF 读数，合成不带仓位的"基金共识"；技术指标缺失时仍不出共识，弃权按原因分开写。
- 不出共识时，Dashboard、`augur cron`、`augur watchlist watch`、聊天机器人、Skill 和 MCP 都显示 WITHHELD，不再显示 5.0，也不再对占位值发提醒。
- 真实波幅 ATR 并重校 Munger / Dalio 阈值；回测上下文与实盘同口径；收盘后预测按下一交易日收盘入场；股息率单位修正。

</details>

<details>
<summary><strong>v14.0.0 — ETF 原生分析、正确性修复、讲清楚大模型的角色</strong></summary>

- ETF 原生分析：识别 ETF，输出规模、费率、净值（A 股带真实净值日期）、按净值日期对齐的溢价折价、前十大占比和体检清单；规则不适用的大师弃权，适用不足 3 位时不给共识和仓位，也不写学习记录。
- 正确性：Wilder RSI、非美元金额换算成美元、大宇波动率单位、Communication Services 算作科技、中性仓位为 0、`--json` 只输出 JSON、恐惧贪婪指数校准。
- 大模型的角色：新增 [Augur 怎么用大模型](#-augur-怎么用大模型)；`augur_configure` 弃用；`[llm]` 不再安装 `anthropic`。

</details>

<details>
<summary><strong>更早版本</strong></summary>

- v13.0.0：`augur earnings --backfill` 从 SEC 8-K 回填财报日期；需要 Python 3.10+；精简公开 API。
- v12.2.0：命令分组（`augur --help` 从 47 项减到 38 项），Dashboard 侧边栏分组并补上财报相关页面。
- v12.1.0：`augur cycle`、`augur scorecard`、`augur thesis-delta`。
- v12.0.0：每条学习预测按自己的日期结算；财报队列、dossier 接上真实的自选和运行记录；包含未单独发布的 v11.0.0 正式版内容。
- v11.0.0-rc1：研究底座（EvidenceItem、RunBundle、SkillSpec）、Thesis Journal、分歧图、估值实验室。
- v10.15.0 及更早：SEC EDGAR 基本面、`augur doctor`、终端界面、委员会、Hermes Agent 接入。

完整记录见 [CHANGELOG.md](CHANGELOG.md)。

</details>

---

<div align="center">

MIT License · 作者 [BruceLanLan](https://github.com/BruceLanLan)（X：[@BruceBlue](https://x.com/BruceBlue)）

*仅供学习研究，不构成投资建议*

</div>
