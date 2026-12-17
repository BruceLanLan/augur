> 이 번역은 v15.0.1 시점의 [docs/en/TIME_MACHINE.md](../en/TIME_MACHINE.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# 타임머신 (v15)

`augur timemachine`은 과거의 어느 날 D로 돌아갑니다. D에 공개되어 있던 데이터만(D까지의 일봉과
D 당일 또는 그 이전에 제출된 최신 10-K) 사용해 **오늘의** 18개 페르소나 규칙과 **오늘의** 합의 엔진을
실행하고, 그 뒤 1, 3, 6, 12개월 후에 실제로 무슨 일이 있었는지 보여 줍니다.

이 기능이 답하는 것은 "오늘의 규칙이 D에 알려져 있던 데이터를 어떻게 읽는가"이며, 당시 augur가 무엇이라고
말했는지가 **아닙니다**. 사례 하나로는 규칙이 유효한지 전혀 알 수 없으므로 적중률, IC, "맞혔다" 같은 판정은
제공하지 않습니다.

## 사용법

```
augur timemachine MSFT --date 2024-12-02
augur timemachine MSFT --date 2024-12-02 --compare 2025-12-01
augur timemachine SPY --date 2025-06-02 --json
augur timemachine 600519.SS --date 2025-06-03 --lang en
augur timemachine AAPL --date 2024-12-02 --benchmark QQQ
augur timemachine AAPL --date 2024-01-02 --compare 2025-01-02 --strip
```

| 옵션 | 의미 |
|---|---|
| `--date YYYY-MM-DD` | 재현할 날짜입니다. 거래일이 아니면 그 이전의 마지막 거래일을 사용하며, 출력에는 `requested_date`와 `as_of`가 모두 나옵니다 |
| `--compare YYYY-MM-DD` | 두 번째 날짜입니다. 기본값은 "오늘(시점 기준)"으로, 같은 재현 파이프라인으로 읽은 최신 봉이며 실시간 `augur analyze` 결과가 **아닙니다** |
| `--benchmark` | 벤치마크 티커입니다. 기본값은 아래를 참고하세요 |
| `--strip` | (v15.0.1) 시간에 따른 합의: `--date`와 그 이후 `--compare`(기본값: 최신 종가)까지 매월 첫 거래일을 계산하며, `GET /api/timemachine/{ticker}/strip`과 같습니다. 사용할 수 있는 가격 이력이 없으면 종료 코드 3 |
| `--json` | `augur.timemachine/1` JSON(`--strip`을 쓰면 `augur.timemachine.strip/1`) |
| `--lang zh\|en` | 출력 언어입니다. `augur --lang en timemachine ...`과 `AUGUR_LANG`도 사용할 수 있습니다 |

종료 코드: 0 표시됨("결론 보류: 가격과 수익률만" 포함), 1 잘못된 티커 또는 날짜, 또는 미래 날짜(다른 모든
명령과 같은 종료 코드 규칙, [NO_DATA.md](NO_DATA.md) 참고), 3 해당 날짜의 가격 데이터가 없거나 데이터 제공자를 일시적으로 사용할 수 없음.

MCP 도구: `augur_timemachine(ticker, date, compare="", benchmark="", lang="", structured=False)`는
CLI 텍스트를 반환하고, `structured=True`이면 JSON을 반환합니다.
REST: `GET /api/timemachine/{ticker}?date=&compare=&benchmark=&lang=`는 JSON을 반환합니다. 잘못된
파라미터(`date` 누락 포함)는 400, 요청 제한은 429이며, 두 타임머신 엔드포인트(`/strip` 포함)는 오류를 항상
`{"error": <code>, "detail": <message>}` 형식으로 응답합니다(코드 `invalid_ticker` / `invalid_date` /
`future_date` / `rate_limited`). `^GSPC` 같은 지수 심볼도 받습니다. 지수와 암호화폐(`BTC-USD`)는 기술적 경로를
따르며(커버리지 `fund_technical`, 지수 / 암호화폐로 표시), 기업용 마스터는 적용되지 않고 SEC도 조회하지 않습니다.

대시보드: `/timemachine` 페이지(사이드바 「리서치」 그룹)에서 티커, 날짜, 선택적인 비교일을 입력합니다.
`/timemachine?ticker=MSFT&date=2024-12-02&compare=2025-12-01`로 바로 열 수도 있습니다. 아래쪽의
「시간에 따른 합의」는 `GET /api/timemachine/{ticker}/strip?from=&to=`(`augur.timemachine.strip/1`, 각 점의 필드는
`date`, `coverage`, `consensus_signal`, `consensus_score`, `withheld`)에서 가져옵니다. `from` 당일과 그 뒤 매월 첫 거래일의
합의(최대 60개 점, 넘으면 월 단위로 솎아 냄)에 분할 조정 종가 계열을 더한 것입니다. 각 점은 그날을 단독으로 조회한
결과와 같습니다(같은 컨텍스트와 기본 가중치). 시장 국면은 VIX/SPY 구간 데이터를 한 번 내려받아 `fetch_macro_features`와
같은 95일 창으로 점마다 계산합니다. 합의만 그리며, 맞고 틀림 표시나 집계 적중률은 없습니다. 결론을 내지 않는
종목(A주, 홍콩 개별주 등)은 가격, 이유, 이후 수익률만 보여 줍니다.

## 출력 내용

1. D에 **실제로 거래된** 가격(배당·분할 조정 전);
2. 커버리지 라벨(아래 표)과 사용한 10-K(회계 기간 말일, 최초 제출일);
3. 합의와 각 마스터의 시그널 및 점수. 각 마스터는 자신이 읽는 필드 중 D에 사용할 수 없었던 것을
   나열합니다("보지 못함");
4. D에 보이지 않던 데이터 목록;
5. 그 이후의 결과: 1/3/6/12개월 시점의 종목, 벤치마크, 초과 수익률. 해당 기간에 아직 도달하지 않았으면
   "YYYY-MM-DD 이후 공개";
6. 비교: D부터 비교일까지 어떤 마스터의 시그널이 바뀌었고 얼마나 바뀌었는지;
7. 고정 꼬리말: D에 알려져 있던 데이터에 오늘의 규칙을 적용한 것이며, 당시 augur가 말한 내용이 아닙니다.

## 커버리지

| 코드 | 조건 | 표시 |
|---|---|---|
| `full` | D까지 10-K를 제출한 기업 | 전체 패널 |
| `partial` | 10-K는 있지만 pe, 시가총액, ROE, 매출총이익률 중 하나 이상을 계산할 수 없음 | 표시하며 빠진 필드를 명시합니다. 그 필드를 읽는 마스터는 "판독 불완전"으로 표시됩니다 |
| `fund_technical` | ETF / 펀드 | 펀드에 적용 가능한 마스터 4명 + 펀드 합의(3명 미만이면 결론 보류) |
| `withheld_no_pit_fundamentals` | D 시점에 확인할 수 있는 10-K가 없는 기업: A주, 홍콩 주식, 20-F/40-F 외국 발행인, 첫 10-K 이전의 기업 | 가격과 그 이후 수익률**만** 표시하며 마스터 판독은 없습니다 |
| `fetch_failed` | SEC 또는 가격 데이터를 일시적으로 사용할 수 없음 | 나중에 다시 시도하세요. 종료 코드 3 |
| `withheld_no_data` | D 당일 또는 이전의 가격 봉이 없음(알 수 없는 티커, 상장 이전의 D) | 종료 코드 3 |

A주와 홍콩 주식은 SEC 요청을 하지 않습니다. 상장 폐지되었거나 이름이 바뀐 티커는 지원하지 않습니다.

## 가격과 수익률의 기준

- **종가만 사용**: 장중(당일 거래가 아직 끝나지 않음)에는 데이터 제공자의 마지막 일봉이 장중 가격이지 종가가 아닙니다.
  타임머신은 시세 메타데이터에 있는 현재 세션의 마감 시각으로 판단해 이 미완성 일봉을 버립니다. 「오늘」은 직전 거래일의
  종가이고, 오늘을 요청하면 `as_of`가 직전 거래일이며, JSON 최상위의 `intraday_excluded`가 버린 날짜를(없으면 `null`)
  알려 주고, 텍스트 출력에는 「장중 가격은 종가가 아님」이라고 적힙니다. 메타데이터를 가져오지 못하면 마지막 일봉을 남깁니다.
- **표시 가격**: D에 거래된 종가입니다. yfinance의 비조정 종가는 이미 분할 조정되어 있으므로,
  타임머신은 D 이후의 모든 분할을 다시 곱해 되돌립니다.
- **밸류에이션**: 같은 거래 종가를 SEC 연차 보고서 비율 계산에 넘기므로 pe, pb, 시가총액은 D 기준입니다.
- **기술적 지표**: 배당 조정 봉으로 계산한 뒤 D의 거래 종가에 맞춰 전체를 다시 스케일링합니다.
  균일한 스케일링은 RSI와 모든 비율을 바꾸지 않고 이동평균을 가격과 같은 단위로 유지하므로, 조정 가격과
  거래 가격을 섞어 가짜 돌파가 생기지 않습니다.
- **이후 수익률**: 배당을 포함한 총수익률(조정 종가)입니다. 지수(`^GSPC`,
  `000001.SS`, 티커나 벤치마크로 쓰인 경우)는 가격 지수이므로 수익률이 **배당을 제외합니다**:
  `return_basis` / `benchmark_basis`에 `price return`이 표시되고, `price_only`에 해당 심볼이 나열되며,
  CLI와 페이지에도 그 사실을 적습니다(v15). 목표일 = D + n
  역월(월말로 고정: Jan 31 + 1개월 = February 말일). 거래일이 아니면 그 이전의 마지막 봉을 종목과 벤치마크 모두에
  사용합니다. 목표일이 최신 봉보다 뒤면 대기 상태이며, 공개 날짜만 제공하고 0이나 일부 기간의 수익률은
  절대 내지 않습니다.
  초과 수익률 = 종목 수익률 - 벤치마크 수익률.

벤치마크: 미국 주식과 ETF는 SPY, A주는 510300.SS(CNY 표시, 환율 변환 없음), 홍콩은 2800.HK.
티커 자체가 벤치마크이면 초과 수익률은 없습니다.

## 시점(as-of) 모드가 하는 일과 하지 않는 일

합의 엔진의 시점(as-of) 모드(`ConsensusEngine.compute(..., as_of=True)`)는:

- augur에 포함된 **기본 가중치**만 사용합니다. 학습된 섹터(산업) 행렬, 전역 가중치, 롤링 IC, 학습된
  가중치를 쓰지 않고, 데이터 디렉터리의 사용자 상관 행렬도 쓰지 않습니다.
  `AUGUR_FORCE_LEARNED` / `AUGUR_FORCE_RIC`는 여기서 효과가 없습니다;
- 뉴스 감성을 더하지 않고, 실시간 섹터 조회를 하지 않으며, 포지션 크기를 내지 않고, 메타 모델을 실행하지 않습니다;
- 학습 기록을 쓰지 않고 과거 예측을 결산하지 않습니다;
- 시장 국면(VIX/SPY)은 D 시점 값을 사용합니다. 가져올 수 없으면 기본값을 쓰고, JSON의 `regime`은 null이
  되며 텍스트에는 "사용 불가"로 표시됩니다.

타임머신 자체는 이력, 결과, 기록을 전혀 쓰지 않습니다. 디스크에 쓰는 것은 `augur analyze`와 공유하는
기존 SEC EDGAR 읽기 캐시(`edgar_cache/`)뿐입니다.

## 필드 가용성

JSON의 `field_availability`는 D 시점에서 각 필드의 상태를 알려 줍니다:

| 상태 | 의미 | 필드 |
|---|---|---|
| `available` | 엄밀한 시점 기준 | 가격, 등락, RSI/MACD/이동평균/ATR/변동성/스토캐스틱, 거래량. 10-K에서: pe, pb, ROE, 매출총이익률과 영업이익률, 매출 및 이익 성장률, 부채비율, 시가총액 |
| `approx` | 시점 기준이지만 실시간 분석과 기준이 다름 | SMA200, 52주 범위(조정 봉, 최근 252개). 연차 보고서의 FCF, 유동비율, 매출, 주가매출비율, ROA, 당좌비율(v15. 제출 기업이 재고자산을 태깅하지 않으면 당좌비율은 빠짐) |
| `current_profile` | 시점 기준이 아님 | 섹터: 당시가 아닌 **현재** 분류 |
| `missing` | 무료 과거 데이터 출처가 없거나 10-K로 계산할 수 없음 | 기관/내부자 보유 비율, 공매도 잔고, 베타, 최대 낙폭, 사업 개요, ETF 프로필. 그리고 계산할 수 없었던 연차 보고서 필드 |

계산할 수 없는 연차 보고서 필드는 컨텍스트에서 0으로 남지만(빈 값이면 대부분의 페르소나 규칙이 실패함),
`missing`으로 표시되고 그 필드를 읽는 마스터의 "보지 못함" 열에 나타납니다.

## 실시간 분석과의 차이

타임머신의 "오늘"과 `augur analyze`는 결코 하나의 비교표에 함께 두지 않습니다. 실시간 분석은 SEC 공시가
제공하지 못하는 필드를 yfinance TTM 데이터로 채우고 보유 비율 데이터도 가지고 있어, 둘은 기준이 다릅니다.
오늘의 실시간 분석은 `augur analyze`를 사용하세요.

## JSON (`augur.timemachine/1`)

최상위 키: `schema`, `augur_version`, `ticker`, `lang`, `currency`, `asset_type`,
`requested_date`, `as_of`, `intraday_excluded`, `coverage`, `coverage_label`, `missing_key_fields`, `price_traded`,
`price_basis`, `rules_note`, `sec_filing`, `sector`, `industry`, `field_availability`, `consensus`
(`signal`, `score`, `confidence`, `withheld`, `withheld_reason`, `regime`, `weights_basis`,
`industry`), `personas`(각각: `name`, `signal`, `score`, `confidence`, `applicable`,
`fields_missing`, `reading_incomplete`), `outcomes`(`benchmark`, `benchmark_unavailable`, `return_basis`, `horizons`. 각 기간은 `{"status": "pending", "available_on": ...}`일 수 있고, 이력이 끊긴 경우 `{"status": "no_data", "last_bar": ...}`일 수 있음),
`compare`(비교일에 대한 같은 일별 필드와 `kind`, `flips`, `score_delta`),
`timing`. 비율은 소수입니다(0.05 = 5%). 결론 보류일 때 `consensus`는 `null`이고 `personas`는
비어 있습니다.

## 알려진 한계

- 정정된 값은 제출일로 걸러지며, SEC 연차 보고서 필드는 분할 조정됩니다(자사주를 포함하는 발행 주식 수가
  아니라 유통 주식 수 기준). 이 수정은 v14.5.2에서 재현 파이프라인에 들어갔고 타임머신의 첫 릴리스부터
  포함되어 있습니다([SPLIT_ADJUSTED_FUNDAMENTALS.md](../SPLIT_ADJUSTED_FUNDAMENTALS.md) 참고). 분할 이력을
  가져올 수 없으면 pe, pb, 시가총액은 계산하지 않습니다(0으로 두고 `missing`으로 표시).
- 미국 기업을 처음 조회하면 SEC 티커 맵(CIK용)을 내려받은 뒤 그 CIK가 필요한 companyfacts를 내려받으므로
  둘은 순차적으로 실행됩니다. 콜드 스타트는 대부분 sec.gov까지의 네트워크에 좌우됩니다: 테스트 머신에서
  v15.0.1로 측정한 값은 7.7~9.4초, 네트워크가 나쁠 때는 13~40초였습니다(추적한 AAPL 실행 하나: 티커 맵
  3.0초, companyfacts 3.6초, 7.8초 중 6.7초). 따라서 네트워크가 느리면 8초 목표를 달성하지 못합니다. 같은
  프로세스에서 다른 날짜를 조회하면 보통 0.5~1초가 걸리며, 이전에 조회한 어떤 날짜보다 이른 날짜는 가격
  이력을 다시 내려받습니다(약 2초). v15.0.1부터 펀드(예: SPY, 가격 이력의 상품 유형으로 판별)는 더 이상
  companyfacts를 내려받거나 티커 맵을 기다리지 않으며(콜드 5.8-17초 -> 1.9-3.2초), 판독이 없는 홍콩 / A주
  종목은 더 이상 시장 국면을 가져오지 않습니다.
- A주와 홍콩 주식을 위한 "기술적 지표 절반 패널"은 v15의 범위 밖입니다.
