> 이 번역은 v15.0.1 시점의 [docs/en/RISK_REVIEW.md](../en/RISK_REVIEW.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# `augur risk-review`: 10-K 위험 요인 비교

`augur risk-review TICKER`는 SEC EDGAR에서 최근 두 해의 10-K Item 1A(Risk Factors)를 읽고, 위험을 1대1로 짝지어 신규·수정·심화·삭제된 위험을 나열합니다. 모두 규칙으로 처리하며 모델을 호출하지 않습니다. `AUGUR_EDGAR_CONTACT_EMAIL`을 설정하십시오. `--json`은 기계가 읽을 수 있는 출력을 줍니다.

## 짝짓기와 분할

- 각 위험(제목 + 본문)은 전년도 위험 가운데 가장 비슷한 것과 짝지어집니다. 표현만 바뀐 위험은 「신규 1건 + 삭제 1건」이 아니라 「수정」에 한 번만, 본문 유사도와 함께 나타납니다.
- 위험 제목은 10-K HTML의 서식(굵게 / 굵은 기울임 / 밑줄)에서 찾습니다. 서식이 없는 공시는 단락으로 나눕니다. 두 해의 서식이 다르면 두 해 모두 단락 규칙으로 나누고, 어떤 분할을 썼는지 출력에 밝힙니다(JSON: `segmentation_mode`).

## 심각도(v15에서 재조정)

심각도는 공시가 위험을 **얼마나 강한 말로 쓰는지**를 재는 것이며, 영향의 크기가 아닙니다. 수준은 가장 심각한 것부터 차례로 맞춰 보고, 처음 맞는 것을 씁니다:

| 수준 | 해당하는 표현 | 비고 |
|---|---|---|
| `critical` | going concern, substantial doubt, existential, 회사의 존속 / 생존 가능성 / 존재 / 계속 기업 능력을 위협함(threatens the company's survival / viability / existence / ability to continue), 투자자가 투자금의 전부 또는 일부를 잃을 수 있음(investors may lose all or part of their investment), 회사 자체에 대한 심각한 / 파국적 영향(a severe / catastrophic effect on the company itself) | 회사 자체가 위태롭다고 말하는 표현에만 남겨 둔 수준입니다. 미국 대형 공시 기업 37곳의 최신 10-K로 측정한 결과 이런 표현을 쓰는 곳은 없었고, critical 위험도 없었습니다 |
| `high` | material / significant / substantial adverse("materially and adversely" 등 포함), 그리고 severe / serious한 adverse, harm, damage, impact | 「material adverse effect」 상투 문구는 어떤 형태든 똑같이 다룹니다 |
| `medium` | 그 밖의 adverse 또는 negative effect / impact, 또는 harm | |
| `low` | 위 어느 것에도 해당하지 않음 | |

v15 이전에는 "critical" / "severe" / "catastrophic" / "could materially adversely"가 들어간 위험은 모두 critical이었습니다. 이 37곳의 위험 1,026건 가운데 176건이 그랬는데, 대부분 "critical to", "critical infrastructure", "critical accounting", "severe weather", "catastrophic events"에서 나온 것으로 심각도에 대해서는 아무것도 말하지 않습니다. 반면 같은 뜻의 상투 문구 "could have a material adverse effect"는 low였습니다.

**마이그레이션**: v15부터 critical 위험은 훨씬 적어지고 high가 늘어납니다. 예전 결과를 저장해 두었거나 critical 건수로 판단하는 스크립트는 `augur risk-review`를 다시 실행하고, 「material adverse」 위험은 `high`를 보십시오.

## 범주

범주(market / operational / financial / legal / competitive / regulatory)도 키워드로 판정하며, 단어 단위로 맞춥니다("sec"는 "security"와 맞지 않습니다). 어느 것에도 맞지 않는 위험은 operational입니다.
