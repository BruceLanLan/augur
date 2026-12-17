> この翻訳は v15.1.0 時点の [docs/en/RESEARCH_LOOP.md](../en/RESEARCH_LOOP.md) に基づきます。内容が異なる場合は原文が優先されます。

# コマンドラインだけで回すリサーチのループ（v15.1）

[中文](../RESEARCH_LOOP.md) · [English](../en/RESEARCH_LOOP.md)

v15.1 より前は、論点（thesis）、リサーチの質問、意思決定はダッシュボードの「投資仮説ジャーナル」ページでしか作れず、前回のガイダンス（guidance）には入口すらありませんでした。そのため `augur cycle` はコマンドラインからは決して ready になりませんでした。また実行（run）は主張（claim）の id を記録していなかったため、`records citations report` と `records comments add claim …` は渡された id を照合できませんでした。v15.1 でこの二つを補いました（ROADMAP 第 56 項）。

## 一巡の流れ

```bash
augur watchlist add AAPL
augur earnings --backfill                 # SEC 8-K Item 2.02 の提出から決算カレンダーを補完（ネットワークが必要）
augur workflow AAPL                       # 分析実行を保存。実行には主張 id が入る
augur records thesis add AAPL "Services margin keeps expanding" \
      --catalyst "services growth" --risk regulation --falsify "services decline"
augur records questions add AAPL "Is services growth above 15%?"
augur records questions answer q_xxxxxxxx "Pending the call" --confidence low
augur records decisions record AAPL wait --reasoning "before earnings"
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9
augur cycle --days 60                     # AAPL: Readiness: ready
```

その後はこれまでどおりです：`augur dossier AAPL`（決算説明会の前）、`augur thesis-delta AAPL`、`augur scorecard AAPL`（説明会の後）。

## `augur cycle` が ready になる条件

見るのは次の項目だけです。論点、質問、意思決定は ready に影響しません（これらは `thesis-delta`、`scorecard`、`dossier` で使われます）。

| 条件 | 満たし方 |
|---|---|
| ティッカーがウォッチリストにある | `augur watchlist add AAPL` |
| `--days` の期間内に決算日がある | `augur earnings --backfill`。提出の周期から推定した日付は 30 日より先になることがあるので、`--days` を長めにしてください |
| 保存された分析実行がある（`fundamentals_snapshot`） | `augur workflow AAPL` |
| 直近の分析実行に SEC/EDGAR の証拠がある（`recent_filings`） | SEC EDGAR にアクセスできる状態で `augur workflow AAPL` を再実行 |
| 前回のガイダンスの記録がある（`prior_guidance`） | `augur records guidance add …` |

（`augur guidance AAPL` は別のコマンドです。10-K/10-Q から経営陣の見通しを LLM で抽出するもので、既定では無効です。ガイダンスの記録は書き込みません。）

## 新しいコマンド

すべて `augur records` の下にあり、トップレベルのコマンド数は変わりません（39 個）。

| コマンド | 内容 |
|---|---|
| `records thesis add TICKER STATEMENT [--catalyst …] [--risk …] [--falsify …] [--run-id ID]` | 論点を作成。`--run-id` を指定しなければ直近の分析実行にひも付けます |
| `records thesis list [--ticker T] [--status active\|weakened\|refuted\|confirmed\|all]` | 論点の一覧 |
| `records thesis status THESIS_ID STATUS [--reason …]` | 状態を変更：`refuted` / `confirmed` で論点を閉じる、`weakened`、または `active` に戻す |
| `records questions add TICKER QUESTION [--context …]` | リサーチの質問を追加 |
| `records questions answer QUESTION_ID ANSWER [--confidence high\|medium\|low] [--run-id ID]` | 質問に回答。`--run-id` を指定しなければ直近の分析実行を記録します |
| `records questions list [--ticker T] [--status open\|answered\|stale\|all]` | 質問の一覧 |
| `records decisions record TICKER buy\|sell\|hold\|wait [--reasoning …] [--run-id ID …] [--thesis-id ID …]` | 意思決定を記録。`--run-id` を指定しなければ直近の分析実行にひも付けます |
| `records guidance add TICKER --metric M --period P --low X --high Y [--source S] [--date YYYY-MM-DD]` | 経営陣のガイダンスのレンジを記録 |
| `records guidance list TICKER` | ガイダンスの一覧 |

規則はダッシュボードの API と同じで、同じコード（`augur.research_records`）を使っています。

- ティッカー：`^\^?[A-Za-z0-9.\-]{1,15}$`、大文字で保存
- 意思決定のアクション：`buy` / `sell` / `hold` / `wait`（大文字小文字は問わない）
- 論点、質問、理由は最大 5000 文字。カタリスト / リスク / 反証条件は 1 件最大 500 文字、最大 50 件
- ガイダンスの `--low` は `--high` を超えてはならず、日付は `YYYY-MM-DD`

終了コードは [NO_DATA.md](NO_DATA.md) に従います：入力が不正なとき、または指定した論点 / 質問 / 実行が存在しないときは、理由を stderr に出して終了コード 1 です。画面の文言は `--lang` に従います（既定は中国語）。検証メッセージ自体は英語です。

記録の保存先はダッシュボードと同じです：`<データディレクトリ>/thesis/theses.json`、`thesis/questions.json`、`thesis/decisions.json`、`guidance/<TICKER>.json`。書き込むたびに監査ログに 1 件追加されます（`augur records audit`）。ダッシュボードはリクエストごとにこれらのファイルを読み込むため、CLI で作った記録はページを再読み込みすれば表示されます（v15.1 リリース前レビューで修正：以前はジャーナルをキャッシュしており、CLI の記録を古いコピーで上書きすることがありました）。

## 主張 id

`augur workflow`（および `personas.analyze` スキル）は、各ペルソナの重要な発見（key finding、ペルソナごとに最大 3 件）ごとに主張を 1 件記録するようになりました。記録先は実行の `claims` ステップです（スキルの実行では出力の `claims`）。

- `claim_id = cl_` + sha256(ペルソナ id + 改行 + 発見の本文) の先頭 16 進 12 桁。同じペルソナが後の実行で同じことを言えば id は変わりません。中国語と英語の実行では本文が違うため、id も異なります。
- ペルソナは各発見がどの証拠を使ったかを記録しないため、`supports` は空で `status` は `unknown` です（証拠のひも付けがない主張についての Claim スキーマの規則）。証拠とのひも付けを捏造することはしません。
- 棄権したペルソナ（ファンドには適用されない場合）は主張を生成しません。

`records citations report TICKER --claim-id …` と `records comments add claim …` はこれらの id と照合します：保存された実行にない id では終了コード 1 です。v15.1 より前に保存された実行には主張 id がないため、引き続き受け付け、「was not checked」と注記します。`augur export` の Markdown レポートには主張の一覧が載ります。

## 移行の注意

- RunBundle のフィールドは変わっていません。実行に `claims` という名前のステップが一つ増えるだけで、古い実行もこれまでどおり読み込めます。
- `step_results` を読み、ステップが `fetch / analyze / consensus …` の固定順だと仮定しているスクリプトには、追加の `claims` ステップが見えます。
- `/api/thesis/create`、`/api/questions/add`、`/api/decisions/record` のリクエストとレスポンスは変わりません。論点と質問の本文は前後の空白を取り除くようになり、空白だけの論点や質問は 422 を返します（以前は保存されていました）。
- MCP には論点と意思決定の読み取り専用リソース（`augur://thesis/{id}`、`augur://decisions/{id}`）があり、作成用のツールはありません。このバージョンでも追加していません。
