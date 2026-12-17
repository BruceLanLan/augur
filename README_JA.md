<div align="center">

# 🦉 Augur

**18 人の投資マスターによるルールベースの採点、正直なコンセンサス、そして過去の任意の日を再生するタイムマシン。**<br>手元のマシンで動き、採点に LLM は使わず、各実行は後から確認できる記録を残します。

[![v15.1.0](https://img.shields.io/badge/v15.1.0-Time_machine-ff6b35?style=for-the-badge)](CHANGELOG.md)
[![Tests](https://img.shields.io/github/actions/workflow/status/BruceLanLan/augur/tests.yml?branch=main&label=tests&style=for-the-badge)](https://github.com/BruceLanLan/augur/actions/workflows/tests.yml)
[![18 Masters](https://img.shields.io/badge/18-Masters-gold?style=for-the-badge)](#-18-人の投資マスター)
[![MCP](https://img.shields.io/badge/MCP-1.x_%2F_2.x-orange?style=for-the-badge)](#-claude--agent-連携)
[![Local-First](https://img.shields.io/badge/Local--First_🔒-blue?style=for-the-badge)](#-データとプライバシー)
[![MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

[简体中文](README.md) · [English](README_EN.md) · **日本語** · [한국어](README_KO.md)

<img src="docs/images/hero.png" alt="Augur v15：タイムマシンのページと augur timemachine の出力の抜粋（AAPL 2024-12-02、実データ）" width="100%">

</div>

> [!NOTE]
> **学習・研究目的のみで、投資助言ではありません。** マスターは公開された投資哲学をルール化したシミュレーションで、本人の見解ではありません。ある 1 日を再生してもルールが有効かどうかは分かりません。私たち自身のバックテストでは、既定ルールでコンセンサスに従った売買は 6 銘柄中 4 銘柄でバイ・アンド・ホールドを下回り、v14.4 の事前登録検証でもバイ・アンド・ホールドに勝つマスターの読みは見つかりませんでした（[バックテスト](#-バックテスト正直な結果)）。

**目次**：[できること](#-できること) · [クイックスタート](#-クイックスタート) · [タイムマシン](#-タイムマシン) · [分析と ETF](#-分析etf暗号資産) · [バックテスト](#-バックテスト正直な結果) · [決算リサーチ](#-決算リサーチの流れ) · [18 人のマスター](#-18-人の投資マスター) · [ダッシュボード](#-ダッシュボード) · [Agent 連携](#-claude--agent-連携) · [リファレンス](#-リファレンス) · [データとプライバシー](#-データとプライバシー) · [ドキュメント](#-ドキュメント) · [変更履歴](#-変更履歴)

---

## ✨ できること

<table>
<tr>
<td width="50%" valign="top"><a href="#-タイムマシン"><img src="docs/images/screenshots/v15/thumb-timemachine.png" alt="タイムマシンのページ：AAPL 2024-12-02" width="100%"></a><br><b>タイムマシン</b><br>今日の 18 のルールが過去のある日に分かっていたデータだけを読み、その後 1〜12 か月に実際に起きたことと並べます。</td>
<td width="50%" valign="top"><a href="#-分析etf暗号資産"><img src="docs/images/screenshots/v15/thumb-masters.png" alt="CLI のマスター一覧の抜粋（実際の出力）" width="100%"></a><br><b>18 人のマスター、1 つのコンセンサス</b><br>バフェットからソロスまで、どれも明文化されたルール。シグナルは加重コンセンサススコアで決まり、ポジションサイズも示します。</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="#-バックテスト正直な結果"><img src="docs/images/screenshots/v15/thumb-backtest.png" alt="バックテストのページ：SPY のコンセンサス追随とバイ・アンド・ホールドの資産曲線" width="100%"></a><br><b>正直なバックテスト</b><br>再生には当時までに提出された SEC データだけを使い、結果は必ずバイ・アンド・ホールドと並べます。負けもそのまま。</td>
<td width="50%" valign="top"><a href="#-分析etf暗号資産"><img src="docs/images/screenshots/v15/thumb-crypto.png" alt="augur consensus BTC-USD の出力の抜粋（実際の出力）" width="100%"></a><br><b>株式、ETF、指数、暗号資産</b><br>ルールが当てはまらないマスターは棄権し、データが取れなければ結論を出しません（終了コード 3）。</td>
</tr>
</table>

---

## 🚀 クイックスタート

試してみる（Python 3.10 以上）：

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[data]"
augur analyze AAPL     # 各マスターの判断、コンセンサス、ポジションサイズ
augur consensus SPY    # ETF：ファンドコンセンサス、ETF 概要、ヘルスチェック、適用できるマスター
```

フルインストール（任意の extra）：

```bash
git clone https://github.com/BruceLanLan/augur.git && cd augur
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[data]"            # コア + yfinance のリアルタイムデータ
# 任意：pip install -e ".[data,mcp]"  MCP サーバー
#       pip install -e ".[export]"    PDF エクスポート

# SEC EDGAR はリクエストに実在の連絡先メールを求めます（米国株の決算データ用）
export AUGUR_EDGAR_CONTACT_EMAIL="you@example.com"
# マスターの分析文は既定で中国語です。英語にするには：
export AUGUR_LANG=en
```

ダッシュボードを開く：

```bash
augur serve --open                 # http://localhost:8000、⌘K でコマンドパレット
```

<details>
<summary><b>よく使うコマンドと英語出力</b></summary>

```bash
augur --lang en analyze AAPL       # 18 人のマスターが同時に分析 + 加重コンセンサス + ポジションサイズ、分析文は英語
augur analyze AAPL                 # 同じ。AUGUR_LANG=en を設定していなければ分析文は中国語
augur fetch SPY                    # ETF：ETF 概要（純資産総額、経費率、NAV、乖離率）+ ヘルスチェック
augur consensus SPY                # ETF：4 人のマスターによるファンドコンセンサス（ポジションなし）。テクニカル欠損で適用が 3 人未満ならなし
augur workflow AAPL                # 複数ステップの分析。RunBundle を保存し、最後に Run ID を表示
augur report from-run AAPL         # 直近の実行からレポート：コンセンサス、意見の分岐マップ、出典情報
augur export AAPL --format md      # 直近の実行をエクスポート（md / json / evidence-pack / pdf）
augur committee AAPL --preset value -q "堀は広がっているのか、狭まっているのか？"
augur valuation AAPL               # 2 段階 DCF（既定は FCFE：レバードの FCF を株主資本コストで割引）。FCF と株式数を自動取得し出典を明記
augur skill run earnings-prep AAPL # 組み込みリサーチスキル：決算前ドシエ（全 4 種、後述）
augur watchlist add AAPL           # ウォッチリストに追加
augur earnings --backfill          # SEC 8-K からウォッチリスト銘柄の決算日を補完（要ネットワーク）
augur cycle                        # ウォッチリストの決算サイクル：準備状況、不足項目、次の一手
```

`augur earnings --backfill` 以外のコマンドは、CI のオフラインスモークテストで新規インストールから実行されています。市場データが取れないとき（存在しないティッカー、ネットワーク障害）は、スコアを出さずに `WITHHELD (no data)` と理由を表示し、終了コード 3 で終わります（v14.5）。ネットワークがない場合は、`augur analyze NVDA --pe 60 --roe 0.45` で指標を手入力でき、`augur backtest AAPL --demo` はオフラインの合成データを使い、`augur cycle` はローカルの状態だけを読みます。

**英語での出力**：マスターの要点・理由・リスク、コンセンサスの説明、ETF ヘルスチェック、`augur report` は、指定しなければ中国語で出力されます（日本語の分析文はまだありません）。どのコマンドでも前にグローバルオプション `--lang en` を付けるか（`augur --lang en consensus SPY`）、`AUGUR_LANG=en` を一度設定すれば（シェルの設定ファイル、または MCP サーバーや cron ジョブの `env`）、すべて英語になります。`--lang` が `AUGUR_LANG` より優先され、どちらもなければ中国語のままです。CLI 自身のラベルは常に英語で（v14.3 からは `augur backtest` の IC の要約と `list-personas` も `--lang` に従う）、JSON 出力には `lang` フィールドが付きます。

</details>

---

## ⏳ タイムマシン

過去のある日を再生します：今日の 18 のルールで、その日に分かっていたデータだけを使います。

```bash
augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en
```

<img src="docs/images/screenshots/v15/cli-timemachine.png" alt="augur timemachine AAPL --date 2024-12-02 --compare 2025-12-01 --lang en" width="100%">

同じコマンドの英語出力（2026-12-17 に実行）。MCP ツール `augur_timemachine`、`GET /api/timemachine/{ticker}?date=…&compare=…`、ダッシュボードのタイムマシンページ（`/timemachine`）からも使えます：

<img src="docs/images/screenshots/v15/dashboard-timemachine.png" alt="ダッシュボードのタイムマシンページ：AAPL 2024-12-02 と 2025-12-01 のコンセンサス（英語 UI）" width="100%">

<details>
<summary><b>ページの残り 3 つの部分：月ごとのコンセンサス帯、マスターの読み、その後に起きたこと</b></summary>

<img src="docs/images/screenshots/v15/dashboard-timemachine-strip.png" alt="各月の最初の取引日のコンセンサス帯" width="100%">

<img src="docs/images/screenshots/v15/dashboard-timemachine-masters.png" alt="D 日と比較日の 18 人のマスターの読み、および D 日に見えないフィールド" width="100%">

<img src="docs/images/screenshots/v15/dashboard-timemachine-outcomes.png" alt="その後 1、3、6、12 か月の個別株と SPY のトータルリターン" width="100%">

</details>

ダッシュボード `/timemachine?ticker=AAPL&date=2024-12-02&compare=2025-12-01`（英語 UI、2026-12-17）。日付入力欄はブラウザの地域設定に従って表示されます（スクリーンショットでは 日/月/年）。ページではマスターのスコアを小数 1 桁に丸めるため、ちょうど x.x5 のスコアは CLI と 0.1 ずれることがあります（Marks 2.25：CLI 2.2、ページ 2.3）。

- 米国株の初回の照会は SEC のデータをダウンロードします。v15.1 の交互計測（AAPL、MSFT、NVDA 各 5 回）では中央値が 7.5 秒から 6.45 秒に短縮しました。残りは主に sec.gov への通信時間なので、回線が遅いと 8 秒を超えます。同じプロセス内（ダッシュボード、MCP サーバー）なら同じ銘柄の別の日付は通常 1 秒以内です。
- 中国 A 株・香港株の個別株はテクニカル・ハーフパネル（v15.1、後述）です。ETF、指数（`^GSPC`）、暗号資産（`BTC-USD`）はテクニカルの経路を使い、米国以外の市場では米国の VIX/SPY による市場環境を使いません。
- 詳細：[docs/ja/TIME_MACHINE.md](docs/ja/TIME_MACHINE.md)。

### 中国 A 株・香港株：テクニカル・ハーフパネル（v15.1）

中国 A 株と香港株には SEC のように提出日で照会できる無料の財務データ源がないため、D の時点で分かっている日足だけを読みます。テクニカルと相場だけを見る 4 人のマスター（arps、dalio、marks、soros）が投票し、企業を読む 14 人のマスターは**棄権**します（「時点の財務報告なし」。棄権は中立の読みではありません）。日付は事前に決めた規則で選んでおり（2025 年 6 月の最初の取引日、12 か月後と比較）、選り好みではありません：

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

<img src="docs/images/screenshots/v15/dashboard-timemachine-cn-half.png" alt="ダッシュボードのタイムマシン：600519.SS 2025-06-03 と 2026-06-03 の比較、テクニカル・ハーフパネル（英語 UI）" width="100%">

同じ規則で 0700.HK（2025-06-02）も中立 5.4 で、12 か月後は株価 −2.2%、2800.HK +15.3% でした。どちらも中立と読み、その後一方はベンチマークを大きく下回り、もう一方は上回ったあと下回りました。**単一の例はルールが機能するかどうかについて何も示しません**。ハーフパネルは完全な読みではなく、米国株の完全なパネルとも比較できません。

<details>
<summary><b>テキスト出力の全文と再生の前提</b></summary>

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

上は 2026-12-17 に実行した出力そのままです（`--lang` は zh / en のみのため英語）。D の日に公開されていたデータだけを使います：D までの日足（その日に実際に取引された価格。調整後の価格ではない）と、D より前に**提出**された最新の 10-K（提出日から D までの実際の株式分割で換算）。今日のマスターのルールとコンセンサスエンジンを既定のウェイトで使い、学習ウェイト、ニュースセンチメント、ポジションサイズは使わず、学習記録にも書き込みません。セクターは現在の分類で、その旨を表示します。「Did not see」は各マスターが D の日に見られなかった項目です。その下は 1・3・6・12 か月後の個別株とベンチマーク SPY のトータルリターン（配当込み）で、`--compare` は 2 日目を同じ方法で読み、シグナルが変わったマスターを示します。**これは augur が当時言ったことではなく、1 つの例ではルールが有効かどうかは分かりません**。そのため的中率や IC は出しません。

</details>

---

## 🤔 なぜ Augur なのか

多くの AI 銘柄推奨ツールは、大規模言語モデル（LLM）に答えを出させます。Augur の分析は LLM を呼び出さず、後から検証できるリサーチ記録を返します。

| | LLM 銘柄推奨ツール | Augur |
|---|---|---|
| 結論の出し方 | LLM が生成し、同じ質問でも答えが変わりうる | ルールで採点し、同じ入力なら同じスコア。バックテストできる |
| 得られるもの | 「一方では……他方では……」 | 18 人のマスターの独立した判断と、どこで一致しどこで分かれたか |
| データの出所 | 不明 | 各証拠に出典、業務時点、入手可能時点、取得時点が付く |
| 欠損データ | 黙って 0 で埋める | `missing` と明示し、そのフィールドに依存するマスターは理由を添えて棄権（`abstain`） |
| 3 か月後に見返すと | 前に何を言ったか覚えていない | 各実行は変更不能な RunBundle として保存され、エクスポート、比較、検証ができる |
| データの保存場所 | クラウド | ローカルの `~/.augur`（`AUGUR_DATA_DIR` で変更可）。テレメトリなし |

---

## 🔍 分析、ETF、暗号資産

<img src="docs/images/screenshots/v15/cli-analyze.png" alt="augur --lang en analyze AAPL" width="100%">

`augur --lang en analyze AAPL`（2026-12-17 のライブデータ、v15）：リアルタイムデータを自動取得し、18 人のマスターがそれぞれ採点した結果をコンセンサスのシグナル、スコア、確信度、ポジションサイズ（v15 からシグナルはスコアで決まる：7 以上で強気、4 以下で弱気。中立のコンセンサスでは 0）にまとめ、続いて要点と強気・中立・弱気のマスターを表示します。要点はマスターのルール出力をそのまま使っており、`--lang en` を付けると英語、付けないと中国語です。

### データが取れなければ結論を出さない

v14.4 までは、すべてのデータソースが失敗したとき（ティッカーの打ち間違い、ネットワーク障害、yfinance のレート制限）でも、すべてゼロの指標で 18 人のマスターがいつも通り採点していました。`augur consensus ZZZZQX` は「NEUTRAL 4.6/10、確信度 57%」に強気の要点まで付けて表示し、ダッシュボードは「データソース：yfinance ライブ」と HOLD 4.6 を表示し、`augur report` はマスターがゼロを採点した 757 行のレポートを出力していました。v14.5 からは、データ層がデータなしと判定したコンテキストには**コンセンサスを出しません**：

```bash
augur --lang en consensus ZZZZQX ; echo $?    # WITHHELD (no data)、終了コード 3
```

<img src="docs/images/screenshots/v15/cli-no-data.png" alt="augur --lang en consensus ZZZZQX：WITHHELD (no data)、終了コード 3" width="100%">

`augur --lang en consensus ZZZZQX`（2026-12-17 実行、v15）：yfinance が 404 を返し、コンセンサスは `WITHHELD (no data)`、スコア `--`、ポジションサイズ n/a。その下にデータソース、失敗理由と対処が表示され、終了コードは 3 です。v15 から stooq は廃止され（クォートのエンドポイントがどの銘柄にも 404 を返す）、データソースのチェーンから外れました。v14.5 ではここに stooq の 404 の行もありました。

- **CLI**：`analyze`、`consensus`、`report`、`fetch`、`committee` も同じ扱いです。`--json` のとき stdout は引き続きパース可能な JSON です（`consensus_withheld`、`withheld_code`、`data_source`、`data_error`）。`augur fetch` は RSI 50.0 や MACD 0.0000 のような既定値をデータとして表示せず、`n/a` と表示します。
- **株価だけの場合も結論を出さない**：価格・出来高・騰落率だけでファンダメンタルズとテクニカルがすべて既定値のときも、コンセンサスは出ません（ファンドはこのルールの対象外）。v14.5 ではこれは stooq へのフォールバックで起きました。v15 から stooq は廃止され、yfinance の後はキーを設定した finnhub / alphavantage だけです。
- **API と MCP**：`/api/analyze`、`/api/report` に `consensus_withheld`、`withheld_code`（`no_data` または `fund_too_few_applicable`）、`withheld_reason`、`data_error` が加わりました。`data_source` は実際にデータを返したソースです（取れなかったときは `none`）。以前は例外が出なければ `yfinance` と書いていました。MCP ツールもデータがないことを返します。
- 学習記録には書き込みません。失敗した取得結果はキャッシュしないので、再試行すると本当に取り直します。指標を手入力した場合（`--pe` など）は従来どおり分析します。詳細は [docs/NO_DATA.md](docs/NO_DATA.md)（中国語）。

<img src="docs/images/screenshots/v15/dashboard-no-data.png" alt="ダッシュボードの銘柄ページ：ZZZZQX の市場データがないことを示す赤いバナー" width="100%">

ダッシュボードの銘柄ページ（`/stocks?ticker=ZZZZQX`、英語 UI、2026-12-17）：赤いバナーが市場データがないことと理由を示し、コンセンサスカードは WITHHELD と `--` で、ポジションもマスターのスコアもありません。

### ETF、指数、暗号資産

<img src="docs/images/screenshots/v15/etf-consensus.png" alt="augur --lang en consensus SPY" width="100%">

`augur --lang en consensus SPY` の出力（2026-12-17 のライブデータ、v15）：ファンドコンセンサスは NEUTRAL 5.2/10、確信度 43%、18 人中 4 人が適用、ポジションサイズは n/a（ファンド）。その下にトータルリターン（年初来、1 年、3 年・5 年の年率）付きの ETF 概要、ヘルスチェック、適用した 4 人の読み（英語）、棄権した 14 人が続きます。

- **ETF の識別方法**：yfinance の `quoteType` が ETF または MUTUALFUND の場合、または A 株のファンドコード（上海は 51 / 56 / 58、深センは 15 で始まるもの）の場合です。`fetch`、`analyze`、`consensus`、`report` はファンドに対して企業のファンダメンタルズではなく ETF 概要を表示します。
- **ETF 概要**：純資産総額（米ドル）、経費率、分配利回り、カテゴリ、NAV とその日付、乖離率（NAV 日付の終値で計算）、上位 10 銘柄の比率、売買スプレッド、組入銘柄ベースの PER。
- **ヘルスチェック**：経費率が 0.50% または 1.00% を超える、純資産総額が 5,000 万ドル未満（償還リスク）、乖離率の絶対値が 1% を超える、上位 10 銘柄の比率が 50% を超える、スプレッドが 0.5% を超える場合に警告します。データ不足で確認できない項目は推測せず「未チェック」と表示します。
- **棄権**：企業の財務データを読むルールを持つマスターは、ファンドに対してスコアを出さず「適用外」を返します。どのマスターが適用できるかはテストで決めています。ETF 上で企業向けのフィールドを変え、スコアが動くマスターは適用外です。v14.0 で適用できたのは Dalio だけでしたが、v14.1 から Marks、Soros、ARPS にもファンド用の読み方が加わりました。テクニカル、相場、ETF 概要（50 / 200 日移動平均との位置、52 週レンジ、RSI、MACD、20 日ボラティリティ）だけを使い、適用できるのは 4 人です。
- **ファンドコンセンサス**：適用できるマスターが 3 人以上なら「ファンドコンセンサス」を出します。等ウェイトでデータのカバー率に応じて割り引き、株式向けに調整した業種ウェイト、学習ウェイト、ニュースセンチメントの補正は使いません。ポジションサイズは出さず、学習記録にも書き込みません。価格、移動平均、MACD が欠けているとき（価格だけを手入力した場合など）は、これらのマスターが「テクニカル指標の欠損」で棄権し、コンセンサスは WITHHELD になります。出力では「ルールが適用外」と「テクニカル指標の欠損」の棄権を分けて表示します。
- **データソースと制限**：米国株・香港株の ETF の NAV は yfinance から取得しますが、日付が付いていません。Augur は最新の足の前営業日と推定し、「推定」と表示します。A 株 ETF の NAV と実際の NAV 日付は Sina の公開相場エンドポイントから取得します。無料のデータソースには A 株 ETF の純資産総額、経費率、保有銘柄がないため、これらは「未チェック」になります。
- **乖離率の履歴とリターン（v14.2）**：A 株 ETF は Eastmoney の NAV 履歴と同じ日の終値を約 58 営業日分比較します（平均、最大の乖離、1% を超えた日数。分配と分割を考慮）。ヘルスチェックは持続的なプレミアム / ディスカウント（20 営業日以上のうち半分以上で 1% 超）を指摘します。2026-12-09 には QDII ETF の 513100.SS が平均 +16.8%、58 日すべてで 1% を超えていました。米国株・香港株の ETF は Yahoo のトータルリターン（年初来、1 年、3 年 / 5 年の年率）を表示します。トラッキングエラーはなく、米国株・香港株の ETF には NAV の履歴もありません。

<img src="docs/images/screenshots/v15/etf-premium-history.png" alt="augur --lang en fetch 510300.SS" width="100%">

`augur --lang en fetch 510300.SS`（2026-12-17）：A 株 ETF には NAV、NAV の日付、乖離率があり、`Premium 58d` の行が乖離の履歴をまとめます（平均 −0.05%、最大 |0.54|%、1% 超の日はなし、2026-09-17..2026-12-15）。純資産総額、経費率、上位 10 銘柄比率は `unknown` で、ヘルスチェックはそれらを `Not checked (no data)` に挙げます。

<img src="docs/images/screenshots/v15/dashboard-etf-card.png" alt="ダッシュボードの銘柄ページの ETF カード" width="100%">

ダッシュボードの銘柄ページ（`/stocks?ticker=SPY`、英語 UI、2026-12-17）：ETF 概要カードにトータルリターンの行があり、コンセンサスカードは Fund Consensus、ポジションは n/a、下に 4 人のマスターの読みで企業のファンダメンタルズは含まないと注記されます。

**指数と暗号資産（v15）**：`^GSPC`、`000001.SS`、`399001.SZ` などの指数はファンドの経路で分析します（資産タイプ `index`）。`BTC-USD` などの暗号資産では ARPS、Dalio、Marks、Soros が読みを出し、企業財務を読むマスターは `crypto` で棄権し、ポジションサイズは出しません。

---

## 📈 バックテスト：正直な結果

`augur backtest` はこれまで IC と的中率しか出しませんでした。v14.3 からは再生したコンセンサスのシグナルで実際に「売買」します。t 日の終値でシグナルを出し、t+1 日の始値で約定。強気なら全額ロング、中立ならノーポジション、弱気は既定でノーポジション（`--bearish short` で空売り）。売買回転 1 単位ごとに `--cost-bps`（既定 5）を差し引きます。結果は同じ期間のバイ・アンド・ホールドと並べて、トータルリターン、年率リターン、ボラティリティ、シャープレシオ（`--risk-free` で無リスク金利を指定）、日付付きの最大ドローダウン、保有期間の割合、売買回数を示します。60 営業日未満はサンプル不足と表示し、再生シグナルがないときは戦略の指標を空にして理由を示します。手法と限界は [BACKTEST_METRICS.md](docs/BACKTEST_METRICS.md)（中国語）を参照してください。

```bash
augur backtest MSFT --days 365                           # 既定：5 bps、弱気はノーポジション
augur backtest MSFT --days 365 --cost-bps 10 --bearish short --risk-free 0.04
augur backtest MSFT --days 365 --agents                  # マスターごとに単独で従った結果も表示
augur backtest MSFT --days 365 --rule mean_score         # v14.4：比率ポジションのルール（上記参照）
augur backtest SPY --days 365 --json                     # 全結果（小数、資産曲線を含む）
```

**結果を正直に書くと、既定のルールでコンセンサスに従った売買がトータルリターンでバイ・アンド・ホールドを上回ったのは、6 銘柄のうちバイ・アンド・ホールドが下がった 2 銘柄（MSFT、2800.HK）だけで、上がった 4 銘柄ではすべて下回りました。** 2026-12-17 に v15 で 365 営業日を実測（既定の設定、`augur --lang en backtest <銘柄> --days 365`。損益の期間：米国銘柄 2025-07-07〜2026-12-16、510300.SS 2025-06-17〜2026-12-17、2800.HK 2025-06-25〜2026-12-17）：

| 銘柄 | コンセンサスに従う | バイ・アンド・ホールド |
|---|---|---|
| MSFT | +2.90%（シャープ 0.20、最大ドローダウン −23.88%、保有 65.8% の日数） | −14.07%（シャープ −0.19、最大ドローダウン −34.50%） |
| SPY | −4.36%（−0.51、−7.19%） | +13.56%（0.69、−11.62%） |
| QQQ | −2.31%（−0.16、−11.45%） | +16.14%（0.59、−19.91%） |
| 510300.SS | +5.39%（0.49、−11.74%） | +6.91%（0.35、−22.24%） |
| 2800.HK | −5.47%（−0.52、−11.86%） | −6.35%（−0.16、−19.27%） |
| AAPL | 0%（365 日間一度も保有せず、取引 0 回） | +56.31%（1.39、−13.80%） |

バックテストの既定 `majority` は 18 人のマスターのシグナルの等ウェイト多数決で、ライブ分析のコンセンサスのシグナルでは**ありません**（v15 からライブのシグナルは加重コンセンサススコアで決まる：7 以上で強気、4 以下で弱気）。MSFT のこの 365 日では、両者は 159 日（43.6%、2026-12-17 実行）で異なり、いずれも多数決が強気・スコアが中立でした（比較には再生の as-of コンセンサススコアを使い、ライブのセンチメント補正は含みません。`PYTHONPATH=src python scripts/majority_vs_live_consensus.py MSFT 365`）。ETF 4 本と AAPL では戦略はほとんどの期間ノーポジション（保有は 0〜35% の日数）で、バイ・アンド・ホールドが上がった銘柄では上昇を逃しました。MSFT では 65.8% の日数で保有し、バイ・アンド・ホールドが 14.07% 下がる中で 2.90% のプラス、2800.HK ではバイ・アンド・ホールドより損失が 0.88 ポイント小さくなりました。ドローダウンはどれも浅く、MSFT と 510300.SS ではシャープが高いものの、上昇した 4 銘柄ではトータルリターンがすべて下回りました。MSFT、SPY、AAPL のバイ・アンド・ホールドは yfinance から直接計算した値と一致します（最初のシグナル後の最初の始値から最後の終値まで：−14.07%、+13.56%、+56.31%）。これは現在のシグナルの計測であり、推奨する売買方法ではありません。v14.4 の事前登録した研究（上記）でもより良いルールは見つかりませんでした。v15 の再生ではセクター分類が加わり（18 人中 13 人が読む）、採点も変わったので、v14.5 の数値（例：MSFT −12.44% 対 −6.79%、当時の保有 16.7% の日数）とは直接比較できません。

<img src="docs/images/screenshots/v15/backtest-cli.png" alt="augur --lang en backtest MSFT --days 365" width="100%">

`augur --lang en backtest MSFT --days 365`（2026-12-17 のライブデータ、v15）：上はマスターごとの IC と的中率、下はコンセンサスに従った場合とバイ・アンド・ホールドの比較です。ルールの行には「マスターのシグナルの多数決（ライブのコンセンサススコアではない）」と書かれ、セクターは現在の分類と明記されます。損益の期間は 2025-07-07〜2026-12-16（直近 365 個のシグナルを最新日まで）、IC の期間は 2025-04-09〜2026-09-22（完全な先行リターンが必要なので最新足の 60 営業日前で終わる）。トータルリターン +2.90% 対 −14.07%、シャープ 0.20 対 −0.19、最大ドローダウン −23.88% 対 −34.50%、保有期間 65.75%、超過リターン +16.97%。

<img src="docs/images/screenshots/v15/backtest-page.png" alt="ダッシュボードのバックテストページ：SPY 365 日の資産曲線" width="100%">

ダッシュボードのバックテストページ（`/backtest`、SPY、365 日、英語 UI、2026-12-17、v15）：オレンジの線がコンセンサスに従った場合、灰色の線がバイ・アンド・ホールドです。上のカードは年率リターン（−3.0% 対 9.2%）、最大ドローダウン（−7.2% 対 −11.6%）、シャープ（−0.51 対 0.69）とマスター平均的中率（45.9%。マスターの 20 日的中率の平均で、戦略の勝率ではない）、下は指標表です。シグナルルールの説明には、4 つのルールのどれもライブのコンセンサスのシグナルではないと書かれています。

- **ETF** はテクニカルだけで再生し、ルールはライブのファンドコンセンサスと同じです（Dalio、Marks、Soros、ARPS をカバレッジで加重し、3 人未満ならコンセンサスなし＝ノーポジション）。SEC を参照しないので、SPY の 1 年分は数秒で終わります。ETF 概要（乖離率、スプレッド、純資産総額）は履歴がないため再生しません。
- **SEC の年次報告書がない銘柄**（香港株、A 株。例：0700.HK、600519.SS）は 1 回の照会で `no_signals`（理由 `no_sec_annual_report`）を返し、バイ・アンド・ホールドだけを示します。ファンダメンタルズはでっち上げません。
- **同じリリースの修正**：Dayu の当日騰落のしきい値を小数で読むようにしました（2% / 5% / 10% / 20%。以前は一度も発火しなかった）。`augur risk-review` は NVDA、MSFT、JPM の Item 1A を正しく見つけ（NVDA 79 → 31 件、MSFT 3 → 21、JPM はエラーから 61）、SEC のダウンロードを圧縮したので `risk-review MSFT` は約 190 秒から 6〜10 秒になりました。
- **残りの部分も英語に**：チャット用のマスターの人物設定とシステムプロンプト、チャットのプロンプト、ダッシュボードの各ページとリアルタイムチャネル、ボット自身の文言（`AUGUR_<BOT>_LANG`）。[docs/I18N.md](docs/I18N.md)（中国語）を参照してください。

<details>
<summary><b>マスターのシグナルで儲かるか？v14.4 の事前登録検証と v15 の正誤表</b></summary>

v14.3 では、既定のルールでコンセンサスに従った売買がバイ・アンド・ホールドに負けました。v14.4 はその先を問います。マスターの読みをポジションに変える誠実な方法で、単純なベンチマークより良くなるものはあるか。研究の手順（4 つのルール：既定の `majority`、平均スコア・純票数・「平均スコア × 一致度」を資金の比率に変える `mean_score`、`net_vote`、`agreement`。2 つの対照：バイ・アンド・ホールドと SMA200 トレンド。サンプル、期間、合格基準）は、どのルールも評価する前に単独でコミットし、結果は後のコミットで追記しました。サンプルはプロジェクト既存の米国株 37 銘柄のリスト（評価したのは 36 銘柄。XOM は当時再生記録がなく、除外して差し替えなし）と、別に報告する ETF 4 本。サンプル外は 2024-01-03〜2026-09-01（668 営業日）。区間は定常ブロック・ブートストラップで、4 ルールに Bonferroni 補正をかけています。

**結果：どのルールも合格せず、既定は `majority` のまま。** サンプル外、36 銘柄の等ウェイト・ポートフォリオ：

| ルール / 対照 | シャープ | トータルリターン | 最大ドローダウン | 平均ポジション |
|---|---|---|---|---|
| `majority`（既定） | 1.05 | +4.1% | −1.5% | 3.4% |
| `mean_score` | 1.42 | +11.2% | −3.5% | 15.6% |
| `net_vote` | 1.21 | +4.7% | −1.4% | 6.5% |
| `agreement` | 1.47 | +5.8% | −1.9% | 8.5% |
| バイ・アンド・ホールド | 1.63 | +79.8% | −18.7% | 100% |
| SMA200 トレンド | 1.42 | +39.2% | −13.5% | 70.7% |

バイ・アンド・ホールドに対するシャープの差は、4 ルールとも点推定で負（−0.16〜−0.57）。SMA200 に対しては −0.37〜+0.05 で、すべての区間が 0 をまたぎます。1.05〜1.47 というシャープは、平均 3〜16% のポジションでのものです。つまり、マスターの読みがタイミングのシグナルとして何かを上乗せする証拠はありません。ただし、役に立たないと証明されたわけでもありません（区間は広く、期間はほぼ一続きの上昇相場で、銘柄リストには生存バイアスがあります）。**マスターは売買シグナルではなく、リサーチの視点とチェックリストとして使ってください。** 手順と結果：[SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md)（中国語。数値は [signal_study_2026-12.json](docs/research/signal_study_2026-12.json)）。

**正誤（v15.0）**：上の表は元の実行（v14.4.0、36 銘柄）です。v14.5.2 で再生データを修正したあと、同じ手順で 2 回再実行しました（R-A：データ修正のみ、R-B：v14.5.2 のコード、37 銘柄）。**それでもどのルールも合格せず、既定は `majority` のまま**です。たとえば R-B では `majority` のシャープ 0.94・平均ポジション 4.9%、`agreement` 1.50・10.5%、バイ・アンド・ホールド 1.65。v14.4.0 のコードで取り直すと元の結果を再現します（シャープの差は 0.046 以内）。3 回とも再生にセクター分類がありませんでした（18 人中 13 人がセクターを読む）。この点は研究文書 §7.9.7 で開示し、研究は再実行しません。v15 から再生にもセクターが入ります。[SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) §7.9 を参照。

<img src="docs/images/screenshots/v14/signal-study.png" alt="事前登録したシグナル研究：サンプル外の結果表とシャープ差の区間" width="100%">

コミットした結果 JSON から生成した研究の図（英語）：サンプル外の結果表と、各ルールのバイ・アンド・ホールドおよび SMA200 トレンドに対するシャープ差と 98.75% 区間。

銘柄ごとに自分で確かめるには、バックテストで `--rule` を指定します（CLI、`/api/backtest/run?rule=`、ダッシュボードのバックテストページの「シグナルルール」）。v14.4 の時点では既定の `majority` は v14.3 と同じ数値でした（v14.5 から損益の期間が最新日まで移ったため数値も変わりました。下記参照）：

```bash
augur backtest MSFT --days 365 --rule mean_score         # 比率ポジション。「平均ポジション」の行が増える
```

</details>

---

## 🧠 Augur の LLM の使い方

採点には LLM を使わず、解釈は LLM に任せることができます。使い方は 3 通りです。

| モード | 考えるのは誰か | API キー | 使い方 |
|---|---|---|---|
| デフォルト：決定的なルール | 18 人のマスターのルールとコンセンサスエンジン | 不要 | `augur analyze` / `consensus` / `workflow` / ダッシュボード。指標を手入力すればオフラインでも動作 |
| MCP / スキル：ホスト側エージェントが解釈 | 普段使っているエージェント（Claude Code、Claude Desktop、Hermes など）が Augur のツールでスコアと証拠を取得し、自身のモデルで解釈 | ホスト側が用意。Augur には不要 | `claude mcp add augur -- augur-mcp`、または Claude Desktop に `augur-mcp` を設定（[Claude / Agent 連携](#-claude--agent-連携) を参照） |
| 任意：自前のキーで使うマスターとのチャット | 設定した OpenAI 互換エンドポイント | `OPENAI_API_KEY` が必要 | `pip install -e ".[llm]"` の後 `OPENAI_API_KEY` を設定。任意で `OPENAI_BASE_URL` と `AUGUR_CHAT_MODEL`（既定は `gpt-4o`）。`augur chat` とダッシュボードの `/chat` で使用。未設定ならテンプレートの返答になる |

もう一つ、既定でオフの有料機能があります。`AUGUR_EDGAR_GUIDANCE_EXTRACTION=1` を設定すると、`augur guidance` が同じ OpenAI 互換エンドポイントを使って 10-K / 10-Q から経営陣の見通しを抽出します。

---

## 📖 決算リサーチの流れ

新しいユーザーが実際にたどる順に説明します。ウォッチリストを作り、決算日を補完し、決算サイクルを回し、リサーチの成果物を確認します。スクリーンショットは AAPL、MSFT、NVDA の実データ（リアルタイム相場と SEC EDGAR）によるもので、ターミナルの画面は出力の主要部分だけを切り取っています。

### ウォッチリストを作り、決算日を補完する

```bash
augur watchlist add AAPL
augur watchlist add MSFT
augur watchlist add NVDA
augur earnings --backfill
```

ウォッチリストは決算サイクルの入力です。`augur earnings`、`augur cycle`、ダッシュボードの Earnings Queue はいずれもここから銘柄を読みます。

<img src="docs/images/screenshots/v15/earnings-backfill.png" alt="augur --lang en earnings --backfill" width="100%">

`augur earnings --backfill` は、ウォッチリストの各銘柄について SEC 8-K（Item 2.02、業績発表）から過去の決算日を読み取り、直近の発表間隔から次回の日付を推定して `estimated` と表示します。「確定」とは表示しません。決算カレンダーに手で書いた項目は上書きしません。ネットワーク接続と `AUGUR_EDGAR_CONTACT_EMAIL` が必要です。`-t AAPL` で特定の銘柄だけを補完できます。

### 決算サイクルをワンコマンドで

<img src="docs/images/screenshots/v15/cycle.png" alt="augur --lang en cycle --days 120" width="100%">

`augur cycle` は、今後 N 日以内（既定は 30 日、`--days` で変更）に決算を迎えるウォッチリストの各銘柄について、ドシエの準備状況、ドシエの内容、直近 2 回の実行間の変化、投資テーゼの変化を順に示し、最後に `ready X/Y` と銘柄ごとの次の一手をまとめます。保存済みのローカル状態だけを読み、ネットワークには接続しません。足りないものがあればそう書き、埋めるためのコマンドを示します。

v15.1 からはリサーチのループを CLI だけで回せます：`augur records guidance add`（過去の経営陣ガイダンス。`cycle` の準備完了に必要）、`augur records thesis add`、`augur records questions add|answer`、`augur records decisions record`。実行には主張 ID も記録されます。[docs/ja/RESEARCH_LOOP.md](docs/ja/RESEARCH_LOOP.md) を参照。

### リサーチの成果物

`augur dossier AAPL` は決算前ドシエを、`augur report from-run AAPL` は最新の実行からリサーチレポートを作り、`augur skill run` は組み込みのリサーチ Skill を実行します。以下のスクリーンショットはすべて 2026-12-17 の v15 の実行（英語出力）で、長い出力を省いた箇所は画像内に斜体で記しています。

<img src="docs/images/screenshots/v15/skill-earnings-prep.png" alt="augur --lang en skill run earnings-prep AAPL" width="100%">

`augur skill run earnings-prep AAPL`：18 人のマスターのコンセンサス。意見の分岐ごとに証拠 ID を引用し、裏付けのない分岐は "evidence gap" として別に示し、前回の実行と比較します。次回の決算日はローカルの決算カレンダーから取り、`confirmed` か `estimated` かを明記します。カレンダーに記録がなければそう書きます。実行前に、各ステップが使う機能、ネットワークドメイン、ローカルリソースがマニフェストで宣言されているかを確認し、一つでも通らなければ実行しません。各実行は RunBundle として保存されます。

<img src="docs/images/screenshots/v15/skill-filing-delta.png" alt="augur --lang en skill run filing-delta AAPL" width="100%">

`augur skill run filing-delta AAPL`：直近 2 本の 10-K の XBRL データを取得し、5% 以上変化した項目を挙げます。金額は B / M / T、比率は % で表示し、変更台帳の項目は `FY2026` のように会計年度で表記します（v15）。ほかの組み込み Skill は `debt-covenant-review`（レバレッジと利払い能力）と `insider-cluster-review`（Form 4 のインサイダーの集中売買）です。[Skill ガイド](docs/skills-guide.md)を参照。

<img src="docs/images/screenshots/v15/research-report.png" alt="augur --lang en report from-run AAPL" width="100%">

`augur report from-run AAPL`（先に `augur workflow AAPL` で実行を保存しておく）：強気・弱気の票数、マスターの意見が分かれた観点（それぞれ証拠 ID を引用し、どの事実が分岐を解消するかを示す）、一致している点、証拠のない分岐、そして実行 ID、コードのバージョン、ステップの状態、証拠のカバー率。

<img src="docs/images/screenshots/v15/risk-review.png" alt="augur --lang en risk-review AAPL --limit 3" width="100%">

`augur risk-review AAPL`：直近 2 本の 10-K のリスク要因の章を比べ、新規、削除、変更、表現が強まったリスクを挙げます。書き直されたリスクは「変更」に 1 度だけ載り、前年の文章との類似度が付きます。AAPL の 2026-11-03 と 2025-10-31 の 10-K：28 件、新規 1、変更 20。v15 から重大度を再調整し（存続に関わる表現だけを critical とする）、表示ラベルは `--lang` に従います。リスクの文章は提出書類からの引用です。

<img src="docs/images/screenshots/v15/eval-personas.png" alt="augur --lang en eval personas AAPL" width="100%">

`augur eval personas AAPL`：`augur backtest` が生成した記録を使い、マスターを 1 人ずつ外してコンセンサスの IC が良くなるか悪くなるかを調べます。スコアが常に一定で情報を持たないマスターは別に示します。先行リターンが日ごとに重なっているため信頼区間は楽観的です。スクリーニングとして使い、そのまま重みにはしないでください。`augur eval factors` は各マスターのスコアをファクターとして扱い、IC と t 検定を示します。

---

## 🎭 18 人の投資マスター

各マスターは公開された投資哲学をルールとして実装したもので、バリュー、グロース、マクロ、中国市場をカバーします。理由と要点は既定では中国語で、`augur --lang en` または `AUGUR_LANG=en` で英語になります（v14.2 から）。

| 流派 | マスター |
|------|------|
| 🏦 古典的バリュー | Warren Buffett · Benjamin Graham · Charlie Munger · Philip Fisher |
| 🚀 グロース・イノベーション | Peter Lynch · Cathie Wood · Peter Thiel · Leopold Aschenbrenner |
| 🌍 マクロ・サイクル | Ray Dalio · George Soros · Howard Marks · ARPS（暗号資産 / 金） |
| 🇨🇳 中国のバリュー | 段永平 · 張磊 · 李録 · 但斌 · 大宇（Dayu） |
| ⚙️ 特殊戦略 | Serenity（AI 計算資源のサプライチェーン） |

コンセンサスエンジンは確信度、データのカバー率、セクターとの関連度で各マスターを加重し（v15 から業種ウェイトは 1 回だけ、組み込みの乗数は業種ごとに平均 1）、コンセンサススコア、確信度、シグナル（スコア 7 以上で強気、4 以下で弱気）とポジションサイズを返します。ポジションサイズは `min(20%, エッジ × 確信度 × 0.5)`、エッジ = (スコア − 5) / 5 で、強気の企業にだけ出すので 0 か約 14〜20% です（v15 より前は「Kelly サイズ」と呼んでいましたが、ケリー基準ではありません）。`augur list-personas` で全マスターの ID を一覧できます。

<img src="docs/images/screenshots/v15/personas.png" alt="ダッシュボードのマスターページ（英語 UI）" width="100%">

ダッシュボードのマスターページ（`/personas`、英語 UI、2026-12-17）：2 人のマスターの比較、流派での絞り込みができ、カードにはマスターの哲学が載っています。

---

## 📊 ダッシュボード

`augur serve --open` でサーバーを起動し、http://localhost:8000 を開きます。サイドバーは Research、Investors、Tools、System の 4 グループです。

UI は中国語、英語、日本語、韓国語に対応しています（v15.1 で日本語・韓国語を完成）。日本語と韓国語のホーム画面：

<img src="docs/images/screenshots/v15/dashboard-home-ja.png" alt="ダッシュボードのホーム（日本語 UI）" width="49%"> <img src="docs/images/screenshots/v15/dashboard-home-ko.png" alt="ダッシュボードのホーム（韓国語 UI）" width="49%">

| ページ | パス | 内容 |
|---|---|---|
| ホーム | `/` | 相場とマスターの概要 |
| 銘柄分析 | `/stocks` | ティッカーを入力すると 18 人のマスターが同時に分析。ETF には ETF 概要カード |
| マスター / 委員会 / ディベート / 比較 | `/personas` · `/committee` · `/debate` · `/compare` | マスター一覧、プリセット委員会、複数ラウンドのディベート、5 軸レーダー |
| Earnings Queue / スコアカード | `/earnings` · `/scorecard` | 決算イベントとドシエの不足項目、決算後スコアカード |
| Thesis Journal / Research Inbox | `/thesis` · `/inbox` | 投資テーゼ、反証条件、意思決定ログ。未処理のイベント |
| Valuation Lab | `/valuation` | 2 段階 DCF と感応度グリッド |
| タイムマシン | `/timemachine` | 過去のある日に戻る：今日のルールでその日に分かっていたデータを読み、その後のリターンと月ごとのコンセンサスの帯を表示（v15） |
| バックテスト | `/backtest` | 再生シグナルの IC ランキング、コンセンサスに従った場合とバイ・アンド・ホールドの資産曲線と指標（v14.3）、シグナルルールの選択（v14.4）、資産曲線は最新日まで・IC と損益の期間を別々に表示（v14.5） |
| 履歴 / ポートフォリオ / ウォッチリスト / 設定 | `/history` · `/portfolio` · `/watchlist` · `/settings` | 実行履歴、ポートフォリオとリスク、定期分析、レイアウトとマスターの選択 |

<img src="docs/images/screenshots/v15/dashboard-home.png" alt="ダッシュボードのホーム（英語 UI）、サイドバーにタイムマシン" width="100%">

<details>
<summary>その他のスクリーンショット：Earnings Queue、スコアカード、Thesis Journal、Valuation Lab</summary>

<img src="docs/images/screenshots/v15/dashboard-earnings-queue.png" alt="決算キューのページ" width="100%">

`/earnings`：Earnings Queue は `augur earnings` と同じウォッチリストと決算カレンダーを読みます。銘柄ごとにドシエで足りない項目と、それぞれを埋めるコマンドを示します。推定した日付には `estimated` と表示します。

<img src="docs/images/screenshots/v15/dashboard-scorecard.png" alt="決算後スコアカードのページ" width="100%">

`/scorecard`：決算後スコアカードは、決算前と決算後の実行がそれぞれどのリサーチクエスチョンに答えたかを照合します。データが足りなければ `unavailable` と理由を表示します。ダッシュボードにはまだ決算前後の実行ペアを保存する場所がないため、完全なスコアカードは作れません。コマンドラインの `augur scorecard` なら使えます。

<img src="docs/images/screenshots/v15/dashboard-thesis-journal.png" alt="Thesis Journal のページ" width="100%">

`/thesis`：投資テーゼのカタリスト、リスク、反証条件を記録し、横に未回答のリサーチクエスチョンと意思決定ログを表示します。リサーチクエスチョンはローカルに保存され、`augur dossier` からも読めます。スクリーンショットの内容は手入力した例です。

<img src="docs/images/screenshots/v15/dashboard-valuation-lab.png" alt="バリュエーションラボのページ" width="100%">

`/valuation`：入力を変えるとすぐに再計算する 2 段階 DCF です（既定は FCFE：レバード FCF を株主資本コストで割り引く、`augur valuation` と同じ。FCFF にも切り替え可能）。強気・基本・弱気の 3 シナリオと確率加重の適正価値を示し、下に割引率 × 永久成長率の感応度グリッドがあります。スクリーンショットのパラメータは入力例です。

</details>

---

## 🔌 Claude / Agent 連携

MCP サーバーは 15 個のツール（組み込みスキルを実行する `augur_run_skill` と v15 のタイムマシン `augur_timemachine` を含む）、7 個のリサーチ用プロンプト、5 種類の読み取り専用リソース（`augur://evidence/{id}`、`augur://runs/{id}`、`augur://thesis/{id}`、`augur://decisions/{id}`、`augur://ledger/{ticker}/{quarter}`）を提供し、`mcp` 1.x と 2.x の両方で実際の stdio セッションによって検証しています。

```bash
pip install -e ".[data,mcp]"
claude mcp add augur -- augur-mcp   # Claude Code：stdio MCP サーバーとして登録
```

Claude Desktop の設定例：

```json
{
  "mcpServers": {
    "augur": { "command": "augur-mcp", "env": { "AUGUR_EDGAR_CONTACT_EMAIL": "you@example.com" } }
  }
}
```

分析、コンセンサス、ディベート、委員会の 4 つのツールは `asset_type`（`equity` / `etf` / `fund`、空なら自動判定）を受け付けます。このほか Hermes / OpenClaw 用のスキルパック（`src/skills/`、[docs/en/hermes-setup-guide.md](docs/en/hermes-setup-guide.md) を参照）と、Telegram、Slack、Lark（飛書）、WeChat のボットがあります。詳しくは [docs/en/agent-integration-guide.md](docs/en/agent-integration-guide.md) を参照してください。

<details>
<summary><b>MCP の 15 のツール</b></summary>

| ツール | 内容 |
|---|---|
| `augur_analyze` | 18 人のマスターが株式、ETF、指数、暗号資産を分析（`lang`、`asset_type`） |
| `augur_consensus` | 加重コンセンサス：スコア、確信度、シグナル、ポジションサイズ。データがなければ WITHHELD |
| `augur_debate` | 強気と弱気のディベート |
| `augur_committee` | プリセットまたは選んだマスターによる投資委員会 |
| `augur_fetch` | 株価、ファンダメンタルズ、ETF 概要。欠けた項目は `n/a` |
| `augur_sentiment` | ニュースとコミュニティのセンチメント。データがなければスコアは空で、仮の値は出さない |
| `augur_workflow` | 複数ステップの分析を行い RunBundle を保存 |
| `augur_timemachine` | タイムマシン：過去のある日の読みとその後のリターン（v15） |
| `augur_run_skill` | 組み込みのリサーチ Skill を実行（実行前に権限を確認） |
| `augur_list_personas` | 全マスターの一覧 |
| `augur_create_persona` | YAML からカスタムマスターを作成 |
| `augur_workspace_get` / `augur_workspace_set` / `augur_workspace_profiles` | ワークスペース設定とプロファイルの読み書き |
| `augur_configure` | 非推奨（互換のため残置） |

</details>

---

## 📎 リファレンス

以下の折りたたみが完全なリファレンスです：コマンド、終了コード、アップグレードの説明、機能の成熟度。

<details>
<summary><b>全コマンド（トップレベル 39 個）</b></summary>

```bash
# 分析
augur analyze AAPL [--persona buffett] [--json]  # v15：--json は {ticker, lang, asset_type, data_source, consensus_withheld, agents}
augur --lang en analyze AAPL                    # どのコマンドでも：分析文を英語に（または AUGUR_LANG=en）
augur consensus SPY · augur fetch 510300.SS · augur report SPY   # ETF にも使える
augur workflow TSLA --steps fetch,analyze,consensus,committee,debate,sentiment
augur committee NVDA --agents buffett,munger,dalio
augur batch AAPL MSFT NVDA                      # 銘柄ごとにコンセンサス。どれもデータがなければ終了コード 3
augur timemachine AAPL --date 2024-12-02 [--compare 2025-12-01] [--json]   # v15 タイムマシン

# リサーチの成果物
augur report from-run AAPL [--format json]      # コンセンサス + 意見の分岐マップ + 出典と所要時間
augur export AAPL --format md|json|evidence-pack|pdf [-o パス] [--run-id ...]
augur records verify-pack pack.zip              # 証拠パック内の全ファイルの SHA-256 を検証
augur dossier AAPL                              # 決算前ドシエ
augur valuation AAPL [--fcf 100e9 --shares 15e9 --growth 0.08 --discount-rate 0.10] [--method fcfe|fcff]  # 既定は FCFE。--method fcff にはアンレバードの --fcf が必要
augur risk-review AAPL                          # 直近 2 期の 10-K のリスク要因の変化
augur records ledger AAPL                       # 直近 2 回の実行間で何が変わったか
augur thesis-delta AAPL                         # 有効な投資テーゼと直近 2 回の実行の照合（オフライン）
augur scorecard AAPL [--pre RUN --post RUN]     # 決算後スコアカード
augur cycle [--days 30] [--format markdown]     # ウォッチリストの決算サイクル
augur filing-delta AAPL --new filing_new.json --prev filing_prev.json   # JSON スナップショット 2 つ（形式は --help）。SEC の 10-K 比較は augur skill run filing-delta

# 組み込みリサーチスキル（実行前に権限を確認し、結果を RunBundle として保存）
augur skill list · augur skill show filing-delta
augur skill run earnings-prep|filing-delta|debt-covenant-review|insider-cluster-review AAPL

# 評価（augur backtest が生成した記録を使う）
augur backtest MSFT --days 365 [--demo]        # IC + コンセンサスに従った場合とバイ・アンド・ホールドのリターン、ドローダウン、シャープ
augur backtest MSFT --cost-bps 10 --bearish short --risk-free 0.04 [--agents] [--json]
augur backtest MSFT --rule mean_score           # ポジションのルール：majority（既定）/ mean_score / net_vote / agreement（v14.4 の研究ではどれもバイ・アンド・ホールドを上回らず）
augur eval ic
augur eval personas AAPL [--horizon 20]         # コンセンサスの IC、的中率、マスターを 1 人ずつ外したときの寄与
augur eval factors AAPL                         # 各マスターのスコアをファクターとした IC、t 値、p 値

# リサーチ記録
augur records decisions list|resolve|report     # 意思決定の結果と勝率
augur records thesis add|list|status · augur records questions add|answer|list   # v15.1：CLI で論点とリサーチ質問を記録
augur records decisions record AAPL hold [--reasoning ...]   # v15.1：CLI で意思決定を記録
augur records guidance add AAPL --metric revenue --period "Q1 FY2027" --low 136e9 --high 140e9   # v15.1：過去のガイダンス（cycle の準備完了に必要）
augur records comments add|list|resolve         # 実行、テーゼ、意思決定、証拠へのコメント
augur records citations report|list|accept|reject|fixed   # 引用の訂正キュー
augur records audit [--action ...]              # 監査ログ
augur records prune-funds [--apply]             # v14 より前の ETF の予測を学習記録から削除（既定はドライラン）

# データ
augur fetch AAPL · augur sentiment AAPL · augur insider AAPL · augur doctor
augur earnings --days 30 · augur earnings --backfill

# 監視とサービス
augur watchlist add AAPL · augur watchlist show · augur watchlist watch AAPL NVDA --interval 60
augur cron run · augur cron start
augur serve [--port 8000] · augur mcp-server · augur skill profiles · augur skill compat
```

`augur --help` には 39 個のトップレベルコマンドが並びます（v15 で `timemachine` を追加。pip でインストールした場合は `augur update` が隠れて 38 個）。v12.2 以降、関連するコマンドはグループ（`watchlist` / `cron` / `report` / `records` / `eval` / `skill`）にまとめられています。旧来のフラットな名前（`watchlist-add`、`research-report`、`ic-report`、`ledger` など）も v15 でも引き続き使え、実行時に stderr へ非推奨の警告と新しい書き方を表示します。`augur report AAPL` は `augur report run AAPL` と同じです。 v15.1 で追加した `records thesis|questions|guidance` と `records decisions record` はサブコマンドで、トップレベルは 39 個のままです。

<img src="docs/images/screenshots/v15/cli-help.png" alt="augur --help" width="100%">

</details>

<details>
<summary><b>終了コード</b></summary>

| コード | 意味 |
|---|---|
| 0 | 正常 |
| 1 | エラー：引数が不正、指定した対象がない（例：保存された実行がない）、依存関係の不足 |
| 2 | 使い方の誤り（click） |
| 3 | データなし / 結論なし：市場データが取れない、当てはまるマスターがいない、`augur batch` がすべてデータなし、比較できる投資仮説がない など |

`--json` のときも stdout はパース可能な JSON で、`consensus_withheld` を含みます。[docs/NO_DATA.md](docs/NO_DATA.md) を参照。

</details>

<details>
<summary><b>v15.0 から v15.1 へのアップグレード</b></summary>

既定のスコアは変わりません。注意すべき変更（移行表の全体は [CHANGELOG](CHANGELOG.md)）：

| 変更 | 影響と対応 |
|---|---|
| WebSocket `/ws/*` が `Origin` を確認 | **リバースプロキシの利用者は必読**：nginx の `location /` と `location /ws/` の両方に `proxy_set_header Host $http_host;`（[docs/self-hosted-guide.md](docs/self-hosted-guide.md)）。ないとリアルタイム分析やワークスペースの同期が拒否されます |
| 設定の GET が token、webhook、API キーを返さない | `{"set": true, "last4": …}` を返します。スクリプトは `<データディレクトリ>/notifications.yaml` か `/api/config/export?include_secrets=1` を読む。書き込みはマージ |
| `AUGUR_CORS_ORIGINS=""` | クロスオリジンを一切許可しない意味になりました。既定（ローカルのオリジン）に戻すには変数を削除 |
| タイムマシン：中国 A 株・香港株の個別株はテクニカル・ハーフパネル。棄権したマスターは `signal: "abstain"` | `coverage` で判定し、`"abstain"` は投票なしとして扱う |
| タイムマシン：米国以外の上場銘柄と指数は米国の市場環境を使わない。`^HSI` のベンチマークは 2800.HK | `regime` は `null`、`regime_not_applied` は `true`。スコアは変わらない |
| 10-K を米ドル以外で提出する企業（例：Imperial Oil、カナダドル） | 金額と 1 株あたりの項目はデータ源の為替換算値を使うため、スコアが変わる。米ドルで提出する企業は変化なし |
| 実行に主張 ID を記録 | `records citations report` / `comments add claim` が ID を照合。v15.1 より前の実行はそのまま受け付ける |

</details>

<details>
<summary><b>v14.5 から v15.0 へのアップグレード</b></summary>

メジャーリリースです。**既定のスコアが変わります**。新しいコマンド `augur timemachine`。注意すべき変更（完全な移行表は [CHANGELOG](CHANGELOG.md)）：

| 変更 | 影響と対処 |
|---|---|
| シグナルはコンセンサススコアで決まる（7 以上で強気、4 以下で弱気）。業種ウェイトは 1 回だけ | 既定のスコアとシグナルが変わります（KO 7.12 強気 → 6.45 中立、600519.SS 7.38 強気 → 6.96 中立、0700.HK 7.39 → 7.13）。保存した古いスコアと比べる前に再実行してください |
| 「Kelly サイズ」を「ポジションサイズ」に改名、1% の下限を削除 | `position_pct` / `position_fraction` を読んでください。`kelly_pct`、`kelly_fraction`、`withheld_kelly_text` は非推奨の別名で v16 で削除 |
| `analyze --json` を 1 つの形に統一 | `{ticker, lang, asset_type, data_source, consensus_withheld, agents}` になり、各マスターは `.agents` から読みます。`consensus --json` には常に `consensus_withheld` があります |
| `POST /api/batch/analyze` が実際に分析する | 取得だけの旧動作は `POST /api/batch/fetch`。`augur batch` はコンセンサスを実行し、どの銘柄もデータがなければ終了コード 3 |
| 終了コードの統一 | 3 = データなし / 結論なし、1 = エラー（指定した対象が存在しない場合を含む） |
| バックテスト API から `win_rate` 別名と `strategy=` を削除。`MarketContext` から `bb_*` と `stoch_d` を削除 | `metrics.avg_master_hit_rate` を読み、`rule=` を使ってください |
| DCF の既定は FCFE。`--net-debt` は `--method fcff` のときだけ | 公正価値が変わります（AAPL の例：$122.47 → $125.07）。旧来の方式は `--method fcff` とアンレバードの FCF で |
| `augur portfolio --weights` は現在の保有、`--days` は削除 | スクリプトから `--days` を外してください |
| `/api/optimize` は日付で揃え、データのない銘柄を除外 | `tickers` は最適化した銘柄だけ。`requested_tickers`、`no_data`、`common_days` を追加。共通の日数が 20 日未満なら 422 |
| センチメント：データがなければ `overall_score` は `null`、`x_score` を削除 | `null` を処理してください。デモデータは `--demo` で |
| Stooq を廃止 | 対処不要（エンドポイントはすでに 404 でした） |
| filing-delta / 変更台帳の年次報告を `FY<年>` と表示。risk-review の重大度を再調整 | エントリ ID と重大度が変わります。保存した結果は再実行してください |
| IC は score − 5 を使い、古い IC / OOS ファイルは無効、同梱の `rolling_ic.json` を削除 | 必要なら `augur eval` で作り直してください |

</details>

<details>
<summary><b>以前のアップグレードの説明（v13 → v14.5）</b></summary>

### v14.4 から v14.5 へ

コマンドの使い方は変わりません。`augur portfolio` に `--capital` が加わりました。注意すべき変更：

| 変更 | 影響と対処 |
|---|---|
| データがなければ結論を出さない、**終了コード 3** | すべてのデータソースが失敗したとき、または株価しかないとき、`analyze` / `consensus` / `report` / `fetch` / `committee` は `WITHHELD (no data)` を表示して 3 で終了します。0 / 非 0 だけを見ているスクリプトは 3 を別に扱ってください。API に `consensus_withheld`、`withheld_code`、`withheld_reason`、`data_error` が加わり、`data_source` は実際のソース（取れなければ `none`）。[docs/NO_DATA.md](docs/NO_DATA.md) を参照 |
| バックテストの損益は最新日まで | 既定の `majority` を含め、すべての銘柄の損益の数値が変わります。IC の期間は変わりません。API に `ic_window`、`pnl_window`、`metrics.avg_master_hit_rate` が加わり、`win_rate` は非推奨の別名、`strategy=` は受け付けるが無視されます。A 株・香港の年率換算は 242 / 247 日 |
| コンセンサスをマスター ID 順に集計、Dalio は本物の %K、複数マスターの要点を修正 | 一部のコンセンサスのスコア、要点の順序、Dalio のスコアが v14.4 と異なります。保存したスコアと比べるときは注意 |
| ティッカーの正規化 | `600519` は `600519.SS`、`00700.HK` は `0700.HK` として記録され、履歴と学習記録も正規化後のティッカーを使います |
| サンプル YAML マスターを `personas/examples/` へ移動 | 同梱の `personas/custom/da-yu.yaml` / `thiel.yaml` に頼っていた場合、自動では読み込まれません。`personas/custom/` に戻すときは組み込みマスターと重ならない `agent_id` に変えてください |
| ローカルからの `/api` はレート制限の対象外 | リバースプロキシ経由のリクエストは引き続き制限されます。ローカルも制限するには `AUGUR_RATE_LIMIT_LOOPBACK=1` |
| `risk-review` の分類キーワードを単語単位で一致、2 年分の分割を揃える | リスク分類ラベルの約 18% が変わり、JSON に `segmentation_mode` などが加わります。古い結果を保存しているスクリプトは再実行してください |

### v14.3 から v14.4 へ

コマンドの使い方は同じで、`augur backtest` に `--rule` が増えました。注意すべき変更：

| 変更 | 影響と対処 |
|---|---|
| バックテストの既定ルールは変わらない | `majority` は v14.3 と同じ数値。`--rule` を指定したときだけ変わる |
| CLI のバックテストが `Consensus IC (20d):` の行を別に出さなくなった | 上の IC サマリーにコンセンサス IC がある。この行を読んでいたスクリプトは `--json` を使う |
| `/api/backtest/run` の `summary` が言語に従う | `?lang=en`、英語 UI の cookie、`AUGUR_LANG=en` のとき英語。レスポンスに `lang` と `metrics.avg_position`、`pnl` に `rule` が増え、前身エンティティを使ったときは `sec_entity` も |
| `risk-review` が申告書のスタイルでリスクの見出しを探す | リスク件数が再び変わる（例：MSFT 21 → 26、JPM 61 → 43）。古い結果を保存したスクリプトは再実行 |
| XOM が SEC の前身エンティティに解決される | XOM のファンダメンタルズ、再生、risk-review が再び使え、出力に申告者が明記される |

### v14.2 から v14.3 へ

コマンドの使い方は同じで、`augur backtest` にオプションが増えただけです。注意すべき変更：

| 変更 | 影響と対処 |
|---|---|
| バックテストのリターン、ドローダウン、シャープを売買シミュレーションで実測 | バックテストページと `/api/backtest/run` の `metrics` は `null` ではなくなる（シグナルがまったくないときだけ `null`）。全結果は `pnl` に小数で入る |
| 棄権したマスターがバックテストに中立 5.0 の記録を残さなくなった | ETF やよく棄権するマスターの記録数、IC、`augur eval` の入力が変わる。古い数値と比べるなら再実行 |
| Dayu の当日騰落のしきい値を小数で読む（2% / 5% / 10% / 20%） | 2% を超えて動いた日は Dayu のスコアが変わり、ライブのコンセンサスもわずかに変わる |
| `risk-review` が Item 1A を探し直す | NVDA、MSFT、JPM などのリスク件数が以前と変わる。古い結果を保存したスクリプトは再実行 |
| ボットの文言を英語にできる | 既定は中国語のまま。`AUGUR_<BOT>_LANG=en` はボット自身の文言だけを切り替え、webhook / cron モードではマスターの分析文は `AUGUR_LANG` に従う。すべて英語にするには `AUGUR_LANG=en` |
| ダッシュボードが cookie `augur_lang` を書く | UI の言語を切り替えたあと、サーバー側で描画する文字は 1 回再読み込みすると切り替わる |

### v14.1 から v14.2 へ

コマンドの使い方は同じで、`--lang` / `AUGUR_LANG` を指定しなければ分析文も変わりません。注意すべき変更：

| 変更 | 影響と対処 |
|---|---|
| ライブデータで `change_pct` を埋める（小数。以前は常に 0） | Dayu のライブ実行でのデータカバレッジが 0.7 から 1.0 に上がり、ライブのコンセンサスでのウェイトがやや増える。`augur watchlist watch` は実際の当日の騰落を表示 |
| `risk-review` が言い換えたリスクを対応付ける | `unchanged_risks` はテキスト類似度 0.95 以上のリスクだけを数え、言い換えたものは新しい `modified_risks` に入る |
| ETF の乖離率の履歴とトータルリターン | ETF 概要の `source` が `yfinance+sina+eastmoney` になることがある。A 株 ETF の取得ごとに Eastmoney へのリクエストが最大 3 件増え（6 時間キャッシュ）、米国株・香港株のファンドは Yahoo へのリクエストが 1 件増える |
| v14 より前の ETF の学習記録 | 任意：`augur records prune-funds` で削除対象を確認し、ダッシュボードと cron を止めてから `--apply` を付ける（先にバックアップを作成） |

### v14.0 から v14.1 へ

コマンドの使い方は変わりません。注意すべき変更：

| 変更 | 影響と対処 |
|---|---|
| ETF に実際のファンドコンセンサスが出る | ほとんどの ETF にシグナルとスコアが出る（ポジションなし）。出力を解析するスクリプトは常に WITHHELD だと仮定しないこと。ウォッチリストの監視と `augur cron` のアラートが ETF でも発火しうる。保留中のコンセンサスでは発火しない |
| ATR を真の値幅に変更し、しきい値を再調整 | Munger（>3% → >5.75%）と Dalio（<2 / >5 → <3.75 / >9.25）のスコアが個別銘柄で変わる。全体の発火率は同じ。[ATR 再調整メモ](docs/research/ATR_RECALIBRATION_2026-11.md)（中国語）を参照 |
| バックテストが本番と同じテクニカル項目を使う | バックテストとレジーム別 IC の数値は以前のバージョンと一致しない。比較する場合はアップグレード後にベースラインを再実行 |
| 引け後の予測は翌営業日の終値でエントリー | 新しく書き込まれる学習記録にのみ影響 |

### v13 から v14 へ

コマンドの使い方は変わりませんが、一部のスコアと出力が変わります。

| 変更 | 影響と対処 |
|---|---|
| RSI を Wilder 平滑化に変更 | arps、dalio、marks、munger、soros、serenity、dayu、カスタムの `da-yu.yaml` のスコアが変わり、RSI が 30 / 70 付近の銘柄で特に目立つ。v13 のスコアを保存して比較している場合は注意 |
| Dayu のボラティリティルールが有効に | ポジションリスクの観点の v13 からの変化：20 日ボラティリティ 15% 未満は変化なし、15–25% は −1、25–40% は −2、40–60% は −3、60% 超は −4。この観点は Dayu のスコアの 20% |
| 米ドル以外の銘柄の金額は米ドル建て | 香港株、A 株、財務諸表が米ドル以外の銘柄（一部の ADR など）：`market_cap`、`fcf`、`revenue` などは 10 億米ドル単位。価格は取引通貨のまま。`MarketContext` を直接読むコードは単位に注意 |
| Communication Services をテックとして扱う | Thiel とコンセンサスエンジンのセクター加重で、GOOGL、META、テンセントなどの判断が変わる |
| 中立のコンセンサスはポジション 0 | 以前は `analyze` が 0.6% のような小さなポジションを出していた |
| ETF に 18 人のマスターのコンセンサスは出ない | ETF 概要、ヘルスチェック、適用できるマスターの結果を出力し、v14.0 ではコンセンサスは WITHHELD（v14.1 からは適用できる 4 人がファンドコンセンサスを出す）。ファンドの `pe` / `pb` は 0 で、組入銘柄ベースの値は `etf` 辞書にある。以前 ETF を株式として分析した結果は使い続けないこと |
| `--json` の進捗表示は stderr へ | stdout は JSON のみ。stdout から進捗の文字列を解析しているスクリプトは stderr を読むよう変更 |
| `[llm]` が `anthropic` をインストールしなくなり、MCP の `augur_configure` は非推奨 | コード内で一度も使われていなかった。自作のコードで `anthropic` が必要なら各自でインストール |
| ダッシュボードのバックテスト API はリターン、ドローダウン、シャープレシオに `null` を返す | 以前の値は的中率から推算したもので、実測ではなかった |

学習データのスキーマは 2 のままで、リセットされません。旧 RSI で記録された未決済の予測はそのまま決済されます。v14 より前に ETF を分析したときに書き込まれた学習記録は残っており、関係するマスターの的中率にわずかなノイズを加えます。v14.2 からは `augur records prune-funds` で削除できます。

### それ以前のバージョンから

各バージョンの移行手順を順に適用してください。要点は次のとおりです。

- **v13**：Python 3.10 以上が必要。製品の入口がない 5 つのモジュールが `augur.experimental.<同名>` に移動（例：`augur.accounting` → `augur.experimental.accounting`）。互換用の再エクスポートモジュール `augur.coordinator`、`augur.skill_spec`、`augur.mcp_entry` を削除。
- **v12**：学習した重みのファイルがスキーマ 2 になり、v11 で記録した決済結果は初回読み込み時に破棄（未決済の予測は保持）。コマンドをグループ化し、旧来のフラットな名前も引き続き使用可能。
- **v11**：[docs/RELEASE_NOTES_v11.md](docs/RELEASE_NOTES_v11.md)（中国語）を参照。`Optional` になった保有比率フィールド、既定でオフの動的な重み、既定で `127.0.0.1` のみで待ち受けることなどを説明しています。

各バージョンの詳細は [CHANGELOG.md](CHANGELOG.md) にあります。

</details>

<details>
<summary><b>v14.x のその他の機能の説明</b></summary>

v14.5 のその他の変更：

- **バックテストの損益は最新日まで**：v14.4 は 60 日先行リターンの余地を残すためにリプレイ全体を最新足の 60 営業日前で切っていたので、資金シミュレーションも約 3 か月前で止まっていました。現在は IC の期間はそのままで、損益の期間は直近 `--days` 個のシグナルを最新日まで売買し、両方の期間を表示します。`--days` は営業日、年率換算は市場別（米国 252、A 株 242、香港 247）。**そのためバックテストの損益の数値はすべて変わりました**。新しい数値は下の [バックテスト](#-バックテスト正直な結果) にあります。バックテストページは直近 50 件のシグナルを表示し、「Win Rate」カードは「マスター平均的中率」に改名（もともとマスターの的中率の平均）、効果のなかったサイズ設定のドロップダウンは削除しました。
- **マスターは本当のことだけを言う**：Dalio のストキャスティクス %K は固定のプレースホルダー 50 のまま表示・採点されていましたが、価格足から計算する高速 %K(14) になり、計算できないときは N/A です。ARPS は成り立つモメンタム条件だけを挙げ、Aschenbrenner と Serenity は AGI / AI の主張に業種の根拠を必要とし、AI と無関係な業種は低適合（カバレッジ 0.25）になります。Thiel、張磊、但斌、段永平（FCF に単位）、Marks（PE 25 は固定の参照値と明記）、Lynch も条件から言えないことは言いません。v14.4 の事前登録研究はプレースホルダーの %K で計算されており、再実行はせず注記を加えました。
- **再現可能なコンセンサス**：集計前にマスター ID で並べるので、同じ入力なら常に同じスコアになります（以前は 6.3 と 6.4 の間で揺れることがありました）。一部のスコアや要点の順序は v14.4 と異なります。
- **ティッカーの書き方**：6 桁だけの A 株・上場ファンドのコードに接尾辞を付けます（`600519` → `600519.SS`、`159915` → `159915.SZ`）。香港の `00700.HK`、`700.HK` → `0700.HK`。
- **`augur risk-review` の 2 年分の揃え**：2 年分の 10-K の分割方法が異なるときは両方を段落ルールで分割し直し、切り方の違いだけで「修正」と報告されないようにします。分割し直すと一方の件数がもう一方の半分未満になる場合は、それぞれ元の分割を保ちその旨を表示します。調べた 32 件の実際の申告書にスタイルの混在はなく、効果はシミュレーションによるものです。分類キーワードは単語単位で一致させ、分類ラベルの約 18% が変わります。
- **ダッシュボード**：UI 言語の出どころを一つに（cookie > localStorage > ブラウザの言語）、サイドバーのボタンで中英を切り替え。銘柄ページは完全にローカライズ。ローカルからの `/api` はレート制限の対象外（`AUGUR_RATE_LIMIT_LOOPBACK=1` で元に戻る）。テーマボタンがナビゲーションを隠さなくなりました。中国語の API はマスター名と理由も中国語です。
- **CLI**：yfinance の pandas 警告が出なくなりました。`augur portfolio` はファンドに n/a を表示し、前提の $100,000 を明記（`--capital` で変更可）。同梱のサンプル YAML マスターは `personas/examples/`（自動では読み込まない）に移り、`augur list-personas` の末尾に「未読み込み」の注記が出なくなりました。

v14.4 のその他の変更：

- **英語 UI の完成**：マスター作成ページと Hermes 設定ページも英語になり、ダッシュボードの 26 ページすべてが英語表示で中国語を含まないことをテストで保証。`/api/backtest/run` の `summary` も言語に従う。
- **`augur risk-review` が申告書のスタイルを読む**：リスクの見出しを 10-K の太字・斜体・下線から判断し、スタイルがなければ段落で判断。最新の 10-K のリスク件数：AAPL 29 → 28、MSFT 21 → 26、NVDA 31 → 24、JPM 61 → 43、KO 41 → 42、GOOGL 2 → 28。
- **SEC の前身エンティティ**：XOM のティッカーは 10-K のまだない新しい持株会社に対応付けられるようになりました。前身の Exxon Mobil Corp（CIK 34088）を見つけて出力に明記するので、XOM のファンダメンタルズ、再生、risk-review（リスク 20 件、修正 9 件）が再び使えます。[データソース](docs/en/data-sources.md)（英語）の第 11 節を参照。
- SEC の JSON も圧縮してダウンロード（AAPL の companyfacts 3.86 MB → 0.28 MB）。CLI のバックテストはコンセンサス IC を 1 回だけ表示。

### マスターの分析を英語で（v14.2）

- `augur --lang en <コマンド>` または `AUGUR_LANG=en` で分析文が英語になります。対象は 18 人のマスター（ファンドの読みを含む）の要点・理由・リスク、コンセンサスと棄権の説明、ETF ヘルスチェック、`augur report` の Markdown レポート、JSON メタデータの哲学タグです。中国名のマスターは英語では Dan Bin、Li Lu、Duan Yongping、Zhang Lei、Dayu (BTCdayu) と表示されます。
- MCP ツール `augur_analyze`、`augur_consensus`、`augur_debate`、`augur_committee` は `lang` を受け付け、ダッシュボードは UI の言語を送ります（日本語・韓国語の UI では英語にフォールバック）。どちらも指定しなければ中国語で、v14.1 とバイト単位で同じ出力です。
- v14.3 で、チャット用のマスターの人物設定とシステムプロンプト、チャットボット自身の文言（`AUGUR_<BOT>_LANG`）、チャットモデルのプロンプト、ダッシュボードのリアルタイムチャネルと各ページも英語になりました。v14.4 でマスター作成ページと Hermes 設定ページも英語になり、ダッシュボードの 26 ページすべてが英語に対応しました。まだ中国語なのは、ボットの中国語コマンド別名、Hermes の人物設定プロンプト、API ドキュメントの要約です。仕組みと言語の追加方法は [docs/I18N.md](docs/I18N.md)（中国語）を参照してください。

### 正確性の修正

- **RSI を Wilder 平滑化に変更**（TA-Lib と一致）。以前は直近 14 個の変化だけを見ていました。RSI を読むマスター（arps、dalio、marks、munger、soros、serenity、dayu、サンプルの `da-yu.yaml`。v14.5 から `personas/examples/`）のスコアが変わります。
- **米ドル以外の銘柄の金額を米ドル換算**：時価総額、FCF、売上高などを為替レートで換算します。テンセント（0700.HK）の時価総額は以前 $3,097.6B と読まれていましたが、現在は約 $397.5B です。レートが取得できない場合は換算せず、出力に現地通貨を明記します。
- **マスターのルール**：Dayu のボラティリティルールは単位の誤りで一度も発動していませんでした。Thiel とコンセンサスエンジンのセクター加重は Communication Services（GOOGL、META、テンセント）をテックとして扱うようになりました。中立のコンセンサスではポジションを 0 にします。
- **出力**：`--json` のとき stdout には JSON だけを出し、進捗は stderr に出します。ダッシュボードの恐怖・強欲指数を再調整しました（VIX 28 は Fear と表示）。バックテストページは的中率からリターン、ドローダウン、シャープレシオを推算するのをやめ、「未計測」と表示します（v14.3 からは売買のシミュレーションによる実測値。上記参照）。

また、この README に [Augur の LLM の使い方](#-augur-の-llm-の使い方) の節を追加し、`[llm]` extra は使っていない `anthropic` をインストールしなくなり、MCP ツール `augur_configure` は非推奨になりました。全項目は [CHANGELOG](CHANGELOG.md)、アップグレードの影響は [リファレンス](#-リファレンス) を参照してください。

</details>

<details>
<summary><b>機能の成熟度と既知の制限</b></summary>

「コードがある」と「使える」を混同しないよう、正直に表示しています。

| 状態 | 範囲 |
|---|---|
| 安定 | 18 人のマスターによる分析とコンセンサス、上に挙げたコマンドラインのリサーチフロー、ダッシュボードの主要ページ、MCP サーバー、RunBundle とエクスポート、データソースのチェーン（yfinance。米国株の決算項目は SEC EDGAR で上書き） |
| 使えるが明確な制限あり | ETF 分析：4 人のマスターがファンドを読み、ファンドコンセンサスは等ウェイトでポジションも学習記録もなし。A 株 ETF は NAV、乖離率と約 58 日分の乖離率の履歴があるが、純資産総額、経費率、保有銘柄はない。米国株・香港株の ETF はトータルリターンがあるが NAV の履歴はない。トラッキングエラーはない。<br>`augur backtest` の損益指標：既定の `majority` は 18 人のマスターのシグナルの等ウェイト多数決で、ライブのコンセンサスのシグナルではない（ライブはコンセンサススコアで決まる。MSFT の 365 日では 43.6% の日で異なる）。戦略はノーポジションのことが多い（上の 6 銘柄のうち 5 銘柄で保有は 35% 未満の日数）。再生のセクターは当時ではなく現在の分類。`--rule` で比率ポジションのルールを 3 つ選べるが、v14.4 の事前登録研究では 4 つのルールのどれもサンプル外でバイ・アンド・ホールドを上回らなかった（計測であって売買シグナルではない）。株式は SEC の年次報告書がある企業のみ、ETF はテクニカルだけで再生。コストは固定の bps のみ。年率換算は市場別（米国 252、A 株 242、香港 247。香港の日数は取引所のカレンダーとまだ照合していない）。損益の期間は最新日まで、IC の期間は最新足の 60 営業日前まで。<br>英語（`--lang en`）：ダッシュボードの 27 ページ（v15 のタイムマシンを含む）はすべて英語に対応。ボットの中国語コマンド別名、Hermes の人物設定プロンプト、API ドキュメントの要約はまだ中国語。ダッシュボードは日本語・韓国語に完全対応（v15.1）。サーバーが返す名前（市場、セクター、データ源）と CLI の出力は中国語か英語のまま。<br>組み込みスキル（4 種）：組み込みのマニフェストのみ実行。債務制限条項のレビューは参考しきい値を使い、実際の融資契約の条項ではない。<br>意見の分岐マップ：各マスターの観点別スコアから導き、証拠を引用。観点と指標の対応は固定の表。<br>`augur risk-review`：テキスト類似度で対応付け。リスクの見出しは 10-K の太字・斜体・下線のスタイルから読む（スタイルがなければ段落で判断）。2 年分の分割方法が異なるときは段落ルールで揃え直す（v14.5。実際の申告書ではまだ遭遇しておらず、効果はシミュレーションによる）。v15 から Item 1A の見出しがないリスク要因（INTC、MCD、GE、C）も見つけ、UI の文言は中国語に対応。リスク項目そのものは申告書の英語のまま。INTC のフォントや色で書かれた見出しでは分割にまだノイズがある。<br>データなし：すべてのデータソースが失敗したとき、または株価しかないときはコンセンサスを出さず終了コード 3（v14.5）。v15 からデータソースが返さなかった値は fetch、MCP、レポートの表で `n/a` と表示され、`$0.0B` や `PE 0.0` は出ない。一度も計算されていなかった `stoch_d` は削除。<br>タイムマシン（v15）：完全なパネルは SEC の年次報告書がある米国株のみ。A 株・香港株の個別株はテクニカル・ハーフパネルだけ（v15.1。企業を読む 14 人は棄権）、その他の米国以外の銘柄は株価と事後リターンだけ。セクターは現在の分類。米国株の初回の照会は中央値で約 6.5 秒、回線が遅いと 8 秒超。的中率や IC は出さない。<br>`augur eval`：単一銘柄の時系列 IC。先行リターンが重なるため有意性は楽観的で、スクリーニング専用。<br>`augur guidance`：`AUGUR_EDGAR_GUIDANCE_EXTRACTION=1` が必要で、有料の LLM を呼び出す。<br>PDF エクスポート：`[export]` が必要。 |
| 実験的（既定でオフ） | rolling-IC による動的な重み（`AUGUR_FORCE_RIC=1`）と学習した重み（`AUGUR_FORCE_LEARNED=1`）。どちらも事前登録したアウトオブサンプル検証をまだ通過していない。v15 から rolling-IC のファイルは同梱しない（古いファイルは符号の扱いが古く削除した）ので、使うには自分で生成する |
| コードのみ、入口なし | `augur.experimental` 配下の会計品質、資本配分、ディベートエンジン（ダッシュボードの `/debate` は別の実装を使用）、相対バリュエーション、ポートフォリオリスク。単体テストはあるが CLI、ダッシュボード、MCP のどこからも呼ばれない。ライブラリとしては使えるが製品機能ではない |
| 未計測 | 実行記録のトークン使用量（現在は所要時間のみ記録） |

</details>

---

## 🔒 データとプライバシー

- すべての状態はローカルのデータディレクトリ（既定は `~/.augur`、`AUGUR_DATA_DIR` で変更）に保存されます。テレメトリはありません。既定はシングルユーザーで登録不要です（`AUGUR_MULTI_USER=1` でマルチユーザーモード）。
- Augur が行うネットワーク通信：相場、ファンダメンタルズ、為替レート（yfinance、SEC EDGAR）。A 株 ETF の NAV（Sina 相場、`hq.sinajs.cn`）と NAV の履歴（Eastmoney、`api.fund.eastmoney.com`）。任意の LLM 呼び出し（`OPENAI_API_KEY` を設定してチャットかガイダンス抽出を使う場合のみ）。ダッシュボードは jsDelivr CDN から Chart.js を読み込みます。
- ダッシュボードは既定でローカルホストのみで待ち受けます。外部に公開する前に `AUGUR_API_TOKEN` を設定してください。詳しくは [docs/self-hosted-guide.md](docs/self-hosted-guide.md) を参照してください。

主な環境変数：

| 変数 | 用途 |
|---|---|
| `AUGUR_DATA_DIR` | データディレクトリ |
| `AUGUR_EDGAR_CONTACT_EMAIL` | SEC EDGAR が求める連絡先メール（未設定ならプレースホルダーを使い警告） |
| `AUGUR_API_TOKEN` / `AUGUR_MULTI_USER` | ダッシュボードの `/api/*` の認証 |
| `AUGUR_CORS_ORIGINS` | 許可する CORS オリジン |
| `AUGUR_FORCE_RIC` / `AUGUR_FORCE_LEARNED` | 実験的な動的な重みを有効化 |
| `AUGUR_LANG` | マスターの分析文の言語：`zh`（既定）または `en`。`augur --lang` が優先 |
| `AUGUR_<BOT>_LANG` | 個々のボット自身の文言の言語（`AUGUR_TELEGRAM_LANG`、`AUGUR_SLACK_LANG`、`AUGUR_LARK_LANG`、`AUGUR_WECHAT_LANG`、`AUGUR_WECOM_LANG`）。未設定なら `AUGUR_LANG`、それもなければ中国語 |
| `AUGUR_SKIP_MACRO_FETCH` | VIX / SPY のマクロデータ取得を省略（オフラインや CI） |
| `AUGUR_EDGAR_GUIDANCE_EXTRACTION` | LLM によるガイダンス抽出を有効化（有料。下記の OpenAI 互換エンドポイントを使用） |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` | 任意：マスターとのチャットとガイダンス抽出に使う OpenAI 互換エンドポイント（`[llm]` が必要。URL 未設定なら OpenAI 公式） |
| `AUGUR_CHAT_MODEL` / `AUGUR_CHAT_MAXTOK` | 任意：チャットのモデル名（既定は `gpt-4o`）と最大出力トークン数（既定は 1024） |

---

## 🔧 開発

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,data,mcp]" "ruff>=0.16,<0.17" build

make verify     # 全テスト + ruff + wheel / sdist のビルドと sha256 の出力
make lint       # ruff（ルールセットは E4/E7/E9/F に固定）
make test-wheel # 新しい仮想環境にビルド成果物をインストールしてスモークテスト
```

- テストは専用の一時的な `AUGUR_DATA_DIR` を使い、`~/.augur` には書き込みません。ネットワークが完全にない環境でもすべて通ります。
- CI：`Tests` は Python 3.10 / 3.11 / 3.12 で全テストを実行します。`Hermetic Smoke` は wheel と sdist からそれぞれ新規インストールし、ruff、pip-audit、上記の README のコマンドを実行します。
- コントリビュートの方法は [CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。

---

## 📚 ドキュメント

| ドキュメント | 内容 |
|---|---|
| [docs/ROADMAP.md](docs/ROADMAP.md) | ロードマップ：現在のフェーズ、各ステップの検証、v14 以降の候補と未決事項（中国語） |
| [docs/en/RELEASE_NOTES.md](docs/en/RELEASE_NOTES.md) | ユーザー向けのリリースノート（英語） |
| [CHANGELOG.md](CHANGELOG.md) | 各バージョンの全変更（英語） |
| [docs/ja/data-sources.md](docs/ja/data-sources.md) | データソースと各フィールドの出所 |
| [docs/I18N.md](docs/I18N.md) | 分析文の多言語化の仕組みと言語の追加方法（中国語） |
| [docs/ja/TIME_MACHINE.md](docs/ja/TIME_MACHINE.md) | v15 タイムマシン：使い方、前提、JSON、既知の制限 |
| [docs/ja/NO_DATA.md](docs/ja/NO_DATA.md) | v14.5 データが取れなければ結論を出さない：判定ルール、終了コード 3、API フィールド、ティッカーの正規化 |
| [docs/research/SIGNAL_STUDY_2026-12.md](docs/research/SIGNAL_STUDY_2026-12.md) | v14.4 の事前登録研究：マスターの読みをポジションにできるか。手順、結果、限界（中国語） |
| [docs/schema-reference.md](docs/schema-reference.md) | EvidenceItem / Claim / StepResult / RunBundle / SkillSpec |
| [docs/api-reference-v11.md](docs/api-reference-v11.md) | Python API / REST / MCP |
| [docs/examples.md](docs/examples.md) | 実践例 |
| [docs/self-hosted-guide.md](docs/self-hosted-guide.md) | Docker / systemd / リバースプロキシ / 認証 |
| [docs/ja/SECURITY.md](docs/ja/SECURITY.md) | セキュリティ：v15.0.1 の修正と v15.1 の仕上げ（`/ws` が Origin を確認。リバースプロキシは両方の location で `Host $http_host` を渡す）、対応が必要な人、移行 |
| [docs/ja/RESEARCH_LOOP.md](docs/ja/RESEARCH_LOOP.md) | CLI だけで回すリサーチのループ：論点、質問、ガイダンス、意思決定、主張 ID（v15.1） |
| [docs/reviews/](docs/reviews/) | プロジェクトのレビュー記録 |
| [docs/INDEX.md](docs/INDEX.md) · [docs/ja/](docs/ja/README.md) | 全ドキュメントの索引（中国語）。日本語訳：[クイックスタート](docs/ja/QUICKSTART.md)、[コンセンサスの採点](docs/ja/CONSENSUS_SCORING.md)、[バックテストの指標](docs/ja/BACKTEST_METRICS.md)、[セキュリティ](docs/ja/SECURITY.md)、[Agent 連携](docs/ja/agent-integration-guide.md)、[用語集](docs/ja/GLOSSARY.md) |

---

## 📝 変更履歴

<details open>
<summary><strong>v15.1.0 — タイムマシンが中国 A 株・香港株に対応（テクニカル・ハーフパネル） (current)</strong></summary>

- **タイムマシンが中国 A 株・香港株に対応**：テクニカルの 4 人が投票し、企業を読む 14 人は棄権（「時点の財務報告なし」）。米国以外の市場では米国 VIX/SPY を使わない。`^HSI` のベンチマークは 2800.HK。`--strip --benchmark`。
- **リサーチのループを CLI だけで**：`augur records thesis|questions|guidance`、`records decisions record`。実行に主張 ID を記録。
- **セキュリティの仕上げ**：`/ws` が Origin を確認（**リバースプロキシは両方の location に `proxy_set_header Host $http_host;`**）。設定の GET は秘密情報を返さない。旧い通知設定ファイルを自動移行。
- ダッシュボードの日本語・韓国語が完成。米ドル以外の 10-K の金額を米ドルとして扱わない。米国株の初回照会の中央値 7.5 → 6.45 秒。既定のスコアは v15.0.1 とビット単位で一致。詳細は [CHANGELOG](CHANGELOG.md)。

</details>

<details>
<summary><strong>v15.0.1 — セキュリティ修正と数値の整合</strong></summary>

- **セキュリティ**：`/thesis` と `/compare` の格納型 XSS を修正。CORS は既定でローカルのオリジンだけを許可。他のサイトからの書き込みを拒否。ボットトークンはデータディレクトリへ移動（古い `src/config/notifications.yaml` は削除してください）。サーバーを外部に公開したことがある人は [docs/ja/SECURITY.md](docs/ja/SECURITY.md) を参照。
- スコアはどこでも同じ規則で丸め、表示するコンセンサススコアはシグナルと矛盾しない。レポートページの評価はレポートの評価を表示。フリーキャッシュフローは最新の 10-K（営業キャッシュフロー − 設備投資）から。バリュエーション・ラボは既定で FCFE。
- `augur timemachine --strip`、ファンドの初回起動の高速化、指数は指数と表示、MCP はすべての手動指標を検証、wheel にコンセンサスに必要なファイルを同梱。日本語・韓国語のドキュメントと韓国語 README。

</details>

<details>
<summary><strong>v15.0.0 — タイムマシン：今日のルールで過去のある日に戻る</strong></summary>

- タイムマシン：`augur timemachine`、MCP `augur_timemachine`、`GET /api/timemachine/{ticker}`、ダッシュボード `/timemachine`。その日に分かっていたデータだけを使い、見られなかった項目と 1/3/6/12 か月後のリターンを表示。
- 既定のスコアが変わる：シグナルはコンセンサススコアで決まり、業種ウェイトは 1 回だけ、「Kelly サイズ」は「ポジションサイズ」（0 か約 14〜20%）、暗号資産の経路、IC は score − 5。
- 厳密な最適化、DCF の既定は FCFE、risk-review の位置特定と重大度、再生にセクターと 2018 年以前の売上高、指数と暗号資産の再生。`analyze --json` の形、`/api/batch/analyze`、終了コードの統一、Stooq の廃止。
- シグナル研究の正誤を完了：どのルールも合格せず、既定は `majority` のまま。

</details>

<details>
<summary><strong>v14.5.0 — データが取れなければ結論を出さない</strong></summary>

- すべてのデータソースが失敗したとき、または株価しかないとき、コンセンサスは `WITHHELD (no data)`、CLI は終了コード 3、API は `consensus_withheld` / `withheld_code` / 本当の `data_source` を返し、ダッシュボードは赤いバナーを表示します。学習記録には書かず、失敗はキャッシュしません。
- バックテストの損益は最新日まで（IC の期間は変わらず）、`--days` は営業日、年率換算は市場別。バックテストページは直近 50 件のシグナルと「マスター平均的中率」を表示し、サイズ設定のドロップダウンは削除。
- マスターの要点は成り立つ条件だけを述べる（Dalio は本物の %K など）。コンセンサスはマスター ID 順で再現可能。A 株・香港のティッカーを正規化。
- `risk-review` は 2 年分の分割を揃え、分類を単語単位で一致。ダッシュボードの言語の出どころを一つに、銘柄ページを完全ローカライズ、ローカルはレート制限なし。サンプル YAML は `personas/examples/` へ。

</details>

<details>
<summary><strong>v14.4.0 — マスターのシグナルの事前登録検証</strong></summary>

- 事前登録した研究で、マスターの読みをポジションに変える 4 つの方法を米国株 36 銘柄のサンプル外（2024-01-03〜2026-09-01）で検証。どれも合格せず、バイ・アンド・ホールドに対するシャープ差は点推定ですべて負で、既定は `majority` のまま。マスターは売買シグナルではなくリサーチの視点として使う。
- `augur backtest --rule`（CLI、API、ダッシュボード）：`majority`（既定、変更なし）、`mean_score`、`net_vote`、`agreement`。
- マスター作成ページと Hermes 設定ページを英語化（26 ページすべて）。バックテスト API のサマリーが言語に従う。
- `risk-review` が申告書のスタイルからリスクの見出しを読む。SEC の前身エンティティ（XOM）。EDGAR の JSON を圧縮。

</details>

<details>
<summary><strong>v14.3.0 — バックテストで損益を測る、Dayu の単位、risk-review の Item 1A、残りの英語化</strong></summary>

- バックテストが再生したコンセンサスで売買し（翌営業日の始値で約定、回転ごとにコスト）、リターン、ドローダウン、シャープをバイ・アンド・ホールドと比較。新オプション `--cost-bps`、`--bearish`、`--risk-free`、`--agents`、`--json`。ダッシュボードのバックテストページに資産曲線。既定のルールでコンセンサスに従うと、試した銘柄すべてでバイ・アンド・ホールドに負けた。
- ETF はテクニカルだけで再生（ライブのファンドコンセンサスと同じルール）。SEC の年次報告書がない銘柄はすぐ `no_signals` を返す。棄権したマスターは 5.0 の記録を残さない。
- Dayu の当日騰落の単位を修正。`risk-review` が NVDA、MSFT、JPM の Item 1A を見つけ、SEC のダウンロードを圧縮。
- チャット用のマスターの人物設定、チャットのプロンプト、ダッシュボードの各ページとリアルタイムチャネル、ボットの文言（`AUGUR_<BOT>_LANG`）を英語化。

</details>

<details>
<summary><strong>v14.2.0 — マスターの分析を英語で、ETF の乖離率の履歴、言い換えを見分ける risk-review</strong></summary>

- 英語出力：`augur --lang en`、`AUGUR_LANG=en`、MCP の `lang`、ダッシュボードの UI 言語で、18 人のマスターの分析、コンセンサスの説明、ETF の所見、`augur report` が英語になる。既定は中国語のままで出力は変わらない。
- ETF：A 株の乖離率の履歴と持続的な乖離のチェック、米国株・香港株のファンドのトータルリターン。
- `augur risk-review` が言い換えたリスクを「変更」として表示。`augur records prune-funds` を追加。ライブの `change_pct`。バックテストの再生に 52 週と 200 日のフィールド。相場コンテキストに VIX / 市況。

</details>

<details>
<summary><strong>v14.1.0 — ETF の実際のファンドコンセンサス、仮置きの 5.0 を表示しない、真の値幅の ATR</strong></summary>

- ファンドコンセンサス：Marks、Soros、ARPS が Dalio に加わり、4 人のマスターが ETF を読んでポジションなしの「ファンドコンセンサス」を作る。テクニカル指標が欠けているときは引き続きコンセンサスなしで、棄権は理由別に表示。
- 保留中のコンセンサスはどこでも WITHHELD と表示し（ダッシュボード、`augur cron`、`augur watchlist watch`、チャットボット、スキル、MCP）、5.0 とは表示せず、アラートも出さない。
- 真の値幅の ATR と Munger / Dalio のしきい値の再調整。バックテストのコンテキストを本番に合わせた。引け後の予測は翌営業日の終値でエントリー。配当利回りの単位を修正。

</details>

<details>
<summary><strong>v14.0.0 — ETF ネイティブ分析、正確性の修正、LLM の役割の明確化</strong></summary>

- ETF ネイティブ分析：ETF を識別し、純資産総額、経費率、NAV（A 株は実際の NAV 日付付き）、NAV 日付に合わせた乖離率、上位 10 銘柄の比率、ヘルスチェックを表示。ルールが当てはまらないマスターは棄権し、適用できるマスターが 3 人未満ならコンセンサスもポジションも出さず、学習記録にも書き込まない。
- 正確性：Wilder RSI、米ドル以外の金額の米ドル換算、Dayu のボラティリティの単位、Communication Services のテック扱い、中立時のポジション 0、`--json` の JSON のみの出力、恐怖・強欲指数の再調整。
- LLM の役割：[Augur の LLM の使い方](#-augur-の-llm-の使い方) の節を追加。`augur_configure` は非推奨。`[llm]` は `anthropic` をインストールしない。

</details>

<details>
<summary><strong>それ以前のバージョン</strong></summary>

- v13.0.0：`augur earnings --backfill` で SEC 8-K から決算日を補完。Python 3.10 以上が必要。公開 API を縮小。
- v12.2.0：コマンドのグループ化（`augur --help` の項目が 47 から 38 に）。ダッシュボードのサイドバーをグループ化し、決算関連ページへのリンクを追加。
- v12.1.0：`augur cycle`、`augur scorecard`、`augur thesis-delta`。
- v12.0.0：学習の各予測をその予測日を基準に決済。Earnings Queue とドシエが実際のウォッチリストと保存済みの実行を使用。単独ではリリースされなかった v11.0.0 の内容を含む。
- v11.0.0-rc1：リサーチ基盤（EvidenceItem、RunBundle、SkillSpec）、Thesis Journal、意見の分岐マップ、Valuation Lab。
- v10.15.0 以前：SEC EDGAR のファンダメンタルズ、`augur doctor`、ターミナル UI、委員会、Hermes Agent 連携。

全履歴は [CHANGELOG.md](CHANGELOG.md) を参照してください。

</details>

---

<div align="center">

MIT License · 作者 [BruceLanLan](https://github.com/BruceLanLan)（X：[@BruceBlue](https://x.com/BruceBlue)）

*研究・教育目的のみです。投資助言ではありません。*

</div>
