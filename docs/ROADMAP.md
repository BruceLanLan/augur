# Augur 开发路线图

**状态**：Active
**生效日期**：2026-08-11（2026-09-17 更新：私有开发仓合并进公开仓；2026-10-29 更新：v12；2026-11-26 更新：v14、v14.1；2026-12-09 更新：v14.2；2026-12-10 更新：v14.3、v14.4、v14.5；2026-12-17 更新：v15.0）
**维护仓库**：`BruceLanLan/augur`（公开，唯一主仓）
**当前基线**：v15.1.0（2026-12-17，未发布：时光机覆盖 A 股、港股（技术面半面板，14 位公司类大师弃权）、美国以外的市场不用美股市场环境、研究闭环可只用命令行走完、`/ws` 检查 Origin 与设置接口不回传密钥、Dashboard 日文韩文完整、非美元 10-K 不当美元用；默认分数与 v15.0.1 逐位一致；见 [CHANGELOG](../CHANGELOG.md) 与下方“v15.1 步骤与状态”）；之前 v15.0.1（2026-12-17：安全修复——`/thesis`、`/compare` 存储型 XSS、CORS 默认只放行本机、拒绝跨站写操作、bot token 移到数据目录；分数四舍五入与评级口径统一、自由现金流取 10-K、估值实验室默认 FCFE；见 [SECURITY.md](SECURITY.md)）；之前 v15.0.0（2026-12-17：时光机——用今天的 18 条规则读过去某一天当时已知的数据（CLI / MCP / REST / Dashboard）；默认分数变化：信号由共识分决定（≥7 看多、≤4 看空），行业权重同一尺度、去掉引擎重复的行业加成，"Kelly" 改名仓位建议（0 或约 14–20%）；优化器精确只做多、DCF 默认 FCFE、risk-review 定位与严重度重校、回放补行业与 2018 年前营收、指数与加密回放；信号研究勘误完成（没有规则通过）；之前 v14.5.2（2026-12-17：每个入口都执行“取不到数据就不给结论”、A 股代码统一、回放估值按真实成交价与拆股口径、流通股数不再含库存股；v14.5.1 修 MCP 凯利 ×100（#17）；之前 v14.5.0（2026-12-10：取不到数据就不给结论——所有数据源失败或只有报价时共识 WITHHELD（no data）、命令行退出码 3、接口 `consensus_withheld` / `withheld_code` / 真实 `data_source`、Dashboard 红色横幅；回测资金窗口算到最新一天（IC 窗口不变）、按市场年化；大师要点只说成立的条件（Dalio 真实 %K）；共识按大师 ID 排序可复现；A 股 / 港股代码规范化；risk-review 两年切分对齐；之前 14.4（2026-12-10）：对大师信号的预注册检验——4 条把读数变成仓位的规则在样本外都没有通过，默认仍是多数票，大师定位为研究视角而非交易信号；`augur backtest --rule`；26 个 Dashboard 页面全部有英文；risk-review 按 HTML 样式找风险标题；SEC 前身实体（XOM）；之前 14.3（2026-12-10）：回测按回放信号模拟交易，与买入持有比较收益、回撤、夏普——按默认规则跟着共识交易全部跑输买入持有；ETF 只用技术面回放；大宇 `change_pct` 单位；risk-review Item 1A 定位；其余对外文字的英文；之前 14.2（2026-12-09）：大师分析可输出英文（`--lang` / `AUGUR_LANG`）、A 股 ETF 溢价折价历史与美港股 ETF 总回报、risk-review 识别改写、`augur records prune-funds`；之前 14.1（2026-11-26）：ETF 有真实的基金共识、不出共识时不再显示 5.0、真实波幅 ATR；之前 14.0 ETF 原生分析、正确性修复、讲清楚大模型的角色；2026-10-29：12.0 财报闭环与学习结算修正 → 12.1 `augur cycle` → 12.2 命令分组与 Dashboard 整理 → 13.0 SEC 财报日期回填、Python 3.10、精简公开 API）
**详细审计**：[`docs/reviews/PROJECT_REVIEW_2026-08-11.md`](reviews/PROJECT_REVIEW_2026-08-11.md)
**后续方向**：[`docs/PRODUCT_DIRECTIONS.md`](PRODUCT_DIRECTIONS.md)
**生态融合调研**：[`docs/research/FINANCIAL_PLATFORM_AGENT_SKILL_BENCHMARK_2026-08-11.md`](research/FINANCIAL_PLATFORM_AGENT_SKILL_BENCHMARK_2026-08-11.md)

## 这份文档的权威性

本文件是接下来开发工作的唯一 canonical roadmap。

- `docs/PROJECT_REVIEW_AND_ROADMAP_2026-07.md`、`docs/V9_ROADMAP.md` 和 Loop reports 是历史执行记录。
- `docs/FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md` 是候选池，不是承诺。
- 新工作只有进入本文件或对应 GitHub milestone/issue 后才算排期。
- 每次 release 后更新完成状态、证据和下一阶段，不再把 session 恢复日志追加到旧 roadmap。

## 北极星与原则

北极星不是“功能数量”，而是用户能否在 10 分钟内，从一个 ticker list 获得可追溯、可理解、不会把缺失数据冒充事实的研究报告。

执行原则：

1. 正确性和可复现性先于新增功能。
2. 任何动态权重、概率或校准声明必须经过预注册 OOS gate。
3. 缺失数据必须显式传播，不能静默补零。
4. 公开仓 `augur/main` 是唯一主干。2026-09-17 起，原私有开发仓 `augur-next` 的全部历史已快进合并进 `augur`，不再作为开发上游；新工作一律走短分支 + PR。
5. 短分支、短 PR、一个 owner；不恢复长期 `feature/v9-dev`。
6. 负结论可以关闭功能；不得因为已经投入开发就降低验收门槛。

## 目标架构

```text
augur/main  (public, single source of truth)
  ├── short-lived feature/fix branches → PR → CI (Tests + Hermetic Smoke) → merge
  └── release commit
          │ tag vX.Y.Z
          ▼
      build once → artifact tests → owner approval → GitHub Release / PyPI
```

每次发布前必须记录：

- release commit 与 tag；
- 测试 / 构建 / 冒烟证据（`make verify` 输出或 CI run 链接）；
- wheel / sdist 的 sha256；
- 迁移说明与已知限制。

## 一周冲刺：交付 v11 Release Candidate

**周期**：2026-08-12 至 2026-08-18（7 个自然日）
**唯一目标**：第 7 天交付一个可安装、可复验、可由 owner 决定是否发布的 v11 RC，同时完成财报事件研究、证据运行包和受限 Skill/MCP 的最小闭环。

一周压缩依赖并行执行，不是降低正确性门槛：

- **轨道 A｜平台与发布**：F0.1、F0.2、F0.4、最小安全收口。
- **轨道 B｜数据与可信度**：F0.3、C1.1、C1.2、C1.3、C1.4。
- **轨道 C｜产品闭环**：P2.1、文档、fresh-install 与 release candidate。
- **轨道 D｜研究能力合约**：E1.1、E1.2、E1.3、E1.4；只包裹现有 workflow，不引入通用 Agent/DAG 框架。

每项工作使用短分支/短 PR；当日未过验收门的改动不得阻塞已通过的轨道合并。

### 一周范围分层

- **RC 必须项**：隔离安装、双形态构建、missingness、provenance、Evidence/RunBundle、财报前 dossier、发布门。
- **应完成项**：`earnings-prep`、`filing-delta` 两个内置 SkillSpec；Evidence/Run MCP resources；结构化 tool output。
- **可降级项**：通用 capability registry 只实现满足两个内置 Skill 的最小子集；Dashboard source card 可先用现有详情页承载。
- **明确不在本周实现**：任意第三方 Skill 执行、OpenBB adapter、Qlib export、通用 DAG、开放 marketplace。

任何应完成项若威胁 RC 必须项，在 Day 4 范围冻结时降为“schema + fixture + feature flag”，不得降低测试或证据门槛。

### Day 1｜冻结范围与隔离状态

**交付**：

- 建立 v11 milestone、任务 owner、依赖关系和每日合并窗口。
- 新增统一 `AUGUR_DATA_DIR` 解析模块；默认仍为 `~/.augur`。
- 测试夹具改用独立临时数据根，不再修改真实 `HOME`。
- CI 断言 `augur.__file__`、`__version__` 和被测 commit/artifact 一致。
- 冻结 `EvidenceItem`、`Claim`、`StepResult`、`RunBundle` v1 schema、ID 规则与 `effective_at/available_at/retrieved_at` 三类时间语义。
- 冻结 Skill、Persona、Provider、Capability、Plugin 的边界；SkillSpec v1 禁止任意代码、shell、module path 和未注册网络访问。

**当日退出门**：隔离 smoke test 连续运行三次，无真实用户目录写入和跨 run 污染；四个 schema 有 round-trip 与向后兼容测试。

### Day 2｜Hermetic test 与双形态构建

**交付**：

- 将 state/cache/profile/history/backtest/users/feedback 全部接入统一数据根。
- CI 分别测试当前 source/editable 与构建后的 wheel/sdist。
- wheel fresh install 通过 CLI help、最小离线报告、Dashboard import/startup、MCP startup。
- 质量门明确运行 ruff、基础类型检查、依赖审计和 package-content 检查；工具缺失视为失败。
- 在不改变现有分析结果的前提下，为 `run_workflow` 的现有阶段加 StepResult wrapper，并生成第一份 immutable RunBundle。
- checkpoint 必须能从本地 bundle 恢复已消费输入和完成状态，不重新请求已完成的网络步骤。

**当日退出门**：两种安装形态都能被证明来自当前 commit，完整离线套件通过；同一 fixture 可生成稳定 manifest/hash 并离线读取。

### Day 3｜Replay schema v2 与缺失值 contract

**交付**：

- replay feature 统一携带 value、availability、source、as_of。
- 11 个 ownership-dependent personas 在缺失时 abstain/renormalize，并返回原因。
- live/replay availability parity test 与旧 schema migration/拒绝信息落地。
- schema 更新使旧 `rolling_ic.json`、`agent_correlation.json` 自动 stale，禁止静默加载。
- provider 输出规范化为最小 EvidenceItem；不具备 `available_at` 的历史数据显式标记 unknown，不参与时间点回测。
- Claim 必须携带 `supports/contradicts/insufficient` evidence references；无证据结论不能进入 validated report。

**当日退出门**：缺失字段不会再被解释为 0，CLI/API/UI 均可机器读取缺失与降级原因。

### Day 4｜智能层验证与状态标注

**交付**：

- 固化 rolling-IC 的 purged walk-forward OOS A/B harness 与预注册 gate。
- 对照静态/简单基线与 50/50 rolling-IC blend；不达标则默认关闭或删除动态权重。
- 输出 Brier、log loss、reliability、slope/intercept、ECE 和 resolved outcome 覆盖度。
- 产品统一使用 raw / experimental / validated-calibrated 状态；样本不足时禁止显示“已校准”。
- 实现最小 Capability registry 与 SkillSpec validator，仅覆盖已注册、typed、预算/超时受控的能力。
- 提交 `earnings-prep` 和 `filing-delta` 两个内置 Skill manifest、fixture 与权限测试；它们复用现有 workflow phase，不新建通用编排框架。

**当日退出门**：实验可复跑，未通过验证的模型不默认改变用户结果。长期样本不足是诚实的未完成证据，不是阻塞 RC 的理由。

### Day 5｜Provenance、可观测性与发布安全

**交付**：

- Dashboard、CLI、MCP 报告统一显示 analysis/as-of、来源与新鲜度、live/replay/demo、persona 启用/跳过原因、缺失/降级字段、schema/version 和概率验证状态。
- 核心 report/consensus/replay 持久化错误结构化展示；provider fallback 和 WebSocket 最终失败可追踪。
- 合并 CORS 策略、弃用 WebSocket query token、日志脱敏；SQLite corruption 不再直接删除用户 DB。
- tag/version 一致性、build/publish 权限隔离、TestPyPI/fresh-install 和 owner approval gate 落地。
- MCP 增加 `augur://evidence/{id}`、`augur://runs/{id}` 只读 resources；workflow tool 返回 typed artifact/citation/resource links，而不是只有拼接字符串。
- Skill 执行默认只读；未注册 capability、network domain 或路径访问在执行前被拒绝并留下审计记录。

**当日退出门**：100% 核心报告带 provenance/degradation metadata；任意 `v*` tag 不能绕过已测试 artifact 直接发布。

### Day 6｜财报事件研究 MVP 与 RC 演练

**交付**：

1. 输入 watchlist/ticker list 并识别临近财报事件。
2. 通过内置 `earnings-prep` 批量生成带 RunBundle/evidence manifest 的 pre-event dossier。
3. 通过内置 `filing-delta` 与上次有效运行比较新增 filing、guidance、风险和 persona 分歧变化。
4. CLI + Dashboard 复用同一领域服务；MCP 仅作为 adapter。
5. 构建 v11 RC wheel/sdist，在全新环境完成 TestPyPI 或本地 artifact 安装演练。
6. 对争议结论记录结构化 claim/evidence gap；本周不承诺完整多轮 re-query debate。

**明确不包含**：broker sync、持仓成本、税务、订单、完整 portfolio accounting。

**当日退出门**：从 fresh install 到第一份有效报告 <10 分钟；迁移、known limitations、artifact digest 齐全。

### Day 7｜总验收与交付

**交付**：

- 完整测试、静态检查、依赖审计、source/wheel smoke、Dashboard 浏览器 smoke 全部复跑。
- 发布 v11 RC commit、候选 tag、release notes、迁移说明和可复验命令。
- 用 3-5 位目标用户的脚本化测试任务启动设计伙伴验证并记录首轮反馈。
- 对两个内置 Skill 运行 citation、no-lookahead、missingness、permission 和离线 replay fixtures。
- owner 在同一 RC commit 上决定：正式 PyPI/GitHub Release，或带具体 blocker 延后。

**一周退出门**：

- 测试和工具不写真实用户目录。
- source 与 wheel 都来自同一 RC commit，artifact digest 可追溯。
- replay 缺失项和所有核心降级在三种产品表面可见。
- 未验证权重/概率不以默认或“已校准”状态呈现。
- 财报事件 MVP 可在 fresh environment 端到端运行。
- 至少一个真实 ticker 的 dossier 可从 MCP/CLI 打开同一 Evidence 与 RunBundle；两个内置 Skill 不能越权或执行任意代码。
- 公开 `augur` 不包含独立开发提交；仅在 owner 批准后同步精确 RC/release commit。

**一周内无法诚实完成的证据**：长期 resolved-outcome 样本、重复使用/留存、生产环境稳定性周期。第 7 天交付收集与判定机制，后续按真实时间累积，不能虚报为已验证。

## Backlog

| ID | 项目 | 优先级 | 目标日 | 前置 | 当前状态 |
|---|---:|---:|---|---|
| F0.1 | 统一 `AUGUR_DATA_DIR` 与测试隔离 | P0 | D1-D2 | 无 | Done |
| F0.2 | source + wheel/sdist CI | P0 | D2 | F0.1 | Done |
| F0.3 | replay schema v2 / missingness | P0 | D3 | F0.1 | Done |
| F0.4 | v11 发布门 | P0 | D5-D7 | F0.2 | Done（本地验证） |
| F0.5 | 部署安全基线 | P1/P0 | D5 | F0.1 | Done |
| C1.1 | rolling IC OOS A/B harness | P0 | D4 | F0.3 | Done |
| C1.2 | calibration readiness 与状态标注 | P1 | D4 | F0.3 | Done |
| C1.3 | provenance contract | P0 | D5 | F0.3 | Done |
| C1.4 | degradation observability | P1 | D5 | C1.3 | Done |
| P2.1 | 财报事件研究 MVP | P0 | D6 | C1.3 | Done |
| P2.2 | v11 RC / PyPI 发布候选 | P0 | D6-D7 | F0.2/F0.4 | Done（本地 build/smoke；TestPyPI 待 owner） |
| P2.3 | 设计伙伴验证机制与首轮任务 | P1 | D7 | P2.1/P2.2 | 待 owner（需真实用户） |
| E1.1 | Evidence/Claim/StepResult/RunBundle v1 | P0 | D1-D3 | F0.1 | Done |
| E1.2 | workflow phase wrapper + local checkpoint | P0 | D2-D3 | E1.1 | Done |
| E1.3 | 最小 Capability registry + SkillSpec validator | P1 | D4-D6 | E1.1 | Done |
| E1.4 | `earnings-prep` + `filing-delta` 内置 Skill | P1 | D4-D7 | E1.2/E1.3/P2.1 | Done |
| E1.5 | Evidence/Run MCP resources + typed results | P1 | D5-D7 | E1.1/E1.2 | Done |
| E1.6 | Skill 权限、citation、replay fixtures | P0 | D4-D7 | E1.3/E1.4 | Done |

> **2026-08-13 状态**：代码层面 backlog 全部完成。v11.0.0-rc1 的 wheel/sdist 已在本地 fresh-venv 双格式 smoke 通过。
>
> **2026-09-03 修正**（[评审报告](reviews/PROJECT_REVIEW_2026-09-03.md)）：上面「全绿」只在本地成立。CI「Tests」自 8/12 起因 `| tail` 吞掉退出码而假绿（实际 0 个测试跑过），「Hermetic Smoke」自创建起全红。两者已修，下一阶段以 CI 真绿为起点。

## 下一阶段：v15.1（已完成，待发布）与 v16

**状态**：v15.1 七步已完成并通过发布前评审（2026-12-17），版本号 15.1.0，尚未合并发布；v16 仍是计划。详见 [PLAN_v15.1_v16.md](PLAN_v15.1_v16.md)。

### v15.1 步骤与状态

| # | 步骤 | 证据 | 状态 |
|---|---|---|---|
| A1 | 时光机 A 股 / 港股技术面半面板（`technical_half_panel`，弃权是 `"abstain"` 不是中性）；美国以外的上市标的和指数不用美股 VIX/SPY；`^HSI` / `^HSCE` 基准 2800.HK / 2828.HK；行情源没给品种类型的港股代码不出结论（`withheld_type_unknown`） | `tests/test_timemachine_cn_hk.py`、`tests/test_timemachine_nonus_v151.py`；按事先定好的规则实跑：600519.SS 2025-06-03 中性 5.4（42%），12 个月后 −11.9% 对 510300.SS +31.6%；0700.HK 2025-06-02 中性 5.4（50%），−2.2% 对 2800.HK +15.3%；四语 README 与 docs/TIME_MACHINE 已写入 | ✅ |
| A2 | 美股公司首次查询冷启动 ≤ 8 秒 | `tests/test_cold_start_v151.py`；AAPL / MSFT / NVDA 各 5 次交错实测，中位数 7.5 → 6.45 秒（v15.0.1 6.2–12.5 秒，v15.1 5.2–10.0 秒），见 [TIME_MACHINE.md](TIME_MACHINE.md)；中位数达标，单次仍可能超过 8 秒（受网络影响） | ✅（中位数） |
| A3 | 安全收尾：`/ws` 检查 Origin；设置接口 GET 不回传密钥、写入合并；旧 `notifications.yaml` 迁移；`AUGUR_CORS_ORIGINS=""` 语义；XSS 扫描补盲点 | `tests/test_ws_origin_v151.py`、`tests/test_notification_secrets_v151.py`、`tests/test_cors_env_v151.py`、`tests/test_xss_scanner_blind_spots_v151.py`；真实 nginx 反向代理手测（旧配置同源写和 WebSocket 403，新配置 200 / 101，外部来源两种配置都 403）；发布前评审补修：设置导入按数据目录里的通知配置合并 | ✅ |
| A4 | 研究闭环可只用命令行走完：`records thesis|questions|guidance`、`records decisions record`；运行记录论断 id | `tests/test_research_loop_v151.py`（空数据目录只用命令行到 `cycle` ready；命令行与 Dashboard 交替写入不丢记录）；发布前评审补修：Dashboard 每次请求从磁盘读记录、临时文件按进程区分、运行 id 校验统一 | ✅ |
| A5 | 估值收尾：非美元 10-K 不当美元用；`fundamentals_source` 如实；不再称 levered；`--strip --benchmark` | `tests/test_edgar_currency_v151.py`、`tests/test_timemachine_nonus_v151.py::test_strip_with_benchmark`；Imperial Oil（加元）实跑；这类公司分数按设计变化，美元申报公司不变 | ✅ |
| A6 | Dashboard 日文、韩文完整 | `tests/test_i18n_jako_full_v151.py`、`tests/test_i18n_templates_v151.py`（四语无缺 key、占位符一致）；财报队列置信度徽章四语；日文、韩文首页截图 | ✅ |
| A7 | 小修（自定义投资人 id、`signalLabel` 双重转义、空白论点、重复 key、`rate_labels`、死代码、MCP `debt_ratio` / `fcf`） | `tests/test_misc_v151.py` 等 | ✅ |

完成定义的核对：全量测试、`ruff check src/ tests/`、README 冒烟（工作区代码）、文档链接检查已在本地通过；默认分数用冻结上下文对比 10 只固定标的，与 v15.0.1 逐位一致；CI 六项与 `~/.augur` 校验清单需在合并前的 CI / owner 环境确认（本地评审没有运行）。

已知边界（不阻塞 v15.1）：命令行 / 接口的校验提示只有英文；Dashboard 未防 DNS rebinding（只在本机监听时风险低）；研究记录跨进程没有文件锁（同时写同一类记录时后写者覆盖，单进程内已安全）；A 股、港股以外的非美上市仍用 SPY 作基准且不出读数；不在美股指数白名单里的 `^` 代码按非美处理。

- **v15.1（不改默认分数）**：头条是时光机覆盖 A 股、港股（技术面半面板）；美股公司首次查询冷启动 ≤ 8 秒；安全收尾（`/ws` Origin、token 不回传、旧通知配置迁移）；研究闭环能从命令行走通（第 56 项）；估值收尾；Dashboard 日文韩文。
- **v16（只做破坏性清理）**：移除 `kelly_*`、`wacc*` 弃用别名和平铺命令名（第 59 项）；顶层包改名；PyPI 发布。
- **需预注册、不排进版本**：按共识分的回测规则（第 42 项）、带行业信息的模型（第 43 项）、rolling-IC 权重（第 44 项）；新的样本外窗口从 2026-09-02 起，至少攒满 12 个月。

## 2026-12 阶段：v15 —— 时光机、评分口径统一、回放与线上一致

**生效日期**：2026-12-17
**主题**：新增时光机（用今天的规则读过去某一天当时已知的数据）；把评分里几处口径不一致的地方一次改掉（默认分数因此变化，属于大版本）；回放与实时分析、时光机用同一个模型；完成 v14.4 信号研究的勘误。

### 步骤与状态

| # | 步骤 | 验证点 | 状态 |
|---|---|---|---|
| 1 | 时光机：`augur timemachine`、MCP `augur_timemachine`、`GET /api/timemachine/{ticker}` 与 `/strip`、Dashboard `/timemachine`；只用当天已知的K线和当天之前申报的 10-K（按申报日、按拆股换算）；默认权重、不写学习记录、不加情绪、不给仓位 | `tests/test_timemachine_*.py`；实跑 `augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01` 中性 5.9 对 6.0；冷启动取决于到 sec.gov 的网络，AAPL 本机 7.7–9.4 秒、网络差时 13–40 秒，SPY 等基金 v15.0.1 起 1.9–3.2 秒（见第 51 项） | ✅ |
| 2 | 评分：信号由分数决定（≥7 / ≤4）；行业权重同一尺度（内置乘数均值 1、训练矩阵均值 1、去掉引擎行业加成、删除空的 RegimeRouter）；仓位建议替代 "Kelly"（去掉 1% 下限）；低参与度不抬高置信度；非有限分数丢弃、无可用权重 WITHHELD；多样性惩罚对称；整词行业匹配；加密货币路径；IC 用 score − 5 | `tests/test_persona_baseline.py`（新增 `ALLOWED_DIFFS` 写明原因）；实跑 KO 7.12 → 6.45、600519.SS 7.38 → 6.96、0700.HK 7.39 → 7.13 | ✅ |
| 3 | 估值与组合：优化器精确只做多、按日期对齐、不再用随机收益填缺；DCF 默认 FCFE、`--method fcff`、敏感度 ±0.02、贴现率 ≤ 永续增长报错；`portfolio --weights` 为当前持仓 | AAPL 公允价值 $122.47 → $125.07 | ✅ |
| 4 | risk-review：无 Item 1A 标题定位、切分修正、EX-13、严重度重校、中文界面 | 测试面板 1,026 条风险中 0 条 critical；JPM 升级 2 → 5 | ✅ |
| 5 | 回放：补当前行业分类、52 周高低点与成交量；2018 年前营收（`SalesRevenueNet`）；指数与加密回放 | 回放与时光机 18 位大师逐位一致（有测试）；MSFT 365 天上回测多数票与 as-of 分数信号在 43.6% 的日子不同（多数票看多、分数中性） | ✅ |
| 6 | 输出面：指数代码、REST 错误一律 JSON、情绪无数据为 null、`/api/batch/analyze` 真的分析、退出码统一、Stooq 退役、`analyze --json` 统一外壳 | 全量测试；README 离线冒烟 | ✅ |
| 7 | 信号研究勘误（R-A、R-B）：没有规则通过，默认保持 `majority`；回放无行业在 §7.9.7 披露，不重跑 | [SIGNAL_STUDY_2026-12.md](research/SIGNAL_STUDY_2026-12.md) §7.9 | ✅ |

### v15.0.1 修复轮（2026-12-17）

| 项 | 改动 | 验证点 | 状态 |
|---|---|---|---|
| 45 | 大师分数和共识分数在命令行、MCP、报告、时光机、Dashboard、机器人里都按十进制写法四舍五入（`augur.rounding.round_half_up`，前端 `augurFixed`） | `tests/test_score_rounding_v1501.py`（含 Python 与 node 对照）；AAPL 2024-12-02 li_lu 4.25 / marks 2.25 / serenity 6.25 原显示 4.2 / 2.2 / 6.2，现 4.3 / 2.3 / 6.3 | ✅ |
| 51 | 包级导出改为按需加载，多线程首次导入不再死锁；`augur timemachine --strip`；基金不再下载 companyfacts、不等 SEC 代码表；非 SEC 公司不取市场环境 | `tests/test_import_race_v1501.py`（改前 18 次中 5 次 `_DeadlockError`，改后 30/30）；`tests/test_timemachine_perf_v1501.py`；冷启动见下方第 51 项 | 部分 |
| 47 | `fetch_annual_financials` 的股数与回放同一偏好（封面股数 → 流通股数 → 稀释加权，不用发行股数） | `tests/test_edgar_shares_v1501.py`；HON 2026-06-29 已查清但未修（见第 47 项） | 部分 |
| 48 | 燃气公用事业归公用事业、"electric" 按整词；RiskManager 的仓位乘数用上了（只会缩小仓位） | `tests/test_risk_industry_v1501.py`；ATO 行业 energy → utilities，共识 6.3653 → 6.3678；看多 7.5 分在 VIX 18 / 32 / 40（β 1.8）时仓位 18.5% / 18.5% / 18.5% → 18.5% / 13.9% / 9.2% | ✅ |
| 49 | 回测记录按规范代码匹配（`600519` 与 `600519.SS` 是同一只）；`eval`、`ic-report`、Dashboard 排行榜说明被排除的 demo / 未标记记录数 | `tests/test_backtest_records_v1501.py` | ✅ |
| 53 | 引擎、CLI、MCP 对指数说"指数"（不是"基金"，WITHHELD (index)）；MCP 接受 `asset_type=crypto`；回测页显示"当前分类，不是回放当时的分类"；手动输入的来源记为 manual | `tests/test_asset_wording_v1501.py` | ✅ |
| 54 | 机器人（Telegram、微信、飞书、Slack）中文输出用中文大师名；日文、韩文回测规则文字写明"大师信号多数票，不是实时共识评分" | `tests/test_bots_i18n_v1501.py` | ✅ |
| 55 | 个股页对 `no_usable_weight` / `no_personas` 的 WITHHELD 给出各自的说明，不再套用基金文字 | `tests/test_dashboard_withheld_codes_v1501.py` | ✅ |
| 57 | earnings-prep 的网络白名单和能力表去掉 stooq.com；两处文档字符串不再说 Kelly | 全量测试 | ✅ |
| 58 | `ruff check tests/` 通过（只做机械修复），CI 的 lint 步骤改为 `ruff check src/ tests/` | `ruff check src/ tests/`（0.17 与 CI 用的 0.16 都通过） | ✅ |
| 安全 | 存储型 XSS（`/thesis`、`/compare` 及全部模板）、CORS 默认本机、拒绝跨站写操作（`Origin` / `Sec-Fetch-Site`）、通知配置与自定义投资人移到数据目录、`/api/export` PDF 与兜底错误页转义、投资人 id 不接受结尾换行、NaN 权重拒绝 | `tests/test_dashboard_xss_sweep.py`、`tests/test_cors_default_v1501.py`、`tests/test_cross_site_writes_v1501.py`、`tests/test_custom_persona_security_v1501.py`、`tests/test_export_html_escape_v1501.py`；见 [SECURITY.md](SECURITY.md) | ✅ |
| 评审 | 报告页与个股页评级取报告里的评级（分档 8.5 / 7.5 / 6.5 / 5.5 / 4.5 / 3.0）；Dashboard 分数兜底截断与命令行一致；估值接口不传 `method` 而传 `net_debt` 时按 FCFF（与 v15.0.0 同数）；earnings-prep 声明全部可能访问的域名；`workflow` / `monitor` 对指数说指数 | `tests/test_consensus_score_surfaces_v1501.py`、`tests/test_valuation_v15.py`、`tests/test_builtin_skills_completeness.py`、`tests/test_asset_wording_v1501.py` | ✅ |

### v15 之后的未决项（未排期）

评分与数据：

42. **回测的多数票不是线上信号**：线上信号由共识分决定，回测默认 `majority` 是大师信号的多数票；要不要加一条"按共识分"的回测规则，需要另行预注册，不能把已看过的样本外窗口当新数据。
43. **回放与时光机用今天的行业分类**看过去；没有时点行业数据源。v14.4 研究是在"无行业"的模型上得出的，对加入行业后的模型没有检验。
44. **没有随包发布的 rolling-IC 文件**：v15 删除了旧口径的 `rolling_ic.json`；rolling-IC 权重仍是实验功能，要用需重新生成并通过预注册验证。
45. ~~**大师分数的一位小数取舍**~~：v15.0.1 已统一为按十进制写法四舍五入；报告评分卡、报告页评级也已与信号和报告一致。
46. **单位与口径**：`max_drawdown` 在大宇（百分数）和 Serenity（小数）里口径不同（字段目前不填，暂不生效）；`fund_profile` 的分红率按"大于 1 就当百分数"猜；20 日波动率 ddof=0、所有市场按 √252（见第 15 项）；加密货币年化仍按 252 天。
47. **拆股与分拆的边界**：HON 2026-06-29 反向拆股加分拆（拆股表比例 0.9535）后到 7 月 23 日新封面股数申报前，回放市值约高 2 倍（6-29 $144.3B、7-22 $147.6B、7-24 $77.1B）；只看比例分不出反向拆股与分拆，需要分拆事件数据，见 `docs/SPLIT_ADJUSTED_FUNDAMENTALS.md`；`_is_share_split` 的启发式有边界情况；跨分拆的年度 EPS。（`fetch_annual_financials` 含发行股数已在 v15.0.1 修复。）
48. **行业分类细节**：部分 `weights.json` 混用两种尺度。（gas / electric 分类与 RiskManager 仓位乘数已在 v15.0.1 修复。）
49. **学习与回测记录**：v14.5.2 之前未标记的重复学习记录没有清理；回测与学习的命中规则不同，IC 没有显著性检验（需写进文档）。（按规范代码匹配、说明被排除的 demo 记录已在 v15.0.1 修复。）
50. **旧版本存下的历史信号**按当时的规则保存，和 v15 规则可能不同，不改写。

输出面：

51. **时光机**：`generate_skills` 的页面表；日期选择器的最早日期；浅色主题下中性色；A 股、港股只给价格和事后收益（v15.1 已改为技术面半面板，见上方 A1）；美股公司冷启动没有达到 ≤8 秒（v15.1 中位数 6.45 秒，见 A2）——瓶颈是串行的 sec.gov 请求（AAPL 一次分段：代码表 3.0 秒、companyfacts 3.6 秒），v15.0.1 交错对照 AAPL 改前 13.1 / 40.4 / 15.3 秒、改后 20.3 / 15.2 / 8.9 秒，基本是网络噪声，没有改善；基金（SPY 改前 17.1 / 8.7 / 5.8 秒 → 改后 1.9 / 3.2 / 2.7 秒）和港股（约 2 秒）已达标。（`--strip` 和多线程首次导入死锁已在 v15.0.1 修复。）
52. **risk-review 剩余**：INTC 按字体 / 颜色写的标题（段落规则有噪声）、C 的描述在缩写处被截断、GE 的分类标题并入、MRK 的警示性声明列表、`describe_entity` 中文界面下仍是英文。
53. ~~**指数与加密的措辞**~~：v15.0.1 已修复。
54. **i18n 剩余**：见第 21 项。（机器人中文大师名、日文韩文回测规则文字已在 v15.0.1 修复。）
55. ~~**Dashboard 前端**~~：`no_usable_weight` 的说明已在 v15.0.1 修复；排行榜和 `eval ic` 对恒定分数的 IC 在 v15.0.0 已改为 null / “无信息”（原文误列为未修）。
56. **研究记录**：claim id 从未写入（`citations accept` 只给警告）；命令行建不了论文、研究问题、决策和前期指引，所以 `augur cycle` 从命令行永远到不了 ready。（`augur cron run` 更新 `last_signal` 在 v15.0.0 已实现，见 `cron.record_last_signal` 与 `tests/test_v15_fy_fixes.py`；原文误列为未修。）
57. ~~**残留文字**~~：v15.0.1 已修复（`PROJECT_REVIEW_AND_ROADMAP_2026-07.md` 的 `cron run-now` 已注明为原文笔误，无需再改；剩余的 Kelly 字样都是“不是 Kelly”的说明或 `kelly_*` 弃用别名）。
58. ~~**`ruff check tests/`**~~：v15.0.1 已修复，CI 同时检查 `tests/`。
59. **旧平铺命令名的移除时间**（第 12 项）与 `kelly_*` 弃用别名（计划 v16 移除）。
60. **港股 247 天、pandas 版本漂移**：见第 40、41 项。

## 2026-11 阶段：v14 —— ETF 原生分析、正确性修复、讲清楚大模型的角色

**生效日期**：2026-11-26
**依据**：[`docs/V14_PLAN.md`](V14_PLAN.md)（规划交接单），以及 Issue #5（ETF 分析、大模型的角色）和 PR #10（RSI 算法）
**主题**：ETF 不再被当成公司打分；修掉几处会让分数系统性偏差的计算错误；在 README 里讲清楚 Augur 本身不调用大模型。

### 步骤与状态

| # | 步骤 | 验证点 | 状态 |
|---|---|---|---|
| 0 | 契约：`MarketContext` 加 `asset_type` / `etf` / `financial_currency` / `fx_rate_usd`；v13 大师基线快照 | `tests/test_persona_baseline.py`（对照 `tests/fixtures/v13_persona_baseline.json`，有意的变化写进 `ALLOWED_DIFFS`） | ✅ |
| 1 | ETF 弃权与共识：规则基于公司财务的大师对基金弃权；适用不足 3 位时共识 WITHHELD、仓位 0、不写 learning；`assess_etf` 体检清单 | `tests/test_etf_consensus.py`；适用名单由"改公司字段、看谁的分数变"的不变性测试决定，v14.0 只有 Dalio | ✅ |
| 2 | 货币换算：金额按 yfinance `<CCY>USD=X` 换成美元，GBp 等辅币单位，拿不到汇率时整体不换算并写 `data_warnings` | 实跑 0700.HK 市值 $3,097.6B → $397.5B | ✅ |
| 3 | ETF 数据：`quoteType` / A 股代码识别，规模、费率、净值、按净值日期对齐的溢价折价、前十大、价差、成分股 PE | `tests/test_etf_data.py`；实跑 SPY 规模 $796.87B、溢价 +0.04%（对 11-24 净值） | ✅ |
| 4 | Wilder RSI 与零依赖 `augur.indicators` | PR #10 的两个测试原样收入 | ✅ |
| 5 | 大师小修：大宇波动率单位、Thiel 与引擎把 Communication Services 算科技、YAML 规则支持列表字面量 | `tests/test_v14_persona_fixes.py` | ✅ |
| 6 | A 股 ETF 净值（新浪 `hq.sinajs.cn`，带真实净值日期） | 实跑 510300.SS 净值 3.9718（2026-11-25），溢价 −0.05% | ✅ |
| 7 | 输出面：fetch / consensus / analyze / report / MCP 识别基金；`--json` 的 stdout 只有 JSON；金额标币种 | `tests/test_etf_output.py` | ✅ |
| 8 | Dashboard 与杂项：ETF 卡片、版本号取 `__version__`、恐惧贪婪校准、回测页风险指标改为 null、分歧措辞、`[llm]` 去掉 `anthropic`、`augur_configure` 弃用 | `tests/test_dashboard_v14.py`；`/api/health` 为 14.0.0，VIX 28.29 显示 Fear | ✅ |
| 9 | 文档与发布准备：三份 README、CHANGELOG、更新说明、数据源与 schema 文档、截图；`readme_smoke.py` 改分组写法并加假 ETF；committee / workflow / `report from-run` / dossier / 分歧图和 Dashboard 股票页、首页显示 WITHHELD | `tests/test_etf_workflow_v14.py`；全量 3792 passed / 1 skipped；README 离线冒烟 28/28 | ✅（未打 tag） |
| 10 | v14.1：Marks / Soros / ARPS 基金读法，4 位适用，真实的基金共识（等权、按覆盖率打折、无仓位、不写 learning） | 不变性测试跑各自的基金路径；实跑 SPY 中性 5.0、置信度 43%、4/18 适用 | ✅ |
| 11 | v14.1：任何输出面不再把不出共识显示成 5.0（`augur.consensus_display`）；`augur cron` / `augur watchlist watch` 不再对占位值发提醒；弃权按原因分开写 | `tests/test_withheld_surfaces_v141.py`、`tests/test_v141_leftovers.py` | ✅ |
| 12 | v14.1：真实波幅 Wilder ATR 并重校 Munger / Dalio 阈值；回测上下文与实盘同口径；收盘后预测按下一交易日收盘入场；股息率单位修正 | `docs/research/ATR_RECALIBRATION_2026-11.md`（41 只、10373 个窗口）；`tests/test_learning_entry_session_v141.py` | ✅ |
| 13 | v14.2：大师分析文本 i18n（消息目录、`--lang` / `AUGUR_LANG` / MCP `lang` / Dashboard 界面语言，默认中文逐字节不变）；A 股 ETF 溢价折价历史与持续溢价体检、美港股 ETF 总回报；risk-review 一对一配对与 `modified_risks`；回放 52 周与 SMA200；yfinance 填 `change_pct`；VIX / 市况字段；旧历史弃权推断；`records prune-funds`；YAML 单位与遮蔽提示；`uv.lock` | `tests/test_i18n.py`、`tests/test_persona_baseline.py`、`tests/test_risk_review_matching.py`、`tests/test_v142_context_fields.py`、`tests/test_yaml_personas_v142.py`；实跑 513100.SS 平均溢价 +16.76%（58/58 天 > 1%），AAPL 10-K 新增 1 / 删除 0 / 修改 21 / 未变 7 | ✅（2026-12-09 经 PR #13 合并，tag `v14.2.0`） |
| 14 | v14.3：回放信号的资金模拟（t+1 开盘成交、按换手计成本、看空空仓/做空、与买入持有对比、低样本标记、无信号时如实为 null）；CLI `--cost-bps` / `--bearish` / `--risk-free` / `--agents` / `--json`，Dashboard 资金曲线；ETF 只用技术面按生产基金规则回放；非 SEC 申报者一次判定 `no_sec_annual_report`；弃权不留 5.0 记录；回放填 `change_pct`；大宇单位；risk-review Item 1A 抽取与 gzip；大师人设/提示词、聊天、`/ws/*`、机器人、Dashboard 英文与 `i18n_sweep.py` | `tests/test_backtest_pnl.py`、`tests/test_dayu_change_pct_units.py`、`tests/test_risk_review_extraction.py`、`tests/test_i18n_v143.py`、`tests/test_i18n_sweep.py`；实跑 365 天 MSFT +11.3% 对买入持有 +32.4%、SPY +2.2% 对 +40.3%（买入持有与 yfinance 直接计算一致）；NVDA 风险 79 → 31、MSFT 3 → 21、JPM 报错 → 61 | ✅ |
| 15 | v14.4：预注册的信号→仓位研究（方案先在开发分支单独提交，再实现、评估、追加结果；发布压成一个提交）；`PnLConfig.rule` / CLI `--rule` / API `rule=` / Dashboard 下拉（`majority` 默认不变，`mean_score` / `net_vote` / `agreement` 分数仓位，SMA 趋势对照）；`/create-persona`、`/hermes-setup` 英文，26 页 CJK-free；`/api/backtest/run` 摘要随语言；CLI 回测去重 IC、80 列换行；risk-review 按 HTML 样式找标题；SEC 前身实体（XOM → CIK 34088）；EDGAR JSON gzip | `docs/research/SIGNAL_STUDY_2026-12.md` + `signal_study_2026-12.json`（样本外 36 只等权：没有一条规则通过，对买入持有的夏普差点估计全为负，区间都跨 0）；`tests/test_backtest_rules_v144.py`、`tests/test_backtest_output_v144.py`、`tests/test_risk_review_styles.py`、`tests/test_edgar_predecessor_v144.py`、`tests/test_i18n_sweep.py`；实跑最新 10-K 风险 AAPL 28、MSFT 26、NVDA 24、JPM 43、KO 42、GOOGL 28、XOM 20（修改 9） | ✅（PR #15 合并，tag v14.4.0） |
| 16 | v14.5：取不到数据就不给结论（`data_source` 为 `none` / `error` 或只有报价时共识 WITHHELD，`withheld_code=no_data`，CLI 退出码 3，REST / MCP / Dashboard 横幅，失败不缓存，见 [NO_DATA.md](NO_DATA.md)）；共识按大师 ID 排序；裸 6 位 A 股 → `.SS` / `.SZ`、港股补 4 位；回测资金窗口算到最新K线、IC 窗口不变、`--days` 按交易日、按市场年化（252 / 242 / 247）、回测页最近 50 条、"大师平均命中率"、删除仓位下拉框（第 25、26 项）；Stooq `change_pct` 按前收盘（第 27 项）；Dalio 真实快速 %K(14)，ARPS / Aschenbrenner / Serenity / Thiel / 张磊 / 但斌 / 段永平 / Marks / Lynch 要点只说成立的条件；risk-review 两年共同切分 + 塌缩保护（第 28 项）、分类整词匹配；Dashboard 语言单一来源、股票页本地化、本机不限流、报告页正则；示例 YAML 移到 `personas/examples/`；CLI 整洁 | `tests/test_no_data_v145.py`、`tests/test_backtest_v145.py`、`tests/test_persona_correctness_v145.py`、`tests/test_risk_review_alignment.py`、`tests/test_stocks_page_v145.py`、`tests/test_ui_lang_source_v145.py`、`tests/test_rate_limit_loopback_v145.py`、`tests/test_cli_hygiene_v145.py`、`tests/test_v145_display_fixes.py`、`tests/test_persona_baseline.py`（新增的 `ALLOWED_DIFFS` 只涉及要点文字）；全量 4486 passed / 1 skipped；README 离线冒烟 33/33；实跑 `augur consensus ZZZZQX` → WITHHELD (no data)、退出码 3；`/api/analyze/ZZZZQX` → `withheld_code=no_data`、`data_source=none`；365 天回测资金窗口 2025-06-27 至 2026-12-09，MSFT −12.44% 对买入持有 −6.79%、SPY −3.75% 对 +18.99%（买入持有与 yfinance 直接计算一致）；risk-review 在探查的 32 份真实申报里没有遇到样式混用，对齐效果来自模拟（MSFT、XOM 变好，JPM 变差） | ✅（PR #16 合并，tag v14.5.0） |

### 推迟项（14.x 之后，未排期）

1. ~~**ATR 用真实波幅（true range）并重校阈值**~~：v14.1 已完成（Munger >5.75%、Dalio <3.75 / >9.25，见 [ATR 重校说明](research/ATR_RECALIBRATION_2026-11.md)）。**MACD 的 EMA 种子**只写明了口径，未改，见下方第 15 项。
2. ~~**回测保真度**~~：v14.3 已完成——收益、回撤、夏普由回放信号的资金模拟实测（见 [BACKTEST_METRICS.md](BACKTEST_METRICS.md)）。剩余见第 23–27 项。
3. ~~**`augur risk-review` 措辞**~~：v14.3 完成 Item 1A 定位（见第 20 项）。v14.2 部分完成——全文一对一配对，改写归入 `modified_risks` 并给相似度，引言段不再算风险（AAPL：新增 4 / 删除 3 → 新增 1 / 删除 0 / 修改 21）。仍未做：NVDA / MSFT / JPM 等的 Item 1A 定位有误，见第 20 项。
4. **`augur memo`**：一页式研究备忘录（规划阶段提出，未开工）。
5. ~~**对基金也有意义的大师规则**~~：v14.1 已完成。Marks、Soros、ARPS 有了只读技术面 / 行情 / ETF 概况的基金读法，加上 Dalio 共 4 位适用；基金共识等权、按覆盖率打折、不给仓位、不写学习记录；技术指标缺失时以 `fund_data_missing` 弃权，仍 WITHHELD。
6. ~~**ETF 历史溢价折价与跟踪误差**~~：v14.2 已完成 A 股 ETF 的溢价折价历史（东方财富净值，约 58 天）和持续溢价体检，美港股 ETF 改为显示总回报。仍未做：跟踪误差、美港股 ETF 的净值历史，见第 22 项。
7. ~~**learning 里 v14 之前的 ETF 记录**~~：v14.2 新增 `augur records prune-funds`（默认演练，`--apply` 先备份）。
8. ~~**自定义 YAML 大师**~~：v14.2 已修单位，被遮蔽时 `augur list-personas` / `augur skill profiles` 给出提示。原记录：`da-yu.yaml` / `thiel.yaml` 里仍有百分比与小数混用的规则；和内置大师同 id 的 YAML 大师会被内置版本遮蔽，用户看不到提示。
9. ~~**ETF 概况的语言**~~：v14.2 起 `augur report` 和 `etf_findings` 随 `--lang` / `AUGUR_LANG` 切换。原记录：v14.0 发布前已把 CLI（fetch / consensus / analyze）和 MCP 文本里的 ETF 概况、体检清单、WITHHELD 说明和数据来源行改成英文标签（原先只有中文）；`augur report` 的 Markdown 报告和引擎的 `etf_findings` 仍是中文。是否按语言切换，留待以后决定。
10. ~~**其他输出面仍把基金显示成 5.0 分**~~：v14.1 已全部改为 WITHHELD / `--`（`augur.consensus_display`），并修了 `augur cron` 和 `augur watchlist watch` 对占位 5.0 发提醒的 bug。原记录：本版改了 CLI（fetch / consensus / analyze / report / committee / workflow / `report from-run` / dossier / portfolio / watch）、MCP、Dashboard 股票页（共识卡、大师卡片和详情弹窗显示 N/A、深度报告）、首页快速分析和委员会页（`routes/committee.py` 与 `/ws/committee`）。仍未处理：Dashboard 自选、组合、扫描器、历史记录和信号页的通知与实时推送（`watchlist.py`、`analysis.py` 批量扫描、`history.py`、`notifications_cron.py`、`/ws/workflow`；历史里基金的分数存的是 5.0 占位值，股票页的历史趋势图已跳过它），定时任务 `cron.py` 的摘要，Telegram / Slack / 飞书 / 微信机器人，以及内置 Skill 的 `skills/handlers.py`。
11. ~~**`uv.lock` 过期**~~：v14.2 已重新生成。
12. **旧的平铺命令名**：12.2 时说"下一个大版本前都能用"，v14 没有移除；v15 执行时在 stderr 打印弃用提示，仍未移除，何时移除由 owner 决定。
13. ~~**回测上下文缺 `price_vs_52w_high` / `price_vs_52w_low` 和 `sma200`**~~：v14.2 已补（252 根区间、200 根均线、251 根预热）。原记录：基金读法和读这两个字段的规则在回放里不能完全复现。
14. ~~**v14.1 之前的精简历史记录**~~：v14.2 读取时按占位三元组（中性、5.0、置信度 0）推断，标 `withheld_inferred`，不改文件。原记录：不出共识的基金存成普通的 5.0，没有 `consensus_withheld` 标记（v14.0 用完整 `to_dict()` 存的记录能识别）；需要迁移或在读取时按 `asset_type` 和弃权数推断。
15. **20 日波动率的方差口径与 MACD 种子**：保持总体方差（ddof=0）；改 ddof=1 会让约一成窗口跨过某条大师阈值，要不要改、改了怎么重校，待定。MACD 的 EMA 种子同样只写明了口径。
16. ~~**大师的分析文字只有中文**~~：v14.2 基本完成，见 [I18N.md](I18N.md)。剩余见第 21 项。
17. **VIX / 市况特征没传进大师上下文**：v14.2 完成数据侧（`MarketContext.vix` / `market_regime` / `market_trend`）；还没有大师读它们，要用的话需预注册验证。
18. **基金的 `change_pct` 没有填**：v14.2 部分完成——yfinance 对股票和基金都填了（小数）。v14.3 回放上下文也填了（只用 t−1 和 t 两根K线），大宇的单位已修（第 19 项）。仍未做：Soros 的基金量价方向规则未恢复；Stooq 的口径见第 27 项。
19. ~~**大宇 `change_pct` 阈值按百分数写**~~：v14.3 改为 0.02 / 0.05 / 0.10 / 0.20，显示 ×100；基线生成器的输入改成小数后与 v13 输出逐项一致。
20. ~~**risk-review 的 Item 1A 定位**~~：v14.3 去掉页眉页脚、取最长 Item 1A 段、拼回分页句子、向旧 submissions 页找上一份 10-K、SEC 下载 gzip（AAPL 不变，NVDA 79 → 31，MSFT 3 → 21，JPM 报错 → 61，KO 42 → 41）。v14.4 按 HTML 粗体 / 粗斜体 / 下划线识别标题（AAPL 28、MSFT 26、NVDA 24、JPM 43、KO 42、GOOGL 2 → 28），`_http_get_json` 也走 gzip。剩余见第 28、29 项。
21. **i18n 剩余**：v14.4 补齐 `/create-persona`、`/hermes-setup`（26 个页面全部 CJK-free）和 `/api/backtest/run` 的 `summary`。v14.3 已完成大师 identity / 系统提示词、机器人自身文字、对话模型提示词、`/ws/analyze` 与 `/ws/workflow`、24 个 Dashboard 页面（见 [I18N.md](I18N.md)）。仍是中文：机器人的中文命令别名、Hermes soul 提示词、OpenAPI 摘要；日文、韩文分析文本（目前回落英文）。
22. **ETF 跟踪误差与美港股净值历史**：免费数据源没有可复现的来源。
23. ~~**用于交易的共识规则**~~：v14.4 已按预注册研究检验（[SIGNAL_STUDY_2026-12.md](research/SIGNAL_STUDY_2026-12.md)）：`majority`、`mean_score`、`net_vote`、`agreement` 四条规则在样本外（36 只美股，2024-01-03..2026-09-01）都没有通过，对买入持有的夏普差点估计全为负、区间都跨 0；默认保持 `majority`，其余三条作为 `--rule` 可选。结论是“没有证据表明带来了什么”，不是“证明无效”。生产 ConsensusEngine 加权分（R5）因无法无未来函数地复现而未纳入；若要再试新规则，需另行预注册，且不能再把本次样本外窗口当作“没见过”的数据。
24. **非美股股票的回放**：没有时点基本面，目前返回 `no_sec_annual_report`；ETF 画像（溢价、价差、规模、费率）没有历史，不进回放（v14.4 仍未做）。
25. ~~**回测页的仓位下拉框**（等权 / Kelly / 固定比例）不影响资金规则~~：v14.5 已删除，API 的 `strategy=` 仍接受但不起作用。
26. ~~**年化统一按 252 天**~~：v14.5 按市场年化（美股 252，与之前逐位相同；A 股 242；港股 247）。港股 247 尚未对照交易所日历核实，见第 40 项。
27. ~~**Stooq 的 `change_pct` 是开盘到收盘**~~：v14.5 只在响应带前收盘时按前收盘计算，否则不填。
28. ~~**risk-review 两年样式不一致**~~：v14.5 两年切分方式不同时都按段落规则重新切分；重新切分后一年不到另一年一半（GOOGL FY2025：2 对 28）时各自保留原切分并注明。如实说明：探查的 32 份真实申报里没有遇到样式混用，效果来自模拟（MSFT、XOM 变好，JPM 变差）。分类关键词改为整词匹配，约 18% 的标签变化。
29. **MSFT 粗斜体小标题怎么算**：v14.4 把它们留在所属的粗体风险里（MSFT 26 条）；拆成单独风险会让条数更多、配对更细。属于口径选择，待 owner 定。
30. **前身实体对照表的维护**：`_PREDECESSOR_OVERRIDES`（`consensus/edgar_fundamentals.py`）目前只有 XOM，靠手工维护、每条需写证据；自动查找只在映射实体没有 10-K 且联合申报仍在近期列表时生效。其他做过控股公司重组的代码要有人发现后再加。
31. ~~**risk-review 的中文输出**~~：v15 界面文字、`--json` 的 `summary` 和报错信息本地化（默认中文）；风险原文仍是申报文件的英文，`describe_entity` 的实体说明仍是英文（见第 52 项）。
32. ~~**基金回测的前三 / 后三**~~：v15 取 k = min(3, n // 2)，4 位基金大师时各列 2 位，不再重叠，标题随之写"前 2 / 后 2"。
33. ~~**报告页（`/report`）**：中文界面仍有英文标签，RISK 显示 `--`~~：v15 指标、表头、数据来源、买入/持有/卖出都走 i18n；报告里没有风险等级这一行，RISK 指标已删除；仓位建议同时识别摘要卡片行；看多/看空计数改按各大师自己的信号。
34. ~~**命令行、报告和 MCP 的大师名**：中文输出里仍是英文名~~：v15 名称表移到 `augur.persona_names`，命令行表格、报告 Markdown、MCP 文本按 `agent_id` 显示中文名（Dashboard 共用同一张表）；`agent_name` 字段和推理文字不变。
35. ~~**占位值被当作数据打印**~~：v15 删除从未计算的 `stoch_d` 与布林带字段；数据源缺的值记进 `field_availability`（`missing_fields`），fetch、MCP、报告表格和几位大师的要点显示 `n/a`，不再打印 `0.00%`、`PE 0.0`、`$0.0B`。打分不变。
36. ~~**行业按子串宽松匹配**~~：v15 行业 / 细分行业关键词改为整词匹配（`has_word`），Serenity 的行业门槛同样。
37. ~~**risk-review 对部分公司几乎找不到风险**~~：v15 能定位没有 Item 1A 标题的风险因素（INTC、MCD、GE、C），修了 IBM、MRK、NKE 的切分，跟进以引用方式并入的 EX-13（WFC）。剩余的切分噪声见第 52 项。
38. ~~**`personas.py` 的 compare / chat** 在没有打标记的空上下文上运行~~：已由 v14.5.2 的统一入口覆盖——compare 走 `fetch_or_no_data` → `analyze_selected`，空的未标记上下文不跑任何大师、返回 `withheld`（`no_data`）；chat 不读行情数据。v15 加了回归测试。
39. ~~**`augur ic-report`** 打印 85 列宽的表~~：v15 控制在 80 列内。
40. **港股年化 247 天**未对照交易所日历核实。
41. **虚拟环境里 pandas 版本漂移**。

### 本阶段 owner 决策

- ~~是否推送 `v14` 分支、合并进 main、打 `v14.0.0` tag~~：已于 2026-11-26 经 PR #11 合并并发布 GitHub release。
- Issue #5 与 PR #10 的回复草稿在 [`docs/V14_PLAN.md`](V14_PLAN.md) 第 7 节，未发出。
- ~~v14.1 是否合并、打 tag~~：已于 2026-11-26 经 PR #12 合并并发布 GitHub release。
- ~~v14.2 是否合并、打 tag~~：已于 2026-12-09 经 PR #13 合并，tag `v14.2.0`。
- ~~v14.3 是否合并、打 tag~~：已于 2026-12-10 经 PR #14 合并（`d051fd5`），tag `v14.3.0`，已发布 GitHub release。
- ~~交易用的共识规则（第 23 项）~~：已用预注册研究回答——没有规则通过，默认保持多数票。
- ~~v14.5 是否合并、打 tag~~：已于 2026-12-10 经 PR #16 合并，tag `v14.5.0`。
- MSFT 粗斜体小标题是否拆成单独风险（第 29 项）。
- PyPI 发布：打 `v*` tag 会触发 `publish.yml`，PyPI Trusted Publisher 仍未配置，发布会失败，需 owner 配置。

## 2026-10 阶段：v12 —— 财报闭环与诚实的学习结算

**生效日期**：2026-10-29
**依据**：2026-10-29 三路只读审计（产品飞轮 / 代码面收敛 / 学习与评估链路）
**主题**：README 承诺的两条闭环——"watchlist → 财报队列 → dossier → 变化账本 → 事后记分卡 → thesis delta"和"预测 → 结果 → 权重"——单个命令都能跑，但每个衔接处都断了。v12 只修衔接处，不新增模块、不新增 persona、不改共识算法。

### 审计发现（2026-10-29）

| 链路 | 发现 | v12 处理 |
|---|---|---|
| 学习结算 | 一个"今天 vs 30 天前"的收益被写进所有 30–60 天龄的预测：漏跑一天，就会把别的区间的收益记到旧预测上。实测已结算的 100 条（7/28–8/04 的预测）全部是同一个值 0.0513 | ✅ 每条预测按自己的日期结算（`resolve_from_prices`），旧格式结果作废、待结算的保留 |
| 学习结算 | 超过 60 天的预测永久作废；30 天边界按秒比较，09:00 的 cron 因为差 14 毫秒每批都晚一天 | ✅ 不再过期；按日历日比较 |
| 学习结算 | 已结算记录只保留最近 100 条，而 accuracy 是累计数，权重无法复核 | ✅ 追加写入 `prediction_outcomes.jsonl` |
| 学习结算 | 同一天重复分析会重复记预测；18 位大师每条预测各重写一次整份 JSON | ✅ 同日去重 + 批量落盘 |
| 财报飞轮 | `augur earnings` 读 `tickers` 字段，而 `watchlist-add` 写的是 `watchlist[].ticker`，不带 `-t` 时队列永远为空 | 见下表步骤 V1 |
| 财报飞轮 | dossier 就绪判断去找不存在的文件名和目录，永远不会 ready | 见下表步骤 V1 |
| 财报飞轮 | Dashboard 的 dossier 返回写死的风险条目和大师名，scorecard 接口是空壳，前端请求的 `/api/scorecard` 不存在 | 见下表步骤 V2 |
| 财报飞轮 | 记分卡和 thesis delta 的引擎都在，但没有 CLI/API 调用方；没有"一条命令跑完一个周期" | v13 |
| 运维 | 参考部署的定时任务 10/16 之后没再运行，且仍跑旧目录的 rc1 | owner |

### 步骤与状态

| # | 步骤 | 验证点 | 状态 |
|---|---|---|---|
| V0 | 学习结算重写（schema 2） | `tests/test_learning_resolution_v12.py`：不同日期的预测各自得到 t→t+30 收益、不用未来 bar、90 天前的预测仍可结算、jsonl 行数与 accuracy 一致、旧文件迁移 | ✅ |
| V1 | 财报队列读真实 watchlist；就绪判断改用真实运行记录 | `tests/test_earnings_flywheel_v12.py` | ✅ |
| V2 | Dashboard 去掉写死的财报内容，缺数据时明确返回 unavailable | `tests/test_dashboard_no_fake_earnings_v12.py` | ✅（scorecard 仍明确返回 unavailable：还没有保存"财报前 / 财报后"运行配对的地方，归 v13 第 1 项） |
| V3 | 步骤 15 / 17 / 18 | 见上表 | ✅ |
| V4 | 历史执行记录归档到 `docs/archive/` | 仓库内无失效引用（CHANGELOG 历史条目除外） | ✅ |

### 同日追加：12.1 与 12.2

| 版本 | 内容 | 验证 |
|---|---|---|
| 12.1.0 | `augur cycle` / `augur scorecard` / `augur thesis-delta`（原 v13 候选第 1 项） | `tests/test_cycle_v13.py`；README 离线冒烟 24/24 |
| 12.2.0 | CLI 分组 + 15 个旧名隐藏别名（原候选第 3 项）；Dashboard 侧边栏分组、财报 / 记分卡 / Thesis Journal 体验整理；学习文件多进程合并写（原候选第 5 项前半） | `tests/test_cli_groups_v14.py`；浏览器实看 1280 / 390 宽度无 console error |
| 13.0.0 | **不兼容**：需要 Python 3.10+；5 个零入口模块移到 `augur.experimental`；删除 `coordinator` / `skill_spec` / `mcp_entry` 三个转发模块。**新增** `augur earnings --backfill`：从 SEC 8-K Item 2.02 回填历史财报日期并按节奏估算下一次（原候选第 2 项 / 步骤 13 的财报日历部分） | `tests/test_earnings_calendar_v13.py`；CI 矩阵改为 3.10 / 3.11 / 3.12 |

12.1 和 12.2 没有不兼容变化（旧命令名都还能用），按语义化版本记为小版本；13.0 改了最低 Python 版本并移动 / 删除了模块，所以是大版本。

### 后续候选（按杠杆排序，未排期）

1. ~~**`augur cycle`**~~（12.1 已完成）：一条命令把 watchlist 依次跑过财报队列 → dossier → 变化账本 → thesis delta，汇总 ready/missing；配套 `augur scorecard`、`augur thesis-delta` 两个入口（引擎已存在：`scorecard.py`、`thesis.py:compute_thesis_delta`）。验证：README 冒烟跑两只票、一只缺数据，输出 `ready 1/2`。
2. ~~**财报日期数据源**~~（13.0 已完成历史回填 + 节奏估算；未来确认日期仍需人工或付费源）：EDGAR 8-K Item 2.02 回填历史事件日期，未来日期按上一年同季度估算并标注 `estimated`（ROADMAP 步骤 13）。
3. ~~**CLI 命令树收敛**~~（12.2 已完成）：47 个顶层命令按 `report / skill / watchlist / cron / eval / records / serve / bot` 分组，旧名保留为带警告的别名；`skills` 与 `skill` 只差一个字母却管两件事，优先处理；`update` 在 pip 安装下必然报错，改为只在 git 检出下注册。
4. ~~**实验模块标注**~~（13.0 已移到 `augur.experimental`）：`accounting` / `capital_allocation` / `debate_engine` / `relative_val` / `scorecard` / `portfolio_risk` 在 `src` 中零引用，接入或移到 `augur.experimental`；`mcp_entry` / `coordinator` / `skill_spec` 是纯兼容垫片。
5. **学习结算的剩余问题**：多进程整文件覆盖写已在 12.2 改为加锁合并；准确率表仍是各进程内累计，跨进程只合并预测与结果；所谓 IC 实为 score×sign(return)，不是相关系数。R6 真门（步骤 3）仍未定口径。
6. 步骤 10（回放产物重跑）、14（横截面 IC / 非重叠窗口）、16（数据源层 mock）不变。

### 文档与截图遗留（2026-10-29 评审后）

- `docs/api-reference.md`（中英）约 40 个端点只核对了方法和路径，字段级内容未逐个核对；Finnhub / Alpha Vantage 免费额度数字沿用旧文本，未对照官方说明。
- `docs/en/CONTRIBUTING.md` 现在是根目录 CONTRIBUTING.md 的中文副本，需要翻译成英文才算与中文版对齐。
- ~~`scripts/readme_smoke.py` 仍用旧的平铺命令名~~（v14 已改为分组写法，并加了假 ETF 的 `fetch` / `consensus` 和 `watchlist add/show`）；`augur earnings --backfill` 需要联网，仍不在离线冒烟里。
- 首页下半部分和"大师对决"区域在英文界面下仍有中文文案（产品侧 i18n 缺口）。
- 记分卡页只能显示 `unavailable`：Dashboard 还没有保存"财报前 / 财报后"运行配对的地方。

### 本阶段 owner 决策

- **v12.0.0 是否推送到公开仓、是否打 tag**：打 `v*` tag 会触发 `publish.yml`（PyPI Trusted Publisher 未配置）。v13.0.0（含 12.0–12.2）已于 2026-10-29 经 PR #7 squash 合并进 main（`6232030`），PR #6 已关闭。尚未打 tag、未发 PyPI：PyPI Trusted Publisher 未配置，打 `v*` tag 会触发 `publish.yml`，需 owner 先配置并批准。
- **参考部署的定时任务**：10/16 后停止，仍指向旧目录的 rc1。建议从 main 安装一个独立的稳定环境（不要指向开发工作区）后再恢复；首次运行会作废 v11 格式的结算结果，待结算的预测保留。
- 2026-09 阶段的 owner 决策批（步骤 1）仍然有效。

## 2026-09 阶段：RC 收口 → GA

**生效日期**：2026-09-03
**依据**：[`docs/reviews/PROJECT_REVIEW_2026-09-03.md`](reviews/PROJECT_REVIEW_2026-09-03.md)
**唯一目标**：让 v11 的每一条「已验证」声明都有 CI 或真实运行证据，然后由 owner 决定 GA。
**范围边界**：不新增模块、不新增 persona、不改共识算法；只做证据、接线、发布、运维。

### 完成定义

- 三个 CI 工作流连续 7 天真绿，且 `Tests` 三个矩阵 job 都能看到真实的 `N passed`。
- v11.0.0 在公开仓 `augur` 与 PyPI 各有一个可复验的 artifact（或 owner 明确决定延后并写明 blocker）。
- 参考部署的定时任务连续 10 个工作日成功取到数据，watchlist ≥ 30 只。
- README 里的每个数字都能指到生成它的命令或 CI run。

### 步骤（按风险排序）与 2026-09-17 进展

| # | 步骤 | 做什么 | 验证点 | 谁 | 2026-09-17 状态 |
|---|---|---|---|---|---|
| 0 | **CI 证据链复活** | 修复后盯三个工作流 | `Tests` 三个矩阵 job 各有真实 `N passed`；`Hermetic Smoke` wheel+sdist 双绿 | Agent | ✅ 9/03、9/12 私有仓 CI 真绿；合并进公开仓后需在 `augur` 上再确认一次 |
| 1 | **Owner 决策批** | ① 公开仓每周数据源烟测是否重新启用（8/10 起 `disabled_manually`）② 下一版是否 v11.0.0 ③ PyPI Trusted Publisher ④ R6 门槛口径 ⑤ 参考部署的定时任务是否保留 | — | Owner | 部分完成：已批准合并进公开仓并做隐私清理；①–⑤ 仍待定 |
| 2 | **v11.0.0 GA** | 版本 `11.0.0`、CHANGELOG 收口、`git tag v11.0.0`、GitHub Release 附 sha256；PyPI 走 `publish.yml` | tag 触发的发布流程成功，fresh install 可用 | Agent 执行 / Owner 批准 | 公开同步已完成（仍标 rc1）；tag / Release / PyPI 未做 |
| 3 | **R6 学习权重的真门** | 用 `consensus/oos_harness.py` 定义预注册 gate：≥5 只票、每 agent ≥30 个不重叠窗口、split-half 权重相关 ≥0.5、对 flat 基线 Brier 改善 CI 不跨零 | 门槛通过前 `AUGUR_FORCE_LEARNED` 默认关 | Owner 定口径 / Agent 实现 | 未开始（opt-in 开关已就位） |
| 4 | **无入口模块处置** | 9 个零引用模块逐个二选一：接入 CLI/Dashboard/MCP，或明确标 experimental | README 功能成熟度表与代码一致 | Agent 提案 / Owner 选 | ✅ 9 个全部接入真实数据入口：`citations` / `comments` / `audit` / `decisions`（研究记录）、`verify-pack`（证据包摘要）、运行记录耗时（cost_budget）、`risk-review`（10-K Item 1A）、`eval personas` / `eval factors`（回测记录）；另把占位的 `ledger` 接上真实运行 |
| 5 | **mcp 2.x 迁移** | 同时支持 `MCPServer` 与 `FastMCP`，解除 `<2` 钉版 | 两个大版本下真实 stdio 会话一致 | Agent | ✅ mcp 1.30 / 2.2 均验证 |
| 6 | **定时任务运维** | 定时任务环境不继承交互 shell 的代理设置；设 `AUGUR_EDGAR_CONTACT_EMAIL`；watchlist 扩到 37 只；日志轮转 | 连续 10 个工作日取数成功 | Owner（涉及运行机器） | 未开始 |
| 7 | **数字自动化** | `make verify` 输出测试数 / lint / sha256；README 测试徽章读 CI | README 不再手写测试数 | Agent | ✅ |

### 2026-09-17 公开合并轮的新发现与后续步骤

公开合并前，按 README 在全新安装上逐条实跑命令，发现并修复了一批单元测试没覆盖到的问题（详见 CHANGELOG）：`workflow` 保存断点崩溃、证据时间戳时区错误、`export` 缺必填参数、`committee` 引用已删除模块直接崩溃、SEC EDGAR 市值单位错 10⁹ 倍、估值命令编造输入、`research-report` 永远只输出标题、服务默认对局域网开放。由此产生的后续步骤（按风险排序）：

| # | 步骤 | 为什么 | 验证点 | 状态 |
|---|---|---|---|---|
| 8 | **README 快速上手进 CI** | 这轮的 8 个问题全是"单测绿、真跑挂"。把 README 里的命令做成离线冒烟脚本（mock 数据源 + `AUGUR_SKIP_MACRO_FETCH`），在 wheel 安装后执行 | 任意 README 命令回归会让 `Hermetic Smoke` 变红 | ✅ 2026-09-17：`scripts/readme_smoke.py` 在 wheel 与 sdist 安装后离线执行 21 条 README 命令 |
| 9 | **测试不再尝试联网** | 2026-09-17 在屏蔽全部 TCP 连接的环境下跑全量测试：3441 通过、9 跳过、0 失败；但后来发现 `test_disagreement_evidence` / `test_skill_runner` 曾读到别的测试从真实 yfinance 缓存下来的行情，通过与否其实依赖网络 | 在 `conftest.py` 默认禁用外部网络（显式标记的集成测试除外），全量耗时不受网络环境影响 | ✅ 2026-09-17：socket/DNS/curl_cffi 全部拦截，每个测试清空行情缓存和 run-id 登记；全量 3519 通过，耗时 289s → 107s |
| 10 | **重新生成回放产物** | EDGAR 市值单位修正前生成的 `feedback/rolling_ic.json`、因子归因与 regime 结论都含单位误差（它们默认不参与共识） | 重跑后在 `docs/FACTOR_ATTRIBUTION_FINDINGS_2026-07.md` 标注新旧结论差异 | — |
| 11 | **分歧图从模板变为证据推导** | 当前冲突点是按信号分布套模板的通用表述 | 每个冲突点引用至少一条 EvidenceItem | ✅ 2026-09-17：按大师分维度评分推导，冲突点引用该维度指标的证据 ID；无证据的分歧记为证据缺口 |
| 12 | **Skill 执行器** | 清单与权限已实现，执行器没有 | 4 个内置 Skill 端到端可运行，越权在执行前被拒绝 | ✅ 2026-09-17：`augur skill run` + MCP `augur_run_skill`，9 个能力均为真实实现 |
| 13 | **Skill 数据缺口** | 财报日期来自手工维护的本地日历；债务约束只有参考阈值；部分公司不在 XBRL 披露利息支出；filing-delta 只比较年度数字 | 财报日历有自动数据源；10-Q 支持；信贷协议条款来源评估 | — |
| 14 | **评估方法升级** | `augur eval` 是单票时间序列 IC，远期收益重叠 | 多票横截面 IC、非重叠窗口或 HAC 标准误 | — |
| 15 | **研究问题队列不持久化** | `QuestionQueue` 只存在内存里，服务重启后 Dashboard 上的问题全部丢失（thesis 与决策日志已落盘） | 问题写入数据目录，重启后仍可列出 | ✅ 2026-10-29（v12）：写入 `<数据目录>/thesis/questions.json`，Dashboard 与 `augur dossier` 共用 |
| 16 | **测试仍在调用真实数据源代码** | 网络已被拦截，但约 50 个测试每轮仍有约 310 次请求走到拦截层后回退（stooq、yfinance、StockTwits） | 在数据源层 mock，`AUGUR_TEST_NETWORK_REPORT=1` 报告为 0 | — |
| 17 | **Kelly 属性测试慢** | `test_iteration11` 的两个 Kelly 测试占全量 107s 中约 79s：`record_prediction` 每次都整份重写权重 JSON，耗时随预测数平方增长 | 批量写入或延迟落盘，两个测试降到秒级 | ✅ 2026-10-29（v12）：`LearningEngine.batch()` 一次落盘 + 同日去重，两个测试 79s → 约 2s |
| 18 | **同一秒多次运行的排序** | `RunTracker.start_run` 为避免 run-id 冲突会把 `created_at` 往后推，同一秒内启动多次运行时"最新运行"的判断可能错位 | 用单调计数或纳秒时间戳区分，不改写 `created_at` | ✅ 2026-10-29（v12）：不再改写 `created_at`，冲突时换哈希槽，按创建时间 + 单调启动序号排序 |

### 本阶段不做

- 第 25 个模块；新的权重花样；把未过门的学习权重重新打开。
- 重新启用公开仓被手动关闭的工作流（步骤 1 owner 决定）。
- 在 owner 批准前打 `v*` tag（会触发 PyPI 发布流程）。

## 功能登记册：已记录、未排期

以下项目已进入产品候选池，但**没有日期、周数或开发承诺**。只有完成当前 7 天 RC、满足进入条件并被移动到上方一周表后，才算开始开发。详细产品定义见 [`docs/PRODUCT_DIRECTIONS.md`](PRODUCT_DIRECTIONS.md)。

| 方向 | 候选功能 | 进入开发的必要条件 |
|---|---|---|
| Evidence | claim-level source cards、evidence graph、引用纠错队列 | v1 Evidence/RunBundle 在真实流程稳定 |
| Earnings | earnings queue、pre/post dossier、跨季度 change ledger | 事件时间和核心来源覆盖可量化 |
| Thesis | thesis journal、证伪条件、thesis delta、decision log | 同 ticker 至少两个有效 RunBundle |
| Filing | 10-K/10-Q/8-K delta、措辞变化、covenant/risk-factor review | SEC locator 与 source-gap gate 稳定 |
| Valuation | deterministic DCF/WACC/comps、scenario lab、敏感性分析 | 输入 provenance、单位和公式测试完备 |
| Alerts | filing/guidance/ownership/disagreement state-change alerts | event dedupe、cooldown、误报指标就绪 |
| Evaluation | persona/prompt/factor chronological lab、ablation、baseline | point-in-time corpus 与 outcome 定义冻结 |
| MCP/Agent | prompts/resources、外部 Agent client、兼容测试 | typed MCP contract 与权限模型稳定 |
| Providers | OpenBB 可选 adapter、私有数据 adapter、provider health | canonical schema 不受第三方 metamodel 影响 |
| Export | Qlib/MLflow run export、Markdown/PDF、research pack | RunBundle schema/versioning 稳定 |
| Collaboration | watchlist sharing、研究模板、review/comment、团队审计 | 单用户闭环有复访证据 |
| Ecosystem | 官方 Skill catalog、贡献者 fixtures、compatibility badge | 至少一个外部贡献者通过安全/兼容门 |
| Research Ops | self-hosted deployment、私有 source、共享模板与支持 | 至少三个团队验证相同运维问题 |

## 暂不开发

本周明确不做：

- 加密、期权、ETF 专用因子体系；
- 新 persona 数量扩张；
- 完整 portfolio/accounting/broker integration；
- 公开托管 demo、多租户 SaaS、计费、移动端；
- 新的共识权重花样；
- 没有真实 outcome 支撑的“校准概率”营销；
- 大规模框架重写；
- OpenBB/Qlib/LEAN/LangGraph 运行时硬依赖；
- 任意第三方 Skill、MCP 或脚本的自动安装/执行；
- 第二条长期开发分支或独立的公开仓开发线。

## Owner 决策

以下决策不应由实现者暗自替 owner 决定：

- 原私有仓 `augur-next` 在合并后是归档（archive）还是删除；其上的过期分支如何处理。
- ~~下一正式版本是否采用 v11.0.0~~：已过时，当前为 v14.x。
- PyPI project/name、Trusted Publisher、environment approver。
- Python/OS 支持矩阵。
- 公开版本支持策略；建议 solo maintainer 只支持最新 minor。
- 数据许可与历史 replay 的再分发边界。
- 未验证概率是隐藏，还是仅在 experimental 开关后显示。
- 是否允许匿名 opt-in telemetry；默认建议不开启，先用设计伙伴人工反馈。

## 维护节奏

- 每日：固定站会、合并窗口、风险与验证证据更新。
- Day 4：只允许删除范围或关闭未通过验证的功能，不新增需求。
- Day 7：基于 release gate 做 go/no-go，不因日期到了而绕过门禁。
- 每次 release：把完成项移入 CHANGELOG；ROADMAP 只保留仍需行动的内容。
