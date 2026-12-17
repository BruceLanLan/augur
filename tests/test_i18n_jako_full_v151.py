# -*- coding: utf-8 -*-
"""v15.1: the ja / ko dashboard catalogs cover every en key, placeholders intact."""

import importlib.util
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("i18n_sweep_jako", _ROOT / "scripts" / "i18n_sweep.py")
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)

_EN = sweep.load_js_catalog("en")

# Things that must survive translation byte for byte: {name} placeholders,
# printf codes, HTML tags and entities, escaped newlines.
_TOKEN = re.compile(r"\{[^{}]*\}|%[sd]|<[^>]*>|&[#\w]+;|\\n")
# Labels that are the language's own name or the zh toggle mark.
_HAN_OK = {"lang-label", "settings-lang-zh"}


def _tokens(value):
    return sorted(_TOKEN.findall(value))


def test_en_catalog_loaded():
    assert len(_EN) > 1000


@pytest.mark.parametrize("lang", ["ja", "ko"])
def test_no_missing_or_extra_keys(lang):
    cat = sweep.load_js_catalog(lang)
    assert sorted(set(_EN) - set(cat)) == []
    assert sorted(set(cat) - set(_EN)) == []


@pytest.mark.parametrize("lang", ["ja", "ko"])
def test_placeholders_and_edge_whitespace_match_en(lang):
    cat = sweep.load_js_catalog(lang)
    bad = []
    for key, en in _EN.items():
        val = cat.get(key)
        if val is None:
            continue
        if _tokens(val) != _tokens(en):
            bad.append((key, "tokens", _tokens(en), _tokens(val)))
        lead = re.match(r"\s*", en).group(0), re.match(r"\s*", val).group(0)
        trail = re.search(r"\s*$", en).group(0), re.search(r"\s*$", val).group(0)
        if lead[0] != lead[1] or trail[0] != trail[1]:
            bad.append((key, "edge whitespace", en, val))
    assert not bad, bad[:20]


def test_script_hygiene():
    ja, ko = sweep.load_js_catalog("ja"), sweep.load_js_catalog("ko")
    assert [k for k, v in ja.items() if re.search(r"[\uac00-\ud7af]", v)] == []
    assert [k for k, v in ko.items() if k not in _HAN_OK and re.search(r"[\u4e00-\u9fff]", v)] == []
