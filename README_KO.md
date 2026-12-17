<div align="center">

# 🦉 Augur

**18명의 투자 마스터가 규칙으로 매기는 점수, 정직한 컨센서스, 그리고 과거의 어느 날이든 다시 재생하는 타임머신.**<br>내 컴퓨터에서 실행되고, 채점에 LLM을 쓰지 않으며, 모든 실행은 나중에 확인할 수 있는 기록을 남깁니다.

[![v15.1.0](https://img.shields.io/badge/v15.1.0-Time_machine-ff6b35?style=for-the-badge)](CHANGELOG.md)
[![Tests](https://img.shields.io/github/actions/workflow/status/BruceLanLan/augur/tests.yml?branch=main&label=tests&style=for-the-badge)](https://github.com/BruceLanLan/augur/actions/workflows/tests.yml)
[![18 Masters](https://img.shields.io/badge/18-Masters-gold?style=for-the-badge)](#-18인의-투자-마스터)
[![MCP](https://img.shields.io/badge/MCP-1.x_%2F_2.x-orange?style=for-the-badge)](#-claude--agent-연동)
[![Local-First](https://img.shields.io/badge/Local--First_🔒-blue?style=for-the-badge)](#-데이터와-프라이버시)
[![MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

[简体中文](README.md) · [English](README_EN.md) · [日本語](README_JA.md) · **한국어**

<img src="docs/images/hero.png" alt="Augur v15: 타임머신 페이지와 augur timemachine 출력 발췌(AAPL 2024-12-02, 실제 데이터)" width="100%">

</div>

> [!NOTE]
> **학습·연구용이며 투자 조언이 아닙니다.** 마스터는 공개된 투자 철학을 규칙으로 옮긴 시뮬레이션이며 본인의 견해가 아닙니다. 하루를 재생해 보는 것만으로는 규칙이 유효한지 알 수 없습니다. 저희 백테스트에서 기본 규칙으로 컨센서스를 따른 매매는 6개 종목 중 4개에서 매수 후 보유보다 뒤처졌고, v14.4의 사전 등록 검증에서도 매수 후 보유를 이기는 마스터 판단은 찾지 못했습니다([백테스트](#-백테스트-정직한-결과)).

**목차**: [할 수 있는 일](#-할-수-있는-일) · [빠른 시작](#-빠른-시작) · [타임머신](#-타임머신) · [분석과 ETF](#-분석-etf-암호화폐) · [백테스트](#-백테스트-정직한-결과) · [실적 리서치](#-실적-리서치-따라-하기) · [18명의 마스터](#-18인의-투자-마스터) · [대시보드](#-대시보드) · [Agent 연동](#-claude--agent-연동) · [참고](#-참고) · [데이터와 개인정보](#-데이터와-프라이버시) · [문서](#-문서) · [변경 이력](#-변경-이력)

---

## ✨ 할 수 있는 일

<table>
<tr>
<td width="50%" valign="top"><a href="#-타임머신"><img src="docs/images/screenshots/v15/thumb-timemachine.png" alt="타임머신 페이지: AAPL 2024-12-02" width="100%"></a><br><b>타임머신</b><br>오늘의 18개 규칙이 과거 어느 날 알려져 있던 데이터만 읽고, 이후 1~12개월 동안 실제로 일어난 일과 나란히 보여 줍니다.</td>
<td width="50%" valign="top"><a href="#-분석-etf-암호화폐"><img src="docs/images/screenshots/v15/thumb-masters.png" alt="CLI 마스터 표 발췌(실제 출력)" width="100%"></a><br><b>18명의 마스터, 하나의 컨센서스</b><br>버핏부터 소로스까지 모두 명시된 규칙입니다. 시그널은 가중 컨센서스 점수로 정해지고 포지션 크기도 함께 나옵니다.</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="#-백테스트-정직한-결과"><img src="docs/images/screenshots/v15/thumb-backtest.png" alt="백테스트 페이지: SPY 컨센서스 추종과 매수 후 보유의 자산 곡선" width="100%"></a><br><b>정직한 백테스트</b><br>재생에는 당시까지 제출된 SEC 데이터만 쓰고, 모든 결과를 매수 후 보유와 나란히 둡니다. 손실도 그대로 적습니다.</td>
<td width="50%" valign="top"><a href="#-분석-etf-암호화폐"><img src="docs/images/screenshots/v15/thumb-crypto.png" alt="augur consensus BTC-USD 출력 발췌(실제 출력)" width="100%"></a><br><b>주식, ETF, 지수, 암호화폐</b><br>규칙이 맞지 않는 마스터는 기권하고, 데이터가 없으면 결론을 내지 않습니다(종료 코드 3).</td>
</tr>
</table>

---

## 🚀 빠른 시작

사용해 보기(Python 3.10+):

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[data]"
augur analyze AAPL     # 마스터별 판정, 합의, 포지션 크기
augur consensus SPY    # ETF: 펀드 합의, 개요, 건전성 체크리스트, 적용되는 마스터
```

전체 설치(선택 extra):

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[data]"            # 코어 + yfinance 실시간 데이터
# 선택: pip install -e ".[data,mcp]"  MCP 서버
#           pip install -e ".[export]"    PDF 내보내기

# SEC EDGAR는 요청에 실제 연락처 이메일을 요구합니다(미국 공시 데이터)
export AUGUR_EDGAR_CONTACT_EMAIL="you@example.com"
# 마스터 분석 텍스트는 기본이 중국어입니다. 영어로 하려면:
export AUGUR_LANG=en
```

대시보드 열기:

```bash
augur serve --open                 # http://localhost:8000, ⌘K로 명령 팔레트 열기
```

<details>
<summary><b>자주 쓰는 명령과 영어 출력</b></summary>

```bash
augur --lang en analyze AAPL       # 18인 마스터 전원 + 가중 합의 + 포지션 크기, 분석 텍스트는 영어
augur analyze AAPL                 # 위와 같음. AUGUR_LANG=en을 설정하지 않으면 중국어 텍스트
augur fetch SPY                    # ETF: 개요(AUM, 총보수, NAV, 프리미엄/디스카운트) + 건전성 체크리스트
augur consensus SPY                # ETF: 마스터 4인의 펀드 합의(크기 없음). 기술적 지표가 없으면(적용 마스터 3인 미만) 합의 없음
augur workflow AAPL                # 다단계 분석, RunBundle 저장, Run ID 출력
augur report from-run AAPL         # 최신 실행 기반 보고서: 합의, 의견 차이 지도, 출처
augur export AAPL --format md      # 최신 실행 내보내기(md / json / evidence-pack / pdf)
augur committee AAPL --preset value -q "Is the moat widening or narrowing?"
augur valuation AAPL               # 2단계 DCF(기본은 FCFE: 자기자본비용으로 할인한 레버드 FCF). FCF와 주식 수를 가져와 출처를 표시
augur skill run earnings-prep AAPL # 내장 리서치 스킬: 실적 발표 전 자료집(총 4개, 아래 참고)
augur watchlist add AAPL           # 관심 종목에 추가
augur earnings --backfill          # SEC 8-K에서 관심 종목 실적 발표일 채우기(네트워크 필요)
augur cycle                        # 관심 종목 실적 사이클: 준비된 종목, 빠진 항목, 다음 할 일
```

`augur earnings --backfill`을 제외한 위 명령은 CI의 오프라인 스모크 테스트에서 새로 설치한 상태로 실행됩니다. 시장 데이터를 전혀 가져올 수 없을 때(알 수 없는 티커, 네트워크 장애) 명령은 점수를 내는 대신 이유와 함께 `WITHHELD (no data)`를 표시하고 상태 코드 3으로 종료합니다(v14.5). 네트워크 없이도 `augur analyze NVDA --pe 60 --roe 0.45`는 지표를 직접 입력받고, `augur backtest AAPL --demo`는 오프라인 합성 데이터를 사용하며, `augur cycle`은 로컬 상태만 읽습니다.

**영어 출력**: 마스터의 발견 사항, 추론, 리스크, 합의 노트, ETF 건전성 점검, `augur report`는 영어를 요청하지 않으면 중국어로 작성됩니다. 어떤 명령이든 앞에 전역 옵션 `--lang en`을 붙이거나(`augur --lang en consensus SPY`), `AUGUR_LANG=en`을 한 번 설정하면(셸 프로필, 또는 MCP 서버나 cron 작업의 `env`) 모든 명령이 영어로 출력합니다. `--lang`이 `AUGUR_LANG`보다 우선하며, 기본값은 중국어로 유지됩니다. CLI 자체의 레이블은 항상 영어이며(v14.3부터 `augur backtest`의 IC 요약과 `list-personas`도 `--lang`을 따름), JSON 출력에는 `lang` 필드가 들어갑니다.

</details>

---

## ⏳ 타임머신

과거의 하루를 재현합니다: 오늘의 18개 규칙을, 그날 알려져 있던 데이터만으로 적용합니다.

```bash
augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en
```

<img src="docs/images/screenshots/v15/cli-timemachine.png" alt="augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en" width="100%">

같은 명령의 영어 출력(2026-12-17 실행). MCP 도구 `augur_timemachine`, `GET /api/timemachine/{ticker}?date=…&compare=…`, 대시보드의 타임머신 페이지(`/timemachine`)로도 쓸 수 있습니다:

<img src="docs/images/screenshots/v15/dashboard-timemachine.png" alt="대시보드 타임머신 페이지: AAPL 2024-12-02와 2025-12-01의 컨센서스(영어 UI)" width="100%">

<details>
<summary><b>페이지의 나머지 세 부분: 월별 컨센서스 띠, 마스터 판단, 이후 실제로 일어난 일</b></summary>

<img src="docs/images/screenshots/v15/dashboard-timemachine-strip.png" alt="매월 첫 거래일의 컨센서스 띠" width="100%">

<img src="docs/images/screenshots/v15/dashboard-timemachine-masters.png" alt="D일과 비교일의 18명 마스터 판단, 그리고 D일에 볼 수 없던 필드" width="100%">

<img src="docs/images/screenshots/v15/dashboard-timemachine-outcomes.png" alt="이후 1, 3, 6, 12개월 동안 종목과 SPY의 총수익" width="100%">

</details>

대시보드 `/timemachine?ticker=AAPL&date=2024-12-02&compare=2025-12-01`(영어 UI, 2026-12-17). 날짜 입력란은 브라우저의 지역 설정을 따릅니다(스크린샷은 일/월/년). 페이지는 마스터 점수를 소수 첫째 자리로 반올림하므로, 정확히 x.x5인 점수는 CLI와 0.1 차이가 날 수 있습니다(Marks 2.25: CLI 2.2, 페이지 2.3).

- 미국 기업을 처음 조회할 때는 SEC 데이터를 내려받습니다. v15.1 교차 측정(AAPL, MSFT, NVDA 각 5회)에서 중앙값이 7.5초에서 6.45초로 줄었습니다. 남은 시간은 대부분 sec.gov까지의 네트워크 시간이라 네트워크가 느리면 여전히 8초를 넘습니다. 같은 프로세스(대시보드, MCP 서버)에서 같은 티커의 다른 날짜는 보통 1초 미만입니다.
- A주·홍콩 개별 주식은 기술적 지표 절반 패널(v15.1, 아래 참고)을 받습니다. ETF, 지수(`^GSPC`), 암호화폐(`BTC-USD`)는 기술적 지표 경로를 타며, 미국 외 시장은 미국 VIX/SPY 시장 국면을 쓰지 않습니다.
- 자세한 내용: [docs/ko/TIME_MACHINE.md](docs/ko/TIME_MACHINE.md).

### A주와 홍콩: 기술적 지표 절반 패널(v15.1)

A주와 홍콩에는 SEC처럼 제출일로 조회할 수 있는 무료 재무 데이터 소스가 없어서, D 시점에 알려진 일봉만 읽습니다. 기술적 지표와 시장 상태만 보는 마스터 4인(arps, dalio, marks, soros)이 투표하고, 기업을 읽는 마스터 14인은 **기권**합니다("시점 재무 보고 없음". 기권은 중립 판독이 아닙니다). 날짜는 미리 정한 규칙으로 골랐으며(2025년 6월 첫 거래일, 12개월 뒤와 비교) 골라낸 것이 아닙니다:

```text
$ augur timemachine 600519.SS --date 2025-06-03 --compare 2026-06-03 --lang en
600519.SS @ 2025-06-03  close 1,509.00 CNY (price actually traded that day)
Technical half panel (no point-in-time filings)

Consensus: neutral  5.4/10  confidence 42%
Market regime that day: not used (US VIX/SPY does not describe non-US markets and usually closes after them)
…
Horizon | Stock  | Benchmark | Excess
12m     | -11.9% | +31.6%    | -43.5%
```

<img src="docs/images/screenshots/v15/dashboard-timemachine-cn-half.png" alt="대시보드 타임머신: 600519.SS 2025-06-03 대 2026-06-03, 기술적 지표 절반 패널(영어 UI)" width="100%">

같은 규칙에서 0700.HK(2025-06-02)도 중립 5.4였고, 12개월 뒤 주가 −2.2%, 2800.HK +15.3%였습니다. 둘 다 중립으로 읽었지만 이후 하나는 벤치마크에 크게 뒤졌고 다른 하나는 앞섰다가 뒤졌습니다. **예시 하나로는 규칙이 효과가 있는지 알 수 없습니다**. 절반 패널은 완전한 판독이 아니며 미국 주식의 전체 패널과 비교할 수도 없습니다.

<details>
<summary><b>텍스트 출력 전문과 재생의 전제</b></summary>

```text
AAPL @ 2024-12-02  close 239.59 USD (price actually traded that day)
Full panel (SEC annual filings)
SEC filing used: 10-K for the period ending 2024-09-28, filed 2024-11-01

Consensus: neutral  5.9/10  confidence 68%
Market regime that day: Sideways
Sector: Technology (current classification, not as of D)

Masters (18 applicable)
Master                | Signal  | Score | Did not see                                                             
------------------------------------------------------------------------------------------------------------------
ARPS Crypto/Gold      | bullish | 7.4   | beta_1y                                                                 
Leopold Aschenbrenner | neutral | 6.6   | insider_ownership, institutional_ownership                              
Warren Buffett        | neutral | 6.7   | institutional_ownership                                                 
Cathie Wood           | bearish | 3.7   |                                                                         
Ray Dalio             | neutral | 6.3   |                                                                         
Dan Bin               | bullish | 7.9   | institutional_ownership                                                 
Dayu (BTCdayu)        | neutral | 6.8   | insider_ownership, institutional_ownership, max_drawdown, short_interest
Duan Yongping         | neutral | 7.1   | insider_ownership, institutional_ownership                              
Philip Fisher         | neutral | 6.2   | institutional_ownership                                                 
Benjamin Graham       | bearish | 2.6   |                                                                         
Li Lu                 | neutral | 4.2   | insider_ownership, institutional_ownership                              
Peter Lynch           | neutral | 5.5   |                                                                         
Howard Marks          | bearish | 2.2   | institutional_ownership, short_interest                                 
Charlie Munger        | neutral | 6.1   | institutional_ownership                                                 
Serenity              | neutral | 6.2   | max_drawdown                                                            
George Soros          | neutral | 5.6   | beta_1y, short_interest                                                 
Peter Thiel           | neutral | 6.5   | insider_ownership, institutional_ownership                              
Zhang Lei             | bullish | 7.5   | insider_ownership, institutional_ownership                              

Data not visible on D: institutional_ownership, insider_ownership, short_interest, beta_1y, max_drawdown, business_summary

What happened next (total return incl. dividends, benchmark SPY)
Horizon | Stock  | Benchmark | Excess
-------------------------------------
1m      | +1.8%  | -2.8%     | +4.6% 
3m      | +1.1%  | -1.2%     | +2.3% 
6m      | -15.6% | -1.2%     | -14.4%
12m     | +20.0% | +14.3%    | +5.7% 

Compared with 2025-12-01
Full panel (SEC annual filings)
Consensus: neutral  6.0/10  confidence 69%
No master changed signal

Consensus uses the default weights (no learned weights), no news sentiment and no position sizing; the sector is the current classification, not as of D.
Today's rules applied to the data known on D, not what augur said at the time; a single example says nothing about whether the rules work.
```

위는 2026-12-17에 실행한 출력을 그대로 옮긴 것입니다. D일에 공개되어 있던 데이터만 사용합니다: D일까지의 일봉(수정 주가가 아니라 그날 실제로 거래된 가격)과 D일 이전에 **제출된** 최신 10-K(제출일과 D일 사이의 실제 주식 분할로 환산)입니다. 오늘의 마스터 규칙과 합의 엔진을 기본 가중치로 실행합니다: 학습된 가중치 없음, 뉴스 심리 없음, 포지션 크기 없음, 학습 기록에 아무것도 쓰지 않음. 섹터는 현재 분류이며 그렇게 표시합니다. "Did not see"는 각 마스터가 D일에 볼 수 없었던 필드를 나열합니다. 그 아래에는 종목과 SPY 벤치마크의 1/3/6/12개월 총수익률(배당 포함)이 나오며, `--compare`는 두 번째 날짜를 같은 방식으로 읽어 시그널이 바뀐 마스터를 나열합니다. **이것은 augur가 당시에 내놓은 결과가 아니며, 한 가지 사례로는 규칙이 유효한지 알 수 없습니다.** 그래서 적중률이나 IC는 없습니다.

</details>

---

## 🤔 왜 Augur인가

대부분의 AI 종목 선정 도구는 대규모 언어 모델에 답을 묻습니다. Augur의 분석은 LLM을 호출하지 않으며, 사용자가 얻는 것은 나중에 검증할 수 있는 리서치 기록입니다.

| | LLM 종목 선정 도구 | Augur |
|---|---|---|
| 판정 방식 | LLM이 생성하며, 같은 질문에도 다른 답이 나올 수 있음 | 규칙 기반 채점. 입력이 같으면 점수도 같으므로 백테스트 가능 |
| 얻는 것 | "한편으로는… 다른 한편으로는…" | 18개의 독립적인 판정과, 마스터들이 합의하는 지점과 갈리는 지점 |
| 데이터 출처 | 불분명 | 모든 근거 항목에 출처, 업무 시점, 이용 가능 시점, 조회 시점이 붙음 |
| 데이터 누락 | 조용히 0으로 처리 | `missing`으로 표시. 해당 필드가 필요한 마스터는 기권(`abstain`)하고 이유를 밝힘 |
| 3개월 뒤 | 무슨 말을 했는지 기억하지 못함 | 매 실행이 내보내기, 비교, 검토가 가능한 변경 불가 RunBundle |
| 데이터 저장 위치 | 누군가의 클라우드 | 로컬 `~/.augur`(`AUGUR_DATA_DIR`로 변경 가능), 원격 측정 없음 |

---

## 🔍 분석, ETF, 암호화폐

<img src="docs/images/screenshots/v15/cli-analyze.png" alt="augur --lang en analyze AAPL" width="100%">

`augur --lang en analyze AAPL`(실시간 데이터, 2026-12-17, v15): 실시간 데이터를 가져와 18인의 마스터가 각자 채점하고, 합의 시그널, 점수, 신뢰도, 포지션 크기를 출력합니다(v15부터 시그널은 점수를 따릅니다: ≥ 7 강세, ≤ 4 약세. 중립 합의이면 0). 이어서 주요 발견 사항과, 강세·중립·약세 쪽 마스터가 표시됩니다. 주요 발견 사항은 마스터 규칙의 출력을 그대로 옮긴 것으로, `--lang en`이면 영어, 없으면 중국어입니다.

### 데이터가 없으면 결론도 없습니다

v14.4까지는 모든 데이터 제공자가 실패했을 때(티커 오타, 네트워크 장애, yfinance 속도 제한) augur가 평소처럼 18인의 마스터에게 전부 0인 컨텍스트를 채점하게 했습니다: `augur consensus ZZZZQX`는 강세 쪽 발견 사항과 함께 "NEUTRAL 4.6/10, confidence 57%"를 출력했고, 대시보드는 "Data source: yfinance live"와 HOLD 4.6을 보여 주었으며, `augur report`는 0을 채점하는 마스터들로 757줄을 출력했습니다. v14.5부터는 데이터 계층이 데이터 없음으로 표시한 컨텍스트에 대해 **합의를 내지 않습니다**:

```bash
augur --lang en consensus ZZZZQX ; echo $?    # WITHHELD (no data), 종료 코드 3
```

<img src="docs/images/screenshots/v15/cli-no-data.png" alt="augur --lang en consensus ZZZZQX: WITHHELD (no data), 종료 코드 3" width="100%">

`augur --lang en consensus ZZZZQX`(2026-12-17 실행, v15): yfinance가 404를 반환합니다. 합의는 `WITHHELD (no data)`, 점수는 `--`, 포지션 크기는 n/a로 표시되고, 이어서 데이터 출처, 오류, 해야 할 일이 나오며 종료 코드는 3입니다. v15부터 stooq는 폐기되어(시세 엔드포인트가 모든 심볼에 404를 반환) 제공자 체인에서 빠졌습니다. v14.5에서는 이 자리에 stooq의 두 번째 404 줄이 있었습니다.

- **CLI**: `analyze`, `consensus`, `report`, `fetch`, `committee`가 같은 방식으로 동작합니다. `--json`을 쓰면 stdout은 여전히 파싱 가능한 JSON입니다(`consensus_withheld`, `withheld_code`, `data_source`, `data_error`). `augur fetch`는 RSI 50.0이나 MACD 0.0000 같은 기본값을 더 이상 데이터처럼 보여 주지 않고 `n/a`를 출력합니다.
- **가격만 있는 경우도 보류됩니다**: 가격, 거래량, 등락만 돌아오고 펀더멘털과 기술적 지표가 기본값에 머물러 있으면 역시 합의를 내지 않습니다(펀드는 이 규칙의 영향을 받지 않습니다). v14.5에서는 stooq 대체 경로가 이 경우였습니다. v15부터 stooq는 폐기되었고, yfinance 다음에는 키를 설정한 경우에 한해 finnhub / alphavantage만 남습니다.
- **API와 MCP**: `/api/analyze`와 `/api/report`에 `consensus_withheld`, `withheld_code`(`no_data` 또는 `fund_too_few_applicable`), `withheld_reason`, `data_error`가 추가되었습니다. `data_source`는 실제로 데이터를 제공한 제공자이며(아무것도 제공하지 않았으면 `none`), 예전에는 예외만 나지 않으면 `yfinance`라고 표시했습니다. MCP 도구는 데이터가 없다고 알립니다.
- 학습 기록에는 아무것도 쓰지 않습니다. 실패한 조회는 캐시하지 않으므로 재시도하면 실제로 다시 가져옵니다. 직접 입력한 지표(`--pe` 등)는 전처럼 분석됩니다. 전체 규약: [docs/NO_DATA.md](docs/NO_DATA.md)(중국어).

<img src="docs/images/screenshots/v15/dashboard-no-data.png" alt="대시보드 종목 페이지: ZZZZQX의 시장 데이터가 없다는 빨간 배너" width="100%">

대시보드 종목 페이지(`/stocks?ticker=ZZZZQX`, 영어 UI, 2026-12-17): 빨간 배너가 시장 데이터가 없다는 사실과 이유를 알려 주고, 컨센서스 카드는 WITHHELD와 `--`를 표시하며 포지션도 마스터 점수도 없습니다.

### ETF, 지수, 암호화폐

<img src="docs/images/screenshots/v15/etf-consensus.png" alt="augur --lang en consensus SPY" width="100%">

실시간 데이터로 실행한 `augur --lang en consensus SPY`(2026-12-17, v15): 펀드 합의 NEUTRAL 5.2/10, 신뢰도 43%, 18인 중 4인 적용, 포지션 크기 n/a(펀드). 이어서 총수익률(YTD, 1년, 3년 및 5년 연율)이 포함된 ETF 개요, 건전성 체크리스트, 적용되는 마스터 4인의 판독(영어), 기권한 14인이 나옵니다.

- **ETF 인식 방법**: yfinance `quoteType`이 ETF 또는 MUTUALFUND이거나, A주 펀드 코드(51 / 56 / 58로 시작하는 상하이 코드, 15로 시작하는 선전 코드)인 경우입니다. `fetch`, `analyze`, `consensus`, `report`는 펀드에 대해 기업 펀더멘털 대신 ETF 개요를 보여 줍니다.
- **ETF 개요**: USD 기준 AUM, 총보수, 분배 수익률, 카테고리, NAV와 그 날짜, 프리미엄/디스카운트(NAV 날짜의 종가 기준), 상위 10종목 비중, 매수/매도 호가 스프레드, 구성 종목 기준 P/E.
- **건전성 체크리스트**: 총보수 0.50% 또는 1.00% 초과, AUM $50M 미만(상장폐지 위험), ±1%를 넘는 프리미엄/디스카운트, 상위 10종목 비중 50% 초과, 스프레드 0.5% 초과를 경고합니다. 데이터가 없어 점검할 수 없는 항목은 추측하지 않고 미점검으로 표시합니다.
- **기권**: 기업 재무 데이터를 읽는 규칙을 가진 마스터는 펀드에 대해 점수 대신 "not applicable"을 반환합니다. 어떤 마스터가 적용되는지는 테스트로 정합니다: ETF의 기업 필드를 바꿔 보고 점수가 움직이는 마스터는 적용되지 않습니다. v14.0에서는 Dalio만 적용되었고, v14.1부터 Marks, Soros, ARPS도 기술적 지표, 시장 데이터, ETF 프로필 데이터(50/200일 이동평균 대비 가격, 52주 범위, RSI, MACD, 20일 변동성)만 사용하는 펀드 판독을 가지므로 4인이 적용됩니다.
- **펀드 합의**: 적용되는 마스터가 3인 이상이면 "펀드 합의"를 출력합니다: 데이터 커버리지로 조정한 동일 가중이며, 주식용으로 조정된 업종 가중치, 학습된 가중치, 뉴스 심리 보정은 쓰지 않습니다. 포지션 크기는 없고 학습 기록에도 쓰지 않습니다. 가격, 이동평균, MACD가 없으면(예: 가격만 직접 입력한 경우) 이 마스터들은 "fund technicals missing"으로 기권하고 합의는 WITHHELD가 됩니다. 출력에는 "rules not applicable"과 "fund technicals missing"이 따로 나열됩니다.
- **데이터 출처와 한계**: 미국과 홍콩 ETF는 yfinance에서 NAV를 가져오는데 날짜가 없습니다. Augur는 이를 최신 봉 직전 거래일로 추정하고 추정값이라고 표시합니다. A주 ETF는 Sina의 공개 시세 엔드포인트에서 단위 NAV와 실제 날짜를 가져옵니다. 무료 출처는 A주 ETF의 AUM, 총보수, 보유 종목을 제공하지 않으므로 이 항목들은 미점검으로 표시됩니다.
- **프리미엄 이력과 수익률 (v14.2)**: A주 ETF는 약 58거래일에 걸쳐 Eastmoney의 NAV 이력을 같은 날의 종가와 비교하고(평균, 최대 |프리미엄|, 1%를 넘은 일수. 배당과 분할 반영), 체크리스트는 지속적인 프리미엄/디스카운트를 경고합니다(20거래일 이상 중 절반 이상에서 1% 초과. 2026-12-09에 QDII ETF 513100.SS는 평균 +16.8%였고 58거래일 모두 1%를 넘었습니다). 미국과 홍콩 ETF는 Yahoo의 총수익률(YTD, 1년, 3년/5년 연율)을 보여 줍니다. 추적 오차는 없으며, 미국 / 홍콩 ETF의 NAV 이력도 없습니다.

<img src="docs/images/screenshots/v15/etf-premium-history.png" alt="augur --lang en fetch 510300.SS" width="100%">

`augur --lang en fetch 510300.SS`(2026-12-17): A주 ETF에는 NAV, NAV 날짜, 괴리율이 있고 `Premium 58d` 줄이 괴리율 이력을 요약합니다(평균 −0.05%, 최대 |0.54|%, 1% 초과한 날 없음, 2026-09-17..2026-12-15). 순자산, 보수, 상위 10종목 비중은 `unknown`이고 헬스 체크는 이를 `Not checked (no data)`로 표시합니다.

<img src="docs/images/screenshots/v15/dashboard-etf-card.png" alt="대시보드 종목 페이지의 ETF 카드" width="100%">

대시보드 종목 페이지(`/stocks?ticker=SPY`, 영어 UI, 2026-12-17): ETF 개요 카드에 총수익 줄이 있고, 컨센서스 카드는 Fund Consensus, 포지션은 n/a이며, 아래에 4명의 마스터 판단이고 기업 펀더멘털은 포함하지 않는다고 적혀 있습니다.

**지수와 암호화폐(v15)**: `^GSPC`, `000001.SS`, `399001.SZ` 같은 지수는 펀드 경로로 분석합니다(자산 유형 `index`). `BTC-USD` 같은 암호화폐는 ARPS, Dalio, Marks, Soros가 판단을 내고, 기업 재무를 읽는 마스터는 `crypto`로 기권하며 포지션 크기는 내지 않습니다.

---

## 📈 백테스트: 정직한 결과

`augur backtest`는 예전에는 IC와 적중률만 보고했습니다. v14.3부터는 재현한 합의 시그널로 매매합니다: t일 종가에 시그널, t+1일 시가에 체결. 강세면 매수, 중립이면 무포지션, 약세면 기본적으로 무포지션(`--bearish short`로 공매도). `--cost-bps`는 회전율 단위당 비용(기본 5)입니다. 결과는 같은 구간의 바이앤홀드와 나란히 표시됩니다: 총수익률과 연율 수익률, 변동성, Sharpe(무위험 수익률은 `--risk-free`), 날짜를 포함한 최대 낙폭, 시장 참여 시간, 거래 수. 60거래일 미만이면 표본 부족으로 표시되며, 재현된 시그널이 없으면 전략 지표가 이유와 함께 비어 있습니다. 방법과 한계: [BACKTEST_METRICS.md](docs/BACKTEST_METRICS.md)(중국어).

```bash
augur backtest MSFT --days 365                           # 기본값: 5 bps, 약세 시 무포지션
augur backtest MSFT --days 365 --cost-bps 10 --bearish short --risk-free 0.04
augur backtest MSFT --days 365 --agents                  # 마스터 한 명만 따랐을 때도 각각 표시
augur backtest MSFT --days 365 --rule mean_score         # v14.4: 비율 포지션 규칙(위 참고)
augur backtest SPY --days 365 --json                     # 전체 결과(비율, 자산 곡선 포함)
```

**솔직한 결과: 기본 규칙으로 합의를 따랐을 때, 6개 티커 중 바이앤홀드가 하락한 2개(MSFT, 2800.HK)에서만 총수익률이 바이앤홀드를 앞섰고, 상승한 4개에서는 뒤처졌습니다.** v15로 2026-12-17에 측정한 365거래일(기본 설정, `augur --lang en backtest <ticker> --days 365`. 손익 구간: 미국 티커 2025-07-07 ~ 2026-12-16, 510300.SS 2025-06-17 ~ 2026-12-17, 2800.HK 2025-06-25 ~ 2026-12-17):

| 티커 | 합의 추종 | 바이앤홀드 |
|---|---|---|
| MSFT | +2.90%(Sharpe 0.20, 최대 낙폭 −23.88%, 시장 참여 65.8%의 거래일) | −14.07%(Sharpe −0.19, 최대 낙폭 −34.50%) |
| SPY | −4.36%(−0.51, −7.19%) | +13.56%(0.69, −11.62%) |
| QQQ | −2.31%(−0.16, −11.45%) | +16.14%(0.59, −19.91%) |
| 510300.SS | +5.39%(0.49, −11.74%) | +6.91%(0.35, −22.24%) |
| 2800.HK | −5.47%(−0.52, −11.86%) | −6.35%(−0.16, −19.27%) |
| AAPL | 0%(365일 동안 시장에 한 번도 참여하지 않음, 거래 0건) | +56.31%(1.39, −13.80%) |

백테스트의 기본 `majority` 규칙은 18인 마스터 시그널의 동일 가중 다수결이며, 실시간 합의 시그널이 **아닙니다**(v15부터 실시간 시그널은 가중 합의 점수를 따릅니다: ≥ 7 강세, ≤ 4 약세). 이 MSFT 365일 동안 둘은 159일(43.6%, 2026-12-17 실행) 달랐고, 매번 투표는 강세, 점수는 중립이었습니다(비교에는 실시간 감성 보정이 없는 재현의 시점(as-of) 합의 점수를 사용. `PYTHONPATH=src python scripts/majority_vs_live_consensus.py MSFT 365`). ETF 4종과 AAPL에서 전략은 대부분 무포지션이었고(시장 참여 0–35%의 거래일), 바이앤홀드가 오른 상승장을 놓쳤습니다. MSFT에서는 65.8%의 거래일에 시장에 참여해 2.90%를 벌었고, 그동안 바이앤홀드는 14.07% 하락했습니다. 2800.HK에서는 바이앤홀드보다 0.88%포인트 덜 잃었습니다. 낙폭은 모두 더 얕았고 MSFT와 510300.SS에서는 Sharpe가 더 높았지만, 상승한 4개 티커 모두에서 총수익률은 더 낮았습니다. MSFT, SPY, AAPL의 바이앤홀드 수치는 yfinance로 직접 계산한 값과 일치합니다(첫 시그널 이후 첫 시가부터 마지막 종가까지: −14.07%, +13.56%, +56.31%). 이는 현재 시그널을 측정한 것이지 권장 매매 방법이 아니며, 사전 등록한 v14.4 연구(위)에서도 더 나은 규칙은 찾지 못했습니다. v15의 재현은 섹터 분류를 추가했고(18인 중 13인의 마스터가 이를 읽음) 채점 방식도 바뀌었으므로, 이 수치는 v14.5의 수치와 비교할 수 없습니다(예: MSFT −12.44% vs −6.79%, 시장 참여 16.7%의 거래일).

<img src="docs/images/screenshots/v15/backtest-cli.png" alt="augur --lang en backtest MSFT --days 365" width="100%">

`augur --lang en backtest MSFT --days 365`(실시간 데이터, 2026-12-17, v15): 위쪽에 마스터들의 IC와 적중률, 이어서 합의 추종과 바이앤홀드의 비교가 나옵니다. 규칙 줄에는 이것이 마스터 시그널의 다수결(실시간 합의 점수가 아님)이라고 적혀 있고, 섹터는 현재 분류로 표시됩니다. 손익 구간 2025-07-07 ~ 2026-12-16(최근 365개 시그널, 최신 일자까지), IC 구간 2025-04-09 ~ 2026-09-22(완전한 선행 수익률이 필요하므로 최신 봉보다 60거래일 앞에서 끝남). 총수익률 +2.90% vs −14.07%, Sharpe 0.20 vs −0.19, 최대 낙폭 −23.88% vs −34.50%, 시장 참여 시간 65.75%, 초과 수익률 +16.97%.

<img src="docs/images/screenshots/v15/backtest-page.png" alt="대시보드 백테스트 페이지: SPY 365일 자산 곡선" width="100%">

대시보드 백테스트 페이지(`/backtest`, SPY, 365일, 영어 UI, 2026-12-17, v15): 주황색 선이 합의 추종, 회색 선이 바이앤홀드입니다. 위쪽 카드는 연율 수익률(−3.0% vs 9.2%), 최대 낙폭(−7.2% vs −11.6%), Sharpe(−0.51 vs 0.69), 마스터 평균 적중률(45.9%, 마스터들의 20일 적중률 평균이며 전략의 승률이 아님)을 보여 주고, 아래에 지표 표가 있습니다. 시그널 규칙 아래의 노트는 네 규칙 중 어느 것도 실시간 합의 시그널이 아니라고 밝힙니다.

- **ETF**는 실시간 펀드 합의와 같은 규칙(Dalio, Marks, Soros, ARPS를 커버리지로 가중, 판독이 3개 미만이면 합의 없음·무포지션)으로 기술적 지표만 사용해 재현하며 SEC 조회를 하지 않으므로, SPY 1년이 몇 초면 끝납니다. ETF 프로필(프리미엄, 스프레드, AUM)은 이력이 없어 재현하지 않습니다.
- **SEC 연차 보고서가 없는 종목**(홍콩과 A주, 예: 0700.HK, 600519.SS)은 한 번 조회한 뒤 `no_signals`(이유 `no_sec_annual_report`)를 반환하고 바이앤홀드만 표시합니다. 펀더멘털을 지어내지 않습니다.
- **같은 릴리스의 수정 사항**: Dayu의 일간 변동 임계값이 이제 비율로 읽힙니다(2% / 5% / 10% / 20%, 전에는 한 번도 발동하지 않았습니다). `augur risk-review`가 NVDA, MSFT, JPM의 올바른 Item 1A를 찾고(NVDA 리스크 79 → 31, MSFT 3 → 21, JPM은 오류에서 61로), SEC 다운로드가 압축되어 `risk-review MSFT`가 약 190초에서 6–10초로 줄었습니다.
- **나머지 부분도 영어로**: 마스터의 채팅 페르소나와 시스템 프롬프트, 채팅 프롬프트, 대시보드 페이지와 실시간 채널, 봇 자체 텍스트(`AUGUR_<BOT>_LANG`). [docs/I18N.md](docs/I18N.md)(중국어)를 참고하세요.

<details>
<summary><b>마스터 시그널로 돈을 벌 수 있을까? v14.4 사전 등록 검증과 v15 정오표</b></summary>

v14.3은 기본 합의로 매매하면 바이앤홀드에 진다는 것을 보여 주었습니다. v14.4는 마스터의 판독을 포지션으로 바꾸는 정직한 방법 중 더 나은 것이 있는지 묻습니다. 프로토콜 — 네 가지 규칙(기본값인 `majority`와, 평균 점수·순투표·합의도로 감쇠한 평균 점수를 자본 비율로 바꾸는 `mean_score`, `net_vote`, `agreement`), 두 가지 대조군(바이앤홀드와 SMA200 추세 규칙), 표본, 구간, 통과 기준 — 은 어떤 규칙도 평가하기 전에 별도로 커밋했고, 결과는 그 뒤의 커밋에 들어 있습니다. 표본은 프로젝트에 있던 미국 주식 37종목 목록(평가 대상 36종목: XOM은 당시 재현 기록이 없어 제외했고 대체하지 않음)과 별도로 보고하는 ETF 4종입니다. 표본 외 구간은 2024-01-03부터 2026-09-01까지(668거래일)이며, 구간 추정은 네 규칙에 대한 Bonferroni 보정을 적용한 stationary block bootstrap으로 구했습니다.

**결과: 통과한 규칙은 없으며, 기본값은 `majority`로 유지됩니다.** 표본 외, 36종목 동일 가중 포트폴리오:

| 규칙 / 대조군 | Sharpe | 총수익률 | 최대 낙폭 | 평균 포지션 |
|---|---|---|---|---|
| `majority`(기본값) | 1.05 | +4.1% | −1.5% | 3.4% |
| `mean_score` | 1.42 | +11.2% | −3.5% | 15.6% |
| `net_vote` | 1.21 | +4.7% | −1.4% | 6.5% |
| `agreement` | 1.47 | +5.8% | −1.9% | 8.5% |
| 바이앤홀드 | 1.63 | +79.8% | −18.7% | 100% |
| SMA200 추세 | 1.42 | +39.2% | −13.5% | 70.7% |

바이앤홀드 대비 모든 규칙의 Sharpe 차이는 점추정으로 음수(−0.16 ~ −0.57)이고, SMA200 대비로는 −0.37 ~ +0.05이며, 모든 구간이 0을 포함합니다. 1.05–1.47의 Sharpe는 3–16%의 평균 노출에서 나온 것입니다. 따라서 마스터의 판독이 타이밍 시그널로서 무언가를 더한다는 증거는 없습니다. 다만 이것이 쓸모없음을 증명한 것은 아닙니다: 구간이 넓고, 기간이 대체로 상승장 하나뿐이며, 티커 목록에 생존 편향이 있습니다. **마스터는 매매 시그널이 아니라 리서치 렌즈와 체크리스트로 사용하세요.** 프로토콜과 결과: [SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md)(중국어, 수치는 [signal_study_2026-12.json](docs/research/signal_study_2026-12.json)에 있음).

**정오표 (v15.0)**: 위 표는 최초 실행(v14.4.0, 36종목)입니다. v14.5.2의 재현 데이터 수정 이후 같은 프로토콜로 연구를 두 번 다시 실행했으며(R-A: 데이터 수정만, R-B: v14.5.2 코드, 37종목), **여전히 통과한 규칙은 없고 기본값은 `majority`로 유지됩니다**. 예를 들어 R-B에서 `majority`의 Sharpe는 평균 노출 4.9%에서 0.94, `agreement`는 10.5%에서 1.50, 바이앤홀드는 1.65입니다. v14.4.0 코드로 새로 다시 가져와 실행하면 최초 결과가 재현됩니다(Sharpe 차이 0.046 이내). 세 번의 실행 모두 섹터 분류 없이 재현되었으며(18인 중 13인의 마스터가 이를 읽음), 이는 다시 실행하지 않은 연구 본문의 §7.9.7에 밝혀 두었습니다. v15부터 재현에는 섹터가 포함됩니다. [SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) §7.9를 참고하세요.

<img src="docs/images/screenshots/v14/signal-study.png" alt="사전 등록 시그널 연구: 표본 외 결과 표와 Sharpe 차이 구간" width="100%">

커밋된 결과 JSON으로 생성한 연구 그림입니다: 표본 외 결과 표와, 각 규칙의 바이앤홀드 대비 및 SMA200 추세 대비 Sharpe 차이와 98.75% 구간입니다.

티커를 직접 확인하려면 백테스트에 `--rule`을 지정합니다(CLI, `/api/backtest/run?rule=`, 또는 대시보드 백테스트 페이지의 "Signal rule" 드롭다운). v14.4에서 기본값 `majority`는 v14.3과 같은 수치를 냈습니다(v14.5부터 손익 구간이 최신 일자로 옮겨져 수치가 바뀌었습니다. 아래 참고):

```bash
augur backtest MSFT --days 365 --rule mean_score         # 비율 포지션; "Average position" 추가
```

</details>

---

## 🧠 Augur의 LLM 활용 방식

채점에는 LLM을 쓰지 않으며, 해석은 LLM에 맡길 수 있습니다. 세 가지 모드가 있습니다:

| 모드 | 생각하는 주체 | API 키? | 방법 |
|---|---|---|---|
| 기본: 결정론적 규칙 | 18인 마스터의 규칙과 합의 엔진 | 불필요 | `augur analyze` / `consensus` / `workflow` / 대시보드. 지표를 직접 입력하면 오프라인으로 실행 |
| MCP / 스킬: 호스트 에이전트가 해석 | 이미 사용 중인 에이전트(Claude Code, Claude Desktop, Hermes 등)가 Augur의 도구를 호출해 점수와 근거를 받고 자신의 모델로 해석 | 호스트가 처리하며 Augur에는 불필요 | `claude mcp add augur -- augur-mcp`, 또는 Claude Desktop에 `augur-mcp` 추가([Claude / Agent 연동](#-claude--agent-연동) 참고) |
| 선택: 자체 키를 쓰는 마스터 채팅 | 사용자가 설정한 OpenAI 호환 엔드포인트 | `OPENAI_API_KEY` | `pip install -e ".[llm]"`, `OPENAI_API_KEY` 설정, 필요하면 `OPENAI_BASE_URL`과 `AUGUR_CHAT_MODEL`(기본 `gpt-4o`) 설정. `augur chat`과 대시보드 `/chat`에서 사용. 키가 없으면 채팅은 템플릿 답변을 반환 |

유료 기능 하나는 기본적으로 꺼져 있습니다: `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1`이면 `augur guidance`가 같은 OpenAI 호환 엔드포인트로 10-K / 10-Q 공시에서 경영진 전망을 추출합니다.

---

## 📖 실적 리서치 따라 하기

새 사용자가 따라갈 순서는 다음과 같습니다: 관심 종목을 만들고, 실적 발표일을 채우고, 실적 사이클을 실행하고, 리서치 결과물을 봅니다. 스크린샷은 AAPL, MSFT, NVDA의 실제 데이터(실시간 시세와 SEC EDGAR)로 찍었으며, 터미널 스크린샷은 출력의 주요 부분을 보여 줍니다.

### 관심 종목을 만들고 실적 발표일 채우기

```bash
augur watchlist add AAPL
augur watchlist add MSFT
augur watchlist add NVDA
augur earnings --backfill
```

관심 종목 목록이 실적 사이클을 이끕니다: `augur earnings`, `augur cycle`, 대시보드 Earnings Queue가 모두 여기서 티커를 읽습니다.

<img src="docs/images/screenshots/v15/earnings-backfill.png" alt="augur --lang en earnings --backfill" width="100%">

`augur earnings --backfill`은 관심 종목 각 티커의 과거 실적 발표일을 SEC 8-K 공시(Item 2.02, 영업 실적)에서 읽은 뒤, 최근 발표 주기로 다음 날짜를 추정하여 `estimated`로 표시하며 확정으로 표시하지 않습니다. 실적 캘린더에 직접 입력한 항목은 유지됩니다. 네트워크 연결과 `AUGUR_EDGAR_CONTACT_EMAIL`이 필요하며, `-t AAPL`로 한 티커만 처리할 수 있습니다.

### 명령 하나로 실적 사이클 보기

<img src="docs/images/screenshots/v15/cycle.png" alt="augur --lang en cycle --days 120" width="100%">

향후 N일(기본 30일, `--days`로 변경) 안에 실적을 발표하는 관심 종목마다 `augur cycle`은 자료집이 준비되었는지, 자료집 내용, 최근 두 실행 사이에 바뀐 것과 투자 논지의 변화를 보여 주고, 마지막에 `ready X/Y`와 티커별 다음 단계를 표시합니다. 저장된 로컬 상태만 읽으며 네트워크 호출을 하지 않습니다. 빠진 것이 있으면 그 사실과 그것을 채우는 명령을 알려 줍니다.

v15.1부터 리서치 루프를 CLI만으로 끝낼 수 있습니다: `augur records guidance add`(이전 경영진 가이던스, `cycle` 준비 완료에 필요), `augur records thesis add`, `augur records questions add|answer`, `augur records decisions record`. 실행에는 주장 ID도 기록됩니다. [docs/ko/RESEARCH_LOOP.md](docs/ko/RESEARCH_LOOP.md) 참고.

### 리서치 결과물

`augur dossier AAPL`은 실적 전 도시에를, `augur report from-run AAPL`은 최신 실행으로 리서치 보고서를 만들고, `augur skill run`은 내장 리서치 Skill을 실행합니다. 아래 스크린샷은 모두 2026-12-17의 v15 실행(영어 출력)이며, 긴 출력을 줄인 곳은 이미지 안에 기울임꼴로 표시했습니다.

<img src="docs/images/screenshots/v15/skill-earnings-prep.png" alt="augur --lang en skill run earnings-prep AAPL" width="100%">

`augur skill run earnings-prep AAPL`: 18인 마스터 전원의 합의를 보여 주며, 각 의견 차이는 근거 ID를 인용하고, 뒷받침하는 근거가 없는 의견 차이는 "evidence gap"으로 표시하며, 이전 실행과 비교합니다. 다음 실적 발표일은 로컬 실적 캘린더에서 가져와 `confirmed` 또는 `estimated`로 표시하고, 캘린더에 항목이 없으면 그렇다고 알립니다. 실행 전에 러너는 각 단계가 쓰는 모든 기능, 네트워크 도메인, 로컬 리소스가 매니페스트에 선언되어 있는지 확인하며, 하나라도 실패하면 시작을 거부합니다. 매 실행은 RunBundle로 저장됩니다.

<img src="docs/images/screenshots/v15/skill-filing-delta.png" alt="augur --lang en skill run filing-delta AAPL" width="100%">

`augur skill run filing-delta AAPL`: 최근 두 건의 10-K에서 XBRL 데이터를 가져와 5% 이상 바뀐 항목을 나열합니다. 금액은 B / M / T, 비율은 %로 표시하고, 변경 원장 항목은 `FY2026`처럼 회계연도로 표기합니다(v15). 다른 내장 Skill은 `debt-covenant-review`(레버리지와 이자보상)와 `insider-cluster-review`(Form 4 내부자 집중 거래)입니다. [Skill 가이드](docs/skills-guide.md)를 참고하세요.

<img src="docs/images/screenshots/v15/research-report.png" alt="augur --lang en report from-run AAPL" width="100%">

`augur report from-run AAPL`(`augur workflow AAPL`로 실행을 저장한 뒤): 강세/약세 투표, 마스터들의 의견이 갈리는 차원(각각 근거 ID를 인용하고 이를 판가름할 사실을 명시), 합의하는 지점, 근거가 부족한 의견 차이, 그리고 실행 ID, 코드 버전, 단계 상태, 근거 커버리지를 보여 줍니다.

<img src="docs/images/screenshots/v15/risk-review.png" alt="augur --lang en risk-review AAPL --limit 3" width="100%">

`augur risk-review AAPL`: 최근 두 건의 10-K 위험 요인 장을 비교해 신규, 삭제, 수정, 표현이 강해진 위험을 나열합니다. 고쳐 쓴 위험은 "수정"에 한 번만 나오고 작년 문장과의 유사도가 붙습니다. AAPL 2026-11-03과 2025-10-31의 10-K: 28건, 신규 1, 수정 20. v15부터 심각도를 다시 보정했고(존속에 관한 표현만 critical), 표시 라벨은 `--lang`을 따릅니다. 위험 문장은 제출 서류에서 인용한 것입니다.

<img src="docs/images/screenshots/v15/eval-personas.png" alt="augur --lang en eval personas AAPL" width="100%">

`augur eval personas AAPL`: `augur backtest`가 생성한 기록을 사용하여 마스터를 한 명씩 빼 보며 합의 IC가 좋아지는지 나빠지는지 확인하고, 점수가 전혀 바뀌지 않아 정보가 없는 마스터를 나열합니다. 선행 수익률이 날마다 겹치므로 신뢰 구간은 낙관적입니다. 가중치가 아니라 선별 도구로 다루세요. `augur eval factors`는 각 마스터의 점수를 팩터로 보고 IC와 t 검정을 제공합니다.

---

## 🎭 18인의 투자 마스터

각 마스터는 공개된 투자 철학을 규칙으로 구현한 것이며, 가치, 성장, 매크로, 중국 시장을 아우릅니다. 추론과 발견 사항은 기본적으로 중국어이며, `augur --lang en` 또는 `AUGUR_LANG=en`을 쓰면 영어입니다(v14.2부터).

| 학파 | 마스터 |
|------|------|
| 🏦 고전 가치 | Warren Buffett · Benjamin Graham · Charlie Munger · Philip Fisher |
| 🚀 성장과 혁신 | Peter Lynch · Cathie Wood · Peter Thiel · Leopold Aschenbrenner |
| 🌍 매크로와 사이클 | Ray Dalio · George Soros · Howard Marks · ARPS (crypto / gold) |
| 🇨🇳 중국 가치 | Duan Yongping · Zhang Lei · Li Lu · Dan Bin · Dayu |
| ⚙️ 특수 전략 | Serenity (AI 연산 공급망) |

합의 엔진은 각 마스터를 신뢰도, 데이터 커버리지, 섹터 관련성으로 가중하며(v15부터 업종 가중치는 한 번만 반영되고, 내장 배수는 섹터별 평균 1), 합의 점수, 신뢰도, 시그널(점수 ≥ 7 강세, ≤ 4 약세), 포지션 크기를 반환합니다: `min(20%, edge × confidence × 0.5)`, edge = (score − 5) / 5이며 강세인 기업에만 적용되므로 0이거나 대략 14–20%입니다(v15 이전에는 "Kelly 크기"라고 불렀지만 Kelly 비율이었던 적은 없습니다). `augur list-personas`는 모든 마스터 ID를 나열합니다.

<img src="docs/images/screenshots/v15/personas.png" alt="대시보드 마스터 페이지(영어 UI)" width="100%">

대시보드 마스터 페이지(`/personas`, 영어 UI, 2026-12-17): 두 마스터를 비교하고 학파별로 거를 수 있으며, 카드에는 마스터의 철학이 나옵니다.

---

## 📊 대시보드

`augur serve --open`은 서버를 시작하고 http://localhost:8000을 엽니다. 사이드바는 Research, Investors, Tools, System의 네 그룹으로 나뉩니다.

UI는 중국어, 영어, 일본어, 한국어를 지원합니다(v15.1에서 일본어·한국어 완성). 일본어와 한국어 홈 화면:

<img src="docs/images/screenshots/v15/dashboard-home-ja.png" alt="대시보드 홈(일본어 UI)" width="49%"> <img src="docs/images/screenshots/v15/dashboard-home-ko.png" alt="대시보드 홈(한국어 UI)" width="49%">

| 페이지 | 경로 | 기능 |
|---|---|---|
| Home | `/` | 시장 데이터와 마스터 개요 |
| Stock analysis | `/stocks` | 티커를 입력하면 18인의 마스터 전원이 분석. ETF에는 ETF 개요 카드 |
| Personas / Committee / Debate / Compare | `/personas` · `/committee` · `/debate` · `/compare` | 전체 마스터, 사전 설정 위원회, 다회차 토론, 5축 레이더 |
| Earnings Queue / Scorecard | `/earnings` · `/scorecard` | 실적 이벤트와 자료집의 빠진 항목, 실적 발표 후 점수표 |
| Thesis Journal / Research Inbox | `/thesis` · `/inbox` | 투자 논지, 반증 조건, 의사결정 로그. 대기 중인 이벤트 |
| Valuation Lab | `/valuation` | 2단계 DCF와 민감도 표 |
| Time Machine | `/timemachine` | 과거의 하루로 돌아가기: 당시 알려진 데이터에 오늘의 규칙 적용, 이후 수익률, 월별 합의 띠(v15) |
| Backtest | `/backtest` | 재현 시그널의 IC 순위표. 합의 추종 대 바이앤홀드의 자산 곡선과 지표(v14.3). 시그널 규칙 드롭다운(v14.4). 자산 곡선은 최신 일자까지 이어지며 IC 구간과 손익 구간을 따로 표시(v14.5) |
| History / Portfolio / Watchlist / Settings | `/history` · `/portfolio` · `/watchlist` · `/settings` | 실행 이력, 포트폴리오와 리스크, 예약 분석, 레이아웃과 마스터 부분 집합 |

<img src="docs/images/screenshots/v15/dashboard-home.png" alt="대시보드 홈(영어 UI), 사이드바에 타임머신" width="100%">

<details>
<summary>스크린샷 더 보기: Earnings Queue, Scorecard, Thesis Journal, Valuation Lab</summary>

<img src="docs/images/screenshots/v15/dashboard-earnings-queue.png" alt="실적 대기열 페이지" width="100%">

`/earnings`: Earnings Queue는 `augur earnings`와 같은 관심 종목 목록과 실적 캘린더를 읽습니다. 티커마다 아직 빠진 자료집 항목과 각각을 채우는 명령을 나열하며, 추정 날짜는 `estimated`로 표시합니다.

<img src="docs/images/screenshots/v15/dashboard-scorecard.png" alt="실적 후 스코어카드 페이지" width="100%">

`/scorecard`: 실적 발표 후 점수표는 실적 발표 전후 실행이 어떤 리서치 질문에 답했는지 확인합니다. 데이터가 없으면 `unavailable`과 이유를 표시합니다. 대시보드에는 아직 발표 전/후 실행 쌍을 저장할 곳이 없어 완전한 점수표를 만들 수 없으며, 명령줄의 `augur scorecard`로는 만들 수 있습니다.

<img src="docs/images/screenshots/v15/dashboard-thesis-journal.png" alt="Thesis Journal 페이지" width="100%">

`/thesis`: 투자 논지의 촉매, 리스크, 반증 조건을 기록하며, 미해결 리서치 질문과 의사결정 로그가 옆에 표시됩니다. 리서치 질문은 로컬에 저장되며 `augur dossier`도 이를 읽습니다. 스크린샷의 내용은 직접 입력한 예시입니다.

<img src="docs/images/screenshots/v15/dashboard-valuation-lab.png" alt="밸류에이션 랩 페이지" width="100%">

`/valuation`: 입력을 고치면 다시 계산하는 2단계 DCF(기본은 FCFE: 레버드 FCF를 자기자본비용으로 할인, `augur valuation`과 동일. FCFF로 전환 가능)로, 강세, 기본, 약세 시나리오와 확률 가중 적정 가치, 그 아래에 할인율 × 영구 성장률 민감도 표가 있습니다. 스크린샷의 파라미터는 예시 입력입니다.

</details>

---

## 🔌 Claude / Agent 연동

MCP 서버는 15개 도구(내장 스킬을 실행하는 `augur_run_skill`과 v15 타임머신 `augur_timemachine` 포함), 7개 리서치 프롬프트, 5종의 읽기 전용 리소스(`augur://evidence/{id}`, `augur://runs/{id}`, `augur://thesis/{id}`, `augur://decisions/{id}`, `augur://ledger/{ticker}/{quarter}`)를 제공합니다. `mcp` 1.x와 2.x 모두에서 실제 stdio 세션으로 테스트합니다.

```bash
pip install -e ".[data,mcp]"
claude mcp add augur -- augur-mcp   # Claude Code: stdio MCP 서버로 등록
```

Claude Desktop 설정:

```json
{
  "mcpServers": {
    "augur": { "command": "augur-mcp", "env": { "AUGUR_EDGAR_CONTACT_EMAIL": "you@example.com" } }
  }
}
```

analyze, consensus, debate, committee 도구는 `asset_type`(`equity` / `etf` / `fund`, 비워 두면 자동 감지)을 받습니다. Hermes / OpenClaw 스킬 팩(`src/skills/`, [docs/en/hermes-setup-guide.md](docs/en/hermes-setup-guide.md) 참고)과 Telegram, Slack, Lark/Feishu, WeChat 봇도 있습니다. 전체 가이드: [docs/en/agent-integration-guide.md](docs/en/agent-integration-guide.md).

<details>
<summary><b>MCP 도구 15개</b></summary>

| 도구 | 하는 일 |
|---|---|
| `augur_analyze` | 18명의 마스터가 주식, ETF, 지수, 암호화폐를 분석(`lang`, `asset_type`) |
| `augur_consensus` | 가중 컨센서스: 점수, 확신도, 시그널, 포지션 크기. 데이터가 없으면 WITHHELD |
| `augur_debate` | 강세와 약세 토론 |
| `augur_committee` | 프리셋 또는 선택한 마스터로 구성한 투자 위원회 |
| `augur_fetch` | 시세, 펀더멘털, ETF 개요. 빠진 항목은 `n/a` |
| `augur_sentiment` | 뉴스와 커뮤니티 심리. 데이터가 없으면 점수는 비어 있고 임시 값을 넣지 않음 |
| `augur_workflow` | 여러 단계 분석 후 RunBundle 저장 |
| `augur_timemachine` | 타임머신: 과거 어느 날의 판단과 이후 수익(v15) |
| `augur_run_skill` | 내장 리서치 Skill 실행(실행 전 권한 확인) |
| `augur_list_personas` | 전체 마스터 목록 |
| `augur_create_persona` | YAML로 사용자 정의 마스터 생성 |
| `augur_workspace_get` / `augur_workspace_set` / `augur_workspace_profiles` | 워크스페이스 설정과 프로필 읽기·쓰기 |
| `augur_configure` | 지원 중단(호환을 위해 유지) |

</details>

---

## 📎 참고

아래 접힌 블록이 전체 참고 자료입니다: 명령, 종료 코드, 업그레이드 안내, 기능 성숙도.

<details>
<summary><b>전체 명령(최상위 명령 39개)</b></summary>

```bash
# 분석
augur analyze AAPL [--persona buffett] [--json]  # v15: --json 형식은 {ticker, lang, asset_type, data_source, consensus_withheld, agents}
augur --lang en analyze AAPL                    # 모든 명령: 분석 텍스트를 영어로(또는 AUGUR_LANG=en)
augur consensus SPY · augur fetch 510300.SS · augur report SPY   # ETF도 지원
augur workflow TSLA --steps fetch,analyze,consensus,committee,debate,sentiment
augur committee NVDA --agents buffett,munger,dalio
augur batch AAPL MSFT NVDA                      # 티커별 합의. 데이터가 있는 티커가 하나도 없으면 종료 코드 3
augur timemachine AAPL --date 2024-12-02 [--compare 2025-12-01] [--json]   # v15 타임머신

# 리서치 결과물
augur report from-run AAPL [--format json]      # 합의 + 의견 차이 지도 + 출처와 시점
augur export AAPL --format md|json|evidence-pack|pdf [-o PATH] [--run-id ...]
augur records verify-pack pack.zip              # 근거 팩의 모든 파일 SHA-256 검증
augur dossier AAPL                              # 실적 발표 전 자료집
augur valuation AAPL [--fcf 100e9 --shares 15e9 --growth 0.08 --discount-rate 0.10] [--method fcfe|fcff]  # 기본은 FCFE. --method fcff에는 언레버드 --fcf 필요
augur risk-review AAPL                          # 최근 두 10-K 사이의 리스크 요인 변화
augur records ledger AAPL                       # 최근 두 실행 사이에 바뀐 것
augur thesis-delta AAPL                         # 활성 투자 논지를 최근 두 실행과 대조(오프라인)
augur scorecard AAPL [--pre RUN --post RUN]     # 실적 발표 후 점수표
augur cycle [--days 30] [--format markdown]     # 관심 종목 실적 사이클
augur filing-delta AAPL --new filing_new.json --prev filing_prev.json   # JSON 스냅샷 2개(형식은 --help 참고). SEC 10-K에는 augur skill run filing-delta 사용

# 내장 리서치 스킬(실행 전 권한 확인, 결과는 RunBundle로 저장)
augur skill list · augur skill show filing-delta
augur skill run earnings-prep|filing-delta|debt-covenant-review|insider-cluster-review AAPL

# 평가(augur backtest가 생성한 기록 사용)
augur backtest MSFT --days 365 [--demo]        # IC + 합의 추종 대 바이앤홀드의 수익률, 낙폭, Sharpe
augur backtest MSFT --cost-bps 10 --bearish short --risk-free 0.04 [--agents] [--json]
augur backtest MSFT --rule mean_score           # 포지션 규칙: majority(기본) / mean_score / net_vote / agreement(v14.4 연구: 어느 것도 바이앤홀드를 이기지 못함)
augur eval ic
augur eval personas AAPL [--horizon 20]         # 합의 IC, 적중률, 마스터별 leave-one-out 기여도
augur eval factors AAPL                         # 각 마스터 점수를 팩터로: IC, t 통계량, p 값

# 리서치 기록
augur records decisions list|resolve|report     # 의사결정 결과와 승률
augur records thesis add|list|status · augur records questions add|answer|list   # v15.1: CLI로 논지와 리서치 질문 기록
augur records decisions record AAPL hold [--reasoning ...]   # v15.1: CLI로 의사결정 기록
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9   # v15.1: 이전 가이던스(cycle 준비 완료에 필요)
augur records comments add|list|resolve         # 실행, 투자 논지, 의사결정, 근거에 대한 코멘트
augur records citations report|list|accept|reject|fixed   # 인용 정정 대기열
augur records audit [--action ...]              # 감사 로그
augur records prune-funds [--apply]             # v14 이전 ETF 예측을 학습 기록에서 제거(기본은 시험 실행)

# 데이터
augur fetch AAPL · augur sentiment AAPL · augur insider AAPL · augur doctor
augur earnings --days 30 · augur earnings --backfill

# 모니터링과 서비스
augur watchlist add AAPL · augur watchlist show · augur watchlist watch AAPL NVDA --interval 60
augur cron run · augur cron start
augur serve [--port 8000] · augur mcp-server · augur skill profiles · augur skill compat
```

`augur --help`는 최상위 명령 39개를 모두 나열합니다(v15에서 `timemachine` 추가. pip 설치에서는 `augur update`가 숨겨져 38개). v12.2부터 관련 명령은 그룹으로 묶여 있습니다(`watchlist` / `cron` / `report` / `records` / `eval` / `skill`). 예전의 평면 이름(`watchlist-add`, `research-report`, `ic-report`, `ledger` 등)도 v15에서 계속 동작하며, stderr에 새 표기와 함께 지원 중단 안내를 한 줄 출력합니다. `augur report AAPL`은 `augur report run AAPL`과 같습니다. v15.1에서 추가된 `records thesis|questions|guidance`와 `records decisions record`는 하위 명령이며, 최상위 명령은 그대로 39개입니다.

<img src="docs/images/screenshots/v15/cli-help.png" alt="augur --help" width="100%">

</details>

<details>
<summary><b>종료 코드</b></summary>

| 코드 | 의미 |
|---|---|
| 0 | 정상 |
| 1 | 오류: 잘못된 인자, 지정한 대상 없음(예: 저장된 실행이 없음), 의존성 누락 |
| 2 | 사용법 오류(click) |
| 3 | 데이터 없음 / 결론 없음: 시장 데이터를 못 가져옴, 적용되는 마스터가 없음, `augur batch` 전부 데이터 없음, 비교할 투자 논지가 없음 등 |

`--json`일 때도 stdout은 파싱 가능한 JSON이며 `consensus_withheld`를 포함합니다. [docs/NO_DATA.md](docs/NO_DATA.md)를 참고하세요.

</details>

<details>
<summary><b>v15.0에서 v15.1로 업그레이드</b></summary>

기본 점수는 바뀌지 않습니다. 주의할 변경 사항(전체 마이그레이션 표는 [CHANGELOG](CHANGELOG.md)):

| 변경 | 영향과 할 일 |
|---|---|
| WebSocket `/ws/*`가 `Origin` 확인 | **리버스 프록시 사용자 필독**: nginx의 `location /`와 `location /ws/` 두 곳 모두 `proxy_set_header Host $http_host;`([docs/self-hosted-guide.md](docs/self-hosted-guide.md)). 없으면 실시간 분석과 작업 공간 동기화가 거부됩니다 |
| 설정 GET이 토큰, 웹훅, API 키를 반환하지 않음 | `{"set": true, "last4": …}`를 반환. 스크립트는 `<데이터 디렉터리>/notifications.yaml`이나 `/api/config/export?include_secrets=1`을 읽음. 쓰기는 병합 |
| `AUGUR_CORS_ORIGINS=""` | 이제 교차 출처를 전혀 허용하지 않음. 기본값(로컬 출처)으로 돌리려면 변수를 삭제 |
| 타임머신: A주·홍콩 개별 주식은 기술적 지표 절반 패널, 기권한 마스터는 `signal: "abstain"` | `coverage`로 판단하고 `"abstain"`은 투표하지 않은 것으로 처리 |
| 타임머신: 미국 외 상장 종목과 지수는 미국 시장 국면을 쓰지 않음, `^HSI` 벤치마크는 2800.HK | `regime`은 `null`, `regime_not_applied`는 `true`. 점수 변화 없음 |
| 10-K를 미국 달러 외 통화로 제출하는 기업(예: Imperial Oil, 캐나다 달러) | 금액과 주당 항목은 데이터 소스의 환산 값을 쓰므로 점수가 바뀜. 달러로 제출하는 기업은 변화 없음 |
| 실행에 주장 ID 기록 | `records citations report` / `comments add claim`이 ID를 확인. v15.1 이전 실행은 그대로 받아들임 |

</details>

<details>
<summary><b>v14.5에서 v15.0으로 업그레이드</b></summary>

메이저 릴리스입니다: **기본 점수가 달라집니다**. 새 명령 `augur timemachine`이 추가되었습니다. 주의할 변경 사항(전체 마이그레이션 표는 [CHANGELOG](CHANGELOG.md)에 있음):

| 변경 | 영향과 대응 |
|---|---|
| 시그널이 합의 점수를 따름(≥ 7 강세, ≤ 4 약세). 업종 가중치는 한 번만 반영 | 기본 점수와 시그널이 바뀜(KO 7.12 강세 → 6.45 중립, 600519.SS 7.38 강세 → 6.96 중립, 0700.HK 7.39 → 7.13). 저장된 점수와 비교하기 전에 다시 실행 |
| "Kelly 크기"를 "포지션 크기"로 개명, 1% 하한 제거 | `position_pct` / `position_fraction`을 읽을 것. `kelly_pct`, `kelly_fraction`, `withheld_kelly_text`는 지원 중단된 별칭이며 v16에서 제거 |
| `analyze --json` 봉투 형식 통일 | 이제 `{ticker, lang, asset_type, data_source, consensus_withheld, agents}`. 마스터는 `.agents`에서 읽을 것. `consensus --json`에는 항상 `consensus_withheld`가 있음 |
| `POST /api/batch/analyze`가 이제 분석을 수행 | 예전의 조회 전용 동작은 `POST /api/batch/fetch` 사용. `augur batch`는 합의를 실행하며 데이터가 있는 티커가 없으면 종료 코드 3 |
| 종료 코드 통일 | 3 = 데이터 없음 / 결론 낼 것 없음, 1 = 오류(지정한 대상이 존재하지 않는 경우 포함) |
| 백테스트 API에서 `win_rate` 별칭과 `strategy=` 제거. `MarketContext`에서 `bb_*`와 `stoch_d` 제거 | `metrics.avg_master_hit_rate`를 읽을 것. `rule=` 사용 |
| DCF 기본값이 FCFE. `--net-debt`는 `--method fcff`와 함께만 | 적정 가치가 바뀜(AAPL 예: $122.47 → $125.07). 예전 기준은 언레버드 FCF와 함께 `--method fcff` 사용 |
| `augur portfolio --weights`는 현재 보유 비중을 의미. `--days` 제거 | 스크립트에서 `--days` 삭제 |
| `/api/optimize`는 날짜로 정렬하고 데이터 없는 티커를 제외 | `tickers`에는 최적화된 티커만. 새 필드 `requested_tickers`, `no_data`, `common_days`. 공통 일수가 20일 미만이면 422 |
| 심리: 데이터가 없으면 `overall_score`는 `null`. `x_score` 제거 | `null` 처리. 모의 데이터는 `--demo` 사용 |
| Stooq 폐기 | 할 일 없음(엔드포인트가 이미 404를 반환하고 있었음) |
| filing-delta / 변경 원장이 연차 공시를 `FY<year>`로 표기. risk-review 심각도 재보정 | 항목 id와 심각도가 바뀜. 저장된 결과는 다시 실행 |
| IC는 score − 5 사용. 예전 IC / OOS 파일은 낡은 것. 함께 배포되던 `rolling_ic.json` 제거 | 필요하면 `augur eval`로 다시 생성 |

</details>

<details>
<summary><b>이전 업그레이드 안내(v13 → v14.5)</b></summary>

### v14.4에서 v14.5로

명령 사용법은 같으며, `augur portfolio`에 `--capital`이 추가되었습니다. 주의할 변경 사항:

| 변경 | 영향과 대응 |
|---|---|
| 데이터가 없으면 결론도 없음, **종료 코드 3** | 모든 제공자가 실패하거나 시세만 있으면 `analyze` / `consensus` / `report` / `fetch` / `committee`가 `WITHHELD (no data)`를 표시하고 3으로 종료. 0 / 0 아님만 확인하는 스크립트는 3을 따로 처리해야 함. API에 `consensus_withheld`, `withheld_code`, `withheld_reason`, `data_error`가 추가되고, `data_source`는 실제 제공자(아무것도 데이터를 제공하지 않으면 `none`). [docs/NO_DATA.md](docs/NO_DATA.md) 참고 |
| 백테스트 손익이 최신 일자까지 이어짐 | 기본 `majority`를 포함해 모든 티커의 손익 수치가 바뀜. IC 구간은 그대로. API에 `ic_window`, `pnl_window`, `metrics.avg_master_hit_rate` 추가. `win_rate`는 지원 중단된 별칭이고 `strategy=`는 받기만 하고 무시. A주와 홍콩은 242 / 247일로 연율화 |
| 합의를 마스터 id 순으로 정렬. Dalio가 실제 %K를 읽음. 여러 마스터의 발견 사항 재작성 | 일부 합의 점수, 발견 사항 순서, Dalio의 점수가 v14.4와 다름. 저장된 점수와 비교할 때 유의 |
| 티커 정규화 | `600519`는 `600519.SS`로, `00700.HK`는 `0700.HK`로 기록. 이력과 학습은 정규화된 티커를 사용 |
| 예시 YAML 페르소나를 `personas/examples/`로 이동 | 함께 배포되던 `personas/custom/da-yu.yaml` / `thiel.yaml`에 의존했다면 더 이상 자동 로드되지 않음. `personas/custom/`으로 다시 복사할 때는 내장 마스터와 겹치지 않는 `agent_id`를 지정 |
| 루프백 클라이언트는 `/api`에서 속도 제한 없음 | 리버스 프록시를 거친 요청은 여전히 제한됨. 로컬 클라이언트도 제한하려면 `AUGUR_RATE_LIMIT_LOOPBACK=1` 설정 |
| `risk-review`의 단어 단위 범주와 두 해 정렬 | 리스크 범주 레이블의 약 18%가 바뀜. JSON에 `segmentation_mode` 등 관련 필드 추가. 예전 결과를 저장한 스크립트는 다시 실행 |

### v14.3에서 v14.4로

명령 사용법은 같으며, `augur backtest`에 `--rule`이 추가되었습니다. 주의할 변경 사항:

| 변경 | 영향과 대응 |
|---|---|
| 기본 백테스트 규칙은 그대로 | `majority`는 v14.3과 같은 수치. `--rule`을 쓸 때만 결과가 다름 |
| CLI 백테스트가 별도의 `Consensus IC (20d):` 줄을 더 이상 출력하지 않음 | 그 위의 IC 요약에 합의 IC가 나옴. 그 줄을 읽던 스크립트는 `--json` 사용 |
| `/api/backtest/run`의 `summary`가 언어를 따름 | `?lang=en`, 영어 UI cookie, `AUGUR_LANG=en`이면 영어. 응답에 `lang`과 `metrics.avg_position` 추가. `pnl`에 `rule`과, 전신 법인을 쓴 경우 `sec_entity` 추가 |
| `risk-review`가 공시 서식에서 리스크 제목을 읽음 | 리스크 수가 다시 바뀜(예: MSFT 21 → 26, JPM 61 → 43). 예전 결과를 저장한 스크립트는 다시 실행 |
| XOM이 전신 SEC 법인으로 해석됨 | XOM에 다시 펀더멘털, 재현, risk-review가 생기고, 출력에 제출 법인 이름이 표시됨 |

### v14.2에서 v14.3으로

명령 사용법은 같으며, `augur backtest`에 옵션만 추가되었습니다. 주의할 변경 사항:

| 변경 | 영향과 대응 |
|---|---|
| 백테스트 수익률, 낙폭, Sharpe를 모의 매매로 측정 | 백테스트 페이지와 `/api/backtest/run`의 `metrics`가 더 이상 `null`이 아님(시그널이 전혀 없을 때는 예외). 전체 결과는 `pnl`에 비율로 들어 있음 |
| 기권한 마스터가 더 이상 중립 5.0 백테스트 기록을 남기지 않음 | ETF와 자주 기권하는 마스터의 기록 수, IC, `augur eval` 입력이 바뀜. 예전 수치와 비교하기 전에 다시 실행 |
| Dayu의 일간 변동 임계값을 비율로 읽음(2% / 5% / 10% / 20%) | 2% 넘게 움직인 날에는 Dayu의 점수가 바뀌므로 실시간 합의가 약간 달라질 수 있음 |
| `risk-review`가 Item 1A 위치를 새로 찾음 | NVDA, MSFT, JPM 등의 리스크 수가 전과 다름. 예전 결과를 저장한 스크립트는 다시 실행 |
| 봇 텍스트를 영어로 할 수 있음 | 기본은 여전히 중국어. `AUGUR_<BOT>_LANG=en`은 봇 자체 텍스트만 전환하며, webhook / cron 모드에서 마스터 분석은 `AUGUR_LANG`을 따름. 전부 영어로 하려면 `AUGUR_LANG=en` 설정 |
| 대시보드가 `augur_lang` cookie를 기록 | UI 언어를 바꾼 뒤 한 번 새로고침하면 서버 렌더링 텍스트가 따라옴 |

### v14.1에서 v14.2로

명령 사용법은 같으며, `--lang` / `AUGUR_LANG`이 없으면 분석 텍스트도 그대로입니다. 주의할 변경 사항:

| 변경 | 영향과 대응 |
|---|---|
| 실시간 데이터에서 `change_pct`가 채워짐(비율, 전에는 항상 0) | 실시간 실행에서 Dayu의 데이터 커버리지가 0.7에서 1.0으로 올라 실시간 합의에서 비중이 약간 커짐. `augur watchlist watch`가 실제 일간 변동을 표시 |
| `risk-review`가 문구가 바뀐 리스크를 짝지음 | `unchanged_risks`는 이제 텍스트 유사도 ≥ 0.95인 리스크만 셈. 문구가 바뀐 것은 새 `modified_risks`에 들어감 |
| ETF 프리미엄 이력과 총수익률 | ETF 프로필의 `source`가 `yfinance+sina+eastmoney`일 수 있음. A주 ETF 조회는 Eastmoney 요청을 최대 3회(6시간 캐시), 미국 / 홍콩 펀드 조회는 Yahoo 요청을 1회 더 보냄 |
| v14 이전의 ETF 학습 기록 | 선택: `augur records prune-funds`가 제거할 대상을 보여 줌. 대시보드와 cron을 멈춘 뒤 `--apply`를 붙임(먼저 파일을 백업함) |

### v14.0에서 v14.1로

명령 사용법은 같습니다. 주의할 변경 사항:

| 변경 | 영향과 대응 |
|---|---|
| ETF가 실제 펀드 합의를 받음 | 대부분의 ETF에 이제 시그널과 점수가 있음(포지션 크기 없음). 출력을 파싱하는 스크립트는 WITHHELD를 가정하지 말 것. 관심 종목 모니터링과 `augur cron` 알림이 ETF에서 발생할 수 있음. 보류된 합의는 알림을 내지 않음 |
| ATR이 true range를 사용하고 임계값 재보정 | Munger(>3% → >5.75%)와 Dalio(<2 / >5 → <3.75 / >9.25)의 점수가 개별 티커에서 바뀜. 전체 발동 비율은 같음. [ATR 재보정 노트](docs/research/ATR_RECALIBRATION_2026-11.md)(중국어) 참고 |
| 백테스트가 실제 운영과 같은 기술적 지표 필드를 사용 | 백테스트와 국면별 IC 수치가 이전 버전과 다름. 버전 간 비교를 한다면 기준선을 다시 실행 |
| 장 마감 후 예측은 다음 거래일 종가에 진입 | 새로 기록되는 학습 기록에만 영향 |

### v13에서 v14로

명령 사용법은 같지만 일부 점수와 출력이 바뀝니다:

| 변경 | 영향과 대응 |
|---|---|
| RSI가 Wilder 평활화를 사용 | arps, dalio, marks, munger, soros, serenity, dayu, 사용자 정의 `da-yu.yaml`의 점수가 바뀌며, RSI가 30 / 70 근처인 티커에서 가장 두드러짐. 저장된 v13 점수와 비교할 때 유의 |
| Dayu의 변동성 규칙이 이제 발동 | v13 대비 포지션 리스크 팩터의 변화: 20일 변동성 15% 미만은 그대로, 15–25% −1, 25–40% −2, 40–60% −3, 60% 초과 −4. 이 팩터는 Dayu 점수의 20% |
| 미국 달러 이외 통화로 상장된 종목의 금액은 USD | 홍콩과 A주 상장 종목, 그리고 재무 데이터가 USD가 아닌 모든 종목(일부 ADR 등): `market_cap`, `fcf`, `revenue` 등은 USD 10억 단위. 가격은 거래 통화 그대로. 코드에서 `MarketContext`를 읽는다면 단위에 유의 |
| 커뮤니케이션 서비스를 기술주로 셈 | GOOGL, META, Tencent 등에서 Thiel과 합의 엔진의 섹터 가중이 바뀜 |
| 중립 합의의 포지션 크기는 0 | 예전에는 `analyze`가 0.6% 같은 작은 크기를 표시했음 |
| ETF는 더 이상 18인 마스터 합의를 받지 않음 | ETF 개요, 건전성 체크리스트, 적용되는 마스터의 판독을 받음. v14.0에서 합의는 WITHHELD(v14.1부터는 적용되는 마스터 4인이 펀드 합의를 냄). 펀드의 `pe` / `pb`는 0이며, 구성 종목 기준 값은 `etf` dict에 있음. ETF를 주식처럼 분석한 결과를 재사용하지 말 것 |
| `--json`의 진행 상황은 stderr로 | stdout에는 JSON만. stdout에서 진행 텍스트를 파싱하던 스크립트는 stderr를 읽을 것 |
| `[llm]`이 더 이상 `anthropic`을 설치하지 않음. MCP `augur_configure` 지원 중단 | 코드에서 쓰는 곳이 없었음. 자체 코드에 필요하면 `anthropic`을 직접 설치 |
| 대시보드 백테스트 API가 수익률, 낙폭, Sharpe에 `null`을 반환 | 예전에는 측정이 아니라 적중률에서 유도한 값이었음 |

학습 데이터 스키마는 2로 유지되며 초기화되지 않습니다. 예전 RSI로 기록된 대기 중인 예측은 평소처럼 확정됩니다. v14 이전에 ETF를 분석하면서 쓴 학습 기록은 그대로 남아 해당 마스터의 정확도에 약간의 잡음을 더합니다. v14.2부터 `augur records prune-funds`로 제거할 수 있습니다.

### 그 이전 버전에서

각 버전의 마이그레이션을 차례로 적용하세요. 주요 사항:

- **v13**: Python 3.10+ 필요. 제품 진입점이 없는 모듈 다섯 개가 `augur.experimental.<same name>`으로 이동(예: `augur.accounting` → `augur.experimental.accounting`). 재내보내기 모듈 `augur.coordinator`, `augur.skill_spec`, `augur.mcp_entry`는 제거.
- **v12**: 학습된 가중치 파일이 스키마 2로 바뀌었고, v11이 기록한 결과는 처음 로드할 때 폐기됩니다(대기 중인 예측은 유지). 명령이 그룹으로 묶였으며, 예전 평면 이름도 계속 동작합니다.
- **v11**: [docs/RELEASE_NOTES_v11.md](docs/RELEASE_NOTES_v11.md)를 참고하세요. `Optional` 보유 지분 필드, 기본으로 꺼진 동적 가중치, 기본 `127.0.0.1` 바인딩 등을 다룹니다.

모든 버전의 자세한 내용은 [CHANGELOG.md](CHANGELOG.md)에 있습니다.

</details>

<details>
<summary><b>v14.x의 기타 기능 설명</b></summary>

v14.5의 그 밖의 변경:

- **백테스트 손익이 최신 일자까지 이어집니다**: v14.4는 60일 선행 수익률을 위한 여유를 두려고 재현 전체를 최신 봉보다 60거래일 앞에서 잘랐기 때문에, 손익 시뮬레이션이 약 3개월 전에 멈췄습니다. 이제 IC 구간은 그대로이고, 손익 구간은 최신 일자까지 최근 `--days`개의 시그널을 사용합니다. 두 구간 모두 출력되며, `--days`는 거래일 기준이고, 연율화는 시장별입니다(미국 252, A주 242, 홍콩 247). **따라서 모든 백테스트 손익 수치가 바뀌었습니다.** 새 수치는 아래 [백테스트](#-백테스트-정직한-결과)에 있습니다. 백테스트 페이지는 최근 50개 시그널을 보여 주고, "Win Rate" 카드는 "Avg. master hit rate"가 되었으며(원래부터 마스터들의 평균 적중률이었습니다), 아무것도 바꾸지 않던 크기 선택 드롭다운은 제거되었습니다.
- **마스터는 사실인 것만 말합니다**: Dalio의 스토캐스틱 %K는 상수 자리표시자 50이었는데 이를 출력하고 채점에 썼습니다. 이제는 가격 봉으로 계산한 fast %K(14)이며, 계산할 수 없으면 N/A입니다. ARPS는 성립하는 모멘텀 조건만 나열합니다. Aschenbrenner와 Serenity는 AGI / AI 관련 주장에 섹터 근거가 필요하며, AI가 아닌 섹터는 낮은 적합도 경로를 탑니다(커버리지 0.25). Thiel, Zhang Lei, Dan Bin, Duan Yongping(단위를 붙인 FCF), Marks(고정 기준으로 표기한 PE 25), Lynch는 조건이 뒷받침하지 않는 주장을 더 이상 하지 않습니다. v14.4의 사전 등록 연구는 자리표시자 %K로 계산되었으며, 다시 실행하지 않고 주석을 달았습니다.
- **재현 가능한 합의**: 집계 전에 결과를 마스터 id 순으로 정렬하므로, 같은 입력은 항상 같은 점수를 냅니다(전에는 6.3과 6.4 사이를 오갈 수 있었습니다). 일부 점수와 발견 사항의 순서가 v14.4와 다릅니다.
- **티커 표기**: 접미사 없는 6자리 A주 / 거래소 펀드 코드에 접미사가 붙습니다(`600519` → `600519.SS`, `159915` → `159915.SZ`). 홍콩 `00700.HK`와 `700.HK` → `0700.HK`.
- **`augur risk-review`가 두 해를 정렬합니다**: 두 10-K의 분할 방식이 다르면 둘 다 문단 규칙으로 다시 분할하여, 단지 잘린 방식이 달라서 리스크가 수정된 것으로 보고되지 않게 합니다. 다시 분할한 결과 한 해의 개수가 다른 해의 절반에 못 미치면 각자 원래 분할을 유지하고 출력에 그 사실을 밝힙니다. 조사한 실제 공시 32건 중 방식이 섞인 경우는 없었으며, 근거는 시뮬레이션입니다. 범주 키워드는 단어 단위로 일치시키며, 레이블의 약 18%가 바뀝니다.
- **대시보드**: UI 언어의 출처가 하나로 통일되었고(cookie > localStorage > 브라우저 언어), 사이드바 버튼으로 zh ⇄ en을 전환합니다. 종목 페이지가 완전히 현지화되었습니다. 로컬 사용 시 `/api`에 더 이상 속도 제한이 걸리지 않습니다(`AUGUR_RATE_LIMIT_LOOPBACK=1`로 되돌릴 수 있음). 테마 버튼이 더 이상 내비게이션을 가리지 않습니다. 중국어 API 응답은 중국어 마스터 이름과 추론을 사용합니다.
- **CLI**: yfinance의 pandas 경고가 더 이상 나오지 않습니다. `augur portfolio`는 펀드에 n/a를 표시하고 가정한 $100,000를 명시합니다(`--capital`로 변경). 함께 배포되던 예시 YAML 페르소나는 `personas/examples/`로 옮겨져(자동 로드되지 않음), `augur list-personas` 끝에 더 이상 "not loaded" 노트가 붙지 않습니다.

v14.4의 그 밖의 변경:

- **영어 UI 완성**: 페르소나 생성 페이지와 Hermes 설정 페이지도 영어가 되었고, 테스트로 대시보드 26개 페이지 모두 영어 모드에서 중국어가 없음을 확인합니다. `/api/backtest/run`의 `summary`가 언어를 따릅니다.
- **`augur risk-review`가 공시 서식을 읽습니다**: 리스크 제목은 10-K의 굵게 / 기울임 / 밑줄 구간에서 가져오고, 일반 문단을 대체 수단으로 씁니다. 최신 10-K의 리스크 수: AAPL 29 → 28, MSFT 21 → 26, NVDA 31 → 24, JPM 61 → 43, KO 41 → 42, GOOGL 2 → 28.
- **전신 SEC 법인**: XOM의 티커는 이제 10-K가 없는 새 지주회사에 연결됩니다. 그 전신(Exxon Mobil Corp, CIK 34088)을 찾아 출력에 이름을 표시하므로, XOM은 다시 펀더멘털, 재현, 리스크 리뷰를 갖게 되었습니다(리스크 20건, 수정 9건). [데이터 출처](docs/en/data-sources.md) 11절을 참고하세요.
- SEC JSON을 압축된 형태로 내려받습니다(AAPL companyfacts 3.86 MB → 0.28 MB). CLI 백테스트는 합의 IC를 한 번만 출력합니다.

### 마스터 분석의 영어 출력 (v14.2)

- `augur --lang en <command>` 또는 `AUGUR_LANG=en`으로 분석 텍스트를 영어로 전환합니다: 18인 마스터 전원의 발견 사항, 추론, 리스크(펀드 판독 포함), 합의 및 기권 노트, ETF 건전성 점검, `augur report` Markdown 보고서, JSON 메타데이터의 철학 태그. 중국어 이름의 마스터는 Dan Bin, Li Lu, Duan Yongping, Zhang Lei, Dayu (BTCdayu)로 표시됩니다.
- MCP 도구 `augur_analyze`, `augur_consensus`, `augur_debate`, `augur_committee`는 `lang`을 받습니다. 대시보드는 UI 언어를 보냅니다(일본어와 한국어는 영어로 대체). 둘 다 설정하지 않으면 출력은 v14.1과 바이트 단위로 같은 중국어입니다.
- v14.3에서 마스터의 채팅 페르소나와 시스템 프롬프트, 채팅 봇 자체 텍스트(`AUGUR_<BOT>_LANG`), 채팅 모델 프롬프트, 대시보드의 실시간 채널과 페이지가 추가되었습니다. v14.4에서 페르소나 생성 페이지와 Hermes 설정 페이지까지 완성되어 대시보드 26개 페이지가 모두 영어입니다. 아직 중국어인 것: 봇의 중국어 명령 별칭, Hermes 페르소나 프롬프트, API 문서 요약. 동작 방식과 언어 추가 방법: [docs/I18N.md](docs/I18N.md)(중국어).

### 정확성 수정

- **RSI가 Wilder 평활화를 사용합니다**(TA-Lib과 일치). 전에는 마지막 14개 변화만 보았습니다. RSI를 읽는 마스터의 점수가 바뀝니다(arps, dalio, marks, munger, soros, serenity, dayu, 그리고 v14.5부터 `personas/examples/`에 있는 예시 `da-yu.yaml`).
- **미국 달러 이외 통화로 상장된 종목의 금액은 미국 달러입니다**: 시가총액, FCF, 매출 등이 환율로 환산됩니다. Tencent(0700.HK)는 예전에 $3,097.6B 기업으로 읽혔지만 이제 약 $397.5B로 읽힙니다. 환율을 구할 수 없으면 환산하지 않고 출력에 현지 통화를 명시합니다.
- **마스터 규칙**: Dayu의 변동성 규칙에 단위 오류가 있어 한 번도 발동하지 않았습니다. Thiel과 합의 엔진의 섹터 가중은 이제 커뮤니케이션 서비스(GOOGL, META, Tencent)를 기술주로 셉니다. 중립 합의의 포지션 크기는 0입니다.
- **출력**: `--json`을 쓰면 stdout에는 JSON만 나오고 진행 상황은 stderr로 갑니다. 대시보드의 공포/탐욕 게이지를 재보정했습니다(VIX 28은 Fear로 읽힘). 백테스트 페이지는 더 이상 적중률에서 수익률, 낙폭, Sharpe를 유도하지 않고 측정되지 않음으로 표시합니다(v14.3부터는 모의 매매로 측정합니다. 위 참고).

이 README에는 [Augur의 LLM 활용 방식](#-augur의-llm-활용-방식) 절도 추가되었습니다. `[llm]` extra는 더 이상 쓰지 않는 `anthropic` 패키지를 설치하지 않으며, MCP 도구 `augur_configure`는 지원 중단되었습니다. 전체 목록은 [CHANGELOG](CHANGELOG.md)에, 업그레이드 영향은 [참고](#-참고)에 있습니다.

</details>

<details>
<summary><b>기능 성숙도와 알려진 제한</b></summary>

"코드가 있다"를 "동작한다"로 오해하지 않도록 솔직하게 표시합니다.

| 상태 | 범위 |
|---|---|
| 안정 | 18인 마스터의 분석과 합의, 위에 나열한 명령줄 리서치 흐름, 대시보드 주요 페이지, MCP 서버, RunBundle과 내보내기, 데이터 출처 체인(yfinance, 미국 공시 필드는 SEC EDGAR가 덮어씀) |
| 사용 가능, 명확한 한계 있음 | ETF 분석: 마스터 4인이 펀드 판독을 제공. 펀드 합의는 동일 가중이며 포지션 크기와 학습 기록이 없음. A주 ETF는 NAV, 프리미엄/디스카운트와 약 58거래일 이력이 있지만 AUM, 총보수, 보유 종목은 없음. 미국 / 홍콩 ETF는 총수익률은 있지만 NAV 이력은 없음. 추적 오차 없음.<br>`augur backtest` 수익 지표: 기본 `majority` 규칙은 18인 마스터 시그널의 동일 가중 다수결이며 실시간 합의 시그널이 아님(실시간 시그널은 합의 점수를 따르며, MSFT 365일 중 43.6%의 날에 서로 다름). 전략은 무포지션인 경우가 많음(위 6개 티커 중 5개는 시장 참여가 35% 미만의 거래일). 재현은 당시가 아니라 현재의 섹터 분류를 사용. `--rule`은 세 가지 비율 포지션 규칙을 제공하며, 사전 등록한 v14.4 연구에서 네 규칙 모두 표본 외에서 바이앤홀드를 이기지 못함(측정이지 매매 시그널이 아님). 주식은 SEC 연차 보고서가 있는 경우만 다루고, ETF는 기술적 지표만으로 재현. 비용은 고정 bps. 연율화는 시장별(미국 252, A주 242, 홍콩 247. 홍콩 수치는 아직 거래소 캘린더와 대조하지 않음). 손익 구간은 최신 일자까지, IC 구간은 최신 봉보다 60거래일 앞에서 끝남.<br>영어(`--lang en`): 대시보드 27개 페이지 모두(v15 타임머신 포함) 영어. 봇의 중국어 명령 별칭, Hermes 페르소나 프롬프트, API 문서 요약은 아직 중국어. 대시보드는 일본어·한국어를 완전히 지원(v15.1)하지만 서버가 주는 이름(시장, 섹터, 데이터 소스)과 CLI 출력은 중국어나 영어 그대로.<br>내장 스킬(4개): 내장 매니페스트만 실행. 채무 약정 검토는 대출 계약 조건이 아니라 참고 임계값을 사용.<br>의견 차이 지도: 근거 인용이 붙은 마스터별 차원 점수에서 도출. 차원과 지표의 대응은 고정 표.<br>`augur risk-review`: 텍스트 유사도 매칭. 리스크 제목은 10-K의 굵게 / 기울임 / 밑줄 서식에서 읽음(일반 문단이 대체 수단). 두 해의 분할 방식이 다르면 문단 규칙으로 다시 정렬(v14.5. 실제 공시에서는 아직 관찰되지 않았으며 근거는 시뮬레이션). v15부터 Item 1A 제목이 없는 Risk Factors도 찾으며(INTC, MCD, GE, C) 인터페이스 텍스트는 현지화되지만 리스크 자체는 공시의 영어 그대로. INTC의 글꼴 / 색상 서식 제목은 여전히 일부 분할 잡음을 냄.<br>데이터 없음: 모든 제공자가 실패하거나 시세만 있으면 합의가 없고 종료 코드는 3(v14.5). v15부터 제공자가 반환하지 않은 값은 fetch, MCP, report 표에서 `$0.0B`나 `PE 0.0` 대신 `n/a`로 출력하며, 한 번도 계산되지 않던 `stoch_d`는 제거.<br>타임머신(v15): 전체 패널에는 SEC 연차 보고서(미국 주식)가 필요. A주와 홍콩 개별 주식은 기술적 지표 절반 패널만(v15.1, 기업을 읽는 14인은 기권), 그 밖의 미국 외 종목은 가격과 이후 수익률만. 섹터는 현재 분류. 미국 기업 첫 조회는 중앙값 약 6.5초, 네트워크가 느리면 8초 초과. 적중률과 IC 없음.<br>`augur eval`: 선행 수익률이 겹치는 단일 티커 시계열 IC이므로 유의성이 낙관적. 선별 용도로만.<br>`augur guidance`: `AUGUR_EDGAR_GUIDANCE_EXTRACTION=1`이 필요하며 유료 LLM을 호출.<br>PDF 내보내기: `[export]` 필요. |
| 실험적(기본 꺼짐) | 롤링 IC 동적 가중치(`AUGUR_FORCE_RIC=1`)와 학습된 가중치(`AUGUR_FORCE_LEARNED=1`). 둘 다 사전 등록한 표본 외 검증을 통과하지 못함. v15부터 롤링 IC 파일을 함께 배포하지 않으므로(예전 파일은 낡은 부호 대응을 써서 제거) 직접 생성해야 함 |
| 코드만 있고 진입점 없음 | `augur.experimental` 아래의 회계 품질, 자본 배분, 토론 엔진(대시보드 `/debate`는 다른 구현 사용), 상대 밸류에이션, 포트폴리오 리스크. 단위 테스트는 있지만 CLI, 대시보드, MCP 경로 어디에서도 호출하지 않음. 라이브러리로는 쓸 수 있지만 제품 기능은 아님 |
| 아직 측정하지 않음 | 실행 기록의 토큰 사용량(시간만 기록) |

</details>

---

## 🔒 데이터와 프라이버시

- 모든 상태는 로컬 데이터 디렉터리(기본 `~/.augur`, `AUGUR_DATA_DIR`로 변경)에 저장됩니다. 원격 측정이 없으며, 기본은 가입 없는 단일 사용자 모드입니다(`AUGUR_MULTI_USER=1`로 다중 사용자 모드).
- Augur가 보내는 네트워크 요청: 시세, 펀더멘털, 환율(yfinance, SEC EDGAR). A주 ETF NAV(Sina 시세, `hq.sinajs.cn`)와 NAV 이력(Eastmoney, `api.fund.eastmoney.com`). 선택적 LLM 호출(`OPENAI_API_KEY`를 설정하고 채팅이나 가이던스 추출을 쓸 때만). 대시보드는 jsDelivr CDN에서 Chart.js를 불러옵니다.
- 대시보드는 기본적으로 localhost에서만 수신합니다. 외부에 노출하기 전에 `AUGUR_API_TOKEN`을 설정하세요. [docs/self-hosted-guide.md](docs/self-hosted-guide.md)를 참고하세요.

주요 환경 변수:

| 변수 | 용도 |
|---|---|
| `AUGUR_DATA_DIR` | 데이터 디렉터리 |
| `AUGUR_EDGAR_CONTACT_EMAIL` | SEC EDGAR가 요구하는 연락처 이메일(설정하지 않으면 경고와 함께 자리표시자 사용) |
| `AUGUR_API_TOKEN` / `AUGUR_MULTI_USER` | 대시보드 `/api/*` 인증 |
| `AUGUR_CORS_ORIGINS` | 허용할 CORS 출처 |
| `AUGUR_FORCE_RIC` / `AUGUR_FORCE_LEARNED` | 실험적 동적 가중치 켜기 |
| `AUGUR_LANG` | 마스터 분석 텍스트의 언어: `zh`(기본) 또는 `en`. `augur --lang`이 우선함 |
| `AUGUR_<BOT>_LANG` | 개별 봇 자체 텍스트의 언어(`AUGUR_TELEGRAM_LANG`, `AUGUR_SLACK_LANG`, `AUGUR_LARK_LANG`, `AUGUR_WECHAT_LANG`, `AUGUR_WECOM_LANG`). 없으면 `AUGUR_LANG`, 그다음 중국어 |
| `AUGUR_SKIP_MACRO_FETCH` | VIX / SPY 매크로 조회 건너뛰기(오프라인 또는 CI) |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | LLM 기반 가이던스 추출 활성화(유료, 아래의 OpenAI 호환 엔드포인트 사용) |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | 선택: 마스터 채팅과 가이던스 추출용 OpenAI 호환 엔드포인트(`[llm]` 필요. URL을 설정하지 않으면 OpenAI 자체 API) |
| `AUGUR_CHAT_MODEL` / `AUGUR_CHAT_MAXTOK` | 선택: 채팅 모델 이름(기본 `gpt-4o`)과 최대 출력 토큰(기본 1024) |

---

## 🔧 개발

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,data,mcp]" "ruff>=0.16,<0.17" build

make verify     # 전체 테스트 + ruff + wheel / sdist 빌드 후 sha256 출력
make lint       # ruff(규칙 집합은 E4/E7/E9/F로 고정)
make test-wheel # 빌드 산출물을 새 venv에 설치하고 스모크 테스트
```

- 테스트는 자체 임시 `AUGUR_DATA_DIR`을 사용하여 사용자의 `~/.augur`에 절대 쓰지 않으며, 네트워크 없이 모두 통과합니다.
- CI: `Tests`는 Python 3.10 / 3.11 / 3.12에서 전체 테스트를 실행합니다. `Hermetic Smoke`는 wheel과 sdist에서 각각 설치하여 ruff, pip-audit, 위에 나열한 README 명령을 실행합니다.
- 기여 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)를 참고하세요.

---

## 📚 문서

| 문서 | 내용 |
|---|---|
| [docs/ROADMAP.md](docs/ROADMAP.md) | 로드맵: 현재 단계, 각 단계의 검증, v14 이후 후보와 미결 사항(중국어) |
| [docs/en/RELEASE_NOTES.md](docs/en/RELEASE_NOTES.md) | 사용자용 릴리스 노트 |
| [CHANGELOG.md](CHANGELOG.md) | 모든 버전의 전체 변경 사항 |
| [docs/ko/data-sources.md](docs/ko/data-sources.md) | 데이터 출처와 각 필드의 출처 |
| [docs/I18N.md](docs/I18N.md) | 분석 텍스트의 번역 방식과 언어 추가 방법(중국어) |
| [docs/ko/TIME_MACHINE.md](docs/ko/TIME_MACHINE.md) | v15 타임머신: 사용법, 근거, JSON, 알려진 한계 |
| [docs/ko/NO_DATA.md](docs/ko/NO_DATA.md) | v14.5 데이터가 없으면 결론도 없음: 규칙, 종료 코드 3, API 필드, 티커 정규화 |
| [docs/research/SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) | 사전 등록한 v14.4 연구: 마스터의 판독을 포지션으로 만들 수 있는가? 프로토콜, 결과, 한계(중국어) |
| [docs/schema-reference.md](docs/schema-reference.md) | EvidenceItem / Claim / StepResult / RunBundle / SkillSpec |
| [docs/api-reference-v11.md](docs/api-reference-v11.md) | Python API / REST / MCP |
| [docs/examples.md](docs/examples.md) | 실전 예제 |
| [docs/self-hosted-guide.md](docs/self-hosted-guide.md) | Docker / systemd / 리버스 프록시 / 인증 |
| [docs/ko/SECURITY.md](docs/ko/SECURITY.md) | 보안: v15.0.1 수정 사항과 v15.1 마무리(`/ws`가 Origin 확인, 리버스 프록시는 두 location 모두 `Host $http_host` 전달), 조치가 필요한 사람, 마이그레이션 |
| [docs/ko/RESEARCH_LOOP.md](docs/ko/RESEARCH_LOOP.md) | CLI만으로 도는 리서치 루프: 논지, 질문, 가이던스, 의사결정, 주장 ID(v15.1) |
| [docs/reviews/](docs/reviews/) | 프로젝트 리뷰 기록 |
| [docs/INDEX.md](docs/INDEX.md) · [docs/ko/](docs/ko/README.md) | 전체 문서 색인(중국어). 한국어 번역: [빠른 시작](docs/ko/QUICKSTART.md), [합의 채점](docs/ko/CONSENSUS_SCORING.md), [백테스트 지표](docs/ko/BACKTEST_METRICS.md), [보안](docs/ko/SECURITY.md), [Agent 연동](docs/ko/agent-integration-guide.md), [용어집](docs/ko/GLOSSARY.md) |

---

## 📝 변경 이력

<details open>
<summary><strong>v15.1.0 — 타임머신이 A주와 홍콩을 지원(기술적 지표 절반 패널)(현재 버전)</strong></summary>

- **타임머신이 A주와 홍콩을 지원**: 기술적 지표 마스터 4인이 투표하고 기업을 읽는 14인은 기권("시점 재무 보고 없음"). 미국 외 시장은 미국 VIX/SPY를 쓰지 않음. `^HSI` 벤치마크는 2800.HK. `--strip --benchmark`.
- **CLI만으로 도는 리서치 루프**: `augur records thesis|questions|guidance`, `records decisions record`. 실행에 주장 ID 기록.
- **보안 마무리**: `/ws`가 Origin 확인(**리버스 프록시는 두 location 모두 `proxy_set_header Host $http_host;`**). 설정 GET은 비밀 값을 반환하지 않음. 예전 알림 설정 파일 자동 이전.
- 대시보드 일본어·한국어 완성. 달러 외 통화 10-K 금액을 달러로 쓰지 않음. 미국 기업 첫 조회 중앙값 7.5 → 6.45초. 기본 점수는 v15.0.1과 비트 단위로 같음. 자세한 내용은 [CHANGELOG](CHANGELOG.md).

</details>

<details>
<summary><strong>v15.0.1 — 보안 수정과 수치 일관성</strong></summary>

- **보안**: `/thesis`와 `/compare`의 저장형 XSS 수정. CORS는 기본적으로 로컬 출처만 허용. 다른 사이트에서 오는 쓰기 요청 거부. 봇 토큰은 데이터 디렉터리로 이동(예전 `src/config/notifications.yaml`은 삭제하십시오). 서버를 외부에 노출한 적이 있다면 [docs/ko/SECURITY.md](docs/ko/SECURITY.md)를 보십시오.
- 점수는 어디서나 같은 규칙으로 반올림하고, 표시되는 합의 점수는 시그널과 모순되지 않음. 보고서 페이지 등급은 보고서의 등급을 표시. 잉여현금흐름은 최신 10-K(영업현금흐름 − 자본지출)에서 가져옴. 밸류에이션 랩은 기본 FCFE.
- `augur timemachine --strip`, 펀드 첫 조회 속도 개선, 지수는 지수로 표시, MCP는 모든 수동 지표를 검증, wheel에 합의에 필요한 파일 포함. 일본어·한국어 문서와 한국어 README.

</details>

<details>
<summary><strong>v15.0.0 — 타임머신: 오늘의 규칙으로 과거의 하루로 돌아가기</strong></summary>

- 타임머신: `augur timemachine`, MCP `augur_timemachine`, `GET /api/timemachine/{ticker}`, 대시보드 `/timemachine`. 그날 알려진 데이터만 사용하고, 볼 수 없었던 필드와 1/3/6/12개월 뒤의 수익률을 표시.
- 기본 점수 변경: 시그널이 합의 점수를 따르고, 업종 가중치는 한 번만 반영되며, "Kelly 크기"가 "포지션 크기"(0 또는 약 14–20%)로 바뀜. 암호화폐 경로 추가, IC는 score − 5 기준.
- 정확한 최적화기, DCF 기본값 FCFE, risk-review 위치 탐색과 심각도, 섹터와 2018년 이전 매출을 포함한 재현, 지수와 암호화폐 재현. `analyze --json` 봉투 형식, `/api/batch/analyze`, 종료 코드 통일, Stooq 폐기.
- 시그널 연구 정오표 완료: 통과한 규칙 없음. 기본값은 `majority`로 유지.

</details>

<details>
<summary><strong>v14.5.0 — 데이터를 가져오지 못하면 자신 있는 판정을 내는 대신 그렇다고 알립니다</strong></summary>

- 모든 제공자가 실패하거나 시세만 있으면 합의는 `WITHHELD (no data)`로 표시되고, CLI는 상태 코드 3으로 종료하며, API는 `consensus_withheld` / `withheld_code` / 실제 `data_source`를 반환하고, 대시보드는 빨간 배너를 표시합니다. 학습 기록에는 아무것도 쓰지 않고 실패한 조회는 캐시하지 않습니다.
- 백테스트 손익이 최신 일자까지 이어지고(IC 구간은 그대로), `--days`는 거래일 기준이며, 연율화는 시장별입니다. 백테스트 페이지는 최근 50개 시그널과 "Avg. master hit rate" 카드를 보여 주고, 크기 선택 드롭다운은 제거되었습니다.
- 마스터의 발견 사항은 참인 조건만 말합니다(Dalio가 실제 %K를 읽는 것 등). 합의는 재현 가능합니다(마스터 id 순 정렬). A주 / 홍콩 티커를 정규화합니다.
- `risk-review`가 두 해의 분할을 정렬하고 범주를 단어 단위로 일치시킵니다. 대시보드는 UI 언어 출처가 하나로 통일되고, 종목 페이지가 완전히 현지화되었으며, 루프백 속도 제한이 없어졌습니다. 예시 YAML은 `personas/examples/`로 이동했습니다.

</details>

<details>
<summary><strong>v14.4.0 — 마스터 시그널의 사전 등록 검증</strong></summary>

- 사전 등록한 연구에서 마스터의 판독을 포지션으로 바꾸는 네 가지 방법을 미국 주식 36종목에 대해 표본 외(2024-01-03 ~ 2026-09-01)로 검증했습니다: 통과한 것은 없고, 바이앤홀드 대비 Sharpe 차이는 점추정으로 모두 음수이며, 기본값은 `majority`로 유지됩니다. 마스터는 매매 시그널이 아니라 리서치 렌즈로 사용하세요.
- `augur backtest --rule`(CLI, API, 대시보드): `majority`(기본, 변경 없음), `mean_score`, `net_vote`, `agreement`.
- 페르소나 생성 페이지와 Hermes 설정 페이지의 영어화(26개 페이지 전부). 백테스트 API 요약이 언어를 따름.
- `risk-review`가 공시 서식에서 리스크 제목을 읽음. 전신 SEC 법인(XOM). EDGAR JSON 압축.

</details>

<details>
<summary><strong>v14.3.0 — 백테스트로 수익 측정, Dayu 단위, risk-review Item 1A, 나머지 부분의 영어화</strong></summary>

- 백테스트가 재현한 합의로 매매하고(다음 시가에 체결, 회전율당 비용) 수익률, 낙폭, Sharpe를 바이앤홀드와 비교합니다. 새 옵션 `--cost-bps`, `--bearish`, `--risk-free`, `--agents`, `--json`. 대시보드 백테스트 페이지에 자산 곡선. 기본 규칙으로 합의를 따르면 시험한 모든 티커에서 바이앤홀드에 졌습니다.
- ETF는 기술적 지표만으로 재현합니다(실시간 펀드 합의 규칙). SEC 연차 보고서가 없는 종목은 즉시 `no_signals`를 반환합니다. 기권한 마스터는 5.0 기록을 남기지 않습니다.
- Dayu의 일간 변동 단위 수정. `risk-review`가 NVDA, MSFT, JPM의 Item 1A를 찾고, SEC 다운로드가 압축됩니다.
- 마스터의 채팅 페르소나, 채팅 프롬프트, 대시보드 페이지와 실시간 채널, 봇 텍스트(`AUGUR_<BOT>_LANG`)의 영어화.

</details>

<details>
<summary><strong>v14.2.0 — 마스터 분석의 영어 출력, ETF 프리미엄 이력, risk-review 문구 변경 인식</strong></summary>

- 영어 출력: `augur --lang en`, `AUGUR_LANG=en`, MCP `lang`, 대시보드 UI 언어로 18인 마스터의 분석, 합의 노트, ETF 발견 사항, `augur report`를 영어로 전환합니다. 기본은 변함없이 중국어입니다.
- ETF: A주 프리미엄/디스카운트 이력과 지속적 프리미엄 점검. 미국 / 홍콩 펀드의 총수익률.
- `augur risk-review`가 문구가 바뀐 리스크를 수정으로 나열. `augur records prune-funds`. 실시간 `change_pct`. 백테스트 재현에 52주 및 200일 필드. 시장 컨텍스트에 VIX / 국면.

</details>

<details>
<summary><strong>v14.1.0 — 실제 ETF 펀드 합의, 자리표시자 5.0 제거, true range ATR</strong></summary>

- 펀드 합의: Marks, Soros, ARPS가 Dalio에 합류하여 마스터 4인이 ETF를 판독하고 포지션 크기 없는 "펀드 합의"를 만듭니다. 기술적 지표가 없으면 여전히 합의가 없으며, 기권은 이유별로 나뉩니다.
- 보류된 합의는 모든 곳(대시보드, `augur cron`, `augur watchlist watch`, 채팅 봇, 스킬, MCP)에서 WITHHELD로 표시되며, 5.0으로 표시되지 않고 더 이상 알림을 발생시키지 않습니다.
- true range ATR과 재보정된 Munger / Dalio 임계값. 백테스트 컨텍스트가 실제 운영과 일치. 장 마감 후 예측은 다음 거래일 종가에 진입. 배당 수익률 단위 수정.

</details>

<details>
<summary><strong>v14.0.0 — ETF 네이티브 분석, 정확성 수정, LLM 역할의 명확한 설명</strong></summary>

- ETF 네이티브 분석: ETF를 인식하여 AUM, 총보수, NAV(A주는 실제 NAV 날짜 포함), NAV 날짜에 맞춘 프리미엄/디스카운트, 상위 10종목 비중, 건전성 체크리스트를 보여 줍니다. 규칙이 적용되지 않는 마스터는 기권하며, 적용되는 마스터가 3인 미만이면 합의, 포지션 크기, 학습 기록이 모두 없습니다.
- 정확성: Wilder RSI, 미국 달러 이외 금액의 USD 환산, Dayu의 변동성 단위, 커뮤니케이션 서비스를 기술주로 분류, 중립 합의의 크기 0, JSON만 내보내는 `--json` 출력, 공포/탐욕 게이지 재보정.
- LLM의 역할: 새 [Augur의 LLM 활용 방식](#-augur의-llm-활용-방식) 절. `augur_configure` 지원 중단. `[llm]`이 더 이상 `anthropic`을 설치하지 않음.

</details>

<details>
<summary><strong>이전 버전</strong></summary>

- v13.0.0: `augur earnings --backfill`이 SEC 8-K에서 실적 발표일을 채움. Python 3.10+. 공개 API 축소.
- v12.2.0: 명령 그룹화(`augur --help` 항목이 47개에서 38개로). 대시보드 사이드바 그룹화와 실적 페이지 연결.
- v12.1.0: `augur cycle`, `augur scorecard`, `augur thesis-delta`.
- v12.0.0: 각 학습 예측이 자신의 날짜에 확정됨. 실적 대기열과 자료집이 실제 관심 종목과 저장된 실행을 사용. 단독으로 릴리스된 적 없는 v11.0.0 작업을 포함.
- v11.0.0-rc1: 리서치 기반(EvidenceItem, RunBundle, SkillSpec), Thesis Journal, 의견 차이 지도, Valuation Lab.
- v10.15.0 이전: SEC EDGAR 펀더멘털, `augur doctor`, 터미널 UI, 위원회, Hermes Agent 연동.

전체 이력은 [CHANGELOG.md](CHANGELOG.md)에 있습니다.

</details>

---

<div align="center">

MIT License · by [BruceLanLan](https://github.com/BruceLanLan) (X: [@BruceBlue](https://x.com/BruceBlue))

*연구 및 교육 목적 전용입니다. 투자 조언이 아닙니다.*

</div>
