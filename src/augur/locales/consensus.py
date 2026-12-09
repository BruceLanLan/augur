# -*- coding: utf-8 -*-
"""Consensus engine text (augur.consensus.engine)."""

MESSAGES = {
    "zh": {
        "equity_reasoning": "Consensus from {n} agents{regime_note}",
        "fund_reasoning": ("基金共识：适用大师 {n} 位的技术/市场读数（{agents}），{n_abstained} 位弃权；"
                           "不含公司基本面，不给仓位{regime_note}"),
        "withheld_reason": "适用大师 {n} 位（少于 {min_n} 位），不输出共识；{n_rules} 位大师的规则不适用于基金",
        "withheld_missing_data": "，{n_missing} 位因技术指标缺失弃权",
    },
    "en": {
        "equity_reasoning": "Consensus from {n} agents{regime_note}",
        "fund_reasoning": ("Fund consensus: technical/market readings from {n} applicable personas ({agents}), "
                           "{n_abstained} abstained; no company fundamentals, no position sizing{regime_note}"),
        "withheld_reason": ("Only {n} applicable personas (fewer than {min_n}), no consensus given; "
                            "{n_rules} personas' rules do not apply to funds"),
        "withheld_missing_data": "; {n_missing} abstained because technical indicators are missing",
    },
}
