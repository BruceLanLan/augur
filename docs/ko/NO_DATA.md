> 이 번역은 v15.0.1 시점의 [docs/NO_DATA.md](../NO_DATA.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# 데이터를 가져올 수 없으면 결론을 내지 않음(v14.5)

예전에는 모든 데이터 제공자가 실패하면(네트워크 단절, yfinance 요청 제한, 존재하지 않는 티커) augur가
전부 영(零)인 지표 세트로 18명의 마스터에게 점수를 매기게 하고, 평소처럼 「NEUTRAL 4.6/10, 신뢰도 57%」, 강세 요점,
수백 줄짜리 보고서를 출력했습니다. v14.5부터는 데이터 계층이 데이터 없음으로 표시한 컨텍스트는 예외 없이
**합의를 내지 않으며**, 그 이유를 명확히 알려 줍니다.

## 판정 규칙

데이터 계층이 붙인 표시만 보며, 지표가 영인지는 보지 않습니다:

| `data_source` | 의미 |
|---|---|
| `"none"` | 모든 데이터 제공자가 실패함(`data_error`에 각 제공자의 실패 원인이 붙음) |
| `"error"` | 티커 자체가 유효하지 않아 데이터를 가져오러 가지 않음 |

또 다른 경우는 **시세만 있는** 경우입니다: 데이터 제공자가 가격, 거래량,
당일 등락만 반환하고 펀더멘털과 기술적 지표(PE, PB, ROE, 시가총액, SMA20/50 등)는 모두 기본값인 경우입니다. 데이터 계층이
가져온 비(非)펀드 컨텍스트가 시세뿐이라면 마찬가지로 합의를 내지 않으며(`metadata["data_quality"]="price_only"`),
`augur fetch`는 평소처럼 가격을 표시하고 나머지 필드는 `n/a`로 표시하며 종료 코드는 0입니다. 펀드에는 이 규칙이
적용되지 않습니다(펀드는 원래 기업 펀더멘털이 없으며 펀드 기권 규칙이 처리합니다). (v15부터 stooq는 엔드포인트 404로 기본 체인에서 빠졌지만, 이 규칙은 시세만 주는 다른 데이터 제공자에도 계속 적용됩니다.)

지표를 수동으로 넘겨(`--pe`, `?pe=`, MCP 파라미터) 만든 컨텍스트에는 이 표시가 없으므로 평소처럼 분석합니다.
`augur committee`와 cron 관심 종목은 데이터 가져오기에 실패했어도 사용자가 덮어쓸 지표를 준 경우 수동 데이터로 분석합니다.
실패한 가져오기 결과는 3분 캐시에 들어가지 않으므로, 재시도하면 실제로 다시 가져옵니다.

## 합의 엔진

`ConsensusEngine.compute()`는 데이터 없는 컨텍스트를 만나면 펀드의 「합의를 내지 않음」과 같은 계약을 반환합니다:
`score=5.0`(자리 표시값), `confidence=0`, `metadata["consensus_withheld"]=True`,
여기에 다음이 추가됩니다:

| 필드 | 값 |
|---|---|
| `metadata["withheld_code"]` | `"no_data"`(펀드에서 적용 가능한 인원이 부족할 때는 `"fund_too_few_applicable"`) |
| `metadata["withheld_reason"]` | 현지화된 설명 문구(중국어/영어) |
| `metadata["data_source"]` / `metadata["data_error"]` | 데이터 계층의 표시와 원인 |
| `metadata["data_quality"]` | `"none"`(데이터 없음) 또는 `"price_only"`(시세만 있음) |
| `metadata["position_pct"]` | `0.0` |

가중 계산, 리스크 거부, 포지션 계산을 하지 않고 학습 기록도 쓰지 않습니다(과거 예측의 만기 결산은 평소처럼 진행됨).
`key_findings`, `risks`는 비어 있습니다. `augur.consensus_display.display_signal()`은
`WITHHELD (no data)`를 표시합니다. 2026-12 이전에 저장된 기록에는 `withheld_code`가 없으며,
`withheld_code()`는 이를 펀드로 취급합니다.

`withheld_code`는 프로그램이 판단하기 위한 안정적인 값이고, `withheld_reason`은 언제나 사람이 읽기 위한 문구입니다.

## 명령줄 종료 코드

`augur analyze` / `consensus` / `report` / `fetch` / `committee`:

| 종료 코드 | 의미 |
|---|---|
| 0 | 정상 |
| 1 | 명령 실패(잘못된 인자, 의존성 누락, 분석 예외 등) |
| 2 | click의 사용법 오류 |
| **3** | **시세 데이터를 가져올 수 없어 결론을 내지 않음**(`augur.cli_helpers.NO_DATA_EXIT_CODE`) |

v15: 형식이 잘못되어 데이터 계층이 바로 거부한 티커(예: `AA;PL`, `data_source="error"`)는 잘못된 인자에 해당하므로 **1**로 종료하며(`INVALID_TICKER_EXIT_CODE`), 더 이상 3이 아닙니다. 형식은 올바르지만 데이터를 가져올 수 없는 티커(예: `ZZZZQX`)는 여전히 3입니다.

종료하기 전에 「사용할 수 있는 시세 데이터가 없음」, 데이터 제공자와 원인, 그리고 권장 조치(티커 확인 / 잠시 후 재시도 /
지표 수동 전달)를 출력합니다. `--json`을 붙이면 stdout에는 여전히 파싱 가능한 JSON(`consensus_withheld`,
`withheld_code`, `data_source`, `data_error`)이 나오고, 설명 문구는 stderr로 갑니다.
`augur fetch`는 더 이상 RSI 50.0, MACD 0.0000 같은 기본값을 데이터처럼 표시하지 않습니다: 데이터가 없으면 모두
`n/a`이고, 시세는 있지만 가격 이력이 없으면(SMA가 0) RSI / MACD를 `n/a`로 표시합니다.

## REST API

`GET /api/analyze/{ticker}`, `GET /api/report/{ticker}`, `POST /api/report/{ticker}`
그리고 `augur.api`의 `/api/analyze`에 최상위 필드가 추가되었습니다(기존 필드는 그대로이며 `status`는 여전히 `"ok"`):

| 필드 | 설명 |
|---|---|
| `consensus_withheld` | 불리언, 항상 존재 |
| `withheld_code` | 합의를 내지 않을 때만 나타남: `"no_data"` 또는 `"fund_too_few_applicable"` |
| `withheld_reason` | 합의를 내지 않을 때만 나타남: 현지화된 설명 문구 |
| `data_error` | 데이터 계층이 준 실패 원인(있는 경우) |

`data_source`는 실제로 사용된 데이터 제공자(`"yfinance"`, `"finnhub"` 등)로 바뀌었고, 가져올 수 없으면
`"none"` / `"error"`입니다. 예전에는 가져오기 함수가 예외만 던지지 않으면 `"yfinance"`라고 썼습니다. 가져오기 함수가 예외를 던지는
경로는 여전히 `"fallback"`을 반환하지만(구 클라이언트 호환), 합의는 마찬가지로 내지 않습니다.
`provenance.freshness`는 데이터가 없을 때 `"unavailable"`입니다.

데이터가 없을 때 `/api/report`의 `report`는 짧은 설명이며, 더 이상 전부 영(零)인 지표에 기반한 전체 보고서가 아닙니다.

`POST /api/committee`, `/ws/committee`의 verdict, `POST /api/batch/analyze`(v15부터 실제로 합의를 계산하며, 예전의 가져오기만 하는 동작은 `POST /api/batch/fetch`에 있음)의 각 항목,
그리고 workflow의 consensus 결과에도 `withheld_code`가 붙습니다.

`GET /api/fetch/{ticker}`: `source`는 실제 데이터 제공자(데이터가 없으면 `"none"`)이며,
`data_available`(불리언)과 `data_error`가 추가되었습니다.

## MCP

`augur_analyze`, `augur_consensus`, `augur_debate`, `augur_committee`,
`augur_fetch`는 데이터가 없으면 설명 문구와 `Signal: WITHHELD (no data)`를 반환하며, 더 이상
전부 영(零)인 지표에 기반한 분석을 내지 않습니다.

## 티커 정규화

데이터 계층은 접미사 없는 6자리 A주 / 상장 펀드 티커에 Yahoo 접미사를 붙입니다: 60/68/90/51/56/58로 시작 →
`.SS`, 00/30/20/15/16으로 시작 → `.SZ`. 베이징 증권거래소(4/8/92로 시작)는 Yahoo에 시세가 없으므로 그대로 둡니다.
홍콩 주식 티커는 Yahoo 관례에 따라 4자리로 맞춥니다: `00700.HK`, `700.HK` → `0700.HK`.
반환되는 컨텍스트의 `ticker`는 정규화된 티커이며, 명령줄과 API는 이것으로 이력과 학습 샘플을 기록합니다.

## v14.5.2: 진입점에서 일괄 적용

v14.5의 규칙은 여러 인터페이스에 흩어져 있어서, 봇, 대시보드의 토론/비교/단일 마스터 견해, workflow,
스킬 등의 진입점은 데이터가 없어도 여전히 점수를 매겼습니다. v14.5.2는 규칙을 세 진입점으로 모으고, 인터페이스는 표시만 담당합니다:

1. **데이터 가져오기 진입점** `augur.context_builder.fetch_or_no_data()`: 모든 인터페이스가 여기서 컨텍스트를 가져오며,
   가져오기 예외가 나도 `data_source="none"`과 `data_error`가 붙은 컨텍스트를 반환하므로
   「표시 없는 빈 컨텍스트」는 더 이상 나오지 않습니다.
2. **마스터 실행 진입점** `DecisionCoordinator.analyze_with_all()` / `analyze_selected()`:
   컨텍스트에 데이터가 없으면 마스터를 한 명도 실행하지 않고 `{}`를 반환합니다. 인터페이스는 더 이상 `agent.analyze()`를 직접 호출하지 않습니다
   (테스트가 소스 코드를 스캔해 이를 확인합니다. 백테스트는 과거 컨텍스트를 쓰므로 여기에 해당하지 않습니다).
3. **합의 진입점** `ConsensusEngine.compute()`: 먼저 티커를 정규화한 다음 데이터 없음 / 참여자 없음을 판단합니다.

### 빈 컨텍스트도 데이터 없음으로 간주

데이터 계층의 표시는 없지만 모든 지표가 기본값인 컨텍스트(예: 봇이 지표 없이, 가져오기에 실패했을 때
구 코드가 만든 `MarketContext(ticker=...)`)도 데이터 없음으로 처리합니다. 정확한 규칙
(`consensus_display.context_is_blank()`):

- `data_source`가 비어 있거나 `None` 또는 `"manual"`(`"none"`/`"error"` 표시가 있으면 위 규칙을 따르며,
  데이터 계층이 실제로 가져온 컨텍스트에는 이 항목이 적용되지 않음);
- `MarketContext`의 모든 수치 필드가 0, `None` 또는 해당 필드의 기본값과 같음
  (예: `rsi=50`, `beta_1y=1.0`, `stoch_d=50`);
- `etf` 딕셔너리에 영이 아닌 수치가 없음.

텍스트 필드(섹터, 회사명, 통화)는 데이터로 치지 않습니다. 실제 지표가 **하나라도** 있으면(예: `--pe 20`만 전달),
평소처럼 분석합니다. `context=None`(마스터 결과만 주고 컨텍스트는 주지 않음)은 빈 것으로 보지 않습니다.
개별 마스터의 `analyze()`는 영향을 받지 않으며, 페르소나 기준선("empty" 시나리오 포함)도 바뀌지 않습니다.

### 참여자 없음: `no_personas`

합의가 마스터 결과를 하나도 받지 못하면(예: `enabled_personas`에 철자가 틀린 id만 있음) 더 이상
`score=0.0`을 내지 않고 합의를 내지 않습니다: `withheld_code="no_personas"`, 표시는
`WITHHELD (no personas)`, 포지션 크기는 `n/a (no personas)`로 표시됩니다.

- 워크스페이스에 `enabled_personas`를 저장할 때 id를 검증합니다: 알 수 없는 id(이전에 저장된 적도 없는 것)는 바로 오류를 냅니다.
  대시보드 `PUT /api/workspace`는 400을, MCP `augur_workspace_set`은 `Error:`를 반환합니다.
- 워크스페이스 백업 가져오기(`import_workspace_bundle`)와 `workspace.yaml` 직접 수정은 이 검증을 하지 않습니다
  (백업에는 이 컴퓨터에 없는 YAML 마스터가 있을 수 있음). 이 경우 분석은 `no_personas`로 합의를 내지 않습니다.
- 워크스페이스 캐시는 `workspace.yaml`이 다른 프로세스에 의해 다시 쓰이면 자동으로 다시 읽습니다.
  `augur api`는 `enabled_personas`가 바뀌면 마스터 레지스트리를 다시 만듭니다.

### 사용할 수 있는 가중치 없음: `no_usable_weight`(v15)

마스터가 모두 실행되었지만 가중에 참여할 수 있는 판독이 하나도 없으면 합의를 내지 않습니다: `withheld_code="no_usable_weight"`,
표시는 `WITHHELD (no usable weight)`, 포지션은 `n/a (no usable weight)`로 표시됩니다. 발생 조건:

- 모든 마스터가 `ERROR`;
- 점수나 신뢰도가 NaN / 무한대(이런 판독은 먼저 제외되며, 목록은 `metadata["nonfinite_agents"]`에 있음);
- 모든 가중치가 0(예: 모든 마스터의 `coverage_confidence`가 0).

이전 동작: 총 가중치가 0이면 `score=0.0`인 중립 판독을 냈고, 마스터 한 명의 점수가 NaN이면 합의 전체가
NaN이 되었다가 마지막에 `0.0`으로 잘리면서도 여전히 "강세"로 표시되었습니다. 이제는 유한하지 않은 판독 하나만 제외되고 나머지 마스터는 평소처럼 가중됩니다.
명령줄은 이 코드를 만나면 설명을 stderr에 쓰고 종료 코드 3으로 끝납니다(데이터 없음과 같은 부류).

### 티커 정규화가 엔진과 기록에 적용됨

`compute()`, `history.save_analysis()`, `RunTracker`는 모두 먼저 티커를 정규화하므로 `600519`와
`600519.SS`는 같은 섹터 가중치, 같은 점수를 얻고, 학습 기록, 만기 결산, 이력 기록, 저장된
실행은 모두 `600519.SS`를 키로 씁니다. 각 인터페이스가 표시하고 반환하는 것도 정규화된 티커입니다.
티커로 저장된 실행을 찾을 때(`report from-run`, earnings-prep의 직전 실행) 양쪽 모두 정규화된
티커로 비교하므로, 구버전이 `600519`로 저장한 실행도 찾을 수 있습니다. 구버전이 접미사 없는 티커로 쓴 학습 기록은
마이그레이션하지 않으며 새 기록과 합쳐지지 않습니다.

### 펀드 기권은 표로 치지 않음

펀드에서 규칙이 적용되지 않는 마스터는 모든 인터페이스에서 「기권 / 해당 없음」으로 표시되고 점수가 없으며
(JSON 행에서 `score`는 `null`, `signal`은 `"abstain"`이고, 전체 `AgentResponse` 내보내기에는
최상위 `not_applicable: true`가 추가됨), 강세/중립/약세 표수에도 포함되지 않고 표수는 따로
「기권 N」으로 표시됩니다. 토론이나 비교에서 어느 한쪽이라도 기권하면 `agreement` / `score_diff`는 `null`입니다.

### 인터페이스별 동작

| 인터페이스 | 데이터가 없을 때 |
|---|---|
| `augur analyze` / `consensus` / `report` / `committee` / `analyze --persona` / `analyze --json` | 종료 코드 3 |
| `augur workflow` | 먼저 요약(또는 JSON)을 출력한 뒤 종료 코드 3으로 끝남 |
| `augur portfolio` | 다른 티커는 계속 처리하고, 해당 행은 `WITHHELD`, 점수 `--`, 포지션 `n/a (no data)`로 표시, 종료 코드 0 |
| `augur watch` | `WITHHELD (no data)`를 표시하고 폴링을 계속함 |
| 임의의 명령이 `no_personas`를 만남 | 설명을 stderr에 쓰고 종료 코드 1 |
| `augur analyze` / `consensus` / `report`가 `no_usable_weight`를 만남(v15) | 설명을 stderr에 쓰고 종료 코드 3 |
| REST / 대시보드 / WebSocket | `status`는 여전히 `"ok"`이며 `consensus_withheld`, `withheld_code`, `withheld_reason`이 붙음. 마스터 행은 없음 |
| workflow(CLI/MCP/REST/ws) | `fetch` 결과에는 `data_available: false`, `data_source`, `data_error`만 있고 더 이상 `$0.00` 가격을 내지 않음. 합의/위원회는 그대로 실행되어 합의를 내지 않음을 반환. 출처 정보는 `data_source="none"`, `freshness="unavailable"` |
| Telegram / Slack / Feishu / WeChat / WeCom | 지표 없이 오면 명령줄처럼 데이터를 가져오고, 가져올 수 없으면 결론을 내지 않는 이유를 답하며 마스터 점수는 나열하지 않음 |
| 스킬 earnings-prep, cron 관심 종목, 대시보드 관심 종목 | 합의를 내지 않고 학습 기록을 쓰지 않음 |

### 리서치 보고서(`report from-run`)

저장된 실행의 마스터가 3명 미만이면(예: `workflow -a buffett`) 의견 분포도의 합의 강도는
`n/a`이며, 더 이상 「Strong consensus(1/1)」나 「strong majority」라고 쓰지 않습니다.
`report from-run`이 어느 저장된 실행을 고르는지는 이번 버전에서 바뀌지 않았습니다.

### 바뀌지 않은 것

- 마스터 채팅(`augur.chat`, 대시보드 `/api/chat`)은 질문 텍스트에만 답하며, 시세 컨텍스트를 만들거나 점수를 매기지 않으므로 이 규칙의 영향을 받지 않습니다. ROADMAP 38에 있던 `personas.py` compare 부분은 위 규칙에 따라 이미 수정되었습니다.
- MCP `augur_fetch`의 출력 형식은 바뀌지 않았습니다.

## v15: 통일된 종료 코드 규칙

v14.5는 `analyze` / `consensus` / `report` / `fetch` / `committee`에만 종료 코드 3을 정했습니다. 다른 명령은
「사용할 수 있는 데이터가 없음」일 때 제각각이었습니다: `eval ic`는 0으로, `eval personas`는 1로 종료했고, `scorecard`,
`thesis-delta`, `dossier`는 unavailable을 출력한 뒤 0으로 종료했지만 `export`, `report from-run`은 1로 종료했습니다.
v15부터 모든 명령이 같은 규칙을 씁니다:

| 종료 코드 | 의미 | 예 |
|---|---|---|
| 0 | 정상, 결론이나 내용이 있음 | |
| 1 | 명령 실패: 잘못된 인자, 지정한 대상이 존재하지 않음, 의존성 누락, 실행 예외 | 형식이 잘못된 티커(`fetch 'AA;PL'`); `chat AAPL -p nobody`; `scorecard AAPL --pre run_不存在`; `records comments add run run_不存在 …`; `records citations report`의 티커에 저장된 실행이 없거나, 실행에 주장 id가 기록되어 있는데 준 id가 그 안에 없음 |
| 2 | click의 사용법 오류 | 인자 부족 |
| **3** | **사용할 수 있는 데이터가 없어 결론을 내지 않음**(`augur.cli_helpers.NO_DATA_EXIT_CODE`) | 시세를 가져올 수 없음; `skill run earnings-prep`이 데이터를 가져올 수 없음(실행 상태 `no_data`, 합의 표시 `WITHHELD (no data)`); 저장된 분석 실행이 없음(`export`, `report from-run`, `scorecard`, `thesis-delta`); `dossier`에 아무것도 없음; `eval ic` / `eval personas` / `eval factors`의 백테스트 기록이 부족함; `insider`의 티커가 SEC EDGAR 커버리지 밖임; `batch`의 어떤 티커도 데이터를 가져오지 못함 |

v15.1부터 `augur workflow`와 `personas.analyze` 스킬은 실행에 주장(claim) id를 기록하며([RESEARCH_LOOP.md](RESEARCH_LOOP.md) 참고), `records citations report` / `records comments add claim …`에 넘긴 id가 그 안에 없으면 1로 종료합니다. v15.1 이전에 저장된 실행에는 주장 id가 없어 대조할 방법이 없으므로, 평소처럼 받아들이고 stderr에 「was not checked」라고 알립니다.

v15.1에서 추가된 `records thesis|questions|guidance`와 `records decisions record`도 같은 규칙을 따릅니다. 입력이 잘못되었거나(티커 형식, 결정 동작이 buy/sell/hold/wait가 아님, 길이 초과, 가이던스 하한이 상한보다 큼, 날짜 형식) 지정한 투자 논지 / 질문 / 실행이 존재하지 않으면 1로 종료합니다.

1과 3을 구분하는 원칙: 사용자가 **지목한** 대상이 존재하지 않으면(철자가 틀린 실행 id, 마스터 id, 댓글 대상) 오류(1)이고,
사용자가 지목하지 않았고 단지 로컬에 아직 데이터가 없는 경우(아직 workflow를 실행하지 않음, 아직 백테스트하지 않음, 미국 외 주식이라 Form 4가 없음)는 데이터 없음(3)입니다.
어느 경우든 원인과 다음 단계를 알려 줍니다.

`augur insider`는 SEC EDGAR가 커버하지 않는 티커(`600519.SS`, `0700.HK`, 지수, 암호화폐, 그리고
SPY처럼 SEC에 영업 회사가 아닌 펀드/신탁으로 등록된 티커)에 대해 바로 「not covered by SEC EDGAR」라고 알리고
종료 코드 3으로 끝나며, 더 이상 「내부자 거래 없음」을 표시하지 않습니다. SEC 티커 표를 가져올 수 없으면 「EDGAR에 일시적으로 접근할 수 없음」이라고 알리고 마찬가지로 3으로 종료합니다.

## v15: 「최근 분석 실행」의 통일된 정의

`export`, `report from-run`, `dossier`, `cycle`(준비 상태 확인), `scorecard`, `thesis-delta`,
투자 논지 반증 확인은 예전에 「최근 실행」을 서로 다르게 이해했습니다: 어떤 것은 가장 최근의 아무 실행이나 가져오고, 어떤 것은 마스터 결과가 없는
실행을 건너뛰었기 때문에, filing-delta 스킬 실행 한 번 뒤에는 명령마다 서로 다른 실행을 가리켰습니다.

v15부터는 **최근 분석 실행**으로 통일합니다: 마스터별 결과가 들어 있는 저장된 실행(마스터를 실행한 workflow, 또는
`personas.analyze` 스킬 실행)입니다. 스킬만 실행한 것(filing-delta, insider-cluster 등)이나 데이터만 가져온 실행은
포함하지 않습니다. 진입점은 `augur.run_tracker.list_analysis_run_ids()` / `latest_analysis_run_id()`입니다.
workflow가 마스터를 실행하기만 하면(`consensus` / `committee`만 요구하는 프리셋 포함) 마스터 결과를 실행에 저장하므로
분석 실행으로 칩니다.

## v15: `analyze --json`의 통일된 봉투

예전에 `augur analyze --json`은 성공하면 마스터 id를 키로 하는 딕셔너리(`--persona`일 때는 단일 마스터의
딕셔너리)를 출력하고, 데이터가 없으면 `{ticker, data_source, …}`를 출력해서 스크립트가 두 가지 파싱을 따로 써야 했습니다. v15부터는 두 경우 모두 다음과 같습니다:

```json
{
  "ticker": "AAPL",
  "lang": "zh",
  "asset_type": "equity",
  "data_source": "yfinance",
  "consensus_withheld": false,
  "agents": {"buffett": {"agent_id": "buffett", "signal": "bullish", "score": 7.1, "...": "..."}}
}
```

데이터가 없으면 `consensus_withheld`가 `true`이고 `withheld_code`, `withheld_reason`, `data_error`가 추가되며,
`agents`는 빈 딕셔너리이고 종료 코드는 3입니다. `--persona X`일 때 `agents`에는 `X` 한 항목만 있습니다.
**호환되지 않는 변경**: 최상위 마스터 id를 읽던 스크립트는 `agents`를 읽도록 바꿔야 합니다.

`augur consensus --json`은 이제 항상 최상위 `consensus_withheld`를 포함하며(예전에는 데이터가 없을 때만 나타남),
합의를 내지 않을 때는 `withheld_code` / `withheld_reason`도 함께 포함합니다.
