# -*- coding: utf-8 -*-
"""Runtime data files shipped inside the ``augur`` package (``augur/resources``).

Resolved with ``importlib.resources`` so they are found in a wheel install as
well as in a git checkout (v15.0.1). Read-only: anything augur writes goes to
the data dir (``augur.data_dir.get_data_dir``).
"""

from importlib import resources
from pathlib import Path


def package_data_dir(*parts: str) -> Path:
    """Path of ``augur/resources/<parts...>`` (may not exist)."""
    root = resources.files("augur").joinpath("resources", *parts)
    return Path(str(root))
