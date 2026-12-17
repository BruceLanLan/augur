# -*- coding: utf-8 -*-
"""v15.0.1: the Valuation Lab is translated in the partial ja / ko catalogs."""

import importlib.util
import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("i18n_sweep_v", _ROOT / "scripts" / "i18n_sweep.py")
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)


def _page_keys():
    html = (_ROOT / "src" / "dashboard" / "templates" / "valuation.html").read_text(encoding="utf-8")
    keys = set(re.findall(r'data-i18n="([^"]+)"', html)) | set(re.findall(r"\bt\('((?:val|valuation)-[^']+)'", html))
    return keys | {"nav-valuation", "page-title-valuation"}


@pytest.mark.parametrize("lang", ["ja", "ko"])
def test_valuation_lab_keys_translated(lang):
    en, cat = sweep.load_js_catalog("en"), sweep.load_js_catalog(lang)
    keys = _page_keys()
    assert {k for k in en if k.startswith("val-")} <= keys | set(cat)
    missing = sorted(k for k in keys if k not in cat)
    assert not missing, missing
    assert set(cat) <= set(en)  # no ja/ko-only keys
    assert all(cat[k] != en[k] for k in keys if k.startswith("val-") and k != "val-rate-hint-fcff")
