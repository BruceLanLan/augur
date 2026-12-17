> 이 번역은 v15.0.1 시점의 [docs/SECURITY.md](../SECURITY.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

# 보안 안내

Augur의 대시보드(`augur dashboard`)와 REST API(`augur serve`)에는 기본적으로 **로그인이 없으며**,
로컬 컴퓨터에서만 쓰도록 설계되었습니다. 이를 공용 인터넷에 직접 노출하지 마세요. 원격 접근이 필요하면 인증이 있는 리버스 프록시 뒤에 두고,
[self-hosted-guide.md](../self-hosted-guide.md)에 따라 API token을 켜세요.

## v15.0.1의 보안 수정과 마이그레이션 안내

### 1. 페이지의 저장형 XSS(/thesis, /compare 등)

투자 논지 일지, 결정, 질문, 사용자 정의 투자자 이름처럼 사용자가 쓰고 페이지가 표시하는 내용은
예전에는 여러 곳에서 HTML에 그대로 이어 붙여졌습니다. 이제는:

- 모든 템플릿에서 HTML을 이어 붙이는 곳은 `escapeHtml`(`& < > " '` 이스케이프)을 거치고, 인라인 이벤트 인자에는 `jsArg`를,
  URL 조각에는 `encodeURIComponent`를 씁니다. `tests/test_dashboard_xss_sweep.py`가 템플릿을 정적으로 스캔하므로,
  새로 추가된 이스케이프되지 않은 이어 붙이기는 테스트를 실패하게 만듭니다.
- 쓰기 엔드포인트에서도 검증합니다: `/api/thesis/create`, `/api/questions/add`, `/api/decisions/record`
  의 티커는 관심 종목 규칙으로 검증하고, 결정 동작은 buy / sell / hold / wait만 허용하며, 텍스트에는 길이 상한이 있습니다.
  사용자 정의 투자자 이름에는 `` < > " ` ``를 쓸 수 없고, 가중치 키에도 같은 문자나 제어 문자를 쓸 수 없습니다(최대 64자).

**마이그레이션:** 할 일이 없습니다. 예전에 저장된 데이터는 평소처럼 표시되며, 다만 이스케이프될 뿐입니다.

### 2. CORS는 기본적으로 로컬 출처만 허용

예전에는 대시보드와 REST API의 CORS 기본값이 `*`여서, 어떤 웹 페이지든 로컬 서비스의 응답
(보유 종목, 알림 설정의 bot token 등)을 읽을 수 있었습니다. 이제 기본값은 `http(s)://localhost`, `127.0.0.1`,
`[::1]`(임의의 포트)만 허용합니다. 대시보드가 자기 엔드포인트를 호출하는 것은 동일 출처 요청이므로 영향이 없습니다.

**마이그레이션:** 다른 도메인에 배포한 프런트엔드가 교차 출처로 Augur를 호출해야 한다면
`AUGUR_CORS_ORIGINS="https://your.app"`(쉼표로 구분)를 설정하세요. 정말로 임의의 출처가 필요하면
`AUGUR_CORS_ORIGINS="*"`를 명시적으로 설정하세요. 예전 변수 `AUGUR_CORS_ALLOW_ORIGINS`도 대체 수단으로 계속 읽힙니다.

### 3. 사용자 정의 투자자와 알림 설정을 데이터 디렉터리에 저장하도록 변경

예전에는 대시보드가 사용자 정의 투자자 YAML을 패키지 디렉터리 옆(`<安装位置>/personas/custom/`)에,
알림 설정(bot token 포함)을 `<安装位置>/config/notifications.yaml`에 썼습니다(安装位置 = 설치 위치). 전자는 CLI / MCP가 읽을 수 없었고,
후자는 git 체크아웃에서 실수로 커밋될 수 있었습니다. 이제는:

- 사용자 정의 투자자는 `<数据目录>/personas/custom/`에 씁니다(数据目录 = 데이터 디렉터리, 기본값은 `~/.augur`이고 `AUGUR_DATA_DIR`로 바꿀 수 있음).
  레지스트리는 "데이터 디렉터리 → 저장소의 `personas/custom/` → 예전 패키지 옆 디렉터리 → 현재 디렉터리의 `personas/custom/`"
  순서로 읽으며, 같은 id는 앞의 것을 따릅니다.
- 알림 설정은 `<数据目录>/notifications.yaml`에 권한 0600으로 씁니다. `config.yaml`도 저장할 때 0600으로 설정합니다.
  예전 위치의 `notifications.yaml`도 계속 읽힙니다(읽기 전용, 더 이상 쓰지 않음).
- 엔드포인트 응답은 더 이상 절대 경로를 반환하지 않습니다. 저장 후 로드에 실패하면 `hot_loaded`가 `false`입니다.
- 사용자 정의 투자자는 내장 마스터의 id(예: `buffett`)를 쓸 수 없으며, 대시보드와 MCP `augur_create_persona` 모두 거부합니다.

**마이그레이션:** 예전 위치의 파일은 계속 읽히므로 바로 할 일은 없습니다. 예전
`personas/custom/*.yaml`과 `config/notifications.yaml`을 데이터 디렉터리로 옮기고 예전 파일을 삭제하기를 권장합니다
(특히 token이 들어 있는 알림 설정). `.gitignore`는 이미 이 두 예전 위치를 무시합니다.

### 4. 수동 지표의 검증이 CLI / MCP에서도 REST와 같아짐

`augur analyze/consensus/debate --pe nan` 같은 입력은 예전에는 결론을 냈지만, 이제는 REST API와 마찬가지로
NaN, 무한대, 그리고 음수인 가격, PER, PBR, 시가총액, 부채비율, 보유 비율을 거부합니다(CLI 종료 코드 1, MCP는 오류 텍스트 반환).
음수 성장률은 여전히 허용합니다. MCP는 여기에 더해 `rsi`(0–100), `volatility_20d`, `short_interest`, `volume`(유한하고 음수가 아님)도 검증합니다.

### 5. 다른 사이트에서 오는 쓰기 요청 거부

CORS는 "응답 읽기"만 제한합니다. `Content-Type: text/plain`인 POST는 "단순 요청"이라 브라우저가 사전 요청 없이 보내므로,
예전에는 어떤 웹 페이지든 방문자의 브라우저로 로컬 서비스의 설정을 바꿀 수 있었습니다(알림 webhook을 다른 곳으로 돌리거나
`/api/config/import`로 임의의 설정 항목을 바꾸는 등). 이제 대시보드와 REST API는 POST / PUT / PATCH / DELETE에 대해:

- `Origin`이 있으면 서비스 자신과 같은 출처이거나 허용된 CORS 출처(기본은 로컬, 2절 참고)에서 온 요청만 받습니다.
  `Origin: null`은 항상 거부합니다.
- `Origin`이 없고 `Sec-Fetch-Site: cross-site`이면 거부합니다.
- 거부하면 403 `{"error": "cross_site_request", ...}`를 반환합니다. curl, 스크립트, MCP 클라이언트는 이런 헤더를 보내지 않으므로 영향이 없습니다.

또한 `/api/export`가 PDF용으로 만드는 HTML은 제목, 머리글, 셀, 파라미터를 이스케이프합니다(weasyprint는 HTML이 참조하는
리소스, 예를 들어 `<img src="file://...">`를 가져오기 때문). 대시보드의 예비 오류 페이지도 내용을 이스케이프합니다.

**마이그레이션:** 로컬에서만 쓴다면 할 일이 없습니다. 리버스 프록시 뒤에 둔다면 프록시가 원래 `Host`(nginx는 `proxy_set_header Host $host;`)나 `X-Forwarded-Host`를 넘기게 하거나, 공개 주소를 `AUGUR_CORS_ORIGINS`에 추가하십시오. 다른 도메인에 둔 프런트엔드에서 쓰기가 필요하면 그 출처를 `AUGUR_CORS_ORIGINS`에 추가하십시오.

## 조치가 필요한 사람

- 대시보드나 REST API를 로컬 컴퓨터 밖(LAN, 포트 포워딩, 인터넷)에 노출했던 사용자: v15.0.1로 업데이트하고, 논점 일지,
  결정, 질문, 사용자 정의 투자자에 모르는 내용이 없는지 확인한 뒤 알림 설정의 봇 토큰을 교체하십시오.
- 대시보드 알림 설정을 써 본 사용자: 예전 `src/config/notifications.yaml`(또는 `<설치 위치>/config/notifications.yaml`)을
  삭제하십시오. 새 파일은 `<데이터 디렉터리>/notifications.yaml`입니다.

## 후속 과제(v15.0.1에서 처리하지 않음)

- wheel의 최상위 패키지 이름 `dashboard`, `skills`는 너무 일반적이어서 다른 패키지와 충돌할 수 있습니다. 이름을 바꾸면 import 경로와 엔트리 포인트가 바뀌므로 이후 버전으로 미룹니다.
- CSRF 토큰은 없습니다: 5절의 `Origin` / `Sec-Fetch-Site` 검사로 브라우저가 보내는 교차 사이트 쓰기는 막지만,
  WebSocket(`/ws`)은 `Origin`을 확인하지 않고, GET 엔드포인트(알림 토큰을 돌려주는 설정 엔드포인트 포함)는 로컬 출처에서 읽을 수 있습니다.
  로그인이 없는 상태에서는 이것도 여전히 "로컬 컴퓨터에서만 사용"에 의존합니다.
- 예전 위치의 `notifications.yaml`은 계속 읽히며, 자동으로 삭제되거나 권한이 바뀌지 않습니다.
