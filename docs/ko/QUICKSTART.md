> 이 번역은 v15.0.1 시점의 [README_EN.md](../../README_EN.md)의 "Quickstart" 절을 따릅니다([README_KO.md](../../README_KO.md)의 같은 절과 내용이 같습니다). 내용이 다르면 원문이 우선합니다.

# 빠른 시작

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

다음 읽을거리: [한국어 문서 목록](README.md) · [용어집](GLOSSARY.md) · [README_KO.md](../../README_KO.md)
