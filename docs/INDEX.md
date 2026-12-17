# 文档索引

## 核心文档

| 文档 | 内容 |
|---|---|
| [ROADMAP.md](ROADMAP.md) | 路线图（唯一权威执行入口）：v11 RC 冲刺记录与 v12 → v15 各阶段 |
| [reviews/PROJECT_REVIEW_2026-09-03.md](reviews/PROJECT_REVIEW_2026-09-03.md) | 2026-09-03 评审：CI 假绿/全红、R6 权重无门槛、mcp 2.x 破坏等 finding 与修复 |
| [PRODUCT_DIRECTIONS.md](PRODUCT_DIRECTIONS.md) | 产品方向 + 功能机会地图（A-H 八类） |
| [DIFFERENTIATION_STRATEGY.md](DIFFERENTIATION_STRATEGY.md) | 竞品差异化策略 + 定位 |
| [RELEASE_NOTES_v11.md](RELEASE_NOTES_v11.md) | v11 完整发布说明 + 迁移指南 |
| [schema-reference.md](schema-reference.md) | EvidenceItem/Claim/StepResult/RunBundle/SkillSpec 字段参考 |
| [skills-guide.md](skills-guide.md) | Skill 使用教程 + 安全模型 + 自定义 Skill |
| [api-reference-v11.md](api-reference-v11.md) | Python API + REST + MCP 参考（当前版本，文件名沿用 v11） |
| [api-reference.md](api-reference.md) | Dashboard REST 端点逐个说明（中英） |
| [examples.md](examples.md) | 10+ 实战示例 |
| [self-hosted-guide.md](self-hosted-guide.md) | 自托管部署（Docker/systemd/nginx/备份/鉴权） |
| [data-sources.md](data-sources.md) | 数据源与 provider 链 |
| [NO_DATA.md](NO_DATA.md) | 取不到数据时不给结论（v14.5 起）：判定规则、v15 统一退出码（3 = 无数据，1 = 错误）、`analyze --json` 信封、接口字段 |
| [RESEARCH_LOOP.md](RESEARCH_LOOP.md) | v15.1 研究闭环：命令行新建论点/问题/决策/指引，`augur cycle` 何时 ready，运行里的论断 id |
| [TIME_MACHINE.md](TIME_MACHINE.md) | v15 时光机：用今天的规则读过去某一天当时已知的数据（CLI / MCP / REST / Dashboard） |
| [CONSENSUS_SCORING.md](CONSENSUS_SCORING.md) | v15 共识评分口径：行业权重、信号由分数决定、仓位建议、加密资产 |
| [RISK_REVIEW.md](RISK_REVIEW.md) | `augur risk-review`：10-K 风险因素配对、v15 严重度口径（critical 只留给存续类措辞）、类别 |
| [VALUATION.md](VALUATION.md) | v15 DCF 口径：默认 FCFE、`--method fcff`、输入校验与敏感性表 |
| [SPLIT_ADJUSTED_FUNDAMENTALS.md](SPLIT_ADJUSTED_FUNDAMENTALS.md) | 回放基本面的拆股与成交价口径（v14.5.2） |
| [I18N.md](I18N.md) | 界面与分析输出的中英文切换 |
| [BACKTEST_METRICS.md](BACKTEST_METRICS.md) | 回测的资金模拟口径：IC 窗口与资金窗口、按市场年化、仓位规则 |
| [agent-integration-guide.md](agent-integration-guide.md) | 外部 Agent 接入（MCP/REST） |
| [hermes-setup-guide.md](hermes-setup-guide.md) / [openclaw-setup-guide.md](openclaw-setup-guide.md) | Hermes / OpenClaw 接入（15 个 MCP 工具） |
| [single-persona-integration.md](single-persona-integration.md) | 只用单个大师的接入方式 |
| [RELEASE_NOTES.md](RELEASE_NOTES.md) | 面向用户的更新说明（最新版本在前，从 v15.0.0 一直到 v10.x） |

## English docs

| 文档 | 内容 |
|---|---|
| [en/TIME_MACHINE.md](en/TIME_MACHINE.md) | Time machine (v15) |
| [en/RESEARCH_LOOP.md](en/RESEARCH_LOOP.md) | Research loop from the CLI, `augur cycle` readiness, claim ids (v15.1) |
| [en/api-reference.md](en/api-reference.md) | Dashboard REST endpoints |
| [en/agent-integration-guide.md](en/agent-integration-guide.md) | Agent integration (MCP / REST) |
| [en/hermes-setup-guide.md](en/hermes-setup-guide.md) / [en/openclaw-setup-guide.md](en/openclaw-setup-guide.md) | Hermes / OpenClaw setup |
| [en/RISK_REVIEW.md](en/RISK_REVIEW.md) | `augur risk-review` and the v15 severity levels |
| [en/data-sources.md](en/data-sources.md) | Data sources and the provider chain |
| [en/RELEASE_NOTES.md](en/RELEASE_NOTES.md) | Release notes |
| [en/CONTRIBUTING.md](en/CONTRIBUTING.md) | Contributing |

## 日本語 / 한국어

| 文档 | 内容 |
|---|---|
| [ja/README.md](ja/README.md) | 日本語ドキュメント一覧：クイックスタート、タイムマシン、データなし時の扱い、コンセンサスの採点、バックテストの指標、セキュリティ、リスク要因の比較、データソース、Agent 連携、用語集 |
| [ko/README.md](ko/README.md) | 한국어 문서 목록: 빠른 시작, 타임머신, 데이터 없음 처리, 합의 채점, 백테스트 지표, 보안, 위험 요인 비교, 데이터 출처, Agent 연동, 용어집 |
| [ja/GLOSSARY.md](ja/GLOSSARY.md) / [ko/GLOSSARY.md](ko/GLOSSARY.md) | 中 / 英 / 日 / 韩术语对照表 |

## 调研文档

| 文档 | 内容 |
|---|---|
| [COMPETITIVE_LANDSCAPE_SUPPLEMENT](research/COMPETITIVE_LANDSCAPE_SUPPLEMENT_2026-08-12.md) | Mira/AI Berkshire/FinSight/LATO 等 8 个竞品深度分析 |
| [FINANCIAL_PLATFORM_BENCHMARK](research/FINANCIAL_PLATFORM_AGENT_SKILL_BENCHMARK_2026-08-11.md) | OpenBB/Qlib/LEAN/TradingAgents 生态融合方案 |
| [SIGNAL_STUDY_2026-12](research/SIGNAL_STUDY_2026-12.md) | v14.4 预注册研究：大师读数能否变成仓位（结论：样本外没有规则胜过简单基准） |
| [SIGNAL_STUDY_2026-12_ERRATUM_PLAN](research/SIGNAL_STUDY_2026-12_ERRATUM_PLAN.md) | 信号研究勘误方案（重跑前单独提交；v15 已按方案重跑） |
| [ATR_RECALIBRATION_2026-11](research/ATR_RECALIBRATION_2026-11.md) | v14.1 真实波幅 ATR 与 Munger / Dalio 阈值重校 |

## 历史文档（非权威）

| 文档 | 状态 |
|---|---|
| [reviews/PROJECT_REVIEW_2026-08-11.md](reviews/PROJECT_REVIEW_2026-08-11.md) | 项目审计（已执行） |
| [PROJECT_REVIEW_AND_ROADMAP_2026-07.md](PROJECT_REVIEW_AND_ROADMAP_2026-07.md) | 2026-07 review（历史依据） |
| [FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md](FUTURE_DIRECTIONS_BRAINSTORM_2026-07.md) | 候选池（不是 roadmap） |
| [V9_ROADMAP.md](V9_ROADMAP.md) | v9 session 日志（大部分完成） |
| [V14_PLAN.md](V14_PLAN.md) | v14 计划（已执行） |
| [FACTOR_ATTRIBUTION_FINDINGS_2026-07.md](FACTOR_ATTRIBUTION_FINDINGS_2026-07.md) | rolling IC 研究结果（重要证据） |
| [archive/LOOP_200_REPORT.md](archive/LOOP_200_REPORT.md) / [archive/LOOP_400_REPORT.md](archive/LOOP_400_REPORT.md) | v8 review backlog（历史记录，已归档） |
| [archive/TEST_PLAN_v9.md](archive/TEST_PLAN_v9.md) / [archive/UI_OPTIMIZATION_PLAN.md](archive/UI_OPTIMIZATION_PLAN.md) | 历史计划（已归档） |
| [archive/](archive/README.md) | 归档目录：历史执行记录（Loop 日志、v10.15 多 Agent 迭代轮次、参考图等），见其 README |
