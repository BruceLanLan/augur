> この翻訳は v15.1.0 時点の [docs/SECURITY.md](../SECURITY.md) に基づきます。内容が異なる場合は原文が優先されます。

# セキュリティについて

Augur のダッシュボード（`augur dashboard`）と REST API（`augur serve`）は既定で**ログインがなく**、設計上ローカルマシンでの利用だけを想定しています。これらをインターネットに直接公開しないでください。リモートからアクセスする必要がある場合は、認証付きのリバースプロキシの背後に置き、[self-hosted-guide.md](../self-hosted-guide.md) に従って API token を有効にしてください。

## v15.0.1 のセキュリティ修正と移行の説明

### 1. ページ内の格納型 XSS（/thesis、/compare など）

論点ログ、意思決定、質問、カスタム投資家の名前など、ユーザーが書き込みページが表示する内容は、以前は複数の箇所でそのまま HTML に連結されていました。現在は：

- テンプレート内で HTML を連結する箇所はすべて `escapeHtml`（`& < > " '` をエスケープ）を通し、インラインのイベント引数には `jsArg`、URL の断片には `encodeURIComponent` を使います。`tests/test_dashboard_xss_sweep.py` がテンプレートを静的にスキャンするため、新たにエスケープされていない連結を加えるとテストが失敗します。
- 書き込み用のエンドポイントでも同時に検証します：`/api/thesis/create`、`/api/questions/add`、`/api/decisions/record` のティッカーはウォッチリストと同じルールで検証し、意思決定のアクションは buy / sell / hold / wait のいずれかに限り、テキストには長さの上限があります。カスタム投資家の名前には `` < > " ` `` を含めることができず、重みのキーにも同じ文字や制御文字は使えません（最大 64 文字）。

**移行：** 操作は不要です。以前に保存したデータは通常どおり表示されますが、エスケープされます。

### 2. CORS は既定でローカルマシンのオリジンのみ許可

以前、ダッシュボードと REST API の CORS の既定値は `*` で、どのウェブページでもローカルのサービスのレスポンス（保有銘柄、通知設定にある bot token など）を読み取れました。現在の既定では `http(s)://localhost`、`127.0.0.1`、`[::1]`（任意のポート）だけを許可します。ダッシュボードが自身のエンドポイントを呼ぶのは同一オリジンのリクエストなので、影響はありません。

**移行：** 別のドメインにデプロイしたフロントエンドからクロスオリジンで Augur を呼び出す場合は、`AUGUR_CORS_ORIGINS="https://your.app"`（カンマ区切り）を設定してください。本当に任意のオリジンが必要な場合は、明示的に `AUGUR_CORS_ORIGINS="*"` を設定してください。旧変数の `AUGUR_CORS_ALLOW_ORIGINS` もフォールバックとして引き続き読み込まれます（v15.1 からは `AUGUR_CORS_ORIGINS` が未設定のときだけ読み込み、非推奨である旨をログに出します。空の値の意味は後述の v15.1 第 4 節を参照）。

### 3. カスタム投資家と通知設定の保存先をデータディレクトリに変更

以前、ダッシュボードはカスタム投資家の YAML をパッケージディレクトリの横（`<安装位置>/personas/custom/`）に、通知設定（bot token を含む）を `<安装位置>/config/notifications.yaml` に書き込んでいました（「安装位置」はインストール先）。前者は CLI / MCP から読めず、後者は git のチェックアウト内で誤ってコミットされるおそれがありました。現在は：

- カスタム投資家は `<数据目录>/personas/custom/` に書き込みます（「数据目录」はデータディレクトリで、既定は `~/.augur`、`AUGUR_DATA_DIR` で変更可能）。
  レジストリは「データディレクトリ → リポジトリの `personas/custom/` → 旧来のパッケージ横のディレクトリ → カレントディレクトリの `personas/custom/`」の順に読み込み、同じ id の場合は先に読んだものが優先されます。
- 通知設定は `<数据目录>/notifications.yaml` に権限 0600 で書き込みます。`config.yaml` も保存時に 0600 に設定します。
  旧来の場所にある `notifications.yaml` には書き込みません。v15.1 からは最初に読み込んだときにデータディレクトリへコピーします（後述の v15.1 第 3 節を参照）。
- エンドポイントのレスポンスは絶対パスを返さなくなりました。保存後の読み込みに失敗した場合、`hot_loaded` は `false` です。
- カスタム投資家に組み込みのマスターの id（例：`buffett`）は使えず、ダッシュボードと MCP の `augur_create_persona` のどちらも拒否します。

**移行：** 旧来の場所のファイルも引き続き読み込まれるため、すぐに操作する必要はありません。旧来の `personas/custom/*.yaml` と `config/notifications.yaml` をデータディレクトリに移し、古いファイルを削除することをお勧めします（特に token を含む通知設定）。`.gitignore` はすでにこの二つの旧来の場所を無視しています。

### 4. 手動指標の検証が CLI / MCP でも REST と一致

以前は `augur analyze/consensus/debate --pe nan` のような指定でも結論を出していましたが、現在は REST API と同様に、NaN、無限大、および負の価格、株価収益率、株価純資産倍率、時価総額、負債比率、保有比率を拒否します（CLI は終了コード 1、MCP はエラーのテキストを返します）。
負の成長率は引き続き許可します。MCP ではさらに `rsi`（0〜100）、`volatility_20d`、`short_interest`、`volume`（有限かつ非負）も検証します。

### 5. 他のサイトからの書き込みを拒否

CORS が制限するのは「レスポンスの読み取り」だけです。`Content-Type: text/plain` の POST は「単純リクエスト」で、ブラウザはプリフライトなしに送信するため、以前はどのウェブページでも訪問者のブラウザを使ってローカルのサービスの設定を書き換えられました（通知の webhook を別の宛先に向ける、`/api/config/import` で任意の設定項目を変えるなど）。現在、ダッシュボードと REST API は POST / PUT / PATCH / DELETE について：

- `Origin` があるときは、サービス自身と同一オリジンか、許可された CORS オリジン（既定はローカル。第 2 節を参照）からのリクエストだけを受け付けます。`Origin: null` は常に拒否します。
- `Origin` がなく `Sec-Fetch-Site: cross-site` のときは拒否します。
- 拒否したときは 403 `{"error": "cross_site_request", ...}` を返します。curl、スクリプト、MCP クライアントはこれらのヘッダーを送らないため影響を受けません。

また、`/api/export` が PDF 用に生成する HTML は、タイトル、見出し、セル、パラメータをエスケープします（weasyprint は HTML が参照するリソース、たとえば `<img src="file://...">` を取得するため）。ダッシュボードの予備のエラーページも内容をエスケープします。

**移行：** ローカルで使うだけなら操作は不要です。リバースプロキシの背後に置く場合は、プロキシが元の `Host`（nginx なら `proxy_set_header Host $http_host;` を `location /` と `location /ws/` の両方に。`$host` は既定以外のポートを落とします。[self-hosted-guide.md](../self-hosted-guide.md) を参照）か `X-Forwarded-Host` を渡すようにするか、公開アドレスを `AUGUR_CORS_ORIGINS` に加えてください。別のドメインに置いたフロントエンドから書き込みが必要な場合は、そのオリジンを `AUGUR_CORS_ORIGINS` に加えてください。


## v15.1 のセキュリティの仕上げ

### 1. WebSocket（`/ws/*`）が `Origin` を確認

WebSocket のハンドシェイクは CORS の制約を受けないため、以前はどのウェブページでもローカルの `/ws/analyze`、`/ws/committee`、`/ws/prices`、`/ws/workflow`、`/ws/workspace` に接続し、サーバーが送る内容を読み取れました。現在はハンドシェイクの `Origin` を第 5 節と同じ規則（`augur.cors.foreign_origin`）で判定します：サービス自身と同一オリジン（`Host` / `X-Forwarded-Host`）か、許可された CORS オリジンの場合だけ受け付けます。`Origin: null` と他のサイトは常に 1008 で切断します（HTTP のレベルでは 403）。`Origin` を送らないクライアント（スクリプト、コマンドラインツール）は影響を受けません。API token を有効にしている場合は、オリジンのチェックが token のチェックより先に行われます。

**移行（リバースプロキシの利用者は必読・互換性のない変更）：** 以前の [self-hosted-guide.md](../self-hosted-guide.md) にあった nginx の設定では `location /ws/` が `Host` を渡しておらず、nginx は `Host` を `proxy_pass` のアドレス（`127.0.0.1:8000` など）に書き換えます。そのため更新後は、ダッシュボードのリアルタイム分析やワークスペースの同期などの WebSocket が拒否されます。`location /ws/` にも `proxy_set_header Host $http_host;` を加えてください。サイトが既定のポート（80/443）以外で動いている場合、`$host` はポートを含まないため同一オリジンの書き込みも拒否されます。したがって両方の箇所で `$http_host`（ブラウザが送ったポートを保持します）を使ってください。ガイドは更新済みで、実際の nginx を使ってローカルで検証しています（後述の「検証記録」を参照）。ガイドの設定は次のとおりです。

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

### 2. 設定系のエンドポイントがシークレットを返さない

`GET /api/notifications/config`、`GET /api/cron/config`（および `PUT` のレスポンス）は、token、webhook URL、API key の値を返さず、`{"set": true, "last4": "abcd"}` を返します（`last4` は値が 16 文字以上のときだけ付き、未設定なら `{"set": false}`）。`GET /api/config` は従来の `***` + 末尾 4 文字の形式のままですが、webhook URL、短い値（`***` のみ表示）、入れ子の `datasource_keys` も対象になりました。`GET /api/config/export` も既定でマスクします。シークレットを含む完全なバックアップが必要な場合は `?include_secrets=1` を使ってください。

書き込み用のエンドポイント（`POST /api/notifications/config`、`PUT /api/cron/config`、`POST /api/config/import` の `notifications` / `datasource_keys`）は**マージ**になりました：送らなかったフィールドは元の値のままです。シークレットのフィールドが空、`null`、`***…`、または GET で読み返した `{"set": true}` のときは保存済みの値を保持し、`{"set": false}` を送ると削除します。これで古い問題も直りました：シグナルページでしきい値とチャネルだけを保存したり、設定ページでチャネルを一つだけ保存したりすると、ほかの token まで消えていました。

**移行：** これらの GET エンドポイントから token を読み取っていたスクリプトは、`<数据目录>/notifications.yaml` を読むか、`/api/config/export?include_secrets=1` を使うように変更してください。

### 3. 旧来の場所の `notifications.yaml` を自動で移行

データディレクトリにまだ `notifications.yaml` がなく、旧来の場所（`<安装位置>/config/notifications.yaml`）にある場合、通知設定を最初に読み込んだときに内容を `<数据目录>/notifications.yaml`（権限 0600）にコピーします。古いファイルを変更、削除、権限変更することはなく、書き込むこともありません。古いファイルが残っている間は、サービスのログに通知が出て（フルパス付き、プロセスごとに 1 回）、設定ページとシグナルページにも通知が表示されます（パスなし）。データディレクトリにすでにファイルがある場合はそちらが優先され、古いファイルで上書きされることはありません。

**移行：** 通知が出たら古いファイルを削除するだけです。

### 4. `AUGUR_CORS_ORIGINS` の値

| 設定 | 意味 |
|---|---|
| 未設定 | 既定：ローカルのオリジン（`localhost` / `127.0.0.1` / `[::1]`、任意のポート）を許可 |
| `AUGUR_CORS_ORIGINS=""`（設定済みで空、または空白とカンマだけ） | クロスオリジンを一切許可しません。ローカルの別のポートも不可で、サービス自身のページだけがレスポンスを読み、書き込みを送れます |
| `AUGUR_CORS_ORIGINS="https://a.example,https://b.example"` | 列挙したオリジンだけを許可 |
| `AUGUR_CORS_ORIGINS="*"` | 任意のオリジンからの読み取りを許可（資格情報なし）。クロスサイトの書き込みも通るため、本当に必要なときだけ使ってください |

非推奨の `AUGUR_CORS_ALLOW_ORIGINS` は `AUGUR_CORS_ORIGINS` が未設定のときだけ読み込まれ、規則は同じです（設定済みで空ならクロスオリジンを許可しません）。また、非推奨である旨をログに 1 回出します。両方を設定した場合は、たとえ空でも `AUGUR_CORS_ORIGINS` が優先されます。

**移行：** 以前 `AUGUR_CORS_ORIGINS` を空文字列に設定していたデプロイは、既定（ローカルのオリジンを許可）と同じ扱いでした。今後はローカルの別のポートにあるフロントエンドを拒否します。以前の動作が必要なら、この変数を削除してください。

### 5. XSS の静的スキャンの死角を解消

`tests/test_dashboard_xss_sweep.py` は現在、次のように動作します：`innerHTML` / `outerHTML` / `insertAdjacentHTML` / `document.write` への代入を（その行に HTML リテラルがなくても）スキャンします。複数行にまたがる `+` の連結を一つの式としてまとめて検査します。`t(...).replace(...)`、`escapeHtml(...).replace(...)` では置換後の値自体が安全であることを求めます。数値系の関数名は、式全体がその呼び出しである場合だけ安全とみなします（以前は式のどこに現れても通していました）。`signalText()` はプレーンテキストなので安全とはみなさず、`signalLabel()` はエスケープ済みです。以前の死角にはそれぞれ対応するテストケースがあります（`tests/test_xss_scanner_blind_spots_v151.py`）。新たに検出された 36 か所は一つずつ確認し、すべてエスケープ済みか数値・定数のみで、修正が必要なテンプレートは見つかりませんでした。

### 検証記録（リバースプロキシ）

ローカルで Homebrew の nginx 1.31 をリバースプロキシにし（ダッシュボードは `127.0.0.1:18731`）、curl でブラウザを模擬しました（`--resolve augur.test:<port>:127.0.0.1`、`Origin` / `Sec-Fetch-Site` 付き）：

| シナリオ | 旧ガイドの設定（`$host`、`/ws/` は Host を渡さない）、ポート 18732 | 新ガイドの設定（両方で `$http_host`）、ポート 18733 |
|---|---|---|
| 同一オリジンの書き込み `POST /api/thesis/create` | 403（`$host` がポートを落とす） | 200 |
| 外部サイト `Origin: https://evil.example` からの `text/plain` の書き込み | 403 | 403 |
| 同一オリジンの WebSocket ハンドシェイク `/ws/workspace` | 403 | 101 |
| 外部サイトからの WebSocket ハンドシェイク | 403 | 403 |

旧設定でも既定のポート（`Host: augur.test`、`Origin: http://augur.test`）では書き込みが 200 になりますが、WebSocket は 403 のままです。外部サイトからの書き込みが 403 を返したあと、バックエンドに論点が増えていないことも確認しました。

## 対応が必要な人

- （v15.1）リバースプロキシの背後に置いている人：[self-hosted-guide.md](../self-hosted-guide.md) に従い、`location /` と `location /ws/` の両方で `proxy_set_header Host $http_host;` を渡してください。そうしないと WebSocket が拒否されます。
- （v15.1）スクリプトで `GET /api/notifications/config` / `GET /api/cron/config` から token を読み取っている人：データディレクトリのファイルを読むか、`/api/config/export?include_secrets=1` を使ってください。
- ダッシュボードや REST API をローカルマシンの外（LAN、ポート転送、インターネット）に公開していた人：v15.0.1 に更新し、論点ジャーナル、意思決定、質問、カスタム投資家に見覚えのない内容がないか確認し、通知設定のボットトークンを交換してください。
- ダッシュボードの通知設定を使ったことがある人：古い `src/config/notifications.yaml`（または `<インストール先>/config/notifications.yaml`）を削除してください。新しいファイルは `<データディレクトリ>/notifications.yaml` です。

## 今後の課題

- wheel のトップレベルのパッケージ名 `dashboard`、`skills` は汎用的すぎて、他のパッケージと衝突するおそれがあります。名前の変更はインポートパスとエントリーポイントに関わるため、今後のバージョンに回します。
- CSRF トークンもログインもありません：クロスサイトの書き込みは `Origin` / `Sec-Fetch-Site` のチェックで防ぎ、WebSocket も `Origin` を確認し（v15.1）、設定系の GET はシークレットを返さなくなりました（v15.1）。ただし他の GET エンドポイント（ポートフォリオ、論点など）や `?include_secrets=1` のエクスポートは許可されたオリジン（既定ではローカルの任意のポート）から読めます。ログインがない以上、これは依然として「ローカルマシンでのみ使う」ことに依存しています。
- ~~WebSocket（`/ws`）が `Origin` を確認しない~~：v15.1 で対応（前述の v15.1 第 1 節）。
- ~~GET のエンドポイントが通知トークンを返す~~：v15.1 で対応（第 2 節）。
- ~~古い場所の `notifications.yaml` が引き続き読み込まれ、自動では削除も権限変更もされない~~：v15.1 からデータディレクトリにコピーし、削除を促します（第 3 節）。古いファイル自体は自動では削除されないため、ご自身で削除してください。
- ~~`AUGUR_CORS_ORIGINS=""` の意味が不明確~~：v15.1 で明文化（第 4 節）。
