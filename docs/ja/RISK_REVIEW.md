> この翻訳は v15.0.1 時点の [docs/en/RISK_REVIEW.md](../en/RISK_REVIEW.md) に基づきます。内容が異なる場合は原文が優先されます。

# `augur risk-review`：10-K のリスク要因を比べる

`augur risk-review TICKER` は SEC EDGAR から直近 2 期の 10-K の Item 1A（Risk Factors）を読み、リスクを 1 対 1 で対応づけて、新規・変更・深刻化・削除されたリスクを一覧にします。すべてルールで処理し、モデルは呼び出しません。`AUGUR_EDGAR_CONTACT_EMAIL` を設定してください。`--json` で機械可読な出力になります。

## 対応づけと分割

- 各リスク（見出し＋本文）は、前年のリスクのうち最も似ているものと対応づけます。言い回しを変えただけのリスクは「新規 1 件＋削除 1 件」ではなく、「変更」に 1 回だけ、本文の類似度とともに表示されます。
- リスクの見出しは 10-K の HTML の書式（太字 / 太字斜体 / 下線）から見つけます。書式のない提出書類は段落で分割します。2 年の書式が異なる場合は両年とも段落のルールで分割し、どの分割を使ったかを出力に示します（JSON：`segmentation_mode`）。

## 深刻度（v15 で再調整）

深刻度は、提出書類がリスクを**どれだけ強い言葉で書いているか**を測るもので、影響の大きさではありません。レベルは深刻なものから順に照合し、最初に当てはまったものを採用します：

| レベル | 該当する言い回し | 備考 |
|---|---|---|
| `critical` | going concern、substantial doubt、existential、会社の存続 / 存立 / 存在 / 事業継続能力を脅かす（threatens the company's survival / viability / existence / ability to continue）、投資家が投資の全部または一部を失う可能性がある（investors may lose all or part of their investment）、会社そのものへの深刻 / 壊滅的な影響（a severe / catastrophic effect on the company itself） | 会社そのものが危ういと書いている言い回しのためだけに残しています。米国の大手提出企業 37 社の最新の 10-K で測ったところ、このような言い回しを使う企業はなく、critical のリスクはありませんでした |
| `high` | material / significant / substantial adverse（"materially and adversely" などを含む）、および severe / serious な adverse、harm、damage、impact | 「material adverse effect」の定型文は、どの形でも同じに扱います |
| `medium` | それ以外の adverse / negative な effect / impact、または harm | |
| `low` | 上のいずれにも当てはまらない | |

v15 より前は、"critical" / "severe" / "catastrophic" / "could materially adversely" を含むリスクはすべて critical でした。この 37 社の 1,026 件のリスクのうち 176 件がそうで、その多くは "critical to"、"critical infrastructure"、"critical accounting"、"severe weather"、"catastrophic events" に由来し、深刻さについては何も述べていません。一方、同じ意味の定型文 "could have a material adverse effect" は low になっていました。

**移行**：v15 からは critical のリスクがずっと少なくなり、high が増えます。古い結果を保存しているスクリプトや、critical の件数で判断しているスクリプトは `augur risk-review` を実行し直し、「material adverse」のリスクは `high` を見てください。

## カテゴリ

カテゴリ（market / operational / financial / legal / competitive / regulatory）もキーワードで判定し、単語単位で照合します（"sec" は "security" に一致しません）。どれにも当てはまらないリスクは operational になります。
