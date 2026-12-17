# 研究闭环：只用命令行走完一轮（v15.1）

[English](en/RESEARCH_LOOP.md)

v15.1 之前，论点、研究问题、决策只能在仪表盘的「论点日志」页里建，前期指引（guidance）根本没有入口，所以
`augur cycle` 从命令行永远到不了 ready；运行里也不记录论断（claim）id，`records citations report`
和 `records comments add claim …` 没法核对 id。v15.1 补上了这两处（ROADMAP 第 56 项）。

## 一轮完整流程

```bash
augur watchlist add AAPL
augur earnings --backfill                 # 从 SEC 8-K Item 2.02 补财报日历（需要联网）
augur workflow AAPL                       # 保存一次分析运行；运行里带论断 id
augur records thesis add AAPL "服务业务利润率继续扩张" \
      --catalyst "服务收入增长" --risk "监管" --falsify "服务收入下滑"
augur records questions add AAPL "服务收入增速是否高于 15%？"
augur records questions answer q_xxxxxxxx "电话会前待定" --confidence low
augur records decisions record AAPL wait --reasoning "等财报"
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9
augur cycle --days 60                     # AAPL：Readiness: ready
```

之后照常：`augur dossier AAPL`（会前）、`augur thesis-delta AAPL`、`augur scorecard AAPL`（会后）。

## `augur cycle` 什么时候算 ready

只看下面四件事，论点、问题、决策不影响 ready（它们供 `thesis-delta`、`scorecard`、`dossier` 使用）：

| 条件 | 怎么补 |
|---|---|
| 自选股里有这个代码 | `augur watchlist add AAPL` |
| `--days` 窗口内有财报日 | `augur earnings --backfill`；按申报节奏估出的日期可能在 30 天之外，用更长的 `--days` |
| 有保存的分析运行（`fundamentals_snapshot`） | `augur workflow AAPL` |
| 最近一次分析运行里有 SEC/EDGAR 证据（`recent_filings`） | 在能访问 SEC EDGAR 时重跑 `augur workflow AAPL` |
| 有前期指引记录（`prior_guidance`） | `augur records guidance add …` |

（`augur guidance AAPL` 是另一个命令：用大模型从 10-K/10-Q 里提取管理层展望，默认关闭，不写指引记录。）

## 新命令

全部在 `augur records` 下，顶层命令数不变（39 个）。

| 命令 | 作用 |
|---|---|
| `records thesis add TICKER STATEMENT [--catalyst …] [--risk …] [--falsify …] [--run-id ID]` | 新建论点；不给 `--run-id` 时关联最近一次分析运行 |
| `records thesis list [--ticker T] [--status active\|weakened\|refuted\|confirmed\|all]` | 列出论点 |
| `records thesis status THESIS_ID STATUS [--reason …]` | 改状态：`refuted` / `confirmed` 即结束论点，`weakened`，或改回 `active` |
| `records questions add TICKER QUESTION [--context …]` | 新建研究问题 |
| `records questions answer QUESTION_ID ANSWER [--confidence high\|medium\|low] [--run-id ID]` | 回答问题；不给 `--run-id` 时记最近一次分析运行 |
| `records questions list [--ticker T] [--status open\|answered\|stale\|all]` | 列出问题 |
| `records decisions record TICKER buy\|sell\|hold\|wait [--reasoning …] [--run-id ID …] [--thesis-id ID …]` | 记录决策；不给 `--run-id` 时关联最近一次分析运行 |
| `records guidance add TICKER --metric M --period P --low X --high Y [--source S] [--date YYYY-MM-DD]` | 记录一条管理层指引区间 |
| `records guidance list TICKER` | 列出指引 |

规则与仪表盘接口完全相同（同一段代码 `augur.research_records`）：

- 代码：`^\^?[A-Za-z0-9.\-]{1,15}$`，存为大写；
- 决策动作只能是 `buy` / `sell` / `hold` / `wait`（大小写不限）；
- 论点、问题、理由最长 5000 字；催化剂/风险/证伪条件每条最长 500 字、最多 50 条；
- 指引的 `--low` 不能大于 `--high`，日期须为 `YYYY-MM-DD`。

退出码按 [NO_DATA.md](NO_DATA.md)：输入不合法、点名的论点/问题/运行不存在时退出 1，说明写到 stderr。
界面文字随 `--lang`（默认中文）；校验说明本身是英文。

写入位置与仪表盘相同：`<数据目录>/thesis/theses.json`、`thesis/questions.json`、`thesis/decisions.json`、
`guidance/<TICKER>.json`。每次写入都记一条审计日志（`augur records audit`）。仪表盘每次请求都从磁盘读取，
命令行新建的记录刷新页面即可看到（v15.1 发布前评审修正：此前仪表盘缓存了日志，还可能用旧副本覆盖命令行写入的记录）。

## 论断 id

`augur workflow`（以及 `personas.analyze` 技能）现在为每位大师的每条关键发现（key finding，最多 3 条）
记一条论断，放在运行的 `claims` 步骤（技能运行放在输出的 `claims` 字段）：

- `claim_id = cl_` + sha256(大师 id + 换行 + 发现原文) 前 12 位。同一位大师下次运行说同一句话，id 不变；
  中文和英文运行的原文不同，id 也不同。
- 大师不记录每条发现用了哪条证据，所以 `supports` 为空、`status` 为 `unknown`（Claim 模式对无证据论断的要求），
  不编造证据关联。
- 弃权的大师（基金不适用）不产生论断。

`records citations report TICKER --claim-id …` 和 `records comments add claim …` 会按这些 id 核对：
不在已保存运行里的 id 退出 1。v15.1 之前保存的运行没有论断 id，仍照旧接受并提示「was not checked」。
`augur export` 的 Markdown 报告会列出这些论断。

## 迁移说明

- 运行包（RunBundle）没有改字段，只是多了一个名为 `claims` 的步骤；旧运行照常读取。
- 读 `step_results` 的脚本如果假设步骤固定是 `fetch / analyze / consensus …`，会看到多出的 `claims` 步骤。
- `/api/thesis/create`、`/api/questions/add`、`/api/decisions/record` 的请求与响应不变；论点和问题文字现在去掉首尾空白，
  只有空白的论点/问题返回 422（以前会存一条空白记录）。
- MCP 目前只有论点、决策的只读资源（`augur://thesis/{id}`、`augur://decisions/{id}`），没有新建工具，本版未增加。
