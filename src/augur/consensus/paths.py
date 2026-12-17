# -*- coding: utf-8 -*-
"""Feedback file path helpers for consensus tuning data."""

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# repo root: src/augur/consensus/paths.py -> parents[3]
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
#: Repo ``feedback/`` (a git checkout only): research scripts' outputs.
FEEDBACK_DIR = _REPO_ROOT / "feedback"
from augur.data_dir import get_data_dir  # noqa: E402
from augur.package_data import package_data_dir  # noqa: E402

#: Feedback files shipped inside the package (``augur/resources/feedback``), so a
#: wheel install has them too (v15.0.1: ``agent_correlation.json`` lived only
#: in the repo, which silently turned the diversity penalty off on PyPI).
PACKAGE_FEEDBACK_DIR = package_data_dir("feedback")

USER_FEEDBACK_DIR = get_data_dir() / "feedback"


#: v15 calibration schema stamp. Per-persona / consensus IC is computed on
#: ``score - 5`` since v15 (before: +score bullish, -score bearish, 0
#: neutral, which is not monotonic in the score). Calibration files built
#: from IC (``rolling_ic.json``, ``oos_evaluation.json``) must carry
#: ``"ic_schema": 15``; files without it predate the mapping and are ignored.
IC_SCHEMA_KEY = "ic_schema"
IC_SCHEMA_VERSION = 15

_STALE_LOGGED: set = set()


def ic_schema_ok(data: Dict[str, Any], name: str) -> bool:
    """True when ``data`` (a loaded calibration file) carries the v15 IC
    schema stamp. Logs once per file name when a non-empty file is ignored."""
    if not data:
        return False
    stamp = data.get(IC_SCHEMA_KEY)
    try:
        ok = stamp is not None and int(stamp) >= IC_SCHEMA_VERSION
    except (TypeError, ValueError):
        ok = False
    if not ok and name not in _STALE_LOGGED:
        _STALE_LOGGED.add(name)
        logger.warning(
            "Ignoring feedback/%s: no %s=%d stamp (computed with the pre-v15 IC "
            "mapping); regenerate it to use it", name, IC_SCHEMA_KEY, IC_SCHEMA_VERSION)
    return ok


def feedback_path(name: str) -> Path:
    """Return path to a feedback file.

    User overrides in ``~/.augur/feedback/`` take precedence over repo
    ``feedback/``, then the copy shipped in the package
    (``augur/resources/feedback``), so PyPI installs can tune weights without
    touching the package.
    """
    user_path = USER_FEEDBACK_DIR / name
    if user_path.exists():
        return user_path
    return shipped_feedback_path(name)


def shipped_feedback_path(name: str) -> Path:
    """The shipped copy of a feedback file, ignoring the user's data dir:
    the repo ``feedback/`` when it has the file (a research script just wrote
    it), else the package copy. May not exist."""
    repo_path = FEEDBACK_DIR / name
    if repo_path.exists():
        return repo_path
    return PACKAGE_FEEDBACK_DIR / name


def load_feedback_json(name: str, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Load JSON from feedback dir; return *default* (or {}) if missing/invalid."""
    default = default if default is not None else {}
    path = feedback_path(name)
    if not path.exists():
        return dict(default)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
        logger.warning("Feedback file %s is not a JSON object; ignoring", path)
    except Exception as exc:
        logger.warning("Failed to load feedback file %s: %s", path, exc)
    return dict(default)


def resolve_feedback_dirs() -> tuple:
    """Return (user_dir, repo_dir) for tests and diagnostics."""
    override = os.environ.get("AUGUR_FEEDBACK_DIR")
    if override:
        return Path(override), FEEDBACK_DIR
    return USER_FEEDBACK_DIR, FEEDBACK_DIR
