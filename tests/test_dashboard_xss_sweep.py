"""Static XSS sweep over dashboard templates and static JS.

The dashboard builds a lot of HTML with string concatenation and template
literals before assigning it to ``innerHTML``.  Server data in those strings
(ticker, thesis status, custom persona names, news titles, LLM output ...)
must be escaped.  This test scans every line that contains an HTML-ish string
literal and checks each concatenated / ``${...}`` interpolated expression:

* it is wrapped in an escaping helper (``escapeHtml``, ``esc``, ``jsArg`` ...),
* or it is obviously numeric / an i18n catalog lookup / a known-safe helper,
* or it is listed in ``ALLOWLIST`` below with a reason.

Inside inline event-handler attributes (``onclick="f('" + x + "')"``) plain
HTML escaping is not enough (the HTML parser decodes ``&#39;`` back to ``'``
before the JS runs), so there only ``jsArg(...)`` / numeric values pass.

It is a heuristic, not a parser: the goal is that a new unescaped sink fails
CI and somebody has to look at it.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src" / "dashboard" / "templates"
STATIC_JS = ROOT / "src" / "dashboard" / "static" / "js"

# Wrappers whose output is safe to drop into HTML.
_SAFE_CALL = re.compile(
    r"^\(*\s*(?:escapeHtml|escapeHtmlText|_escapeHtml|escHtml|_escHtml|esc|_esc|escAttr|_escAttr|"
    r"_?jsArg|encodeURIComponent|safeUrl|_safeUrl|renderMarkdown|renderReportMarkdown|"
    r"escapeAttr|richText|signalLabel|augurScoreText|augurFixed|perfExcludedNote|relativeTime|consScoreText|formatHistoryDate|"
    r"Number|parseInt|parseFloat|Math\.\w+|String\(Number|"
    r"t|_t|tr|i18nT|_i18n|tf)\s*\("
)
# Expressions that only ever yield numbers / booleans.
_NUMERIC = re.compile(
    r"(\.toFixed\(|\.toPrecision\(|\.toLocaleString\(|\.length\b|Math\.|parseInt\(|"
    r"parseFloat\(|Number\(|\bformatScore\w*\(|\bfmtNum\w*\(|\bfmtPct\w*\(|\bfmt\w*\(|"
    r"\bformatNum\w*\(|\bformatPct\w*\(|\bformatPrice\w*\(|\bformatMoney\w*\(|"
    r"\bformatCurrency\w*\(|\bpct\w*\(|\bfmtPrice\(|\bfmtPct\(|\bfmtNumber\(|"
    r"\bformatDisplayScore\(|\bformatLargeNumber\(|\bformatMarketCap\(|\bformatChange\(|"
    r"\bformatVolume\(|\bformatDate\w*\(|\bfmtDate\w*\(|\bfmtTime\w*\(|\.getTime\(\)|"
    r"\bisNaN\(|\.toISOString\(|\bsignColor\(|\bscoreColor\(|\bcolorFor\w*\(|"
    r"\b\w*[cC]olou?r\w*\(|\bbadge\w*Class\(|\b\w*Class\(|\bicon\w*\(|\bsvg\w*\()"
)
# Bare identifiers / members that are safe by construction in this codebase
# (loop counters, widths, colours, CSS classes built from constants...).
_SAFE_IDENT = re.compile(
    r"^(?:i|j|k|n|idx|index|pct|width|w|h|x|y|cx|cy|r|count|total|ms|delay|"
    r"color|colour|cls|klass|cssClass|barColor|scoreColor|sigColor|signalColor|"
    r"pctWidth|barWidth|rank|"
    # variables that hold HTML fragments built (and scanned) elsewhere
    r"\w*Html|\w*HTML|html\w*)$"
)

# (file name, expression) -> reason.  Every entry was read by a human.
ALLOWLIST: dict[tuple[str, str], str] = {
    ('scorecard.html', "window.t('sc-next-dossier', 'Review the <a href=\"/earnings\">pre-event dossier</a> in the Earnings Queue before the call.')"):
        'static i18n catalog text with a fixed internal link; no user data',
    ('inbox.html', 'dots[t]'):
        'constant colour map keyed by EVENT_TYPES keys',
    ('inbox.html', 'EVENT_TYPES[t].label'):
        'constant EVENT_TYPES label',
    ('inbox.html', 'cnt'):
        'integer counter',
    ('timemachine.html', 'missSm'):
        'fragment built with esc()',
    ('timemachine.html', 'dCell'):
        'sigBadge() (esc()) + Number.toFixed(1)',
    ('timemachine.html', 'oCell'):
        'sigBadge() (esc()) + Number.toFixed(1)',
    ('timemachine.html', 'cols'):
        'constant 3 or 1',
    ('timemachine.html', 'g'):
        'constant group key from a literal array',
    ('timemachine.html', 'W'):
        'constant SVG width',
    ('timemachine.html', 'H'):
        'constant SVG height',
    ('timemachine.html', 'fill'):
        'constant colour map value or a constant pattern url',
    ('report_view.html', 'subLabelFill'):
        'reportThemeColor(): CSS custom property of our own stylesheet',
    ('report_view.html', 'maxScore'):
        'numeric argument (always 10)',
    ('report_view.html', 'badgeClass'):
        'constant buy/sell/neutral chosen from signal',
    ('report_view.html', 'bullCount'):
        'integer counter',
    ('report_view.html', 'neutralCount'):
        'integer counter',
    ('report_view.html', 'bearCount'):
        'integer counter',
    ('report_view.html', 'grade'):
        'constant letter grade chosen by score thresholds',
    ('report_view.html', 'gaugeClass'):
        'constant class chosen by score thresholds',
    ('report_view.html', 'gaugePct'):
        'Math.min/Math.max of a parsed float',
    ('report_view.html', 'gaugeColor'):
        'constant CSS colour',
    ('report_view.html', 'sigClass'):
        'constant class chosen from the signal text',
    ('report_view.html', 'scoreClass'):
        'constant class chosen by score thresholds',
    ('report_view.html', 'isOpen'):
        "constant ' open' or ''",
    ('report_view.html', 'labelWidth'):
        'constant chart dimension',
    ('report_view.html', 'chartWidth'):
        'constant chart dimension',
    ('report_view.html', 'totalHeight'):
        'number computed from constants and agent count',
    ('report_view.html', 'labelFill'):
        'reportThemeColor(): CSS custom property of our own stylesheet',
    ('report_view.html', 'barW'):
        'number computed from score',
    ('report_view.html', 'svg'):
        "SVG built from numbers, theme colours and escapeHtml()'d names",
    ('index.html', 'pctStr'):
        "Number.toFixed(2) with a constant sign, or '--'",
    ('index.html', 'arrow'):
        'constant arrow character',
    ('index.html', 'label'):
        '_fgLabel(): i18n catalog string',
    ('index.html', 'commentary'):
        '_macroCommentary(): i18n catalog string',
    ('index.html', 'arrowCls'):
        'constant class',
    ('index.html', 'arrowChar'):
        'constant arrow character',
    ('index.html', 'pctColor'):
        'constant CSS colour',
    ('index.html', 'entry.region'):
        '_t() i18n catalog string',
    ('index.html', 'changeColor'):
        'constant CSS colour',
    ('index.html', 'badgeClass'):
        'constant class chosen from the signal',
    ('index.html', 'signalLabel'):
        'augurWithheldLabel() or constant BUY/SELL/HOLD',
    ('index.html', 'mcap'):
        'Number.toFixed() with a constant unit',
    ('index.html', 'sevColor'):
        'constant colour chosen from a.severity',
    ('stocks.html', 'barW'):
        'Math.round() of a category average',
    ('stocks.html', 'display'):
        'Number.toFixed(1) or em dash',
    ('stocks.html', 'sigLbl'):
        'signalLabel() (escapes unknown values) or an i18n string',
    ('stocks.html', 'sigTone'):
        'constant buy/sell/warn derived from cons.signal',
    ('stocks.html', 'scoreSz'):
        'constant font size chosen by score thresholds',
    ('stocks.html', 'sigCls'):
        'constant buy/sell/neutral chosen from m.signal',
    ('stocks.html', 'signalClass'):
        'constant buy/sell/neutral chosen from the consensus signal',
    ('stocks.html', 'scoreClass'):
        'constant class chosen by score thresholds',
    ('stocks.html', 'sigClass'):
        'constant class chosen from the signal',
    ('stocks.html', 'signal'):
        'signalLabel() result or a constant BUY/SELL/HOLD',
    ('stocks.html', 'conf'):
        'Number.toFixed(0) of confidence',
    ('stocks.html', 'subLabelFill'):
        'reportThemeColor(): CSS custom property of our own stylesheet',
    ('stocks.html', 'maxScore'):
        'numeric argument (always 10)',
    ('stocks.html', 'createScoreGauge(score, 10, signal)'):
        'SVG built from numbers and theme colours',
    ('stocks.html', 'signalLabel'):
        'constant BUY/SELL/HOLD',
    ('stocks.html', 'score'):
        "Number.toFixed(1) or '--'",
    ('stocks.html', 'signalText'):
        'augurWithheldLabel() or constant BUY/SELL/HOLD',
    ('base.html', 'level'):
        'markdown heading level: hMatch[1].length (1-3)',
    ('base.html', 'inline(hMatch[2])'):
        'renderReportMarkdown inline(): esc() first, then a markup allow-list',
    ('base.html', 'inline(h)'):
        'renderReportMarkdown inline(): esc() first',
    ('base.html', 'inline(c)'):
        'renderReportMarkdown inline(): esc() first',
    ('base.html', "inline(trimmed.replace(/^>\\s?/, ''))"):
        'renderReportMarkdown inline(): esc() first',
    ('base.html', "inline(trimmed.replace(/^[-*•]\\s+/, ''))"):
        'renderReportMarkdown inline(): esc() first',
    ('base.html', "inline(trimmed.replace(/^\\d+\\.\\s+/, ''))"):
        'renderReportMarkdown inline(): esc() first',
    ('base.html', "inline(para.join(' '))"):
        'renderReportMarkdown inline(): esc() first',
    ('base.html', 'closeList()'):
        'statement, emits only constant closing tags',
    ('base.html', 'styles'):
        'CSS built from constant theme colours',
    ('base.html', 'date'):
        'new Date().toISOString().slice(0, 10)',
    ('base.html', 'dir'):
        'constant class chosen from the sign of pct',
    ('base.html', 'src'):
        "constant ' tape-mock' or ''",
    ('base.html', 'price'):
        "Number.toFixed(2) or '--'",
    ('base.html', 'sign'):
        "constant '+' or ''",
    ('portfolio.html', 'days'):
        'daysBetween(): Math.floor integer',
    ('portfolio.html', 'pnlClass'):
        'constant class chosen from the sign of pnl',
    ('portfolio.html', 'e.color'):
        'constant palette colour',
    ('portfolio.html', 'pad'):
        'constant SVG padding',
    ('portfolio.html', 'trend'):
        'constant colour chosen by comparing values',
    ('portfolio.html', 'sigClass'):
        'constant class chosen from signal',
    ('portfolio.html', 'signalLabel'):
        'augurWithheldLabel() or constant BUY/SELL/HOLD',
    ('portfolio.html', 'flag'):
        "constant fragment with escapeHtml()'d i18n text",
    ('thesis.html', 'statusClass'):
        'constant class chosen from q.status',
    ('inbox.html', 'et.cssClass'):
        "constant EVENT_TYPES entry ('' for unknown types)",
    ('inbox.html', 'et.icon'):
        'constant EVENT_TYPES entity',
    ('inbox.html', "parts.join('')"):
        'fragments built from constants above',
    ('inbox.html', 'high'):
        'integer counter',
    ('inbox.html', 'medium'):
        'integer counter',
    ('inbox.html', 'low'):
        'integer counter',
    ('earnings_queue.html', 'readinessLabel'):
        'constant Ready/Partial/Insufficient',
    ('earnings_queue.html', "eqEmptyHtml('🗂️', 'Dossier is empty', 'Run <code>augur workflow ' + escapeHtml(d.ticker || '') + '</code> to populate it.')"):
        'eqEmptyHtml escapes title; desc built with escapeHtml()',
    ('signals.html', 'sigText'):
        'constant BUY/SELL/HOLD',
    ('signals.html', 'detColor'):
        'constant CSS colour chosen from det.signal',
    ('earnings_queue.html', 'icon'):
        'constant emoji passed by callers / chosen from verdict',
    ('performance.html', 'rankClass'):
        "constant ' top-3' or ''",
    ('performance.html', 'nameSuffix'):
        "constant fragment with escapeHtml()'d i18n text",
    ('performance.html', 'icColor'):
        'constant CSS colour by sign of ic',
    ('performance.html', 'icDisplay'):
        'constant N/A fragment or Number.toFixed(4)',
    ('scorecard.html', 't'):
        'escapeHtml(ticker) assigned at the top of renderUnavailable',
    ('scorecard.html', 'runs'):
        "typeof === 'number' checked or null",
    ('scorecard.html', "count('confirmed')"):
        'local counter: Array.length',
    ('scorecard.html', "count('refuted')"):
        'local counter: Array.length',
    ('scorecard.html', "count('unknown')"):
        'local counter: Array.length',
    ('scorecard.html', 'icon'):
        'constant emoji chosen from verdict',
    ('committee.html', 'finding'):
        "escapeHtml()'d where assigned",
    ('committee.html', 'risk'):
        "escapeHtml()'d where assigned",
    ('committee.html', 'voteText'):
        "built from escapeHtml()'d parts",
    ('committee.html', 'note'):
        'verdict-note fragment built with escapeHtml()',
    ('etf-card.js', 'key'):
        'constant i18n key passed by the cell() callers',
    ('etf-card.js', 'note'):
        'HTML note fragment built with esc() by the callers',
    ('history.html', 'ts'):
        'formatHistoryDate(): toLocaleString of a Date',
    ('settings.html', 'p.label'):
        'constant WORKSPACE_NAV_PAGES entry',
    ('settings.html', 'p.id'):
        'constant WORKSPACE_NAV_PAGES entry',
    ('watchlist.html', 'sigClass'):
        'constant class chosen from signal',
    ('watchlist.html', 'signalLabel'):
        'augurWithheldLabel() or a constant BUY/SELL/HOLD',
    ('debate.html', 'reasoning'):
        "escapeHtml()'d above",
    ('saved-views.js', 'activeClass'):
        "constant ' active' or ''",
    ('valuation.html', 'tiles[i].value'):
        'fmtBigMoney() numeric output',
    ('valuation.html', 's.key'):
        'constant scenario key (bull/base/bear)',
    ('valuation.html', 's.emoji'):
        'constant scenario emoji',
    ('valuation.html', 's.name'):
        'constant scenario name',
    ('valuation.html', 'colors[s.key]'):
        'constant colour map',
    ('valuation.html', 'cellClass'):
        'constant class chosen by numeric thresholds',
    ('valuation.html', 'displayVal'):
        "Number.toFixed(2) or 'N/A'",
    ('backtest.html', 'hitPct'):
        'Number.toFixed(1) of hit_rate',
    ('backtest.html', 'W'):
        'constant SVG width',
    ('backtest.html', 'H'):
        'constant SVG height',
    ('backtest.html', 'signalClass'):
        'constant class chosen from s.signal',
    ('backtest.html', 'signalLabel'):
        'constant label chosen from s.signal',
    ('chat.html', 'sign'):
        "'+' or '' from a numeric comparison",
    ('chat.html', 'pctDisplay'):
        'Number.toFixed(2) result',
    ('personas.html', 'signalClass'):
        'mapped from data.signal to a constant class name',
    ('personas.html', 'signalText'):
        'mapped from data.signal to a constant label',
    ('personas.html', 'txt'):
        "escapeHtml()'d signal label",
    ('personas.html', 'signalBadge(p1.signal)'):
        'local helper: constant class + escaped label',
    ('personas.html', 'signalBadge(p2.signal)'):
        'local helper: constant class + escaped label',
    ('personas.html', 'findings1'):
        "built from escapeHtml()'d findings",
    ('personas.html', 'findings2'):
        "built from escapeHtml()'d findings",
    ('create_persona.html', 'String(s).replace(/&/g,\'&amp;\').replace(/"/g,\'&quot;\').replace(/\'/g,\'&#39;\').replace(/</g,\'&lt;\').replace(/>/g,\'&gt;\')'):
        'the escapeAttr helper itself',
    ('compare.html', 'confPct'):
        'Math.round() of confidence',
    ('compare.html', "catAvgs.join(' vs ')"):
        'array of Number.toFixed(1) / em dash',
    ('compare.html', 'textColor'):
        'constant CSS colour chosen by numeric thresholds',
    ('compare.html', 'barW'):
        'Math.round() of a parsed float',
    ('compare.html', 'display'):
        'Number.toFixed(1) or em dash',
}

_HTML_LITERAL = re.compile(r"""(['"`])[^'"`]*<\s*/?\s*[a-zA-Z][^'"`]*\1|['"`][^'"`]*\b(?:class|style|href|src|onclick|title|data-[\w-]+)=""")
_STRING = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`""")


def _source_files():
    files = sorted(TEMPLATES.glob("*.html")) + sorted(STATIC_JS.glob("*.js"))
    return [f for f in files if f.name != "i18n.js"]


def _js_lines(path: Path):
    """Yield (lineno, line) for JS code: whole .js files, <script> bodies in HTML."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if path.suffix == ".js":
        yield from enumerate(lines, 1)
        return
    in_script = False
    for no, line in enumerate(lines, 1):
        low = line.lower()
        if "<script" in low and "src=" not in low:
            in_script = True
            if "</script>" in low:
                in_script = False
            continue
        if "</script>" in low:
            in_script = False
            continue
        if in_script:
            yield no, line


def _template_exprs(literal: str):
    """Yield (expr, text_before) for every ${...} in a template literal."""
    for m in re.finditer(r"\$\{", literal):
        depth, i = 1, m.end()
        while i < len(literal) and depth:
            if literal[i] == "{":
                depth += 1
            elif literal[i] == "}":
                depth -= 1
            i += 1
        yield literal[m.end(): i - 1].strip(), literal[: m.start()]


_PH = re.compile(r"\x00(\d+)\x00")


def _mask_strings(line: str):
    """Replace string literals with \x00N\x00 placeholders."""
    table: list[str] = []

    def repl(m):
        table.append(m.group(0))
        return f"\x00{len(table) - 1}\x00"

    return _STRING.sub(repl, line), table


def _drop_unbalanced(e: str) -> str:
    pairs = {")": "(", "]": "[", "}": "{"}
    stack, drop = [], set()
    for i, ch in enumerate(e):
        if ch in "([{":
            stack.append(i)
        elif ch in ")]}":
            if stack and e[stack[-1]] == pairs[ch]:
                stack.pop()
            else:
                drop.add(i)
    # an opener left unclosed continues on the next line: close it here
    closers = {"(": ")", "[": "]", "{": "}"}
    tail = "".join(closers[e[i]] for i in reversed(stack))
    return "".join(ch for i, ch in enumerate(e) if i not in drop) + tail


def _top_level_split(e: str, sep: str):
    """Split on a separator appearing at paren depth 0."""
    depth, cur, out, i = 0, "", [], 0
    while i < len(e):
        ch = e[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if depth == 0 and e.startswith(sep, i):
            out.append(cur)
            cur = ""
            i += len(sep)
            continue
        cur += ch
        i += 1
    out.append(cur)
    return out


def _wrapped(e: str) -> bool:
    if not (e.startswith("(") and e.endswith(")")):
        return False
    depth = 0
    for i, ch in enumerate(e):
        depth += ch in "([{"
        depth -= ch in ")]}"
        if depth == 0 and i < len(e) - 1:
            return False
    return True


_MAP_JOIN = re.compile(
    r"^.*?\.map\(\s*(?:function\s*\w*\s*\([^)]*\)\s*\{\s*return\s+(?P<a>.*?);?\s*\}"
    r"|\(?[\w\s,]*\)?\s*=>\s*(?P<b>.*))\s*\)\s*\.join\(\s*\x00\d+\x00\s*\)$",
    re.S,
)


def _check(e: str, table, prev: str, out: list):
    e = e.strip().rstrip(";,").strip()
    e = re.sub(r"^[:?]\s*", "", e)  # ternary branch continued from the line above
    m_if = re.match(r"^(?:\}\s*)?(?:else\s+)?if\s*\(", e)
    if m_if:  # "if (cond) html += ..." -> drop the condition
        depth, i = 1, m_if.end()
        while i < len(e) and depth:
            depth += e[i] == "("
            depth -= e[i] == ")"
            i += 1
        e = e[i:].strip()
    if e.startswith("return "):
        e = e[7:].strip()
    m_push = re.match(r"^[\w$.\[\]]+\.(?:push|unshift)\((?P<arg>.*)\)$", e, re.S)
    if m_push:  # parts.push('<b>' + x + '</b>'): the argument is the HTML
        e = m_push.group("arg")
    e = re.sub(r"^(?:var |let |const )?[\w$.\[\]\x00]+\s*[+\-]?=(?![=>])\s*", "", e)
    parts = re.split(r"(?<![=!<>+\-*/])=(?![=>])", e)
    if len(parts) > 1:
        e = parts[-1].strip()
    if "?" not in e:  # object literal "key: value"
        e = re.sub(r"^[\w$\x00]+\s*:\s*", "", e)
    e = re.sub(r"^\+=?\s*|\s*\+$", "", e).strip()
    e = _drop_unbalanced(e).strip()
    while _wrapped(e) or (e.startswith("[") and e.endswith("]") and _wrapped("(" + e[1:-1] + ")")):
        e = e[1:-1].strip()  # (...) or a one-element array literal [...]
    if not e or _PH.fullmatch(e) or e in ("return", "break", "continue", "else"):
        return
    # ternary: only the branches reach the output
    q = _top_level_split(re.sub(r"\?(?=[.?])", "\x01", e), "?")
    if len(q) > 1:
        rest = "?".join(q[1:]).replace("\x01", "?")
        for branch in _top_level_split(rest, ":"):
            _check(branch, table, prev, out)
        return
    plus = _top_level_split(e, "+")
    if len(plus) > 1:
        for operand in plus:
            op = operand.strip()
            _check(op, table, prev, out)
            m = _PH.fullmatch(op)
            if m:
                prev = table[int(m.group(1))]
        return
    for sep in ("||", "??"):
        alts = _top_level_split(e, sep)
        if len(alts) > 1:
            for a in alts:
                _check(a, table, prev, out)
            return
    ands = _top_level_split(e, "&&")
    if len(ands) > 1:  # "cond && '<b>..</b>'": only the last operand is HTML
        _check(ands[-1], table, prev, out)
        return
    m = re.match(r"^[\w$.\[\]]+\.forEach\(\s*function\s*\([^)]*\)\s*\{(?P<body>.*)\}\s*\)$", e, re.S)
    if m:  # one-line forEach: check the statements of its body
        for stmt in _paren_level_statements(m.group("body")):
            _check(stmt, table, prev, out)
        return
    m = _MAP_JOIN.match(e)
    if m:
        _check(m.group("a") or m.group("b"), table, prev, out)
        return
    if _is_safe(_PH.sub("''", e), _in_handler(prev)):
        return
    out.append(("[handler] " if _in_handler(prev) else "") + _PH.sub(lambda mm: table[int(mm.group(1))], e))


def _paren_level_statements(code: str):
    """Split on ';' and block braces that are not inside (...)."""
    depth, cur, out = 0, "", []
    for ch in code:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if depth <= 0 and ch in ";{}":
            out.append(cur)
            cur = ""
            continue
        cur += ch
    out.append(cur)
    return out


def _line_problems(line: str):
    masked, table = _mask_strings(line)
    masked = re.sub(r"(?<![:\\])//.*$", "", masked)  # trailing comment
    out: list[str] = []
    for stmt in _paren_level_statements(masked):
        _check(stmt, table, "", out)
    for lit in table:
        if lit.startswith("`"):
            for expr, before in _template_exprs(lit):
                sub_masked, sub_table = _mask_strings(expr)
                _check(sub_masked, sub_table, before, out)
    return out


def _is_safe(expr: str, in_handler: bool) -> bool:
    e = expr.strip()
    if not e or e in ("''", "\"\""):
        return True
    if re.fullmatch(r"-?\d+(\.\d+)?|true|false|null|undefined", e):
        return True
    if re.fullmatch(r"[\w.\s]+(?:[-*/%][\w.\s]+)+", e):
        return True  # arithmetic (a - b, w * 2): yields a number
    if re.match(r"^_?jsArg\s*\(", e):
        return True
    if re.match(r"^\.\w+\(", e) or re.match(r"^document\.(?:getElementById|querySelector)", e):
        return True  # method chain continued from the line above; DOM lookups
    if in_handler:
        return bool(_NUMERIC.search(e) or _SAFE_IDENT.match(e))
    if _SAFE_CALL.match(e):
        return True
    return bool(_NUMERIC.search(e) or _SAFE_IDENT.match(e))


def _in_handler(prefix: str) -> bool:
    """True if the literal before the expression opens an inline on*= handler."""
    m = list(re.finditer(r"\bon[a-z]+\s*=\s*\\?[\"']", prefix))
    if not m:
        return False
    tail = prefix[m[-1].end():]
    return '"' not in tail.replace('\\"', "")


def find_unescaped():
    problems = []
    for path in _source_files():
        for no, line in _js_lines(path):
            if not _HTML_LITERAL.search(line):
                continue
            if line.strip().startswith("//"):
                continue
            for expr in _line_problems(line):
                if (path.name, expr.replace("[handler] ", "")) in ALLOWLIST:
                    continue
                problems.append(f"{path.name}:{no}: {expr}")
    return problems


def test_no_unescaped_interpolation_in_html_strings():
    problems = find_unescaped()
    assert not problems, "Unescaped interpolation into HTML:\n" + "\n".join(problems)


def test_allowlist_entries_still_exist():
    seen = set()
    for path in _source_files():
        for _no, line in _js_lines(path):
            if not _HTML_LITERAL.search(line):
                continue
            for expr in _line_problems(line):
                seen.add((path.name, expr.replace("[handler] ", "")))
    stale = [k for k in ALLOWLIST if k not in seen]
    assert not stale, f"stale ALLOWLIST entries: {stale}"


# ---------------------------------------------------------------- helpers ---

def _helper_source(name: str) -> str:
    text = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    m = re.search(r"function " + name + r"\(.*?\n    \}\n", text, re.S)
    assert m, f"{name} not found in base.html"
    return m.group(0)


def test_escape_html_helper_escapes_quotes_and_keeps_zero():
    src = _helper_source("escapeHtml")
    for needle in ("&amp;", "&lt;", "&gt;", "&quot;", "&#39;", "String(str)"):
        assert needle in src, needle
    assert "if (!str)" not in src  # 0 must render as "0"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_escape_helpers_under_node():
    js = "\n".join([
        _helper_source("escapeHtml"),
        _helper_source("jsArg"),
        _helper_source("renderMarkdown"),
        "const out = {",
        "  a: escapeHtml(`<img src=x onerror=\"alert('1')\">&`),",
        "  zero: escapeHtml(0), nul: escapeHtml(null), und: escapeHtml(undefined),",
        "  js: jsArg(\"x');alert(1);//\"),",
        "  md: renderMarkdown('## Hi <b>x</b>\\n**P/E < 15** <script>alert(1)</script>'),",
        "};",
        "console.log(JSON.stringify(out));",
    ])
    res = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    import json
    out = json.loads(res.stdout)
    assert out["a"] == "&lt;img src=x onerror=&quot;alert(&#39;1&#39;)&quot;&gt;&amp;"
    assert out["zero"] == "0"
    assert out["nul"] == "" and out["und"] == ""
    # jsArg yields an HTML-escaped JSON string literal: no raw quotes survive.
    assert out["js"] == "&quot;x&#39;);alert(1);//&quot;"
    assert "<script>" not in out["md"] and "<b>" not in out["md"]
    assert "&lt;script&gt;" in out["md"]
    assert "<strong>P/E &lt; 15</strong>" in out["md"]


def test_no_jinja_safe_filter_or_raw_string_in_script():
    bad = []
    for path in sorted(TEMPLATES.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        for no, line in enumerate(text.splitlines(), 1):
            if re.search(r"\|\s*safe\b", line):
                bad.append(f"{path.name}:{no}: |safe")
        for no, line in _js_lines(path):
            for m in re.finditer(r"['\"]\{\{\s*([^}]+?)\s*\}\}['\"]", line):
                expr = m.group(1)
                if expr.startswith("augur_version"):
                    continue
                bad.append(f"{path.name}:{no}: quoted {{{{ {expr} }}}} in <script> (use |tojson)")
    assert not bad, "\n".join(bad)


def test_no_jinja_value_inside_inline_handler():
    """Jinja autoescape turns ' into &#39;, which the HTML parser decodes back
    before the handler JS runs; inline handlers must read data-* instead."""
    bad = []
    for path in sorted(TEMPLATES.glob("*.html")):
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for m in re.finditer(r"\bon[a-z]+=\"([^\"]*)\"", line):
                if "{{" in m.group(1):
                    bad.append(f"{path.name}:{no}: {m.group(1)[:80]}")
    assert not bad, "\n".join(bad)


def test_every_local_escape_helper_escapes_quotes():
    """A weaker local escapeHtml (textContent/innerHTML trick) leaves quotes
    raw, which breaks attribute values; every helper must escape ' and "."""
    bad = []
    pat = re.compile(r"function\s+(escapeHtml|_escapeHtml|escapeHtmlText|escHtml|esc|_esc|escapeAttr)\s*\(")
    for path in _source_files():
        text = path.read_text(encoding="utf-8")
        for m in pat.finditer(text):
            body = text[m.end(): m.end() + 400]
            body = body[: body.find("\n}") if "\n}" in body else len(body)]
            if m.group(1) == "escapeAttr" and "[^a-zA-Z0-9_-]" in body:
                continue  # evidence-graph: strips everything but [A-Za-z0-9_-]
            if "createTextNode" in body or "textContent" in body:
                bad.append(f"{path.name}: {m.group(1)} uses the DOM text trick")
            elif "&#39;" not in body and "&#x27;" not in body:
                bad.append(f"{path.name}: {m.group(1)} does not escape single quotes")
    assert not bad, "\n".join(bad)


def test_inbox_shows_real_events_not_samples():
    text = (TEMPLATES / "inbox.html").read_text(encoding="utf-8")
    assert "SAMPLE_EVENTS" not in text
    assert "/api/inbox/list" in text
    # no hard-coded fake headlines left behind
    assert "Q3 2026 Earnings Beat" not in text
