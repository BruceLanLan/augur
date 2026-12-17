# -*- coding: utf-8 -*-
"""v15.0.1 (ROADMAP item 51): concurrent first imports must not deadlock.

``augur``, ``augur.personas`` and ``augur.datasources`` used to import their
submodules in ``__init__``. A thread importing the package while another
imported one of its submodules directly took the two module locks in
opposite orders and CPython raised ``_DeadlockError`` (seen in the time
machine's worker threads). The packages now resolve exports lazily.
"""

import subprocess
import sys
from pathlib import Path

SRC = str(Path(__file__).resolve().parents[1] / "src")


def _run(code: str) -> str:
    env = {"PYTHONPATH": SRC, "PATH": "/usr/bin:/bin", "AUGUR_SKIP_MACRO_FETCH": "1"}
    import os
    if os.environ.get("AUGUR_DATA_DIR"):
        env["AUGUR_DATA_DIR"] = os.environ["AUGUR_DATA_DIR"]
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         timeout=120, env=env)
    assert out.returncode == 0, out.stderr[-2000:]
    return out.stdout.strip()


def test_packages_import_no_submodules():
    out = _run(
        "import sys, augur, augur.personas, augur.datasources\n"
        "print(sorted(m for m in sys.modules if m.startswith(('augur.personas.', 'augur.datasources.'))))"
    )
    assert out == "[]"


def test_lazy_exports_still_resolve():
    out = _run(
        "import augur, augur.personas as p, augur.datasources as d\n"
        "from augur import MarketContext, AgentRegistry\n"
        "from augur.personas import BuffettAgent, SignalType\n"
        "from augur.datasources import YFinanceProvider, safe_num, default_providers\n"
        "print(p.BuffettAgent is BuffettAgent, p.base.MarketContext is MarketContext,"
        " d.YFinanceProvider is YFinanceProvider, type(default_providers()[0]).__name__)"
    )
    assert out == "True True True YFinanceProvider"


def test_threaded_first_imports_do_not_deadlock():
    code = (
        "import threading, importlib\n"
        "mods = ['augur.datasources', 'augur.datasources.fund_profile', 'augur.personas',"
        " 'augur.personas.base', 'augur.personas.buffett', 'augur.registry', 'augur.data',"
        " 'augur.consensus.engine']\n"
        "b = threading.Barrier(len(mods)); errs = []\n"
        "def run(m):\n"
        "    b.wait()\n"
        "    try: importlib.import_module(m)\n"
        "    except BaseException as e: errs.append(repr(e))\n"
        "ts = [threading.Thread(target=run, args=(m,), daemon=True) for m in mods]\n"
        "[t.start() for t in ts]; [t.join(60) for t in ts]\n"
        "print('HUNG' if any(t.is_alive() for t in ts) else (errs or 'OK'))\n"
    )
    for _ in range(3):
        assert _run(code) == "OK"
