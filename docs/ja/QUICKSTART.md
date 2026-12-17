> この翻訳は v15.0.1 時点の [README_EN.md](../../README_EN.md) の「Quickstart」節に基づきます（[README_JA.md](../../README_JA.md) の同じ節と同一の内容です）。内容が異なる場合は原文が優先されます。

# クイックスタート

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

次に読む：[日本語ドキュメントの一覧](README.md) · [用語集](GLOSSARY.md) · [README_JA.md](../../README_JA.md)
