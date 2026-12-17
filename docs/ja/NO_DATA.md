> この翻訳は v15.0.1 時点の [docs/NO_DATA.md](../NO_DATA.md) に基づきます。内容が異なる場合は原文が優先されます。

# データが取得できないときは結論を出さない（v14.5）

以前は、すべてのデータソースが失敗したとき（ネットワーク断、yfinance のレート制限、存在しないティッカー）、augur はすべてゼロの指標で 18 人のマスターに採点させ、いつもどおり「NEUTRAL 4.6/10、信頼度 57%」や強気のポイント、数百行のレポートを出力していました。v14.5 以降、データ層がデータなしとマークしたコンテキストでは一律に**コンセンサスを出さず**、その理由を明示します。

## 判定ルール

指標がゼロかどうかではなく、データ層が付けたマークだけを見ます：

| `data_source` | 意味 |
|---|---|
| `"none"` | すべてのデータソースが失敗（`data_error` に各ソースの失敗理由を付記） |
| `"error"` | ティッカー自体が不正で、データ取得を行っていない |

もう一つのケースは**気配値のみ**の場合です：データソースが価格、出来高、当日の値動きだけを返し、ファンダメンタルズとテクニカル指標（PE、PB、ROE、時価総額、SMA20/50 など）がすべて既定値のままのものです。データ層が取得したファンド以外のコンテキストが気配値だけの場合も、同様にコンセンサスを出しません（`metadata["data_quality"]="price_only"`）。`augur fetch` は通常どおり価格を表示し、その他のフィールドは `n/a` と表示して、終了コード 0 で終わります。ファンドにはこのルールは適用されません（ファンドにはもともと企業のファンダメンタルズがなく、ファンドの棄権ルールで処理されます）。（v15 以降、stooq はエンドポイントが 404 を返すためデフォルトのチェーンから外されましたが、このルールは気配値だけを返す他のデータソースには引き続き適用されます。）

手動で渡した指標（`--pe`、`?pe=`、MCP のパラメータ）で構築したコンテキストにはこのマークがなく、通常どおり分析します。`augur committee` と cron のウォッチリストは、データ取得に失敗してもユーザーが上書き用の指標を与えていれば、手動データとして分析します。失敗した取得結果は 3 分間のキャッシュに入らないため、再試行すると実際に再取得します。

## コンセンサスエンジン

`ConsensusEngine.compute()` はデータなしのコンテキストを受け取ると、ファンドの「コンセンサスを出さない」と同じ契約を返します：`score=5.0`（プレースホルダー）、`confidence=0`、`metadata["consensus_withheld"]=True`、さらに以下を加えます：

| フィールド | 値 |
|---|---|
| `metadata["withheld_code"]` | `"no_data"`（ファンドで適用できるマスターが足りない場合は `"fund_too_few_applicable"`） |
| `metadata["withheld_reason"]` | ローカライズされた説明文（中国語 / 英語） |
| `metadata["data_source"]` / `metadata["data_error"]` | データ層のマークと理由 |
| `metadata["data_quality"]` | `"none"`（データなし）または `"price_only"`（気配値のみ） |
| `metadata["position_pct"]` | `0.0` |

重み付け、リスクによる拒否、ポジション計算は行わず、学習記録も書き込みません（過去の予測の満期確定は通常どおり行います）。`key_findings` と `risks` は空です。`augur.consensus_display.display_signal()` は `WITHHELD (no data)` と表示します。2026-12 より前に保存された記録には `withheld_code` がなく、`withheld_code()` はそれをファンドとして扱います。

`withheld_code` はプログラムが判定に使う安定した値で、`withheld_reason` は常に人が読むための文章です。

## コマンドラインの終了コード

`augur analyze` / `consensus` / `report` / `fetch` / `committee`：

| 終了コード | 意味 |
|---|---|
| 0 | 正常 |
| 1 | コマンド失敗（パラメータ不正、依存関係の欠落、分析中の例外など） |
| 2 | click の使用法エラー |
| **3** | **価格データが取得できず、結論を出さない**（`augur.cli_helpers.NO_DATA_EXIT_CODE`） |

v15：形式が不正で、データ層が直接拒否するティッカー（例：`AA;PL`、`data_source="error"`）はパラメータ不正として扱い、終了コード **1**（`INVALID_TICKER_EXIT_CODE`）で終わり、3 ではなくなりました。形式は正しいがデータが取得できないティッカー（例：`ZZZZQX`）は引き続き 3 です。

終了前に「利用できる価格データがない」こと、データソースと理由、そして提案（ティッカーを確認する / 後で再試行する / 指標を手動で渡す）を表示します。`--json` を付けた場合、stdout には引き続きパース可能な JSON（`consensus_withheld`、`withheld_code`、`data_source`、`data_error`）を出力し、説明文は stderr に出します。`augur fetch` は RSI 50.0、MACD 0.0000 のような既定値をデータとして表示しなくなりました：データなしのときはすべて `n/a`、気配値はあるが価格履歴がない（SMA が 0）ときは RSI / MACD を `n/a` と表示します。

## REST API

`GET /api/analyze/{ticker}`、`GET /api/report/{ticker}`、`POST /api/report/{ticker}`、および `augur.api` の `/api/analyze` に、トップレベルのフィールドを追加しました（既存のフィールドは変わらず、`status` は引き続き `"ok"`）：

| フィールド | 説明 |
|---|---|
| `consensus_withheld` | 真偽値、常に存在 |
| `withheld_code` | コンセンサスを出さない場合のみ出現：`"no_data"` または `"fund_too_few_applicable"` |
| `withheld_reason` | コンセンサスを出さない場合のみ出現：ローカライズされた説明文 |
| `data_error` | データ層が示した失敗理由（ある場合） |

`data_source` は実際にヒットしたデータソース（`"yfinance"`、`"finnhub"` など）になり、取得できない場合は `"none"` / `"error"` です。以前は取得関数が例外を投げなければ `"yfinance"` と書いていました。取得関数が例外を投げる経路では引き続き `"fallback"` を返します（旧クライアントとの互換のため）が、コンセンサスはやはり出しません。データなしのとき、`provenance.freshness` は `"unavailable"` です。

データなしのとき、`/api/report` の `report` は短い説明文になり、すべてゼロの指標に基づく完全なレポートではなくなりました。

`POST /api/committee` と `/ws/committee` の verdict、`POST /api/batch/analyze`（v15 以降は実際にコンセンサスを実行します。旧来の取得のみの動作は `POST /api/batch/fetch` にあります）の各項目、そして workflow の consensus の結果にも `withheld_code` が付きます。

`GET /api/fetch/{ticker}`：`source` は実際のデータソース（データなしのときは `"none"`）で、`data_available`（真偽値）と `data_error` を追加しました。

## MCP

`augur_analyze`、`augur_consensus`、`augur_debate`、`augur_committee`、`augur_fetch` は、データなしのとき説明文と `Signal: WITHHELD (no data)` を返し、すべてゼロの指標に基づく分析は出さなくなりました。

## ティッカーの正規化

データ層は、サフィックスのない 6 桁の中国 A 株 / 上場ファンドのコードに Yahoo のサフィックスを補います：60/68/90/51/56/58 で始まるもの → `.SS`、00/30/20/15/16 で始まるもの → `.SZ`。北京証券取引所（4/8/92 で始まるもの）は Yahoo に価格データがないため、そのままにします。香港株のコードは Yahoo の慣習に従って 4 桁に揃えます：`00700.HK`、`700.HK` → `0700.HK`。返されるコンテキストの `ticker` は正規化後のコードで、コマンドラインと API はこれを使って履歴と学習サンプルを記録します。

## v14.5.2：入口で一元的に適用

v14.5 のルールは各インターフェースに散らばっており、ボット、ダッシュボードのディベート / 比較 / 単独の見解、workflow、スキルなどの入口では、データなしでも採点してしまうことがありました。v14.5.2 ではルールを三つの入口に集約し、インターフェースは表示だけを担当します：

1. **データ取得の入口** `augur.context_builder.fetch_or_no_data()`：すべてのインターフェースはここからコンテキストを取得します。取得時の例外でも `data_source="none"` と `data_error` を持つコンテキストを返すため、「マークのない空のコンテキスト」はもう生じません。
2. **マスター実行の入口** `DecisionCoordinator.analyze_with_all()` / `analyze_selected()`：コンテキストにデータが欠けている場合は一人のマスターも実行せず、`{}` を返します。インターフェースは `agent.analyze()` を直接呼ばなくなりました（テストがソースコードをスキャンしてこれを確認します。バックテストは過去のコンテキストを使うため対象外です）。
3. **コンセンサスの入口** `ConsensusEngine.compute()`：まずティッカーを正規化し、その後でデータなし / 参加者なしを判定します。

### 空白のコンテキストもデータなしとみなす

データ層のマークがなくても、すべての指標が既定値のコンテキスト（例えば、ボットが指標なしで呼ばれ、データ取得に失敗したときに旧コードが構築する `MarketContext(ticker=...)`）は、同様にデータなしとして扱います。正確なルール（`consensus_display.context_is_blank()`）：

- `data_source` が空、`None`、または `"manual"`（`"none"`/`"error"` のマークがあるものは上記のルールに従い、データ層が実際に取得したコンテキストにはこの条件は適用されません）
- `MarketContext` のすべての数値フィールドが 0、`None`、またはそのフィールドの既定値（例：`rsi=50`、`beta_1y=1.0`、`stoch_d=50`）に等しい
- `etf` 辞書にゼロ以外の数値がない

テキストのフィールド（セクター、社名、通貨）はデータとみなしません。実際の指標が**一つ**でもあれば（例えば `--pe 20` だけを渡した場合）、通常どおり分析します。`context=None`（マスターの結果だけが渡され、コンテキストがない）は空白とみなしません。個々のマスターの `analyze()` には影響がなく、ペルソナのベースライン（"empty" シナリオを含む）も変わりません。

### 参加者なし：`no_personas`

コンセンサスがマスターの結果をゼロ件受け取った場合（例えば `enabled_personas` にスペルミスの id しかない場合）、`score=0.0` を出すのではなく、コンセンサスを出しません：`withheld_code="no_personas"`、表示は `WITHHELD (no personas)`、ポジションサイズは `n/a (no personas)` と表示します。

- ワークスペースが `enabled_personas` を保存するときに id を検証します：未知の id（かつ以前に保存されたことがないもの）はそのままエラーになります。ダッシュボードの `PUT /api/workspace` は 400 を返し、MCP の `augur_workspace_set` は `Error:` を返します。
- ワークスペースのバックアップのインポート（`import_workspace_bundle`）と `workspace.yaml` の手動編集ではこの検証を行いません（バックアップにはこのマシンにない YAML マスターが含まれている可能性があるため）。その場合、分析は `no_personas` としてコンセンサスを出しません。
- `workspace.yaml` が他のプロセスに書き換えられると、ワークスペースのキャッシュは自動的に再読み込みされます。`augur api` は `enabled_personas` が変わるとマスターのレジストリを再構築します。

### 使える重みがない：`no_usable_weight`（v15）

マスターはすべて実行されたものの、重み付けに参加できる読みが一つもない場合はコンセンサスを出しません：`withheld_code="no_usable_weight"`、表示は `WITHHELD (no usable weight)`、ポジションは `n/a (no usable weight)` と表示します。発生する状況：

- すべてのマスターが `ERROR`
- スコアまたは信頼度が NaN / 無限大（こうした読みは先に除外され、その一覧は `metadata["nonfinite_agents"]` にあります）
- すべての重みが 0（例えば、どのマスターの `coverage_confidence` も 0）

旧来の動作：重みの合計が 0 のときは `score=0.0` の中立の読みを出し、一人のマスターのスコアが NaN だとコンセンサス全体が NaN になり、最後に `0.0` に切り詰められても「強気」と表示されていました。現在は、有限でない読みは個別に除外されるだけで、残りのマスターは通常どおり重み付けされます。コマンドラインがこのコードに遭遇した場合、説明を stderr に書き、終了コード 3（データ欠落と同じ分類）で終わります。

### ティッカーの正規化をエンジンと記録に適用

`compute()`、`history.save_analysis()`、`RunTracker` はいずれも先にティッカーを正規化するため、`600519` と `600519.SS` は同じセクターの重み、同じスコアになり、学習記録、満期確定、履歴記録、保存された実行はすべて `600519.SS` をキーにします。各インターフェースが表示し返すのも正規化後のティッカーです。ティッカーで保存済みの実行を探す処理（`report from-run`、earnings-prep の前回の実行）は両側とも正規化後のティッカーで比較するため、旧バージョンで `600519` として保存された実行も見つかります。旧バージョンがサフィックスなしのティッカーで書き込んだ学習記録は移行せず、新しい記録とは統合されません。

### ファンドでの棄権は票に数えない

ファンドでルールが適用されないマスターは、すべてのインターフェースで「棄権 / 適用外」と表示され、スコアはありません（JSON の行では `score` が `null`、`signal` が `"abstain"`、完全な `AgentResponse` のエクスポートではトップレベルに `not_applicable: true` を追加）。強気 / 中立 / 弱気の票数にも数えず、票数とは別に「棄権 N」と表示します。ディベートや比較では、どちらか一方が棄権すると `agreement` / `score_diff` は `null` になります。

### インターフェースごとの動作

| インターフェース | データなしのとき |
|---|---|
| `augur analyze` / `consensus` / `report` / `committee` / `analyze --persona` / `analyze --json` | 終了コード 3 |
| `augur workflow` | まず要約（または JSON）を出力し、その後終了コード 3 で終わる |
| `augur portfolio` | 他のティッカーの処理を続け、その行は `WITHHELD`、スコア `--`、ポジション `n/a (no data)` と表示し、終了コード 0 |
| `augur watch` | `WITHHELD (no data)` と表示し、ポーリングを続ける |
| 任意のコマンドで `no_personas` が発生 | 説明を stderr に書き、終了コード 1 |
| `augur analyze` / `consensus` / `report` で `no_usable_weight` が発生（v15） | 説明を stderr に書き、終了コード 3 |
| REST / ダッシュボード / WebSocket | `status` は引き続き `"ok"`、`consensus_withheld`、`withheld_code`、`withheld_reason` を含む。マスターの行はなし |
| workflow（CLI/MCP/REST/ws） | `fetch` の結果は `data_available: false`、`data_source`、`data_error` だけで、`$0.00` の価格は出さない。コンセンサス / 委員会は引き続き実行され、コンセンサスを出さない結果を返す。出所情報は `data_source="none"`、`freshness="unavailable"` |
| Telegram / Slack / Feishu / WeChat / WeCom | 指標なしで呼ばれた場合はコマンドラインと同様にデータを取得し、取得できなければ結論を出さない理由を返信し、マスターのスコアは列挙しない |
| スキル earnings-prep、cron のウォッチリスト、ダッシュボードのウォッチリスト | コンセンサスを出さず、学習記録も書き込まない |

### リサーチレポート（`report from-run`）

保存された実行のマスターが 3 人未満の場合（例：`workflow -a buffett`）、意見分布図のコンセンサス強度は `n/a` となり、「Strong consensus（1/1）」や「strong majority」とは書かなくなりました。`report from-run` がどの保存済み実行を選ぶかは、このバージョンでは変更していません。

### 変更なし

- マスターとのチャット（`augur.chat`、ダッシュボードの `/api/chat`）は質問の文章だけに基づいて回答し、価格のコンテキストを構築せず採点も行わないため、このルールの影響を受けません。ROADMAP 38 にある `personas.py` の compare の部分は、上記のルールに従ってすでに修正済みです。
- MCP の `augur_fetch` の出力形式は変更していません。

## v15：統一された終了コードのルール

v14.5 で終了コード 3 を定めたのは `analyze` / `consensus` / `report` / `fetch` / `committee` だけでした。他のコマンドは「使えるデータがない」ときの扱いがばらばらで、`eval ic` は 0 で終了、`eval personas` は 1 で終了。`scorecard`、`thesis-delta`、`dossier` は unavailable と表示して 0 で終了するのに、`export` と `report from-run` は 1 で終了していました。v15 以降、すべてのコマンドが同じルールに従います：

| 終了コード | 意味 | 例 |
|---|---|---|
| 0 | 正常、結論または内容がある | |
| 1 | コマンド失敗：パラメータ不正、指定した対象が存在しない、依存関係の欠落、実行時の例外 | 形式が不正なティッカー（`fetch 'AA;PL'`）。`chat AAPL -p nobody`。`scorecard AAPL --pre run_不存在`。`records comments add run run_不存在 …`。`records citations report` でティッカーに保存済みの実行がない、または実行に主張 id が記録されているのに指定した id がその中にない |
| 2 | click の使用法エラー | 引数不足 |
| **3** | **使えるデータがなく、結論を出さない**（`augur.cli_helpers.NO_DATA_EXIT_CODE`） | 価格データが取得できない。`skill run earnings-prep` でデータが取得できない（実行状態は `no_data`、コンセンサスは `WITHHELD (no data)` と表示）。保存された分析実行がない（`export`、`report from-run`、`scorecard`、`thesis-delta`）。`dossier` に何もない。`eval ic` / `eval personas` / `eval factors` のバックテスト記録が足りない。`insider` のティッカーが SEC EDGAR のカバー範囲外。`batch` でどのティッカーもデータを取得できなかった |

v15.1 から `augur workflow` と `personas.analyze` スキルは実行の中に主張（claim）の id を記録し（[RESEARCH_LOOP.md](RESEARCH_LOOP.md)）、`records citations report` / `records comments add claim …` に渡した id がその中になければ終了コード 1 になります。v15.1 より前に保存された実行には主張 id がないため照合できず、通常どおり受け付けたうえで stderr に「was not checked」と表示します。v15.1 で追加された `records thesis|questions|guidance` と `records decisions record` も同じ規則で、入力が不正なとき、または指定した論点・質問・実行が存在しないときは終了コード 1 です。

1 と 3 を区別する原則：ユーザーが**名指しした**ものが存在しない（スペルミスの実行 id、マスター id、コメント対象）場合はエラー（1）。ユーザーが名指ししておらず、単にローカルにまだデータがない（まだ workflow を実行していない、まだバックテストしていない、米国株以外には Form 4 がない）場合はデータなし（3）。どちらの場合も理由と次の手順を説明します。

`augur insider` は SEC EDGAR がカバーしないティッカー（`600519.SS`、`0700.HK`、指数、暗号資産、および SPY のように SEC に事業会社ではなくファンド / 信託として登録されているティッカー）に対しては、そのまま「not covered by SEC EDGAR」と説明して終了コード 3 で終わり、「インサイダー取引なし」とは表示しなくなりました。SEC のティッカー対応表が取得できない場合は「EDGAR に一時的にアクセスできない」と説明し、同じく終了コード 3 で終わります。

## v15：「直近の分析実行」の統一的な定義

`export`、`report from-run`、`dossier`、`cycle`（準備状況チェック）、`scorecard`、`thesis-delta`、論点の反証チェックは、以前は「直近の実行」の解釈がそれぞれ異なっていました：最新の任意の実行を取るものもあれば、マスターの結果を含まない実行を飛ばすものもあったため、filing-delta スキルを一度実行した後は、コマンドごとに違う実行を指していました。

v15 以降は**直近の分析実行**に統一しました：保存された実行の中にマスターごとの結果があるもの（workflow がマスターを実行した、または `personas.analyze` スキルの実行）です。スキルだけ（filing-delta、insider-cluster など）や、データ取得だけの実行は含みません。入口は `augur.run_tracker.list_analysis_run_ids()` / `latest_analysis_run_id()` です。workflow はマスターを実行しさえすれば（`consensus` / `committee` だけを要求するプリセットを含む）マスターの結果を実行に保存するため、分析実行とみなされます。

## v15：`analyze --json` の統一エンベロープ

以前の `augur analyze --json` は、成功時にはマスター id をキーとする辞書（`--persona` 指定時は単一マスターの辞書）を出力し、データなしのときは `{ticker, data_source, …}` を出力していたため、スクリプトは二通りのパース処理を書く必要がありました。v15 以降はどちらの場合も次の形です：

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

データなしのときは `consensus_withheld` が `true` になり、さらに `withheld_code`、`withheld_reason`、`data_error` が付き、`agents` は空の辞書で、終了コード 3 です。`--persona X` のときは `agents` には `X` の一項目だけが入ります。
**互換性のない変更**：トップレベルのマスター id を読んでいるスクリプトは、`agents` を読むように変更する必要があります。

`augur consensus --json` は現在、常にトップレベルの `consensus_withheld` を含みます（以前はデータなしのときだけ出現）。コンセンサスを出さないときは、さらに `withheld_code` / `withheld_reason` が付きます。
