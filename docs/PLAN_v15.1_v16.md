# 下一阶段规划：v15.1 与 v16

**状态**：已定（2026-12-17，owner 授权实施方自行定夺）；v15.1 七步已完成并通过发布前评审（版本号 15.1.0，未发布）；v16 未开始
**日期**：2026-12-17
**基线**：v15.0.1（main `b01a6a6`）
**依据**：[ROADMAP.md](ROADMAP.md) 第 42–60 项、v15.0.1 评审遗留项、[SECURITY.md](SECURITY.md) 的后续事项

## 一句话

v15.1 不改任何默认分数。它让时光机覆盖 A 股和港股，让第一次查询明显变快，让研究闭环能从命令行走通，并把安全收尾做完。
v16 是一次性清理兼容层：移除弃用别名和旧命令名、改顶层包名、上 PyPI。它不加新的评分花样。

## 这一轮不做

- 不改共识公式、阈值和权重。任何改动分数的工作都要先预注册，见第 C 部分。
- 不增加大师数量，不做新的因子体系。
- 不把时光机变成"命中率统计"：单日回放不给胜率，这条在 v15 已定，继续保持。
- 不引入 OpenBB / Qlib / LangGraph 的运行时硬依赖。

## A. v15.1（小版本，不改默认分数）

**头条功能：时光机覆盖 A 股和港股（技术面半面板）**

v15 的时光机对 A 股、港股只给价格和之后的收益，没有大师读数。原因是这两个市场没有像 SEC companyfacts 那样按申报日可查的免费财报源。
v15.1 先做诚实的一半：只用当天已知的 K 线，让只看技术面和行情的大师给出读数（arps、dalio、marks、soros，与加密路径相同）；公司类大师标"弃权：没有时点财报"。页面和输出写明"技术面半面板"。

步骤按风险排序（风险高的先做），每步带验证点：

| # | 步骤 | 风险 | 验证点 | 状态 |
|---|---|---|---|---|
| 1 | **时光机 A 股 / 港股技术面半面板**：600519.SS、0700.HK、510300.SS、2800.HK 走技术面路径；覆盖标签新增 `technical_half_panel`；CLI / MCP / REST / 页面四处一致 | 高：碰回放管线；容易误把"弃权"写成"中性" | 新增 `tests/test_timemachine_cn_hk.py`：公司类大师全部 `not_applicable`、只有 4 位技术面大师投票；四个入口同一日期数字一致；固定样例 `augur timemachine 600519.SS --date 2025-06-03` 的读数写进文档，按事先定好的规则选日期，不挑 | ✅ 已完成：`tests/test_timemachine_cn_hk.py`、`tests/test_timemachine_nonus_v151.py`；样例写进四语 README（600519.SS 2025-06-03 中性 5.4，0700.HK 2025-06-02 中性 5.4）；发布前评审补充：所有非美上市都不用美股市场环境，`^HSI` 基准 2800.HK |
| 2 | **冷启动 ≤ 8 秒（美股公司首次查询）**：已有磁盘缓存，所以慢的只是"第一次"。SEC 代码表与行情下载并发；Dashboard 启动时后台预热代码表；代码表缓存 7 天、过期后先用旧表再后台刷新 | 中：并发改动容易带回 v15.0.1 修掉的导入死锁 | 交错冷启动 AAPL、MSFT、NVDA 各 5 次，中位数 ≤ 8 秒（记录网络条件）；`tests/test_import_race_v1501.py` 继续 30/30 | ✅ 中位数达标：交错实测 7.5 → 6.45 秒（单次 5.2–10.0 秒，网络慢时仍超过 8 秒）；`tests/test_cold_start_v151.py` |
| 3 | **安全收尾**（[SECURITY.md](SECURITY.md) 后续事项）：`/ws` 校验 Origin；通知设置的 GET 不再回传 token 明文（只回"已设置"）；旧位置的 `notifications.yaml` 读一次后迁移并提示删除；`AUGUR_CORS_ORIGINS=""` 的语义写清；XSS 扫描测试补齐盲点（`t(...).replace`、多行拼接） | 中：可能误拦反向代理后的正常写操作 | 新增测试覆盖每一项；在真实 nginx 反向代理后手测一次写操作（v15.0.1 只有单元测试） | ✅ 已完成，含真实 nginx 手测；评审补修设置导入的合并基准 |
| 4 | **研究闭环从命令行走通**：`augur thesis add`、`augur decision record`、`augur question add`，让 `augur cycle` 能从命令行到达 ready；claim id 写进 run bundle，`citations report` 能真正校验 | 中：涉及 run bundle 格式（加字段，不改旧字段） | 空数据目录里只用命令行走完 workflow → thesis → decision → cycle ready 的端到端测试 | ✅ 已完成；评审补修 Dashboard 读旧副本覆盖命令行写入的问题（改为每次请求读盘） |
| 5 | **估值收尾**：非美元 10-K 的 FCF 按申报币种换算或标注；`fundamentals_source` 只在真的用了 EDGAR 时写 edgar；CLI 把"经营现金流 − 资本开支"如实标注，不再写 levered；`--strip` 支持 `--benchmark` | 低 | 单元测试；用一家以非美元申报的公司实跑 | ✅ 已完成，含 `--strip --benchmark` |
| 6 | **Dashboard 日文、韩文**：目前多数页面回退英文；补齐 i18n.js 的 ja / ko 目录（以英文为源，术语用 docs/ja、docs/ko 的术语表） | 低：工作量大但机械 | i18n 扫描测试对 ja / ko 无缺 key；四语各截一张首页图 | ✅ 已完成；财报队列内部文字与置信度徽章四语 |
| 7 | **小修**：`soul.py` 自定义投资人 id 撞上真实大师文档（如 `cathie-wood`）；`signalLabel` 双重转义；空白论点被接受；zh 缺 `home-watchlist-empty`；zh/en 98 个重复 key；`valuation.html` 改读 `rate_labels`；死代码（`RiskManager.apply_veto`、`registry._custom_persona_dir`、`result["derived"]`）；MCP `has_metrics` 单独给 `debt_ratio` / `fcf` 时不算手动数据 | 低 | 各自的回归测试 | ✅ 已完成 |

**v15.1 完成定义**（2026-12-17 核对：前五项本地已满足，见 [ROADMAP.md](ROADMAP.md) 的“v15.1 步骤与状态”；CI 六项与 `~/.augur` 校验清单待合并前确认）

- 全量测试、`ruff check src/ tests/`、README 冒烟、CI 六项全绿；
- 默认分数与 v15.0.1 逐位一致：固定 10 只股票（AAPL MSFT NVDA JPM KO XOM 600519.SS 0700.HK SPY BTC-USD）用冻结上下文对比，差异为 0；
- 时光机 A 股 / 港股样例写进四语 README，日期按事先定好的规则选；
- 冷启动中位数 ≤ 8 秒，附测量记录；
- `~/.augur` 校验清单前后一致。

## B. v16（大版本，只做破坏性清理）

| # | 步骤 | 验证点 |
|---|---|---|
| 1 | 移除弃用别名：`kelly_pct` / `kelly_fraction` / `withheld_kelly_text`、估值接口的 `wacc*`、平铺命令名（v15 起打印弃用提示）| 迁移表逐条列出；全仓 grep 无残留；README、四语文档同步 |
| 2 | 顶层包改名：`dashboard`、`skills` → `augur_dashboard`、`augur_skills`（避免和其他包冲突）；保留一版导入兼容提示 | wheel 安装后 `pip show` 只有 `augur*` 顶层包；旧导入路径给出清楚的报错 |
| 3 | PyPI 发布（需要 owner 在 PyPI 配置 Trusted Publisher） | `pip install augur-agents` 在全新环境可用；README 安装说明改为 PyPI |
| 4 | Python 支持矩阵复核（3.10–3.13） | CI 增加 3.13 |

v16 的前提：v15.1 发布后至少两周没有新的高危问题。

## C. 需要预注册才能开始的研究（不排进版本）

1. **"按共识分"的回测规则**（第 42 项）：线上信号由共识分决定，回测默认仍是多数票。要检验共识分规则，必须用没看过的样本外窗口：v14.4 研究的样本外窗口到 2026-09-01，所以新窗口最早从 2026-09-02 开始，至少攒满 12 个月（2027-09 之后）才能跑。现在只写预注册文档，不跑。
2. **带行业信息的模型**（第 43 项）：v14.4 研究是在无行业的回放上做的；同样等新窗口。
3. **rolling-IC 权重**（第 44 项）：v15 删除了旧口径的文件，重新生成并验证同样需要预注册。

## D. 决定（2026-12-17）

1. v15.1 头条：**时光机覆盖 A 股 / 港股（技术面半面板）**。研究闭环（A4）同版交付，不作头条。
2. "拒绝跨站写操作"保持默认开启；反向代理用户按 [SECURITY.md](SECURITY.md) 传 `Host` 或设置 `AUGUR_CORS_ORIGINS`。
3. PyPI：包名沿用 `augur-agents`；Trusted Publisher 只能由 owner 在 PyPI 配置，配置前 v16 仍从 GitHub 安装，B3 顺延。
4. 旧远端分支：实施方无权删除，留给 owner；不影响开发。
