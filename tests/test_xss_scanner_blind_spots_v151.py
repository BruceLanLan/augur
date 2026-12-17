# -*- coding: utf-8 -*-
"""v15.1: the static XSS sweep (tests/test_dashboard_xss_sweep.py) must catch
the patterns it used to miss. Each snippet below is a sink the old scanner
waved through; each "ok" snippet must stay quiet."""

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "xss_sweep", Path(__file__).with_name("test_dashboard_xss_sweep.py"))
sweep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sweep)


def _scan(snippet: str):
    return sweep.scan_js("fixture.js", snippet.splitlines())


@pytest.mark.parametrize("snippet", [
    # pre-filter: a sink without an HTML literal on the line
    "el.innerHTML = data.message;",
    "el.innerHTML += item.name;",
    "box.insertAdjacentHTML('beforeend', row.title);",
    # t(...).replace(...) with raw data as the replacement
    "el.innerHTML = '<p>' + _t('k').replace('{name}', p.name) + '</p>';",
    "html += '<b>' + escapeHtml(a).replace('{x}', b.raw) + '</b>';",
    # chained .replace continued on its own line
    "html += '<b>' + _t('k')\n    .replace('{n}', user.name) + '</b>';",
    # multi-line concatenation: data on a line without HTML
    "html += '<div class=\"x\">' +\n    item.title +\n    '</div>';",
    "var html = '<li>' +\n    escapeHtml(a) + ' ' + b.label\n    + '</li>';",
    # _NUMERIC name heuristic no longer matches anywhere in the expression
    "html += '<td>' + pick(row.name, fmtPct(1)) + '</td>';",
    "html += '<td>' + row.name.slice(0, x.length) + '</td>';",
    "html += '<td>' + userIcon + iconFor(x) + '</td>';",
    "html += '<td>' + labelFor(Math.max(1, 2), row.name) + '</td>';",
    # fmt() in timemachine.html interpolates text; it is not a number formatter
    "html += '<td>' + fmt(_t('k'), {n: row.name}) + '</td>';",
    "html += '<td>' + rowClass(row.name) + '</td>';",
    # signalText() is raw text (signalLabel() is the escaped one)
    "html += '<span>' + signalText(s) + '</span>';",
])
def test_blind_spot_now_flagged(snippet):
    assert _scan(snippet), snippet


@pytest.mark.parametrize("snippet", [
    "el.innerHTML = '';",
    "el.innerHTML = escapeHtml(data.message);",
    "el.innerHTML = '<p>' + _t('k').replace('{n}', escapeHtml(p.name)) + '</p>';",
    "el.innerHTML = '<p>' + _t('k').replace('{n}', count) + '</p>';",
    "el.innerHTML = '<p>' + _t('k').replace('{n}', x.toFixed(1)) + '</p>';",
    "html += '<b>' + escapeHtml(a).replace(/\\n/g, '<br>') + '</b>';",
    "html += '<div>' +\n    escapeHtml(item.title) +\n    '</div>';",
    "html += '<td>' + fmtPct(row.pct) + '</td>';",
    "html += '<td>' + row.items.length + '</td>';",
    "html += '<td>' + (row.v * 100).toFixed(1) + '%</td>';",
    "html += '<td>' + Math.round(row.v) + '</td>';",
    "html += '<span>' + signalLabel(s) + '</span>';",
    "box.insertAdjacentHTML('beforeend', '<b>' + escapeHtml(x) + '</b>');",
    "text.textContent = _t('k').replace('{n}', user.name);",
])
def test_safe_patterns_stay_quiet(snippet):
    assert not _scan(snippet), (snippet, _scan(snippet))
