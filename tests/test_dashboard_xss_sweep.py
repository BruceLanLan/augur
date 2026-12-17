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

# Wrappers whose output is safe to drop into HTML. (signalText() is the raw
# text twin of signalLabel() and is deliberately not listed.)
_SAFE_CALL = re.compile(
    r"^\(*\s*(?:escapeHtml|escapeHtmlText|_escapeHtml|escHtml|_escHtml|esc|_esc|escAttr|_escAttr|"
    r"_?jsArg|encodeURIComponent|safeUrl|_safeUrl|renderMarkdown|renderReportMarkdown|"
    r"escapeAttr|richText|signalLabel|augurScoreText|augurFixed|perfExcludedNote|relativeTime|consScoreText|formatHistoryDate|"
    r"Number|parseInt|parseFloat|Math\.\w+|String\(Number|"
    r"t|_t|tr|i18nT|_i18n|tf)\s*\("
)
# Functions that only ever yield numbers / formatted numbers / constant CSS
# (v15.1: the whole expression must be one such call; before, the name could
# appear anywhere in the expression, e.g. ``pick(row.name, fmtPct(1))``).
_NUMERIC_FN = re.compile(
    # v15.1: explicit names, each read (no fmt\w* / \w*Class / \w*Color
    # wildcards: timemachine.html's fmt() interpolates text, for example)
    r"Math\.\w+|parseInt|parseFloat|Number|isNaN|"
    r"fmtMoney|fmtBigMoney|fmtRet|fmtPct|fmtDecPct|fmtSigned|fmtAum|"  # toFixed() + unit
    r"formatNumber|formatNumberEN|pct|"                                # toFixed() + unit
    r"pctClass|icClass|signalBadgeClass|signalColor|_factorBarColor|"  # constant class / colour
    r"reportThemeColor"                                                # our own CSS custom property
)
# Methods whose result is a number / number string when they end the expression.
_NUMERIC_TAIL = re.compile(r"\.(?:toFixed|toPrecision|toLocaleString|getTime|toISOString)$")
# v15.1: local functions that return HTML, read by a human. Their bodies are
# scanned like any other code; the value is the set of argument positions
# that the function inserts as HTML (those must be safe at the call site).
_HTML_BUILDERS: dict[str, set] = {
    "tjEmpty": set(),                 # thesis.html: escapes icon, title, desc
    "renderThesisCard": set(),        # thesis.html
    "renderDossierContent": set(),    # earnings_queue.html
    "renderScorecardContent": set(),  # earnings_queue.html
    "eqEmptyHtml": {0, 2},            # earnings_queue.html: icon + descHtml raw
    "renderUnavailable": set(),       # scorecard.html
    "_opinionCardHtml": set(),        # committee.html
    "createScoreGauge": set(),        # report_view.html / stocks.html: numbers + theme colours
    "renderScoreChart": set(),        # report_view.html
    "createSparklineSVG": set(),      # index.html / watchlist.html: numeric polyline
    "sigBadge": set(),                # timemachine.html: esc() label, constant class
    "cell": {0, 3},                   # etf-card.js: key goes into data-i18n raw; note is HTML
    "premiumHistCell": set(),         # etf-card.js
    "returnsCell": set(),             # etf-card.js
}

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
    # v15.1: HTML sinks without an HTML literal on the line, multi-line
    # concatenations and .replace() chains, each read by a human
    ('backtest.html', 'baseY'):
        'Number.toFixed(1)',
    ('backtest.html', "bPts.join(' ')"):
        'xy(): coordinates from toFixed()',
    ('backtest.html', "sPts.join(' ')"):
        'xy(): coordinates from toFixed()',
    ('backtest.html', 'svg'):
        'equity SVG built above from numbers and _t() text',
    ('base.html', 'String(str) .replace(/&/g, \'&amp;\') .replace(/</g, \'&lt;\') .replace(/>/g, \'&gt;\') .replace(/"/g, \'&quot;\') .replace(/\'/g, \'&#39;\')'):
        'the escapeHtml / esc helper itself',
    ('base.html', "String(s) .replace(/&/g, '&amp;') .replace(/</g, '&lt;') .replace(/>/g, '&gt;')"):
        'the escapeHtml / esc helper itself',
    ('base.html', 'esc(s) .replace(/\\*\\*(.+?)\\*\\*/g, \'<strong>$1</strong>\') .replace(/`([^`+?)`/g, \'<code class="md-code">$1</code>\''):
        'renderMarkdown inline(): esc() first; regex replacements reuse the escaped text',
    ('base.html', 'renderedBody'):
        'renderReportMarkdown() output (esc() first) from the callers',
    ('compare.html', 'hRow'):
        "header row built from escapeHtml()'d names and catalog text",
    ('earnings_queue.html', "escapeHtml(String(s)).replace(/`([^`+)`/g, '<code>$1</code>'"):
        'richText(): escapeHtml() first; the regex reuses the escaped text',
    ('earnings_queue.html', 'missing'):
        'renderMissingBlock(): escapeHtml()/richText() parts',
    ('earnings_queue.html', "eqEmptyHtml('🗂️', window.t('eq-no-dossier', 'No dossier for {ticker} yet').replace('{ticker}', ticker), reason)"):
        'title is escaped by eqEmptyHtml; reason is richText() or an escapeHtml() string',
    ('earnings_queue.html', "eqEmptyHtml('🗓️', eqt('eq-sc-not-yet', 'Scorecard not available yet'), reason + '<br><br>' + richText(eqfmt('eq-sc-next-step', 'Next step: make sure a pre-event run exists (`augur workflow {ticker}`), then check back after {date}.', {ticker: ticker, date: when})))"):
        'title escaped by eqEmptyHtml; reason is richText() or escapeHtml(); the rest is richText()',
    ('hermes_setup.html', 'unknown'):
        'constant span with i18n catalog text',
    ('index.html', 'svg'):
        'createSparklineSVG(): numeric polyline / gauge SVG built from numbers',
    ('index.html', 'points'):
        'coordinates from toFixed(1)',
    ('index.html', 'arcs'):
        'gauge arcs built from numbers and constant colours',
    ('index.html', 'needle'):
        'gauge needle built from numbers and constant colours',
    ('portfolio.html', 'r.html'):
        'row HTML built above with escapeHtml()',
    ('portfolio.html', 'svg'):
        'pie SVG built from numbers and palette colours',
    ('portfolio.html', 'legend'):
        'legend built with escapeHtml(e.ticker) and toFixed()',
    ('scorecard.html', "escapeHtml(window.t('sc-none-title', 'No scorecard for {ticker} yet')).replace('{ticker}', t)"):
        't is escapeHtml(ticker)',
    ('signals.html', 'origLabel'):
        "the button's own innerHTML saved before the request",
    ('stocks.html', "escapeHtml(_t('an-oracle-msg', 'The council has spoken. {ticker} draws a {signal} omen — score {score}, confidence {conf}. Suggested position size: {pos}.')) .replace(/\\{(ticker|signal|score|conf|pos)\\}/g, function(_, k) { return vals[k]; })"):
        "vals entries are escapeHtml()'d / consScoreText() / toFixed()",
    ('stocks.html', 'oracleMsg'):
        'escapeHtml() template with escaped values, see the .replace entry',
    ('timemachine.html', "notes.join('')"):
        'notes.push() fragments built with esc()',
    ('timemachine.html', "foot.join('')"):
        'foot.push() fragments built with esc()',
    ('timemachine.html', 'head'):
        'table header built with esc()',
    ('timemachine.html', "rows.join('')"):
        'rows built with esc() / sigBadge() / toFixed()',
    ('timemachine.html', 'svg'):
        'price chart SVG from numbers, esc() label',
    ('timemachine.html', 'strip'):
        'strip SVG from numbers, esc() dates and labels',
    ('timemachine.html', 'labels'):
        'axis labels built with esc()',
    ('watchlist.html', 'points'):
        'coordinates from toFixed(1)',
    ('watchlist.html', 'svg'):
        'createSparklineSVG(): numeric polyline',
    ('etf-card.js', "cell('etf-premium', 'Premium / NAV', fmtSigned(ov.premium_pct), navNote)"):
        'navNote built with esc() just above',
    ('evidence-graph.js', 'String(str) .replace(/&/g, \'&amp;\') .replace(/</g, \'&lt;\') .replace(/>/g, \'&gt;\') .replace(/"/g, \'&quot;\') .replace(/\'/g, \'&#39;\')'):
        'the escapeHtml / esc helper itself',
}

_HTML_LITERAL = re.compile(r"""(['"`])[^'"`]*<\s*/?\s*[a-zA-Z][^'"`]*\1|['"`][^'"`]*\b(?:class|style|href|src|onclick|title|data-[\w-]+)=""")
_STRING = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`""")
# v15.1: HTML sinks are scanned even when the line has no HTML-ish literal.
_SINK = re.compile(r"\.(?:inner|outer)HTML\s*\+?=(?!=)|\binsertAdjacentHTML\s*\(|\bdocument\.write(?:ln)?\s*\(")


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
    m_cb = re.match(r"^\s*setTimeout\(\s*function\s*\(\)\s*\{(?P<body>[^{}]*)\}\s*,\s*\d+\s*\)\s*;?\s*$", e)
    if m_cb:  # setTimeout(function() { el.innerHTML = ''; }, 3000)
        for stmt in m_cb.group("body").split(";"):
            _check(stmt, table, prev, out)
        return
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
    m_sink = re.match(r"^(?:[\w$.\[\]]+\.insertAdjacentHTML\(\s*\x00\d+\x00\s*,|document\.write(?:ln)?\()"
                      r"(?P<arg>.*)\)$", e, re.S)
    if m_sink:  # el.insertAdjacentHTML('beforeend', html): the second argument
        e = m_sink.group("arg")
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
    e = e.rstrip(";").strip()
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
    if re.fullmatch(r"[\w$.\[\]()]+\.map\(\s*function\s*\w*\s*\([^)]*\)\s*\{\s*\}\s*\)", e):
        return  # "x.map(function(a) {" opening a multi-line body: its lines are scanned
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


def _close_paren(e: str, open_idx: int):
    """Index just past the parenthesis that closes ``e[open_idx]``."""
    depth = 0
    for i in range(open_idx, len(e)):
        depth += e[i] in "([{"
        depth -= e[i] in ")]}"
        if depth == 0:
            return i + 1
    return None


def _numeric(e: str) -> bool:
    """The whole expression yields a number (v15.1: anchored, see _NUMERIC_FN)."""
    if re.fullmatch(r"[\w$.\[\]()\s]*\.length", e) and _drop_unbalanced(e) == e:
        return True
    if e.endswith(")"):
        # trailing .toFixed(...) etc.: find the call's opening parenthesis
        depth = 0
        for i in range(len(e) - 1, -1, -1):
            depth += e[i] in ")]}"
            depth -= e[i] in "([{"
            if depth == 0:
                if _NUMERIC_TAIL.search(e[:i]):
                    return True
                break
    m = re.match(r"^([\w$.]+)\s*\(", e)
    return bool(m and _NUMERIC_FN.fullmatch(m.group(1)) and _close_paren(e, m.end() - 1) == len(e))


# Methods allowed after an escaping call / i18n lookup: they cannot add markup.
_HARMLESS_METHODS = {"trim", "trimStart", "trimEnd", "toUpperCase", "toLowerCase",
                     "slice", "substring", "substr", "toString", "padStart", "padEnd",
                     "join"}


def _safe_chain(rest: str) -> bool:
    """``.replace(a, safe)`` / harmless methods after a safe value (v15.1).

    ``t('k').replace('{name}', p.name)`` used to pass because the expression
    *started* with a safe call; the replacement value must be safe too.
    """
    rest = rest.strip()
    while rest:
        m = re.match(r"^\.\s*(\w+)\s*", rest)
        if not m:
            return False
        name, i = m.group(1), m.end()
        if i >= len(rest) or rest[i] != "(":
            return name == "length" and not rest[i:].strip()
        end = _close_paren(rest, i)
        if end is None:
            return False
        args = _top_level_split(rest[i + 1:end - 1], ",")
        if name in ("replace", "replaceAll"):
            if len(args) != 2:
                return False
            if not all(_is_safe(op.strip(), False) for op in _top_level_split(args[1], "+")):
                return False
        elif name not in _HARMLESS_METHODS:
            return False
        rest = rest[end:].strip()
    return True


def _builder_call_safe(e: str) -> bool:
    m = re.fullmatch(r"[\w$.\[\]]+\.map\(\s*(\w+)\s*\)\.join\(\s*''\s*\)", e)
    if m:  # rows.map(renderThesisCard).join('')
        return _HTML_BUILDERS.get(m.group(1)) == set()
    m = re.match(r"^(\w+)\s*\(", e)
    if not m or m.group(1) not in _HTML_BUILDERS or _close_paren(e, m.end() - 1) != len(e):
        return False
    args = _top_level_split(e[m.end():-1], ",")
    return all(_is_safe(op.strip(), False)
               for i in _HTML_BUILDERS[m.group(1)] if i < len(args)
               for op in _top_level_split(args[i], "+"))


def _is_safe(expr: str, in_handler: bool) -> bool:
    e = expr.strip()
    if not e or e in ("''", "\"\""):
        return True
    if re.fullmatch(r"-?\d+(\.\d+)?|true|false|null|undefined", e):
        return True
    if re.fullmatch(r"[\w.\s]+(?:[-*/%][\w.\s]+)+", e):
        return True  # arithmetic (a - b, w * 2): yields a number
    if re.match(r"^_?jsArg\s*\(", e) and _close_paren(e, e.index("(")) == len(e):
        return True
    if re.match(r"^document\.(?:getElementById|querySelector)", e):
        return True  # DOM lookups
    if e.startswith("."):  # method chain continued from the line above
        return _safe_chain(e)
    if _numeric(e) or _SAFE_IDENT.match(e):
        return True
    if in_handler:
        return False
    if _builder_call_safe(e):
        return True
    m = _SAFE_CALL.match(e)
    if m:
        end = _close_paren(e, m.end() - 1)
        return end is not None and _safe_chain(e[end:])
    return False


def _in_handler(prefix: str) -> bool:
    """True if the literal before the expression opens an inline on*= handler."""
    m = list(re.finditer(r"\bon[a-z]+\s*=\s*\\?[\"']", prefix))
    if not m:
        return False
    tail = prefix[m[-1].end():]
    return '"' not in tail.replace('\\"', "")


def _strip_comment(line: str) -> str:
    masked, table = _mask_strings(line)
    masked = re.sub(r"(?<![:\\])//.*$", "", masked)
    return _PH.sub(lambda m: table[int(m.group(1))], masked)


def _logical_lines(numbered):
    """Join lines of one concatenation (v15.1).

    A line ending in ``+`` and a line starting with ``+``, ``.``, ``?`` or
    ``:`` continue the previous expression, so ``'<div>' +\n  name +\n
    '</div>'`` is checked as one expression instead of only the line that
    happens to hold the HTML literal.
    """
    group, first = [], None
    for no, line in numbered:
        if line.strip().startswith("//"):
            continue
        code = _strip_comment(line).rstrip()
        if group and not (group[-1].endswith("+") or re.match(r"^\s*[+.?:](?![.:])", code)):
            yield first, " ".join(group)
            group = []
        if not group:
            first = no
        group.append(code.strip())
    if group:
        yield first, " ".join(group)


def scan_js(name: str, numbered_lines):
    """Problems in JS source lines (``(lineno, line)`` pairs or plain lines)."""
    numbered = [ln if isinstance(ln, tuple) else (i, ln)
                for i, ln in enumerate(numbered_lines, 1)]
    problems = []
    for no, line in _logical_lines(numbered):
        if not (_HTML_LITERAL.search(line) or _SINK.search(line)):
            continue
        for expr in _line_problems(line):
            if (name, expr.replace("[handler] ", "")) in ALLOWLIST:
                continue
            problems.append(f"{name}:{no}: {expr}")
    return problems


def _all_exprs(name: str, numbered):
    for _no, line in _logical_lines(numbered):
        if _HTML_LITERAL.search(line) or _SINK.search(line):
            for expr in _line_problems(line):
                yield expr.replace("[handler] ", "")


def find_unescaped():
    problems = []
    for path in _source_files():
        problems.extend(scan_js(path.name, list(_js_lines(path))))
    return problems


def test_no_unescaped_interpolation_in_html_strings():
    problems = find_unescaped()
    assert not problems, "Unescaped interpolation into HTML:\n" + "\n".join(problems)


def test_allowlist_entries_still_exist():
    seen = set()
    for path in _source_files():
        for expr in _all_exprs(path.name, list(_js_lines(path))):
            seen.add((path.name, expr))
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
