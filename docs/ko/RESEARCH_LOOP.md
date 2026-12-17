> 이 번역은 v15.1.0 시점의 [docs/en/RESEARCH_LOOP.md](../en/RESEARCH_LOOP.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# 명령줄만으로 도는 리서치 루프 (v15.1)

[中文](../RESEARCH_LOOP.md) · [English](../en/RESEARCH_LOOP.md)

v15.1 이전에는 투자 논지(thesis), 리서치 질문, 결정을 대시보드의 「투자 논지 저널」 페이지에서만 만들 수 있었고,
이전 가이던스(guidance)는 입력할 곳조차 없었습니다. 그래서 `augur cycle`은 명령줄에서 절대 ready가 될 수 없었습니다.
실행(run)에 주장(claim) id도 기록되지 않아서, `records citations report`와 `records comments add claim …`은 넘겨받은
id를 대조할 수 없었습니다. v15.1은 이 두 가지를 모두 고쳤습니다(ROADMAP 56번 항목).

## 한 바퀴 전체

```bash
augur watchlist add AAPL
augur earnings --backfill                 # SEC 8-K Item 2.02 공시로 실적 일정 보충(네트워크 필요)
augur workflow AAPL                       # 분석 실행을 저장. 실행에 주장 id가 들어감
augur records thesis add AAPL "Services margin keeps expanding" \
      --catalyst "services growth" --risk regulation --falsify "services decline"
augur records questions add AAPL "Is services growth above 15%?"
augur records questions answer q_xxxxxxxx "Pending the call" --confidence low
augur records decisions record AAPL wait --reasoning "before earnings"
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9
augur cycle --days 60                     # AAPL: Readiness: ready
```

그다음은 예전과 같습니다: `augur dossier AAPL`(실적 발표 전), `augur thesis-delta AAPL`, `augur scorecard AAPL`(발표 후).

## `augur cycle`이 ready라고 하는 조건

아래 항목만 봅니다. 투자 논지, 질문, 결정은 ready에 영향을 주지 않습니다(이들은 `thesis-delta`, `scorecard`,
`dossier`에 쓰입니다).

| 조건 | 채우는 방법 |
|---|---|
| 티커가 관심 종목에 있음 | `augur watchlist add AAPL` |
| `--days` 기간 안에 실적 발표일이 있음 | `augur earnings --backfill`. 공시 주기로 추정한 날짜는 30일보다 뒤일 수 있으니 `--days`를 더 길게 주세요 |
| 저장된 분석 실행이 있음(`fundamentals_snapshot`) | `augur workflow AAPL` |
| 최근 분석 실행에 SEC/EDGAR 증거가 있음(`recent_filings`) | SEC EDGAR에 접속할 수 있을 때 `augur workflow AAPL`을 다시 실행 |
| 이전 가이던스 기록이 있음(`prior_guidance`) | `augur records guidance add …` |

(`augur guidance AAPL`은 다른 명령입니다. 10-K/10-Q에서 경영진 전망을 LLM으로 추출하는 선택 기능이며 기본은
꺼져 있고, 가이던스 기록을 쓰지 않습니다.)

## 새 명령

모두 `augur records` 아래에 있으며, 최상위 명령 수는 그대로입니다(39개).

| 명령 | 하는 일 |
|---|---|
| `records thesis add TICKER STATEMENT [--catalyst …] [--risk …] [--falsify …] [--run-id ID]` | 투자 논지 작성. `--run-id`를 주지 않으면 최근 분석 실행에 연결 |
| `records thesis list [--ticker T] [--status active\|weakened\|refuted\|confirmed\|all]` | 투자 논지 목록 |
| `records thesis status THESIS_ID STATUS [--reason …]` | 상태 변경: `refuted` / `confirmed`는 논지를 닫음, `weakened`, 또는 `active`로 되돌림 |
| `records questions add TICKER QUESTION [--context …]` | 리서치 질문 추가 |
| `records questions answer QUESTION_ID ANSWER [--confidence high\|medium\|low] [--run-id ID]` | 질문에 답함. `--run-id`를 주지 않으면 최근 분석 실행을 기록 |
| `records questions list [--ticker T] [--status open\|answered\|stale\|all]` | 질문 목록 |
| `records decisions record TICKER buy\|sell\|hold\|wait [--reasoning …] [--run-id ID …] [--thesis-id ID …]` | 결정 기록. `--run-id`를 주지 않으면 최근 분석 실행에 연결 |
| `records guidance add TICKER --metric M --period P --low X --high Y [--source S] [--date YYYY-MM-DD]` | 경영진 가이던스 범위 기록 |
| `records guidance list TICKER` | 가이던스 목록 |

규칙은 대시보드 API와 같으며, 같은 코드(`augur.research_records`)를 씁니다.

- 티커: `^\^?[A-Za-z0-9.\-]{1,15}$`, 대문자로 저장
- 결정 동작: `buy` / `sell` / `hold` / `wait`(대소문자 무관)
- 투자 논지, 질문, 근거는 최대 5000자. 촉매 / 위험 / 반증 조건은 항목당 최대 500자, 최대 50개
- 가이던스의 `--low`는 `--high`보다 클 수 없고, 날짜는 `YYYY-MM-DD`

종료 코드는 [NO_DATA.md](NO_DATA.md)를 따릅니다. 입력이 잘못되었거나 지정한 투자 논지 / 질문 / 실행이 존재하지 않으면
이유를 stderr에 쓰고 1로 종료합니다. 화면 문구는 `--lang`을 따르며(기본은 중국어), 검증 메시지 자체는 영어입니다.

기록은 대시보드가 쓰는 곳에 저장됩니다: `<데이터 디렉터리>/thesis/theses.json`, `thesis/questions.json`,
`thesis/decisions.json`, `guidance/<TICKER>.json`. 쓸 때마다 감사 로그에 한 줄이 추가됩니다(`augur records audit`).
대시보드는 요청마다 이 파일들을 읽으므로, CLI로 만든 기록은 페이지를 새로 고치면 보입니다(v15.1 릴리스 전 리뷰에서 수정: 이전에는 저널을 캐시해 CLI 기록을 오래된 사본으로 덮어쓸 수 있었음).

## 주장 id

`augur workflow`(그리고 `personas.analyze` 스킬)는 이제 각 페르소나의 핵심 발견(key finding, 페르소나당 최대 3개)마다
주장을 하나씩 기록하며, 실행의 `claims` 단계에 둡니다(스킬 실행에서는 출력의 `claims`).

- `claim_id = cl_` + sha256(페르소나 id + 줄바꿈 + 발견 원문)의 앞 16진수 12자리. 같은 페르소나가 나중 실행에서 같은
  말을 하면 id가 유지됩니다. 중국어 실행과 영어 실행은 원문이 달라 id도 다릅니다.
- 페르소나는 각 발견이 어떤 증거를 썼는지 기록하지 않으므로 `supports`는 비어 있고 `status`는 `unknown`입니다
  (연결된 증거가 없는 주장에 대한 Claim 스키마의 규칙). 증거 연결을 지어내지 않습니다.
- 기권한 페르소나(펀드에 적용되지 않는 경우)는 주장을 만들지 않습니다.

`records citations report TICKER --claim-id …`와 `records comments add claim …`은 이 id들과 대조합니다. 저장된 실행에
없는 id는 1로 종료합니다. v15.1 이전에 저장된 실행에는 주장 id가 없으므로 예전처럼 받아들이고 「was not checked」라고
알립니다. `augur export`의 Markdown 보고서에 주장 목록이 실립니다.

## 마이그레이션 참고

- RunBundle 필드는 바뀌지 않았습니다. 실행에 `claims`라는 단계가 하나 더 생길 뿐이며, 예전 실행도 그대로 불러옵니다.
- `step_results`를 읽으면서 단계가 `fetch / analyze / consensus …` 순서로 고정되어 있다고 가정하는 스크립트에는
  추가된 `claims` 단계가 보입니다.
- `/api/thesis/create`, `/api/questions/add`, `/api/decisions/record`의 요청과 응답은 그대로입니다. 투자 논지와 질문
  본문은 이제 앞뒤 공백을 잘라 내며, 공백뿐인 논지나 질문은 422를 반환합니다(예전에는 저장되었음).
- MCP에는 투자 논지와 결정의 읽기 전용 리소스(`augur://thesis/{id}`, `augur://decisions/{id}`)만 있고 만들기 도구는
  없습니다. 이번 버전에서도 추가하지 않았습니다.
