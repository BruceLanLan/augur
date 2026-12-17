# -*- coding: utf-8 -*-
"""List Chinese (CJK) text that still reaches an English user.

Renders every dashboard page with a FastAPI TestClient, emulates what
``static/js/i18n.js`` does in the browser for ``en`` (``data-i18n*``
elements whose key has an English entry are replaced), and reports CJK left
in visible text, user-facing attributes and inline-script string literals.
It also calls the analysis APIs with ``lang=en`` and runs every CLI
command's ``--help`` plus a set of hermetic commands with ``--lang en``.

Hermetic: sockets are blocked, market data comes from a stub, and
``AUGUR_DATA_DIR`` points at a temporary directory.

    python scripts/i18n_sweep.py            # full report
    python scripts/i18n_sweep.py --pages    # dashboard pages only
    python scripts/i18n_sweep.py --cli      # CLI only
    python scripts/i18n_sweep.py --api      # JSON APIs only

``tests/test_i18n_sweep.py`` imports the helpers below to pin the surfaces
that are already clean.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
CJK = re.compile(r"[　-〿一-鿿＀-￯]")

PAGES = [
    "/", "/backtest", "/chat", "/committee", "/compare", "/create-persona", "/debate",
    "/earnings", "/hermes-setup", "/history", "/inbox", "/login", "/optimizer",
    "/performance", "/personas", "/portfolio", "/register", "/report/AAPL", "/scanner",
    "/scorecard", "/settings", "/signals", "/stocks", "/thesis", "/timemachine", "/valuation", "/watchlist",
]

#: Text that is CJK on purpose in an English UI (language endonyms in the
#: language picker, the toggle label that names the *next* language).
ALLOWED_TEXT = {"中文", "日本語", "한국어", "中", "日", "한"}


# ---------------------------------------------------------------- hermetic setup

def make_hermetic() -> None:
    """Block the network, isolate the data dir, skip macro fetches."""
    import socket

    def _blocked(*_a, **_k):
        raise OSError("network blocked by i18n_sweep")

    socket.socket.connect = _blocked  # type: ignore[assignment]
    socket.socket.connect_ex = _blocked  # type: ignore[assignment]
    socket.create_connection = _blocked  # type: ignore[assignment]
    socket.getaddrinfo = _blocked  # type: ignore[assignment]
    os.environ.setdefault("AUGUR_DATA_DIR", tempfile.mkdtemp(prefix="augur-i18n-sweep-"))
    os.environ["AUGUR_SKIP_MACRO_FETCH"] = "1"
    os.environ.pop("AUGUR_LANG", None)
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))


def stub_market_data() -> None:
    """Deterministic MarketContext instead of live quotes."""
    import augur.data as data
    from augur.personas.base import MarketContext

    def fake_fetch(ticker, *a, **k):
        return MarketContext(
            ticker=str(ticker).upper(), price=210.0, pe=32.0, roe=0.5, gross_margins=0.46,
            revenue_growth=0.08, sma20=205.0, sma50=200.0, sma200=190.0, rsi=58.0,
            macd=1.2, macd_signal=0.9, macd_histogram=0.3, volume=5e7, market_cap=3000.0,
            sector="Technology", industry="Consumer Electronics",
        )

    data.fetch_market_context = fake_fetch


# ---------------------------------------------------------------- i18n.js

def load_js_catalog(lang: str = "en") -> Dict[str, str]:
    """``window.I18N[lang]`` from ``static/js/i18n.js`` (string entries only)."""
    text = (SRC / "dashboard" / "static" / "js" / "i18n.js").read_text(encoding="utf-8")
    m = re.search(r"^    %s: \{\n(.*?)^    \},?$" % re.escape(lang), text, re.S | re.M)
    if not m:
        return {}
    out: Dict[str, str] = {}
    for km in re.finditer(r'^\s*"([^"]+)"\s*:\s*"((?:[^"\\]|\\.)*)"', m.group(1), re.M):
        out[km.group(1)] = km.group(2)
    return out


# ---------------------------------------------------------------- HTML emulation

_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
         "param", "source", "track", "wbr"}
_TEXT_ATTRS = ("title", "placeholder", "aria-label", "alt")
_I18N_ATTR = {"data-i18n-title": "title", "data-i18n-aria": "aria-label",
              "data-i18n-meta": "content"}


class _PageScan(HTMLParser):
    """Collect CJK an English browser would still show after i18n.js ran."""

    def __init__(self, en: Dict[str, str]):
        super().__init__(convert_charrefs=True)
        self.en = en
        self.stack: List[Tuple[str, bool]] = []   # (tag, replaced-by-i18n)
        self.hits: List[str] = []
        self.scripts: List[str] = []
        self._in_script = False
        self._in_style = False
        self._buf: List[str] = []

    def _replaced(self) -> bool:
        return any(r for _, r in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self._in_script = not a.get("src")
            self._buf = []
        if tag == "style":
            self._in_style = True
        key = a.get("data-i18n")
        replaced = bool(key and key in self.en)
        if tag in ("input", "textarea") and replaced:
            a.pop("placeholder", None)
        for data_attr, target in _I18N_ATTR.items():
            if a.get(data_attr) in self.en:
                a.pop(target, None)
        if not self._replaced():
            for name in _TEXT_ATTRS + (("content",) if tag == "meta" else ()):
                v = a.get(name)
                if v and CJK.search(v) and v.strip() not in ALLOWED_TEXT:
                    self.hits.append(f"<{tag} {name}>: {v.strip()[:80]}")
        if tag not in _VOID:
            self.stack.append((tag, replaced))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID and self.stack and self.stack[-1][0] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag == "script" and self._in_script:
            self.scripts.append("".join(self._buf))
            self._in_script = False
        if tag == "style":
            self._in_style = False
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self._in_script:
            self._buf.append(data)
            return
        if self._in_style or self._replaced():
            return
        s = data.strip()
        if s and CJK.search(s) and s not in ALLOWED_TEXT:
            self.hits.append(f"text: {s[:80]}")


_JS_COMMENT = re.compile(r"/\*.*?\*/|(?<![:'\"\\])//[^\n]*", re.S)
_JS_STRING = re.compile(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`", re.S)
_JS_T_CALL = re.compile(
    r"\b(?:window\.)?_?t\(\s*(['\"])([^'\"]+)\1\s*,\s*(?:'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*\)")


#: The false branch of a language-switching ternary, e.g. ``isEN ? 'x' : '中文'``,
#: ``lang === 'en' ? ... : '中文'``, ``typeof t === 'function' ? t('k') : '中文'``.
_LANG_TERNARY = re.compile(
    r"(?:\bis_?[Ee][Nn]\b|[Ll]ang\b[^?;\n]{0,40}|\b_?t\([^)]*\))\s*\?[^;\n]*:\s*$|"
    r"\?\s*(?:window\.)?_?t\([^)]*\)\s*:\s*$|"
    r"\b_?t\([^)]*\)\s*\|\|\s*$")

#: Lines carrying this comment hold Chinese that only a zh UI shows (the
#: else-branch of an ``isEN`` block, the fallback table of ``t(key, fallback)``).
ZH_ONLY_MARK = "i18n: zh-only"
#: Same for text only a zh / ja / ko UI shows (per-language tables in base.html).
CJK_ONLY_MARK = "i18n: cjk-only"


def js_cjk_literals(code: str, en: Dict[str, str]) -> List[str]:
    """CJK string literals in inline JS that i18n.js does not replace.

    ``t('key', '中文')`` / ``_t('key', '中文')`` fallbacks are dropped when
    ``key`` has an English entry; comments are ignored.
    """
    code = "\n".join(line for line in code.splitlines()
                     if ZH_ONLY_MARK not in line and CJK_ONLY_MARK not in line)
    code = _JS_T_CALL.sub(lambda m: "''" if m.group(2) in en else m.group(0), code)
    code = _JS_COMMENT.sub("", code)
    out = []
    for m in _JS_STRING.finditer(code):
        lit = m.group(0)[1:-1]
        if not CJK.search(lit) or lit.strip() in ALLOWED_TEXT:
            continue
        if _LANG_TERNARY.search(code[max(0, m.start() - 200):m.start()]):
            continue  # ``isEN ? 'English' : '中文'`` / ``t ? t('k') : '中文'``
        out.append(lit.strip()[:80])
    return out


def scan_html(html: str, en: Dict[str, str]) -> Dict[str, List[str]]:
    p = _PageScan(en)
    p.feed(html)
    p.close()
    script_hits: List[str] = []
    for code in p.scripts:
        script_hits.extend(js_cjk_literals(code, en))
    return {"html": p.hits, "script": script_hits}


def sweep_pages(client, pages: Iterable[str] = PAGES) -> Dict[str, Dict[str, List[str]]]:
    en = load_js_catalog("en")
    report = {}
    for path in pages:
        r = client.get(path, cookies={"augur_lang": "en"})
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            report[path] = {"error": [f"HTTP {r.status_code}"]}
            continue
        report[path] = scan_html(r.text, en)
    return report


# ---------------------------------------------------------------- JSON APIs

API_CALLS = [
    ("GET", "/api/analyze/AAPL?price=210&pe=32&roe=0.5&gross_margins=0.46&auto_fetch=false&lang=en", None),
    ("GET", "/api/report/AAPL?price=210&pe=32&roe=0.5&gross_margins=0.46&auto_fetch=false&lang=en", None),
    ("GET", "/api/personas?lang=en", None),
    ("GET", "/api/persona/buffett?lang=en", None),
    ("GET", "/api/persona/buffett/opinion?ticker=AAPL&lang=en", None),
    ("GET", "/api/persona/compare?persona1=buffett&persona2=duan_yongping&ticker=AAPL&lang=en", None),
    ("POST", "/api/watchlist/run?lang=en", None),
    ("POST", "/api/chat", {"message": "What about AAPL?", "agent_id": "buffett", "lang": "en"}),
    ("POST", "/api/committee", {"ticker": "AAPL", "question": "Buy?", "lang": "en"}),
    ("POST", "/api/debate", {"ticker": "AAPL", "agent_ids": ["buffett", "duan_yongping"], "lang": "en"}),
    ("POST", "/api/compare", {"ticker": "AAPL", "agent_ids": ["buffett", "li_lu"], "lang": "en"}),
    ("GET", "/api/history?lang=en", None),
    ("GET", "/api/backtest/run?ticker=AAPL&days=30&mode=demo&lang=en", None),
]


def _strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")


#: JSON fields that are persona *definitions* or user data, not output text.
API_IGNORED_FIELDS = re.compile(r"\.(name_cn|aliases|ticker_names)\b")


def json_cjk(payload) -> List[str]:
    return [f"{p}: {s[:80]}" for p, s in _strings(payload)
            if CJK.search(s) and not API_IGNORED_FIELDS.search(p)]


def sweep_api(client, calls=API_CALLS) -> Dict[str, List[str]]:
    report = {}
    for method, url, body in calls:
        r = client.request(method, url, json=body) if body is not None else client.request(method, url)
        try:
            payload = r.json()
        except Exception:
            report[f"{method} {url}"] = [f"HTTP {r.status_code}: not JSON"]
            continue
        report[f"{method} {url}"] = ([f"HTTP {r.status_code}"] if r.status_code >= 400 else []) + json_cjk(payload)
    return report


# ---------------------------------------------------------------- CLI

CLI_RUNS = [
    ["consensus", "AAPL", "--pe", "30", "--roe", "0.5"],
    ["consensus", "AAPL", "--pe", "30", "--roe", "0.5", "--json"],
    ["analyze", "AAPL", "--pe", "30", "--roe", "0.5", "-p", "duan_yongping"],
    ["list-personas"],
    ["analyze", "AAPL", "-p", "li_lu"],
    ["consensus", "SPY"],
    ["committee", "AAPL"],
    ["report", "run", "AAPL"],
    # workflow first: dossier reads the latest saved run and exits 3 without one.
    ["workflow", "AAPL"],
    ["dossier", "AAPL"],
    ["batch", "AAPL", "MSFT"],
    ["backtest", "AAPL", "--demo", "--days", "30"],
]


def _walk_commands(group, prefix=()):
    import click
    for name, cmd in sorted(getattr(group, "commands", {}).items()):
        if getattr(cmd, "hidden", False):
            continue
        yield prefix + (name,)
        if isinstance(cmd, click.Group):
            yield from _walk_commands(cmd, prefix + (name,))


def cli_cjk(output: str) -> List[str]:
    return [line.strip()[:100] for line in output.splitlines() if CJK.search(line)]


def sweep_cli(runs=CLI_RUNS, helps: Optional[Iterable[Tuple[str, ...]]] = None) -> Dict[str, List[str]]:
    from click.testing import CliRunner

    from augur.cli import main
    runner = CliRunner()
    report = {}
    if helps is None:
        helps = [()] + list(_walk_commands(main))
    for path in helps:
        res = runner.invoke(main, ["--lang", "en", *path, "--help"])
        report["augur " + " ".join(path) + " --help"] = cli_cjk(res.output)
    for args in runs:
        res = runner.invoke(main, ["--lang", "en", *args])
        hits = cli_cjk(res.output)
        if res.exit_code != 0:
            hits.insert(0, f"exit {res.exit_code}")
        report["augur --lang en " + " ".join(args)] = hits
    return report


# ---------------------------------------------------------------- main

def _factor_common(report: Dict[str, Dict[str, List[str]]]) -> Dict[str, Dict[str, List[str]]]:
    """Move hits present on every page (the base.html layout) to one entry."""
    pages = [v for v in report.values() if "error" not in v]
    if len(pages) < 2:
        return report
    common = {k: [h for h in pages[0].get(k, []) if all(h in p.get(k, []) for p in pages[1:])]
              for k in ("html", "script")}
    out = {"(every page: base.html)": common}
    for path, v in report.items():
        out[path] = v if "error" in v else {
            k: [h for h in v.get(k, []) if h not in common[k]] for k in ("html", "script")}
    return out


def _print(title: str, report: Dict) -> int:
    dirty = 0
    print(f"\n==== {title}")
    for target, hits in report.items():
        if isinstance(hits, dict):
            flat = [f"[{k}] {h}" for k, v in hits.items() for h in v]
        else:
            flat = list(hits)
        if not flat:
            print(f"  ok    {target}")
            continue
        dirty += 1
        print(f"  {len(flat):4d}  {target}")
        for h in flat[:400]:
            print(f"          {h}")
    return dirty


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    make_hermetic()
    stub_market_data()
    which = {a.lstrip("-") for a in argv} or {"pages", "api", "cli"}
    dirty = 0
    if which & {"pages", "api"}:
        from fastapi.testclient import TestClient

        from dashboard.app import app
        client = TestClient(app)
        if "pages" in which:
            dirty += _print("dashboard pages (lang=en)", _factor_common(sweep_pages(client)))
        if "api" in which:
            dirty += _print("dashboard JSON APIs (lang=en)", sweep_api(client))
    if "cli" in which:
        dirty += _print("CLI (--lang en)", sweep_cli())
    print(f"\n{dirty} surface(s) with CJK left")
    return 0


if __name__ == "__main__":
    sys.exit(main())
