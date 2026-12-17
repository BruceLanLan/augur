# -*- coding: utf-8 -*-
"""augur.consensus resolves its exports lazily (v15).

Its ``__init__`` used to import its own submodules, and two threads
importing different submodules for the first time could deadlock
(``_DeadlockError``): one ran the package ``__init__`` waiting for
``macro_features``, the other held ``macro_features``' import lock waiting
for the package. The checks run in a fresh interpreter, where nothing is
imported yet.
"""

import os
import subprocess
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parents[1] / "src")


def _run(code: str, tmp_path) -> str:
    env = dict(os.environ, PYTHONPATH=_SRC, AUGUR_DATA_DIR=str(tmp_path),
               AUGUR_SKIP_MACRO_FETCH="1")
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                          text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def test_package_import_does_not_import_submodules(tmp_path):
    out = _run(
        "import sys, augur.consensus as c\n"
        "print(sorted(m for m in sys.modules if m.startswith('augur.consensus.')))\n"
        "from augur.consensus import build_consensus_weights, fetch_macro_features\n"
        "assert build_consensus_weights.__module__ == 'augur.consensus.weighting'\n"
        "assert c.edgar_fundamentals.__name__ == 'augur.consensus.edgar_fundamentals'\n"
        "try:\n"
        "    c.no_such_name\n"
        "except AttributeError:\n"
        "    print('attr-error')\n",
        tmp_path)
    assert out.splitlines() == ["[]", "attr-error"]


def test_every_export_resolves():
    import augur.consensus as c

    for name in c.__all__:
        assert getattr(c, name) is not None, name


def test_concurrent_first_imports_do_not_deadlock(tmp_path):
    code = (
        "import threading\n"
        "mods = ['augur.consensus.edgar_fundamentals', 'augur.consensus.engine',\n"
        "        'augur.consensus.macro_features', 'augur.consensus.weighting']\n"
        "errs = []\n"
        "barrier = threading.Barrier(len(mods))\n"
        "def go(m):\n"
        "    barrier.wait()\n"
        "    try:\n"
        "        __import__(m)\n"
        "    except Exception as exc:\n"
        "        errs.append(repr(exc))\n"
        "ts = [threading.Thread(target=go, args=(m,)) for m in mods]\n"
        "[t.start() for t in ts]\n"
        "[t.join(60) for t in ts]\n"
        "print(errs)\n"
    )
    for _ in range(3):
        assert _run(code, tmp_path) == "[]"
