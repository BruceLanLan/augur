# -*- coding: utf-8 -*-
"""augur.i18n - message catalogs for user-facing analysis text.

Persona reasoning / findings / risks, consensus notes, ETF health-check lines
and the Markdown report are looked up here instead of being hard-coded
f-strings, so the same analysis can be rendered in Chinese or English.

Language resolution (highest first):
    1. an explicit ``lang`` argument (``MarketContext.lang``, ``--lang``,
       the dashboard UI language, an MCP ``lang`` argument);
    2. the ``AUGUR_LANG`` environment variable;
    3. ``DEFAULT_LANG`` ("zh"), so existing users and the persona baseline see
       exactly the pre-v14.2 text.

Catalogs live in ``augur/locales/<namespace>.py``. Each module defines::

    MESSAGES = {
        "zh": {"moat_strong": "护城河强大：毛利率{gm:.0f}%"},
        "en": {"moat_strong": "Strong moat: gross margin {gm:.0f}%"},
    }

and a key is addressed as ``"<namespace>.<name>"`` (``"buffett.moat_strong"``).
Templates use ``str.format`` named placeholders with the format spec inside
the template, so callers pass raw numbers. Lookup falls back
lang -> "en" -> "zh"; a key missing everywhere returns the key itself (the
catalog tests catch that before release). How to add a language:
docs/I18N.md.
"""

from __future__ import annotations

import importlib
import os
import string
from typing import Any, Dict, Iterable, List, Optional

DEFAULT_LANG = "zh"
#: Languages with a complete catalog.
SUPPORTED_LANGS = ("zh", "en")
#: Languages the UI knows but that have no analysis catalog yet.
LANG_FALLBACKS = {"ja": "en", "ko": "en"}
ENV_VAR = "AUGUR_LANG"

_CATALOGS: Dict[str, Dict[str, Dict[str, str]]] = {}


def normalize_lang(value: Any) -> Optional[str]:
    """Map ``"en-US"`` / ``"zh_CN"`` / ``"EN"`` / ``"ja"`` to a supported code.

    Returns None for empty or unknown values so callers can fall through to
    the next resolution step.
    """
    if not value or not isinstance(value, str):
        return None
    primary = value.strip().lower().replace("_", "-").split("-", 1)[0]
    if primary in SUPPORTED_LANGS:
        return primary
    if primary in LANG_FALLBACKS:
        return LANG_FALLBACKS[primary]
    return None


def resolve_lang(explicit: Any = None) -> str:
    """explicit argument > ``AUGUR_LANG`` > ``DEFAULT_LANG``."""
    return (normalize_lang(explicit)
            or normalize_lang(os.environ.get(ENV_VAR))
            or DEFAULT_LANG)


def lang_of(obj: Any = None) -> str:
    """Language for a ``MarketContext`` (its ``lang`` field), a code, or None."""
    if isinstance(obj, str) or obj is None:
        return resolve_lang(obj)
    return resolve_lang(getattr(obj, "lang", None))


def with_lang(ctx: Any, lang: Any = None) -> Any:
    """Shallow copy of a ``MarketContext`` whose ``lang`` is ``lang`` (resolved).

    Servers (dashboard, MCP) must not mutate a context that may be shared
    through the fetch cache, so they localize a copy per request. Extra
    attributes set on the instance (``data_source`` ...) are kept.
    """
    import copy

    out = copy.copy(ctx)
    out.lang = resolve_lang(lang)
    return out


def load_catalog(namespace: str) -> Dict[str, Dict[str, str]]:
    """``{lang: {name: template}}`` for one namespace (cached)."""
    cat = _CATALOGS.get(namespace)
    if cat is None:
        try:
            mod = importlib.import_module(f"augur.locales.{namespace}")
            cat = dict(getattr(mod, "MESSAGES", {}) or {})
        except ImportError:
            cat = {}
        _CATALOGS[namespace] = cat
    return cat


def template(key: str, lang: Any = None) -> Optional[str]:
    """Raw template for ``"<namespace>.<name>"``; None when missing everywhere."""
    namespace, _, name = key.partition(".")
    cat = load_catalog(namespace)
    lang = resolve_lang(lang)
    for code in (lang, "en", DEFAULT_LANG):
        tpl = cat.get(code, {}).get(name)
        if tpl is not None:
            return tpl
    return None


def has(key: str, lang: Any = None) -> bool:
    """True when ``key`` exists in the catalog of ``lang`` itself (no fallback)."""
    namespace, _, name = key.partition(".")
    return name in load_catalog(namespace).get(resolve_lang(lang), {})


#: Template fields that hold a score. Their ``{:.1f}`` rounds half-up on the
#: decimal form (augur.rounding), like the tables and the dashboard (v15.0.1).
SCORE_FIELDS = frozenset({"score", "total", "bull_score", "bear_score", "avg", "mx", "mn"})


def t(key: str, lang: Any = None, /, **kwargs: Any) -> str:
    """Render ``key`` in ``lang`` with ``str.format(**kwargs)``."""
    tpl = template(key, lang)
    if tpl is None:
        return key
    for name in SCORE_FIELDS.intersection(kwargs):
        value = kwargs[name]
        if isinstance(value, float) and not isinstance(value, bool):
            from augur.rounding import ScoreFloat
            kwargs[name] = ScoreFloat(value)
    return tpl.format(**kwargs)


def t_list(key: str, lang: Any = None, sep: str = "|") -> List[str]:
    """A ``sep``-separated catalog entry as a list (e.g. persona philosophy)."""
    tpl = template(key, lang)
    return tpl.split(sep) if tpl else []


class Translator:
    """``t`` bound to one language and namespace: ``_ = Translator("en", "buffett")``
    then ``_("moat_strong", gm=46.0)``. A name containing a dot is used as a
    full key, so ``_("common.na")`` reaches other namespaces."""

    __slots__ = ("lang", "namespace")

    def __init__(self, lang: Any = None, namespace: str = ""):
        self.lang = lang_of(lang)
        self.namespace = namespace

    def key(self, name: str) -> str:
        return name if "." in name or not self.namespace else f"{self.namespace}.{name}"

    def __call__(self, name: str, /, **kwargs: Any) -> str:
        return t(self.key(name), self.lang, **kwargs)

    def list(self, name: str, sep: str = "|") -> List[str]:
        return t_list(self.key(name), self.lang, sep)

    @property
    def is_default(self) -> bool:
        return self.lang == DEFAULT_LANG


def placeholders(tpl: str) -> List[str]:
    """Named fields used by a template (for the catalog tests)."""
    out = []
    for _, field, _, _ in string.Formatter().parse(tpl):
        if field is not None:
            out.append(field.split(".", 1)[0].split("[", 1)[0])
    return out


def catalog_namespaces() -> Iterable[str]:
    """All namespaces shipped in ``augur/locales``."""
    import pkgutil

    import augur.locales as pkg
    return sorted(m.name for m in pkgutil.iter_modules(pkg.__path__) if not m.name.startswith("_"))
