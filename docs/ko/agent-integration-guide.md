[English](../en/agent-integration-guide.md) | [中文](../agent-integration-guide.md) | [日本語](../ja/agent-integration-guide.md) | 한국어

> 이 번역은 v15.0.1 시점의 [docs/en/agent-integration-guide.md](../en/agent-integration-guide.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# Augur Agent 연동 가이드

> 전설적인 투자 마스터 18인을 AI Agent 동료로 삼아, 언제 어디서나 분석을 맡기십시오

먼저 짚어 둘 점이 있습니다. 18인 마스터의 **점수는 결정론적 규칙입니다**(`src/augur/personas/`). LLM을 호출하지 않으며 오프라인으로 동작합니다. LLM이 등장하는 것은 선택 사항인 두 경로뿐입니다. 하나는 Skill을 불러와 자체 모델로 대화하는 외부 Agent(Claude Code, Hermes, ...)이고, 다른 하나는 OpenAI 호환 엔드포인트가 설정되어 있을 때 페르소나의 말투로 답변을 작성하는 대시보드 채팅입니다.

---

## 1. 제품 개요

| 형태 | 상호작용 | 용도 |
|------|------------|----------|
| 🖥️ **Augur 대시보드** | Web UI(FastAPI) | 심층 분석, 여러 Agent 비교, 시각화 |
| 🧩 **Skill + MCP** | Hermes Studio / Claude Desktop / Claude Code / OpenClaw 등 | 대화형 조회, 일상 분석 |
| 📱 **Telegram / Slack / WeChat** | 내장 봇 | 언제 어디서나 조회 |
| 🔧 **REST API** | HTTP | 자동화 워크플로 |
| 🔗 **Agentic 워크플로** | CLI / MCP / API | 여러 단계의 조회 → 분석 → 합의 → 위원회 |

---

## 2. 플랫폼별 연동 가이드

### 방법 1: Augur 대시보드(내장 Web UI)

```bash
pip install 'augur-agents[data]'
augur serve              # default http://127.0.0.1:8000
augur serve --port 8080  # custom port
augur serve --open       # open the browser on start
```

18인의 마스터가 모두 자동으로 로드됩니다. localhost 밖으로 공개하려면 `--host 0.0.0.0`을 쓰고, 그 전에 `AUGUR_API_TOKEN`을 설정하십시오.

주요 페이지:

| 페이지 | 기능 |
|------|----------|
| 🏠 `/` | 시스템 개요 + 빠른 분석 진입점 |
| 🤖 `/personas` | 투자 마스터 18인 비교 |
| 📈 `/stocks` | 단일 티커 심층 분석 + 실시간 Agent 채점 |
| ⚡ `/signals`, `/scanner` | 시그널 모니터링과 일괄 스캔 |
| 🧪 `/backtest` | 과거 백테스트(적중률 / IC) |
| ⚙️ `/settings` | 설정 |

---

### 방법 2: Skill + MCP(Hermes Studio, Claude Desktop, OpenClaw, ...)

각 마스터는 저장소의 Skill 디렉터리 `src/skills/augur-<id>/`이며, 다음을 담고 있습니다:

- `SKILL.md` — YAML frontmatter + 페르소나 시스템 프롬프트
- `manifest.json` — 범용 JSON 매니페스트(OpenClaw, Hermes Studio, Claude Desktop 등이 읽음)

그 밖에 `src/skills/augur-committee/`(투자 위원회 코디네이터)와 `src/skills/augur-terminal/`이 있습니다. Skill은 Augur MCP 서버에서 데이터와 점수를 가져오므로, 먼저 `augur-mcp`가 동작하는지 확인하십시오:

```bash
pip install 'augur-agents[data,mcp]'
augur-mcp            # MCP server in stdio mode (same as `augur mcp-server`)
```

플랫폼별 설정은 [src/skills/README.md](../../src/skills/README.md)에서 관리합니다. 핵심만 정리하면 다음과 같습니다:

#### Hermes Studio

```yaml
# hermes/config.yaml
mcp_servers:
  augur:
    command: augur-mcp

skills_dir: ./src/skills
```

그런 다음 채팅에서 활성화합니다: `/skill augur-buffett`, `/skill augur-committee` 등.

#### Claude Desktop

```json
// claude_desktop_config.json
{
  "mcpServers": {
    "augur": { "command": "augur-mcp" }
  }
}
```

해당 `SKILL.md`의 내용을 시스템 프롬프트로 사용하십시오.

#### OpenClaw

OpenClaw는 Skill 디렉터리의 `manifest.json`을 읽습니다. 설치 명령은 [src/skills/README.md](../../src/skills/README.md)의 OpenClaw 절을 참고하십시오(`src/skills/augur-<id>`를 지정합니다).

#### 대화 예시

| 사용자 명령 | 결과 |
|-------------|--------|
| `/skill augur-buffett` → "Buffett의 프레임워크로 AAPL을 분석해 줘" | Buffett 관점의 분석(데이터와 점수는 MCP 도구에서 가져옴) |
| `/skill augur-zhang-lei` → "PDD에 대한 Zhang Lei의 견해는?" | Zhang Lei의 장기 구조적 가치 평가 |
| `/skill augur-dayu` → "Dayu, 지금 BTC 심리는 어때?" | Dayu의 암호화폐 내러티브 분석 |
| `/skill augur-committee` → "마스터들은 모두 NVDA를 어떻게 봐?" | 투자 위원회 합의 보고서 |

---

### 방법 3: Claude Code / Codex

Claude Code에는 `--skill` 플래그가 없습니다. MCP 서버를 등록한 뒤, Skill을 Claude Code의 skills 디렉터리에 넣으십시오.

```bash
# Register the Augur MCP server (stdio)
claude mcp add augur -- augur-mcp

# Optional: use a master as a project Skill (Claude Code reads .claude/skills/<name>/SKILL.md)
mkdir -p .claude/skills/augur-buffett
cp src/skills/augur-buffett/SKILL.md .claude/skills/augur-buffett/SKILL.md

# One-shot, non-interactive
claude -p "Use the augur MCP tools to get the consensus on AAPL"
```

Codex를 비롯해 MCP를 지원하는 터미널 Agent: `augur-mcp`를 stdio MCP 서버로 등록하고(정확한 명령은 해당 도구의 문서 참고), `SKILL.md`의 내용을 지시문으로 사용하십시오.

#### v14의 MCP 변경 사항

- **ETF**: `augur_analyze`, `augur_consensus`, `augur_debate`, `augur_committee`가 `asset_type`(`equity` / `etf` / `fund`, 비워 두면 자동 판별)을 받습니다. 펀드에 대해서는 18인의 마스터 중 Dalio, Marks, Soros, ARPS가 기술적 지표와 시장 데이터로 판독을 내고, 나머지는 "not applicable"을 반환합니다. 적용되는 마스터가 3인 이상이면 결과는 "펀드 합의"(동일 가중치, 포지션 크기 없음, 학습 기록 없음)이며, 기술적 지표가 없어 3인 미만이 되면 합의는 **보류**됩니다: 시그널도 포지션 크기도 없습니다. `augur_fetch`는 펀드에 대해 ETF 개요와 건전성 점검 목록을 출력합니다.
- **`augur_configure`는 폐기 예정**: Augur의 채점은 모델을 호출하지 않으며, 이 도구가 기록한 설정을 읽는 곳도 처음부터 없었습니다. v14부터는 폐기 안내만 반환하고 아무것도 기록하지 않습니다. 모델은 호스트 Agent(예: Claude Code)가 직접 선택합니다.
- **분석 언어(v14.2)**: `augur_analyze`, `augur_consensus`, `augur_debate`, `augur_committee`가 `lang`(`zh` / `en`)을 받습니다. 지정하지 않으면 서버는 자신의 `env`에 있는 `AUGUR_LANG`을 쓰고, 그것도 없으면 중국어를 씁니다. 기본값을 영어로 하려면 MCP 서버 `env`에 `"AUGUR_LANG": "en"`을 설정하십시오.

#### v15의 MCP 변경 사항

- **새 도구 `augur_timemachine`**(전체 15개 도구): 과거 어느 날짜에 알려져 있던 데이터에 오늘의 규칙 18개를 적용하고, 그 뒤 1/3/6/12개월 후에 실제로 어떻게 되었는지 보여 줍니다. [TIME_MACHINE.md](TIME_MACHINE.md)를 참고하십시오.
- **합의 시그널은 점수를 따릅니다**: 강세 ≥ 7.0, 약세 ≤ 4.0, 그 외는 중립입니다. 더 이상 마스터들의 시그널을 투표로 정하지 않습니다. [CONSENSUS_SCORING.md](CONSENSUS_SCORING.md)를 참고하십시오.
- **"Kelly"는 이제 "포지션 크기"입니다**: `min(20, edge × confidence × 0.5 × 100)`, 여기서 `edge = (score − 5) / 5`이며, 강세인 기업 자산에만 적용하고 1% 하한은 없습니다.
- **지수와 암호화폐**: `^GSPC`, `000001.SS`, `399001.SZ` 같은 지수는 펀드(기술적 지표) 경로로 분석합니다. `BTC-USD` 같은 암호화폐에서는 기업형 마스터가 기권하고(`crypto`), Dalio, Marks, Soros, ARPS만 투표하며, 포지션 크기는 내지 않습니다.
- **`augur_sentiment`**: StockTwits와 Reddit 어느 쪽도 가져오지 못하면 플레이스홀더 점수를 출력하는 대신 데이터가 없다고 알립니다.

---

### 방법 4: Telegram / Slack / WeChat 봇

#### Telegram

```bash
pip install 'augur-agents[telegram,data]'
export TELEGRAM_TOKEN=your_bot_token
augur telegram
```

명령: `/analyze`, `/consensus`, `/ask`, `/personas`, `/help`.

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

슬래시 명령: `/augur-analyze TICKER [pe=X roe=X ...]`(또는 `/augur`), `/augur-ask`, `/augur-personas`, `/augur-help`.

#### WeChat

```bash
pip install 'augur-agents[wechat]'
export GEWECHAT_TOKEN='...' GEWECHAT_BASE_URL='http://127.0.0.1:2531/v2/api'
augur wechat --mode personal --port 8066
```

개인 WeChat(GeWeChat), WeCom, Webhook 모드를 지원합니다. 자세한 내용은 [README](../../README_KO.md)를 참고하십시오.

---

### 방법 5: REST API

대시보드(`augur serve`, 포트 8000)의 주요 엔드포인트:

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

Python 예시:

```python
import requests

data = requests.get("http://localhost:8000/api/analyze/AAPL").json()
print(f"Consensus signal: {data['consensus']['signal']}")
print(f"Overall score: {data['consensus']['score']:.1f}")
for a in data["agents"]:
    print(f"  {a['agent_name']}: {a['signal']} ({a['score']:.1f}/10)")
```

---

### 방법 6: Agentic 워크플로 파이프라인

설정 가능한 여러 단계의 파이프라인을 실행합니다: **조회 → 분석 → 합의 → 위원회 → 토론 → 심리**.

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

유효한 단계: `fetch`, `analyze`, `consensus`, `committee`, `debate`, `sentiment`.

#### MCP 도구

`augur-mcp`(또는 `augur mcp-server`)에서 `augur_workflow` 도구를 호출합니다:

```
augur_workflow(ticker="AAPL", steps="fetch,analyze,consensus,committee")
```

선택 매개변수: `agents`(쉼표로 구분한 ID), `question`(위원회에 묻는 질문).

#### REST API

독립 REST API 서버(`augur api`, 기본 포트 8900)가 `/api/workflow`를 제공합니다:

```bash
augur api   # http://127.0.0.1:8900

curl -X POST http://localhost:8900/api/workflow \
  -H "Content-Type: application/json" \
  -d '{"ticker":"AAPL","steps":"fetch,analyze,consensus,committee"}'
```

Python 예시:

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

## 3. Skill 파일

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

디렉터리 이름은 하이픈을 쓰고(`augur-duan-yongping`), CLI와 API의 페르소나 ID는 밑줄을 씁니다(`duan_yongping`).

### Skill 파일 구조

- **Frontmatter**: `name`, `description`, `version`, 권장 모델, `metadata.augur.persona`(대응하는 페르소나 ID), `mcp_required: augur-mcp`.
- **본문**: 마스터의 시스템 프롬프트. 말투, 핵심 신념, 그리고 데이터와 점수를 얻기 위해 Augur MCP 도구를 호출하는 방법이 담겨 있습니다.
- 실제 채점 규칙은 `src/augur/personas/<id>.py`(또는 `personas/custom/*.yaml`)에 있으며, Skill에는 채점 로직이 없습니다.

---

## 4. Agent별 모델 설정

`config/agents.yaml`은 마스터마다 권장 LLM을 기록하며(`defaults` + `per_agent`), 대시보드 설정 페이지가 이 파일을 읽습니다. 이 파일은 **점수에 영향을 주지 않습니다**. 점수는 결정론적 규칙이며, augur 자체 코드도 이 파일을 읽지 않습니다(선택 사항인 채팅 LLM은 `AUGUR_CHAT_MODEL`에서 모델을 고릅니다). Skill을 쓰는 외부 Agent를 위한 참고용일 뿐이며, v15부터 설정 페이지, `/api/models`, `/api/config/persona/*`는 이를 사용되지 않음으로 표시합니다.

---

## 5. 사용자 정의 연동

### 5.1 사용자 정의 Agent 만들기(YAML)

코드는 필요 없습니다. `personas/custom/` 아래에 YAML 파일을 추가하면 자동으로 등록됩니다(형식은 `personas/examples/thiel.yaml` 참고. `personas/examples/`의 예시는 자동으로 로드되지 않으며, 복사본에는 내장 페르소나가 쓰지 않는 `agent_id`가 필요합니다):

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

### 5.2 사용자 정의 Skill 만들기

아무 Skill 디렉터리나 템플릿으로 사용하십시오:

```bash
cp -r src/skills/augur-buffett src/skills/augur-my-strategy
# Edit SKILL.md and manifest.json: name, description, metadata.augur.persona and the body
```

그런 다음 방법 2에서 설명한 대로 사용하는 플랫폼에 맞게 불러옵니다.

### 5.3 Python에서 호출하기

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

### 5.4 독립 Agent 프로세스

tmux나 systemd로 백그라운드에서 실행합니다:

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

### 5.5 여러 Agent 비교

일부 마스터만 실행합니다:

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

## 6. 아키텍처 개요

![Augur 아키텍처](../images/architecture-baoyu.svg)

```
User Input
  │
  ├──→ Skill (Hermes Studio / Claude Desktop / Claude Code / OpenClaw) → augur-mcp → 18 Agents → Consensus
  ├──→ Augur Dashboard (augur serve) → src/augur/ → 18 Agents → Consensus → Result
  ├──→ Telegram / Slack / WeChat Bot → Messaging platform interaction
  └──→ REST API (augur serve / augur api) → Automated workflow
```

---

## 7. 빠른 참조 카드

| 플랫폼 | 한 줄 실행 | 상호작용 |
|----------|---------------|-------------|
| 대시보드 | `augur serve` | 웹 브라우저 |
| MCP 서버 | `augur-mcp` | 모든 MCP 클라이언트 |
| Hermes Studio | `mcp_servers.augur.command: augur-mcp` + `skills_dir: ./src/skills` | 채팅 `/skill augur-buffett` |
| Claude Code | `claude mcp add augur -- augur-mcp` | 터미널 |
| Telegram | `augur telegram` | 메신저 |
| Slack | `augur slack` | 메신저 |
| API | `curl localhost:8000/api/analyze/AAPL` | HTTP |

---

## 8. 자주 묻는 질문

**Q: GPU나 고성능 하드웨어가 필요합니까?**
A: 아니요. 채점은 로컬 규칙 평가이므로 Python만 있으면 됩니다.

**Q: 오프라인에서도 동작합니까?**
A: 채점 엔진은 완전히 오프라인으로 동작합니다(지표를 직접 넘기거나 캐시된 데이터를 사용). 실시간 시장 데이터에는 네트워크 연결이 필요합니다. LLM은 선택 사항인 채팅 경로와 외부 Agent에서만 사용됩니다.

**Q: 새 투자자를 어떻게 추가합니까?**
A: 두 가지 방법이 있습니다. 1) `personas/custom/` 아래에 YAML을 작성합니다(코드 불필요). 2) `src/augur/personas/` 아래에 Python Agent를 작성합니다(더 강력함).

**Q: 18개 Agent가 동시에 동작할 수 있습니까?**
A: 예. `analyze_with_all`이 모든 Agent를 병렬로 실행하고, 합의 엔진이 결과를 집계합니다.

**Q: 어떤 자산 유형을 지원합니까?**
A: 미국 주식, 홍콩 주식, A주, 암호화폐를 하나의 시스템에서 모두 지원합니다.

---

*더 궁금한 점은 GitHub Issue를 열거나 [README_KO.md](../../README_KO.md)를 참고하십시오*
