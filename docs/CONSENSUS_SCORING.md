# 共识打分说明（v15）

本文按代码实际行为写明 v15 共识引擎（`src/augur/consensus/engine.py`）怎样从各位大师的读数得到最终分数、信号、置信度和仓位建议。v15 的原则是"删掉而不是重新调参"：没有引入新的权重或阈值。

## 1. 参与投票的读数

- 状态为 ERROR、主动弃权（基金/加密资产上的公司派大师）、分数或置信度不是有限数（NaN/inf）的读数，都不参与加权。
- 剩下的可用权重为 0 或不是有限数时，结果为 **WITHHELD**，代码 `no_usable_weight`（见 `docs/NO_DATA.md`），CLI 退出码 3，不给信号也不给仓位。
- 股票路径下有效参与者少于 3 位时，结果带"低参与"标记（`metadata["low_participation"]`）；基金/加密路径下适用大师少于 `MIN_APPLICABLE_FOR_CONSENSUS`（3）位时直接 WITHHELD。v14 会把置信度托底到 0.2，v15 删掉了这个托底，参与少不会再抬高置信度。

## 2. 权重公式

每位大师 i 的权重：

```
w_i = base_i × m_i(行业) × [可选：滚动 IC / 学习权重混合] × coverage_i × diversity_i
```

- `base_i`：等权 1/N，或者 `weights.json` 中训练出的全局权重。
- `m_i`：行业乘数，由 `industry_matrix.get_industry_multipliers` 给出。内置表和训练出的 `industry_matrix.json` 都先在该行业列出的大师上缩放到均值 1（比例和先后不变），没列出的大师乘数为 1.0。内置表原始值大多是加成（各行业均值 1.08–1.26，例如科技 1.1429、中国 1.2583），v15.0 早期版本直接使用原始值，等于在行业表本意之外又把被列出的大师整体抬高一截；现已统一缩放。
- v14 有两处重复计算：(1) 被行业表映射的大师直接用行业表给出的权重，没被映射的大师用 1/N 默认权重，两者不在同一尺度上（以 KO 为例，消费行业被映射的 buffett 原始权重 0.212，未被映射的 graham 为 0.056，约 3.8 倍，远超行业表本意的 ×1.25）；(2) 引擎在这之上又对科技（cathie_wood/aschenbrenner/thiel ×1.3）、金融（buffett/graham/marks ×1.2）、医疗（fisher ×1.2）再加一次成。v15 把行业表改成以 1.0 为中心的乘数，并删除了引擎这层加成。
- 滚动 IC 和学习权重的混合逻辑没有改动，开关条件也照旧：只有 `feedback/oos_evaluation.json` 的 `calibration_status` 为 `validated-calibrated` 时，才把 `rolling_ic.json` 的权重按 50/50 混入（`AUGUR_FORCE_RIC=1` 可强制）。
- **校准文件版本戳（v15）**：v15 起 IC 统一按 `score − 5` 计算（v14 及以前是看多取 +分数、看空取 −分数、中性取 0，不随分数单调）。`rolling_ic.json` 和 `oos_evaluation.json` 必须带 `"ic_schema": 15` 才会被读取；没有版本戳的文件按旧口径算出，一律忽略（日志警告一次），`oos_evaluation.json` 被忽略时校准状态按 `raw` 处理。仓库原先附带的 `feedback/rolling_ic.json`（2026-07-14，旧口径）已删除；重新生成需要 `scripts/generate_rolling_ic.py` 拉取 37 只股票多年的联网数据，耗时很长，所以 v15 不附带滚动 IC 文件，需要的用户自行运行该脚本（脚本会写入版本戳）。
- `coverage_i`：该大师实际用到的数据覆盖率（0–1）。
- `diversity_i`：对称的相似度惩罚。先用全体两两相关性统一算一遍，再乘到每个人身上，所以结果不再依赖处理顺序。v14 只惩罚排在后面的那一方。
- 最后做归一化；`metadata["vote_weights"]` 保存归一化后的份额。

**Regime router 已删除。** `regime_weights` 的表一直是空的，router 实际上不起作用（no-op），v15 把 `consensus/regime_router.py` 整个删掉了。`regime_weights.apply_regime_weights` 只留给研究脚本使用，文件头注明了 INACTIVE。

## 3. 分数与信号

- 共识分数 = 可用读数按上面的权重求的加权平均（0–10），之后才可能经过 meta-model。
- **实时情绪偏移**：股票的实时共识（不带 `as_of`）在加权平均之后、判信号之前，再加上情绪因子（`sentiment.get_sentiment_factor`，`consensus/engine.py` 的 v8 段），幅度最多 ±0.5，结果仍截在 0–10。只有真正抓到的情绪来源才计入，一个都没抓到时偏移为 0；基金/加密路径不加。时间机器和其他带 `as_of` 的回放**没有**这一步，所以同一组历史数据，实时与回放的分数最多可差 0.5，并可能因此跨过 7.0/4.0 的信号门槛。
- 信号**只由分数决定**，和每位大师自己的门槛相同（`personas/base.py` 的 `signal_from_score`）：分数 ≥ 7.0 为看多，≤ 4.0 为看空，其余为中性。比较前分数先四舍五入到 6 位小数，免得 6.9999… 这类浮点误差把"全员 7.0"判成中性。
- v14 的信号由多数票决定，所以可能出现"分数 6.3 却看多"这样和分数矛盾的结果，v15 不会再出现。在人格基线的 3 个有效场景中，改动后有 0 个信号发生变化。
- **单个大师的信号可以和他自己的分数不一致，这是有意保留的。** 每位大师按自己的规则定信号，
  不一定是"自己的分数 ≥ 7 看多"：例如 Buffett 的信号取各因子的简单平均，显示的分数却是按因子权重的
  加权和，所以分数 7.05 时信号仍可能是中性；有的大师的门槛不是 7.0/4.0（arps、marks、li_lu、dan_bin 看多门槛 6.5，zhang_lei 6.8；保存的超参数还可以覆盖）；
  基金路径用固定的 6.5/4.0（`etf.FUND_BULLISH_CUTOFF`），所以 6.5–7.0 之间的基金读数是看多。
  在 400 个随机生成的上下文上逐一比较"大师信号"与"按 7.0/4.0 从他自己的分数推出的信号"，
  18 位里有 13 位的信号与自己的分数出现过不一致（与“13 位读行业”是两组不同的大师，只是数字相同；Buffett、Duan Yongping、Lynch 有"分数过 7 仍中性"，
  Li Lu、Dan Bin、Thiel 等有"分数不到 7 就看多"，Cathie Wood、Serenity 有"分数不到 4 仍中性"）。
- **共识信号只跟共识分数走**，不看大师们的信号怎么投：大多数大师看多而加权平均分没到 7.0 时，
  共识是中性。各信号的加权份额仍保存在 `metadata["vote_weights"]` 里供展示。
- 回测的默认规则 `majority` 仍是**大师信号的多数票**（预注册规则，没有改），因此和实时共识信号
  可能不同；回测输出用 `pnl.rule_label` 写明了这一点，实测的分歧比例见 `docs/BACKTEST_METRICS.md`
  "多数票 vs 实时共识"一节（MSFT 365 个资金区间交易日中 159 天、43.6% 不同，2026-12-17 运行；比较用的是 as-of 共识分，不含情绪偏移）。

## 4. 置信度

先算参与者置信度的加权值，先封顶到 0.95（`consensus/engine.py`），再经过 `calibrate_confidence`（`consensus/probability_calibrator.py`）校准：乘以 `0.85 + 0.15 × |分数 − 5| / 5`，然后**截到 [0.05, 0.95]**。所以只要有可用读数，共识置信度最低是 0.05、最高是 0.95，不会出现 0 或 100%。v15 删掉的是"低参与时托底到 0.2"（见第 1 节），这个 0.05 的下限一直都在。如果最终置信度不是有限数，记为 0.0；没有可用权重时不出结论（WITHHELD）。

## 5. 仓位建议（原 "Kelly"）

```
edge = (score - 5) / 5
position_pct = min(20, round(edge × confidence × 0.5 × 100, 1))   # 仅看多、非基金/加密路径、edge > 0
```

- 这个公式只是一个按分数和置信度缩放的仓位上限，**不是** Kelly 公式（没有赔率和胜率输入），所以 v15 在所有界面上都改叫"仓位建议 / Position Size"，`metadata["position_sizing"]["method"]` 说明了公式。
- v14 有 1% 的最低仓位，v15 删掉了：中性或看空一律为 0。
- 兼容别名会保留一个版本，计划在 v16 删除：
  - JSON 字段 `kelly_pct`（新名 `position_pct`）
  - 规则数据 `kelly_fraction`（新名 `position_fraction`）
  - `consensus_display.withheld_kelly_text`（新名 `withheld_position_text`）

## 6. IC 符号

回测和 OOS 的 IC 都以 `centered_score = score - 5` 作为方向，在四处统一（`backtest._calculate_ics`、`_calculate_consensus_ic`、`_signed_agent_scores`、`oos_harness`）。v14 的做法是看多取 +score、看空取 −score，相当于把"0–10 的分数"当成方向：一个 3 分的看空和一个 7 分的看多被映射到 −3 和 +7，中心并不在 5，IC 的符号因此可能被扭曲。IC 排行榜的前 3 名和后 3 名取 `k = min(3, n // 2)`，两份名单不会重叠。

## 7. 加密资产

- 识别为 `crypto` 的条件：`quoteType` 为 `CRYPTOCURRENCY`，或代码形如 `BTC-USD` / `ETH-USDT` / `SOL-USDC`。
- 公司派大师（巴菲特、格雷厄姆等）弃权，弃权理由为 `crypto`；只有技术/宏观派读者（dalio、marks、soros、arps）投票。
- 结果标注为加密读数，不展示 ETF 画像，不给仓位。

## 8. 缺失字段显示

数据源没有提供的字段，provider 仍然填入数值默认值，保证大师打分不受影响（例如 PE 0、beta 1.0）。同时这些字段会在 `field_availability` 里标记为 `missing`。fetch 摘要、`augur fetch`、MCP fetch、报告财务表，以及 ARPS/Soros/Aschenbrenner/Cathie Wood/Lynch 理由中的市值/beta 行，遇到标记为 `missing` 的字段都显示 `n/a`。ARPS 在没有波动率时使用的 20% 替代值同样显示 `n/a`。手工构造的 context 没有 `field_availability`，按原样显示数字。

## 9. 行业关键词

大师判断行业时用整词匹配（`personas/base.py` 的 `has_word`）。`ai`、`gene` 这类短词要求前后都是词边界，以免 "retail" 被当成 AI 公司、"general" 被当成基因公司。
