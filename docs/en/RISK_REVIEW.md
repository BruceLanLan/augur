# `augur risk-review`: comparing 10-K risk factors

🇨🇳 [中文](../RISK_REVIEW.md) | 🇺🇸 English | 🇯🇵 [日本語](../ja/RISK_REVIEW.md) | 🇰🇷 [한국어](../ko/RISK_REVIEW.md)

`augur risk-review TICKER` reads Item 1A (Risk Factors) of the two latest 10-Ks from SEC EDGAR, pairs the risks one to one and lists new, modified, escalated and removed risks. It is all rules; no model is called. Set `AUGUR_EDGAR_CONTACT_EMAIL`; `--json` gives machine-readable output.

## Pairing and splitting

- Each risk (heading + body) is paired with its most similar risk from the year before. A reworded risk shows up once under "Modified" with its text similarity, not as one new plus one removed item.
- Risk headings are found from the 10-K HTML styling (bold / bold-italic / underline); unstyled filings are split by paragraph. When the two years are styled differently, both years use the paragraph rule and the output says which split was used (JSON: `segmentation_mode`).

## Severity (recalibrated in v15)

Severity measures how strongly the filing **words** a risk, not its impact. Levels are matched from most to least severe; the first match wins:

| Level | Wording that triggers it | Notes |
|---|---|---|
| `critical` | going concern, substantial doubt, existential, threatens the company's survival / viability / existence / ability to continue, investors may lose all or part of their investment, a severe / catastrophic effect on the company itself | Kept for wording that says the company itself is at stake. Measured on the latest 10-Ks of 37 large US filers: none uses such wording, so they have no critical risks |
| `high` | material / significant / substantial adverse (including "materially and adversely" and similar), and severe / serious adverse, harm, damage or impact | Every form of the "material adverse effect" boilerplate is treated alike |
| `medium` | any other adverse or negative effect / impact, or harm | |
| `low` | none of the above | |

Before v15 any risk containing "critical" / "severe" / "catastrophic" / "could materially adversely" was critical: 176 of the 1,026 risks of those 37 filers, mostly from "critical to", "critical infrastructure", "critical accounting", "severe weather" and "catastrophic events", which say nothing about severity, while the equivalent boilerplate "could have a material adverse effect" scored low.

**Migration**: from v15 there are far fewer critical risks and more high ones. Scripts that stored old results or decide on the critical count should re-run `augur risk-review` and look at `high` for "material adverse" risks.

## Categories

Categories (market / operational / financial / legal / competitive / regulatory) are keyword-based too, matched on whole words ("sec" does not match "security"); a risk that matches none is operational.
