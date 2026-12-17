[English](../en/agent-integration-guide.md) | [中文](../agent-integration-guide.md) | 日本語 | [한국어](../ko/agent-integration-guide.md)

> この翻訳は v15.0.1 時点の [docs/en/agent-integration-guide.md](../en/agent-integration-guide.md) に基づきます。内容が異なる場合は原文が優先されます。

# Augur エージェント連携ガイド

> 伝説的な投資マスター 18 人を AI エージェントの相棒に。いつでもどこでも分析します

最初に一点：18 人のマスターの **スコアは決定論的なルール** です（`src/augur/personas/`）。LLM は呼ばず、オフラインで動きます。LLM が登場するのは任意の経路二つだけです：Skill を読み込んで自分のモデルで会話する外部エージェント（Claude Code、Hermes など）と、OpenAI 互換のエンドポイントが設定されているときにペルソナの口調で返信を書くダッシュボードのチャットです。

---

## 1. 製品の概要

| 形態 | 操作方法 | 用途 |
|------|------------|----------|
| 🖥️ **Augur ダッシュボード** | Web UI（FastAPI） | 詳細な分析、複数エージェントの比較、可視化 |
| 🧩 **Skill + MCP** | Hermes Studio / Claude Desktop / Claude Code / OpenClaw など | 会話による照会、日々の分析 |
| 📱 **Telegram / Slack / WeChat** | 組み込みボット | いつでもどこでも照会 |
| 🔧 **REST API** | HTTP | 自動化ワークフロー |
| 🔗 **エージェント型ワークフロー** | CLI / MCP / API | 複数ステップの取得 → 分析 → コンセンサス → 委員会 |

---

## 2. プラットフォーム別の連携ガイド

### 方法 1：Augur ダッシュボード（組み込み Web UI）

```bash
pip install 'augur-agents[data]'
augur serve              # default http://127.0.0.1:8000
augur serve --port 8080  # custom port
augur serve --open       # open the browser on start
```

18 人のマスター全員が自動で読み込まれます。localhost 以外に公開する場合は `--host 0.0.0.0` を使い、先に `AUGUR_API_TOKEN` を設定してください。

主なページ：

| ページ | 機能 |
|------|----------|
| 🏠 `/` | システムの概要 + クイック分析の入口 |
| 🤖 `/personas` | 投資マスター 18 人の比較 |
| 📈 `/stocks` | 単一ティッカーの詳細分析 + エージェントによるリアルタイムのスコアリング |
| ⚡ `/signals`, `/scanner` | シグナルの監視と一括スキャン |
| 🧪 `/backtest` | 過去データでのバックテスト（的中率 / IC） |
| ⚙️ `/settings` | 設定 |

---

### 方法 2：Skill + MCP（Hermes Studio、Claude Desktop、OpenClaw など）

各マスターはリポジトリ内の Skill ディレクトリ `src/skills/augur-<id>/` で、次を含みます：

- `SKILL.md` — YAML フロントマター + ペルソナのシステムプロンプト
- `manifest.json` — 汎用の JSON マニフェスト（OpenClaw、Hermes Studio、Claude Desktop などが読む）

ほかに `src/skills/augur-committee/`（投資委員会のコーディネーター）と `src/skills/augur-terminal/` があります。Skill はデータとスコアを Augur MCP サーバーから取得するので、まず `augur-mcp` が動くことを確認してください：

```bash
pip install 'augur-agents[data,mcp]'
augur-mcp            # MCP server in stdio mode (same as `augur mcp-server`)
```

プラットフォームごとの設定は [src/skills/README.md](../../src/skills/README.md) で管理しています。要点は次のとおりです：

#### Hermes Studio

```yaml
# hermes/config.yaml
mcp_servers:
  augur:
    command: augur-mcp

skills_dir: ./src/skills
```

その後、チャットで有効化します：`/skill augur-buffett`、`/skill augur-committee` など。

#### Claude Desktop

```json
// claude_desktop_config.json
{
  "mcpServers": {
    "augur": { "command": "augur-mcp" }
  }
}
```

該当する `SKILL.md` の内容をシステムプロンプトとして使います。

#### OpenClaw

OpenClaw は Skill ディレクトリの `manifest.json` を読みます。インストールコマンドは [src/skills/README.md](../../src/skills/README.md) の OpenClaw の節を参照してください（`src/skills/augur-<id>` を指定します）。

#### 会話の例

| ユーザーのコマンド | 結果 |
|-------------|--------|
| `/skill augur-buffett` → 「バフェットの枠組みで AAPL を分析して」 | バフェットの視点による分析（データとスコアは MCP ツールから） |
| `/skill augur-zhang-lei` → 「PDD について張磊の見方は？」 | 張磊による長期の構造的価値の評価 |
| `/skill augur-dayu` → 「大宇、今の BTC のセンチメントは？」 | 大宇による暗号資産のナラティブ分析 |
| `/skill augur-committee` → 「マスター全員は NVDA をどう見ている？」 | 投資委員会のコンセンサスレポート |

---

### 方法 3：Claude Code / Codex

Claude Code には `--skill` フラグはありません。MCP サーバーを登録してから、Skill を Claude Code の skills ディレクトリに置きます。

```bash
# Register the Augur MCP server (stdio)
claude mcp add augur -- augur-mcp

# Optional: use a master as a project Skill (Claude Code reads .claude/skills/<name>/SKILL.md)
mkdir -p .claude/skills/augur-buffett
cp src/skills/augur-buffett/SKILL.md .claude/skills/augur-buffett/SKILL.md

# One-shot, non-interactive
claude -p "Use the augur MCP tools to get the consensus on AAPL"
```

Codex など MCP 対応のターミナル型エージェント：`augur-mcp` を stdio MCP サーバーとして登録し（正確なコマンドはそのツールのドキュメントを参照）、`SKILL.md` の内容を指示として使います。

#### v14 での MCP の変更点

- **ETF**：`augur_analyze`、`augur_consensus`、`augur_debate`、`augur_committee` は `asset_type`（`equity` / `etf` / `fund`。空なら自動判定）を受け付けます。ファンドに対しては、18 人のマスターのうち Dalio、Marks、Soros、ARPS がテクニカルデータと市場データから読みを出し、他は「適用外」を返します。適用可能なマスターが 3 人以上なら結果は「ファンドのコンセンサス」になります（均等な重み、ポジションサイズなし、学習記録なし）。テクニカルデータが欠けて 3 人未満になった場合、コンセンサスは **結論保留** となり、シグナルもポジションサイズも出しません。`augur_fetch` はファンドについて ETF の概要とヘルスチェックリストを出力します。
- **`augur_configure` は非推奨**：Augur のスコアリングはモデルを呼ばず、このツールが書き込んだ設定を読むものはこれまで何もありませんでした。v14 以降は非推奨の通知を返すだけで、何も書き込みません。モデルはホスト側のエージェント（たとえば Claude Code）が自分で選びます。
- **分析の言語（v14.2）**：`augur_analyze`、`augur_consensus`、`augur_debate`、`augur_committee` は `lang`（`zh` / `en`）を受け付けます。指定がなければサーバーは自身の `env` の `AUGUR_LANG` を使い、それもなければ中国語です。デフォルトで英語にするには、MCP サーバーの `env` に `"AUGUR_LANG": "en"` を設定します。

#### v15 での MCP の変更点

- **新ツール `augur_timemachine`**（全 15 ツール）：今日の 18 のルールを過去のある日に分かっていたデータに当て、その 1/3/6/12 か月後に何が起きたかを示します。[TIME_MACHINE.md](TIME_MACHINE.md) を参照してください。
- **コンセンサスシグナルはスコアに従う**：強気 ≥ 7.0、弱気 ≤ 4.0、それ以外は中立。マスターのシグナルの投票ではなくなりました。[CONSENSUS_SCORING.md](CONSENSUS_SCORING.md) を参照してください。
- **「Kelly」は「ポジションサイズ」に変更**：`min(20, edge × confidence × 0.5 × 100)`、ただし `edge = (score − 5) / 5`。強気の企業資産にのみ適用し、1% の下限はありません。
- **指数と暗号資産**：`^GSPC`、`000001.SS`、`399001.SZ` などの指数はファンド（テクニカル）の経路を通ります。`BTC-USD` などの暗号資産では企業向けのマスターは棄権し（`crypto`）、Dalio、Marks、Soros、ARPS だけが投票し、ポジションサイズは出しません。
- **`augur_sentiment`**：StockTwits と Reddit のどちらも取得できない場合、プレースホルダーのスコアを出す代わりにデータがないと伝えます。

---

### 方法 4：Telegram / Slack / WeChat ボット

#### Telegram

```bash
pip install 'augur-agents[telegram,data]'
export TELEGRAM_TOKEN=your_bot_token
augur telegram
```

コマンド：`/analyze`、`/consensus`、`/ask`、`/personas`、`/help`。

```
User: /analyze AAPL pe=32 gm=46 roe=55
User: /ask buffett Is Apple worth holding right now?
User: /consensus TSLA
```

#### Slack

```bash
pip install 'augur-agents[slack,data]'
export SLACK_BOT_TOKEN=xoxb-...
export SLACK_APP_TOKEN=xapp-...
augur slack
```

スラッシュコマンド：`/augur-analyze TICKER [pe=X roe=X ...]`（または `/augur`）、`/augur-ask`、`/augur-personas`、`/augur-help`。

#### WeChat

```bash
pip install 'augur-agents[wechat]'
export GEWECHAT_TOKEN='...' GEWECHAT_BASE_URL='http://127.0.0.1:2531/v2/api'
augur wechat --mode personal --port 8066
```

個人の WeChat（GeWeChat）、WeCom、Webhook の各モードに対応しています。詳しくは [README](../../README_JA.md) を参照してください。

---

### 方法 5：REST API

ダッシュボード（`augur serve`、ポート 8000）でよく使うエンドポイント：

```bash
# Single-ticker analysis: returns consensus + agents (one per master) + market_data
curl http://localhost:8000/api/analyze/AAPL

# Supply metrics by hand (no data fetch)
curl "http://localhost:8000/api/analyze/AAPL?price=210&pe=32&gross_margins=0.46&roe=0.55"

# Persona list / single persona
curl http://localhost:8000/api/personas
curl http://localhost:8000/api/persona/buffett

# Health check (includes the version)
curl http://localhost:8000/api/health
```

Python の例：

```python
import requests

data = requests.get("http://localhost:8000/api/analyze/AAPL").json()
print(f"Consensus signal: {data['consensus']['signal']}")
print(f"Overall score: {data['consensus']['score']:.1f}")
for a in data["agents"]:
    print(f"  {a['agent_name']}: {a['signal']} ({a['score']:.1f}/10)")
```

---

### 方法 6：エージェント型ワークフローのパイプライン

設定可能な複数ステップのパイプラインを実行します：**取得 → 分析 → コンセンサス → 委員会 → ディベート → センチメント**。

#### CLI

```bash
# Default: fetch, analyze, consensus
augur workflow AAPL

# Full committee pipeline
augur workflow AAPL --steps fetch,analyze,consensus,committee

# Specific agents + committee question
augur workflow NVDA --agents buffett,munger,dalio --steps fetch,analyze,committee -q "Is the moat widening or narrowing?"

# JSON output (for scripts)
augur workflow TSLA --steps fetch,consensus,sentiment --json
```

有効なステップ：`fetch`、`analyze`、`consensus`、`committee`、`debate`、`sentiment`。

#### MCP ツール

`augur-mcp`（または `augur mcp-server`）で `augur_workflow` ツールを呼び出します：

```
augur_workflow(ticker="AAPL", steps="fetch,analyze,consensus,committee")
```

任意のパラメータ：`agents`（カンマ区切りの ID）、`question`（委員会への質問）。

#### REST API

スタンドアロンの REST API サーバー（`augur api`、デフォルトのポート 8900）が `/api/workflow` を提供します：

```bash
augur api   # http://127.0.0.1:8900

curl -X POST http://localhost:8900/api/workflow \
  -H "Content-Type: application/json" \
  -d '{"ticker":"AAPL","steps":"fetch,analyze,consensus,committee"}'
```

Python の例：

```python
import requests

resp = requests.post(
    "http://localhost:8900/api/workflow",
    json={
        "ticker": "AAPL",
        "steps": "fetch,analyze,consensus,committee",
        "question": "Is the current valuation worth adding to?",
    },
)
data = resp.json()
print(data["step_status"])
print(data["results"]["consensus"]["signal"])
```

---

## 3. Skill ファイル

```
src/skills/
├── augur-buffett/{SKILL.md,manifest.json}        # Warren Buffett - moat value investing
├── augur-graham/                                 # Benjamin Graham - deep value / margin of safety
├── augur-lynch/                                  # Peter Lynch - GARP growth
├── augur-dalio/                                  # Ray Dalio - macro / All Weather
├── augur-munger/                                 # Charlie Munger - latticework
├── augur-soros/                                  # George Soros - reflexivity
├── augur-marks/                                  # Howard Marks - cycles / contrarian
├── augur-cathie-wood/                            # Cathie Wood - disruptive innovation
├── augur-fisher/                                 # Philip Fisher - growth / scuttlebutt
├── augur-arps/                                   # ARPS - crypto / gold macro
├── augur-aschenbrenner/                          # Leopold Aschenbrenner - AI geopolitics
├── augur-dayu/                                   # Dayu (BTCdayu) - information edge / sentiment momentum
├── augur-thiel/                                  # Peter Thiel - zero to one monopoly
├── augur-duan-yongping/                          # Duan Yongping - integrity, extreme concentration
├── augur-zhang-lei/                              # Zhang Lei (Hillhouse) - long-term structural value
├── augur-li-lu/                                  # Li Lu (Himalaya) - deep value
├── augur-dan-bin/                                # Dan Bin (Oriental Harbor) - brand moats
├── augur-serenity/                               # Serenity - AI / semiconductor supply-chain bottlenecks
├── augur-committee/                              # investment-committee coordinator
└── augur-terminal/                               # terminal workspace
```

ディレクトリ名はハイフン区切り（`augur-duan-yongping`）、CLI と API のペルソナ ID はアンダースコア区切り（`duan_yongping`）です。

### Skill ファイルの構成

- **フロントマター**：`name`、`description`、`version`、推奨モデル、`metadata.augur.persona`（対応するペルソナ ID）、`mcp_required: augur-mcp`。
- **本文**：マスターのシステムプロンプト。口調、中核となる信念、データとスコアを得るための Augur MCP ツールの呼び方。
- 実際のスコアリングのルールは `src/augur/personas/<id>.py`（または `personas/custom/*.yaml`）にあります。Skill にはスコアリングのロジックは含まれません。

---

## 4. エージェントごとのモデル設定

`config/agents.yaml` には各マスターに推奨する LLM（`defaults` + `per_agent`）が記録されており、ダッシュボードの設定ページがこれを読みます。このファイルは **スコアに影響しません**（スコアは決定論的なルールです）。augur 自身のコードもこれを読みません（任意のチャット用 LLM は `AUGUR_CHAT_MODEL` からモデルを選びます）。Skill を使う外部エージェント向けの参考情報にすぎません。v15 以降、設定ページ、`/api/models`、`/api/config/persona/*` はこれを未使用と表示します。

---

## 5. カスタム連携

### 5.1 カスタムエージェントの作成（YAML）

コードは不要です。`personas/custom/` に YAML ファイルを追加すれば自動で登録されます（形式は `personas/examples/thiel.yaml` を参照。`personas/examples/` の例は自動では読み込まれず、コピーして使う場合は組み込みのペルソナが使っていない `agent_id` が必要です）：

```yaml
agent_id: my_quant
name: "My Quant Strategy"
description: "Technical indicator-based quant strategy agent"
scoring_weights:
  momentum: 0.50
  value: 0.50
factors:
  momentum:
    base: 5
    rules:
      - {if: "rsi > 60 and rsi < 75", add: 2}
      - {if: "macd > macd_signal", add: 1}
  value:
    base: 5
    rules:
      - {if: "pe < 15", add: 2}
      - {if: "pb < 1.5", add: 1}
```

### 5.2 カスタム Skill の作成

任意の Skill ディレクトリをテンプレートとして使います：

```bash
cp -r src/skills/augur-buffett src/skills/augur-my-strategy
# Edit SKILL.md and manifest.json: name, description, metadata.augur.persona and the body
```

その後、方法 2 で説明した、お使いのプラットフォーム向けの手順で読み込みます。

### 5.3 Python から呼び出す

```bash
# Scheduled analysis (cron)
0 9 * * 1-5 curl -s http://localhost:8000/api/analyze/AAPL >> ~/augur-reports.log
```

```python
from augur.personas.base import MarketContext
from augur.registry import AgentRegistry, DecisionCoordinator

coord = DecisionCoordinator(AgentRegistry())
ctx = MarketContext(ticker="AAPL", price=210, pe=32, gross_margins=0.46, roe=0.55)
results = coord.analyze_with_all(ctx)
consensus = coord.get_consensus(results, ticker="AAPL", context=ctx)
print(consensus.signal.value, round(consensus.score, 1))
```

### 5.4 独立したエージェントプロセス

tmux または systemd でバックグラウンド実行します：

```bash
# tmux
tmux new-session -d -s augur 'augur serve --port 8000'

# systemd service (replace ExecStart with the absolute path of augur on your machine, e.g. `which augur`)
cat <<EOF | sudo tee /etc/systemd/system/augur.service
[Unit]
Description=Augur Investment Analysis Dashboard
After=network.target

[Service]
ExecStart=/usr/local/bin/augur serve --port 8000
Restart=always
User=augur

[Install]
WantedBy=multi-user.target
EOF
```

### 5.5 複数エージェントの比較

一部のマスターだけを実行します：

```python
from augur.personas.base import MarketContext
from augur.registry import AgentRegistry, DecisionCoordinator

coord = DecisionCoordinator(AgentRegistry())
ctx = MarketContext(ticker="AAPL", price=210, pe=32, gross_margins=0.46, roe=0.55)
results = coord.analyze_with_all(ctx, enabled_personas=["buffett", "lynch", "dayu", "duan_yongping"])
for agent_id, r in results.items():
    print(f"{r.agent_name:>30}: {r.signal.value.upper():>8} ({r.score:.1f}/10)")
```

---

## 6. アーキテクチャの概要

![Augur のアーキテクチャ](../images/architecture-baoyu.svg)

```
User Input
  │
  ├──→ Skill (Hermes Studio / Claude Desktop / Claude Code / OpenClaw) → augur-mcp → 18 Agents → Consensus
  ├──→ Augur Dashboard (augur serve) → src/augur/ → 18 Agents → Consensus → Result
  ├──→ Telegram / Slack / WeChat Bot → Messaging platform interaction
  └──→ REST API (augur serve / augur api) → Automated workflow
```

---

## 7. クイックリファレンス

| プラットフォーム | 一行で起動 | 操作方法 |
|----------|---------------|-------------|
| ダッシュボード | `augur serve` | Web ブラウザ |
| MCP サーバー | `augur-mcp` | 任意の MCP クライアント |
| Hermes Studio | `mcp_servers.augur.command: augur-mcp` + `skills_dir: ./src/skills` | チャットで `/skill augur-buffett` |
| Claude Code | `claude mcp add augur -- augur-mcp` | ターミナル |
| Telegram | `augur telegram` | メッセージ |
| Slack | `augur slack` | メッセージ |
| API | `curl localhost:8000/api/analyze/AAPL` | HTTP |

---

## 8. よくある質問

**Q：GPU や高性能なハードウェアは必要ですか？**
A：いいえ。スコアリングはローカルでのルール評価なので、Python があれば十分です。

**Q：オフラインで動きますか？**
A：スコアリングエンジンは完全にオフラインで動きます（指標を手で渡すか、キャッシュ済みデータを使います）。リアルタイムの市場データにはネットワーク接続が必要です。LLM を使うのは任意のチャット経路と外部エージェントだけです。

**Q：新しい投資家を追加するには？**
A：方法は二つあります：1) `personas/custom/` に YAML を書く（コード不要）、2) `src/augur/personas/` に Python のエージェントを書く（より強力）。

**Q：18 のエージェントすべてを同時に動かせますか？**
A：はい。`analyze_with_all` が全エージェントを並列に実行し、コンセンサスエンジンが結果を集計します。

**Q：どの資産タイプに対応していますか？**
A：米国株、香港株、中国 A 株、暗号資産のすべてに一つのシステムで対応しています。

---

*その他の質問は GitHub Issue を立てるか、[README_JA.md](../../README_JA.md) を参照してください*
