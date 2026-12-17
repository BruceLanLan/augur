# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 55): the stocks page explains a no_usable_weight /
no_personas withhold in its own words instead of the fund message."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STOCKS = ROOT / "src" / "dashboard" / "templates" / "stocks.html"
I18N = ROOT / "src" / "dashboard" / "static" / "js" / "i18n.js"


def test_keys_exist_in_zh_and_en():
    js = I18N.read_text(encoding="utf-8")
    for key in ("withheld-no-usable-weight", "withheld-no-usable-weight-oracle",
                "withheld-no-personas", "withheld-no-personas-oracle"):
        assert js.count(f'"{key}":') >= 2, key


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_withheld_message_by_code():
    html = STOCKS.read_text(encoding="utf-8")
    funcs = []
    for name in ("withheldCode", "_withheldMessage"):
        m = re.search(r"function %s\(.*?\n}\n" % re.escape(name), html, re.S)
        assert m, name
        funcs.append(m.group(0))
    script = (
        "var T = {'withheld-no-usable-weight-oracle': 'NUW {ticker}',"
        " 'fund-withheld-oracle': 'FUND {ticker} {n}/{total}'};\n"
        "function _t(k, d) { return T[k] || d; }\n" + "\n".join(funcs) +
        "\nvar cons = {metadata: {withheld_code: 'no_usable_weight', applicable_agents: [], abstained_agents: []}};\n"
        "console.log(_withheldMessage('XYZ', cons, {consensus: cons}));\n"
        "var f = {metadata: {withheld_code: 'fund_too_few_applicable', applicable_agents: ['a'], abstained_agents: ['b', 'c']}};\n"
        "console.log(_withheldMessage('SPY', f, {consensus: f}));\n"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert out.stdout.split("\n")[:2] == ["NUW XYZ", "FUND SPY 1/3"]
