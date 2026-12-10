# -*- coding: utf-8 -*-
"""CLI text for ``augur risk-review``: how Item 1A was split into risks."""

MESSAGES = {
    "zh": {
        "mode_label": "切分方式：{mode}",
        "mode_paragraph": "段落规则",
        "mode_unaligned": "两年各自切分（未能对齐）",
        "mode_style": "{style}标题",
        "style_b": "粗体",
        "style_i": "斜体",
        "style_u": "下划线",
        "style_sep": "",
        "note_one_unstyled": "两年切分方式不同（新：{new}；旧：{prev}），两年都改用段落规则切分，避免因切分不同出现假的“修改”。",
        "note_styles_differ": "两年的风险标题样式不同（新：{new}；旧：{prev}），两年都改用段落规则切分，避免因切分不同出现假的“修改”。",
        "note_align_failed": "两年切分方式不同（新：{new}；旧：{prev}），但都改用段落规则后条数相差太大（{n_new} 对 {n_prev}），所以两年各自切分；部分“新增 / 删除 / 修改”可能只是切分不同造成的。",
    },
    "en": {
        "mode_label": "Segmentation: {mode}",
        "mode_paragraph": "paragraph rule",
        "mode_unaligned": "each year split on its own (could not align)",
        "mode_style": "{style} headings",
        "style_b": "bold",
        "style_i": "italic",
        "style_u": "underline",
        "style_sep": "-",
        "note_one_unstyled": "The two years were split differently (new: {new}; previous: {prev}); both were re-split with the paragraph rule so differences in splitting do not show up as \"modified\" risks.",
        "note_styles_differ": "The two years set risk headings in different styles (new: {new}; previous: {prev}); both were re-split with the paragraph rule so differences in splitting do not show up as \"modified\" risks.",
        "note_align_failed": "The two years were split differently (new: {new}; previous: {prev}), but re-splitting both with the paragraph rule gave very different counts ({n_new} vs {n_prev}), so each year keeps its own split; some new, removed or modified risks may only reflect the different split.",
    },
}
