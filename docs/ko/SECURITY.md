> 이 번역은 v15.1.0 시점의 [docs/SECURITY.md](../SECURITY.md)를 따릅니다. 내용이 다르면 원문이 우선합니다.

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
`AUGUR_CORS_ORIGINS="*"`를 명시적으로 설정하세요. 예전 변수 `AUGUR_CORS_ALLOW_ORIGINS`도 대체 수단으로 계속 읽힙니다
(v15.1부터는 `AUGUR_CORS_ORIGINS`가 설정되지 않았을 때만 읽고, 지원 중단 안내를 로그에 남깁니다. 빈 값의 의미는 아래 v15.1 4절 참고).

### 3. 사용자 정의 투자자와 알림 설정을 데이터 디렉터리에 저장하도록 변경

예전에는 대시보드가 사용자 정의 투자자 YAML을 패키지 디렉터리 옆(`<安装位置>/personas/custom/`)에,
알림 설정(bot token 포함)을 `<安装位置>/config/notifications.yaml`에 썼습니다(安装位置 = 설치 위치). 전자는 CLI / MCP가 읽을 수 없었고,
후자는 git 체크아웃에서 실수로 커밋될 수 있었습니다. 이제는:

- 사용자 정의 투자자는 `<数据目录>/personas/custom/`에 씁니다(数据目录 = 데이터 디렉터리, 기본값은 `~/.augur`이고 `AUGUR_DATA_DIR`로 바꿀 수 있음).
  레지스트리는 "데이터 디렉터리 → 저장소의 `personas/custom/` → 예전 패키지 옆 디렉터리 → 현재 디렉터리의 `personas/custom/`"
  순서로 읽으며, 같은 id는 앞의 것을 따릅니다.
- 알림 설정은 `<数据目录>/notifications.yaml`에 권한 0600으로 씁니다. `config.yaml`도 저장할 때 0600으로 설정합니다.
  예전 위치의 `notifications.yaml`에는 쓰지 않습니다. v15.1부터는 처음 읽을 때 데이터 디렉터리로 복사합니다(아래 v15.1 3절 참고).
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

**마이그레이션:** 로컬에서만 쓴다면 할 일이 없습니다. 리버스 프록시 뒤에 둔다면 프록시가 원래 `Host`(nginx는 `location /`와 `location /ws/` 모두에 `proxy_set_header Host $http_host;`. `$host`는 기본값이 아닌 포트를 버립니다. [self-hosted-guide.md](../self-hosted-guide.md) 참고)나 `X-Forwarded-Host`를 넘기게 하거나, 공개 주소를 `AUGUR_CORS_ORIGINS`에 추가하십시오. 다른 도메인에 둔 프런트엔드에서 쓰기가 필요하면 그 출처를 `AUGUR_CORS_ORIGINS`에 추가하십시오.

## v15.1의 보안 마무리

### 1. WebSocket(`/ws/*`)이 `Origin`을 확인

WebSocket 핸드셰이크는 CORS의 제약을 받지 않아서, 예전에는 어떤 웹 페이지든 로컬의 `/ws/analyze`, `/ws/committee`,
`/ws/prices`, `/ws/workflow`, `/ws/workspace`에 연결해 서버가 보내는 내용을 읽을 수 있었습니다. 이제 핸드셰이크의
`Origin`을 5절과 같은 규칙(`augur.cors.foreign_origin`)으로 판단합니다. 서비스 자신과 같은 출처(`Host` /
`X-Forwarded-Host`)이거나 허용된 CORS 출처일 때만 받아들이고, `Origin: null`과 다른 사이트는 항상 1008로 닫습니다
(HTTP 수준에서는 403). `Origin`을 보내지 않는 클라이언트(스크립트, 명령줄 도구)는 영향이 없습니다. API token을
켠 경우 출처 검사가 token 검사보다 먼저 이루어집니다.

**마이그레이션(리버스 프록시 사용자 필독, 호환되지 않는 변경):** 예전 [self-hosted-guide.md](../self-hosted-guide.md)의
nginx 설정은 `location /ws/`에서 `Host`를 넘기지 않았고, 그러면 nginx가 `Host`를 `proxy_pass` 주소(예: `127.0.0.1:8000`)로
바꿉니다. 따라서 업그레이드 후에는 대시보드의 실시간 분석, 작업 공간 동기화 같은 WebSocket이 거부됩니다.
`location /ws/`에도 `proxy_set_header Host $http_host;`를 추가하세요. 사이트가 기본 포트(80/443)가 아닌 곳에 있으면
`$host`에는 포트가 없어서 같은 출처의 쓰기 요청도 거부되므로, 두 곳 모두 `$http_host`(브라우저가 보낸 포트를 유지)를
써야 합니다. 가이드는 이미 고쳤고, 로컬에서 실제 nginx로 검증했습니다(아래 "검증 기록" 참고). 가이드의 설정은 다음과 같습니다.

```nginx
server {
    listen 443 ssl;
    server_name augur.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### 2. 설정 엔드포인트가 더 이상 비밀 값을 돌려주지 않음

`GET /api/notifications/config`, `GET /api/cron/config`(그리고 `PUT`의 응답)는 token, webhook URL, API key의 값을
돌려주지 않고 `{"set": true, "last4": "abcd"}`를 돌려줍니다(값이 16자 이상일 때만 `last4`가 붙고, 설정되지 않았으면
`{"set": false}`). `GET /api/config`는 기존의 `***` + 마지막 4자 형식을 유지하지만, 이제 webhook URL, 짧은 값
(`***`만 표시), 중첩된 `datasource_keys`도 가립니다. `GET /api/config/export`도 기본적으로 가립니다. 비밀 값을 포함한
전체 백업이 필요하면 `?include_secrets=1`을 쓰세요.

쓰기 엔드포인트(`POST /api/notifications/config`, `PUT /api/cron/config`, `POST /api/config/import`의
`notifications` / `datasource_keys`)는 **병합** 방식으로 바뀌었습니다. 보내지 않은 필드는 원래 값을 유지하고, 비밀 값
필드가 비어 있거나 `null`, `***…`, 또는 GET으로 읽어 온 `{"set": true}`이면 저장된 값을 유지하며, `{"set": false}`를
보내면 지웁니다. 이로써 예전 문제도 고쳐졌습니다. 시그널 페이지에서 임계값과 채널만 저장하거나 설정 페이지에서
채널 하나만 저장하면 다른 token까지 함께 지워졌습니다.

**마이그레이션:** 이 GET 엔드포인트에서 token을 읽던 스크립트는 `<数据目录>/notifications.yaml`을 읽거나
`/api/config/export?include_secrets=1`을 쓰도록 바꾸세요.

### 3. 예전 위치의 `notifications.yaml` 자동 이전

데이터 디렉터리에 아직 `notifications.yaml`이 없고 예전 위치(`<安装位置>/config/notifications.yaml`)에 있으면,
알림 설정을 처음 읽을 때 내용을 `<数据目录>/notifications.yaml`(권한 0600)로 복사합니다. 예전 파일은 수정, 삭제,
권한 변경을 하지 않으며 절대 쓰지도 않습니다. 예전 파일이 남아 있는 동안에는 서비스 로그에 안내가 나오고(전체 경로 포함,
프로세스마다 한 번), 설정 페이지와 시그널 페이지에도 안내가 뜹니다(경로 없음). 데이터 디렉터리에 이미 파일이 있으면
그것을 따르며 예전 파일로 덮어쓰지 않습니다.

**마이그레이션:** 안내가 보이면 예전 파일을 지우면 됩니다.

### 4. `AUGUR_CORS_ORIGINS`의 값

| 설정 | 의미 |
|---|---|
| 설정하지 않음 | 기본값: 로컬 출처(`localhost` / `127.0.0.1` / `[::1]`, 임의의 포트) 허용 |
| `AUGUR_CORS_ORIGINS=""`(설정했지만 비어 있거나 공백·쉼표만 있음) | 교차 출처를 전혀 허용하지 않으며 로컬의 다른 포트도 안 됩니다. 서비스 자신의 페이지만 응답을 읽고 쓰기 요청을 보낼 수 있습니다 |
| `AUGUR_CORS_ORIGINS="https://a.example,https://b.example"` | 나열한 출처만 허용 |
| `AUGUR_CORS_ORIGINS="*"` | 임의의 출처에서 읽기 허용(자격 증명 없음). 교차 사이트 쓰기도 통과하므로 정말 필요할 때만 쓰세요 |

지원 중단된 `AUGUR_CORS_ALLOW_ORIGINS`는 `AUGUR_CORS_ORIGINS`가 설정되지 않았을 때만 읽고 규칙은 같으며(설정했지만
비어 있어도 교차 출처를 허용하지 않음), 지원 중단 안내를 로그에 한 번 남깁니다. 두 변수가 모두 설정되어 있으면
비어 있더라도 `AUGUR_CORS_ORIGINS`를 따릅니다.

**마이그레이션:** 예전에 `AUGUR_CORS_ORIGINS`를 빈 문자열로 설정한 배포는 기본값(로컬 출처 허용)과 같았지만,
이제는 로컬의 다른 포트에 있는 프런트엔드를 거부합니다. 예전 동작이 필요하면 이 변수를 지우세요.

### 5. XSS 정적 스캔의 사각지대 보완

`tests/test_dashboard_xss_sweep.py`는 이제 `innerHTML` / `outerHTML` / `insertAdjacentHTML` / `document.write`
대입을(그 줄에 HTML 리터럴이 없어도) 스캔하고, 여러 줄에 걸친 `+` 이어 붙이기를 하나의 식으로 합쳐 검사하며,
`t(...).replace(...)`, `escapeHtml(...).replace(...)`에서는 바꿔 넣는 값 자체가 안전해야 합니다. 숫자용 함수 이름은 식
전체가 그 호출일 때만 안전한 것으로 봅니다(예전에는 식의 어디에 있든 통과). `signalText()`는 일반 텍스트이므로 안전한
것으로 보지 않고, `signalLabel()`은 이스케이프된 값입니다. 예전의 사각지대마다 대응하는 테스트 사례가 있습니다
(`tests/test_xss_scanner_blind_spots_v151.py`). 새로 잡힌 36곳은 하나하나 확인했으며, 모두 이스케이프되었거나 숫자·상수만
담고 있어 고쳐야 할 템플릿은 없었습니다.

### 검증 기록(리버스 프록시)

로컬에서 Homebrew의 nginx 1.31을 리버스 프록시로 두고(대시보드는 `127.0.0.1:18731`), curl로 브라우저를 흉내 냈습니다
(`--resolve augur.test:<port>:127.0.0.1`, `Origin` / `Sec-Fetch-Site` 포함):

| 시나리오 | 예전 가이드 설정(`$host`, `/ws/`는 Host를 넘기지 않음), 포트 18732 | 새 가이드 설정(두 곳 모두 `$http_host`), 포트 18733 |
|---|---|---|
| 같은 출처 쓰기 `POST /api/thesis/create` | 403(`$host`가 포트를 버림) | 200 |
| 외부 사이트 `Origin: https://evil.example`의 `text/plain` 쓰기 | 403 | 403 |
| 같은 출처 WebSocket 핸드셰이크 `/ws/workspace` | 403 | 101 |
| 외부 사이트 WebSocket 핸드셰이크 | 403 | 403 |

예전 설정도 기본 포트(`Host: augur.test`, `Origin: http://augur.test`)에서는 쓰기가 200이지만 WebSocket은 여전히 403입니다.
외부 사이트의 쓰기가 403을 받은 뒤 백엔드에 투자 논지가 새로 생기지 않았음도 확인했습니다.

## 조치가 필요한 사람

- (v15.1) 리버스 프록시 뒤에 둔 사용자: [self-hosted-guide.md](../self-hosted-guide.md)에 따라 `location /`와
  `location /ws/` 두 곳 모두에서 `proxy_set_header Host $http_host;`를 넘기십시오. 그렇지 않으면 WebSocket이 거부됩니다.
- (v15.1) 스크립트로 `GET /api/notifications/config` / `GET /api/cron/config`에서 token을 읽던 사용자: 데이터 디렉터리의
  파일을 읽거나 `/api/config/export?include_secrets=1`을 쓰십시오.
- 대시보드나 REST API를 로컬 컴퓨터 밖(LAN, 포트 포워딩, 인터넷)에 노출했던 사용자: v15.0.1로 업데이트하고, 논점 일지,
  결정, 질문, 사용자 정의 투자자에 모르는 내용이 없는지 확인한 뒤 알림 설정의 봇 토큰을 교체하십시오.
- 대시보드 알림 설정을 써 본 사용자: 예전 `src/config/notifications.yaml`(또는 `<설치 위치>/config/notifications.yaml`)을
  삭제하십시오. 새 파일은 `<데이터 디렉터리>/notifications.yaml`입니다.

## 후속 과제

- wheel의 최상위 패키지 이름 `dashboard`, `skills`는 너무 일반적이어서 다른 패키지와 충돌할 수 있습니다. 이름을 바꾸면 import 경로와 엔트리 포인트가 바뀌므로 이후 버전으로 미룹니다.
- CSRF 토큰과 로그인은 없습니다: 교차 사이트 쓰기는 `Origin` / `Sec-Fetch-Site` 검사로 막고, WebSocket도 `Origin`을 확인하며(v15.1), 설정 GET은 더 이상 비밀 값을 돌려주지 않습니다(v15.1). 다만 다른 GET 엔드포인트(포트폴리오, 투자 논지 등)와 `?include_secrets=1` 내보내기는 허용된 출처(기본값은 로컬의 모든 포트)에서 읽을 수 있습니다. 로그인이 없는 상태에서는 여전히 "로컬 컴퓨터에서만 사용"에 의존합니다.
- ~~WebSocket(`/ws`)이 `Origin`을 확인하지 않음~~: v15.1에서 처리(위 v15.1 1절).
- ~~GET 엔드포인트가 알림 토큰을 돌려줌~~: v15.1에서 처리(2절).
- ~~예전 위치의 `notifications.yaml`이 계속 읽히며 자동으로 삭제되거나 권한이 바뀌지 않음~~: v15.1부터 데이터 디렉터리로 복사하고 삭제를 안내합니다(3절). 예전 파일 자체는 여전히 자동으로 삭제되지 않으므로 직접 지워야 합니다.
- ~~`AUGUR_CORS_ORIGINS=""`의 의미가 불분명함~~: v15.1에서 명시(4절).
