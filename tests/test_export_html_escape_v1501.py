# -*- coding: utf-8 -*-
"""v15.0.1: /api/export's PDF HTML escapes the request's title, headers,
cells and params (weasyprint would fetch an injected <img src=file://...>)."""

import builtins

from fastapi.testclient import TestClient

from dashboard.routes.valuation import ExportRequest, _build_export_html

EVIL = '<img src="file:///etc/passwd">'


def test_export_html_escapes_request_values():
    body = ExportRequest(format="pdf", title=EVIL, headers=[EVIL, "3%"],
                         rows=[[EVIL, 1.5, None]], params={EVIL: EVIL})
    html = _build_export_html(body)
    assert "<img" not in html
    assert html.count("&lt;img src=&quot;file:///etc/passwd&quot;&gt;") == 6  # title, h1, th, td, key, value
    assert "<td>N/A</td>" in html and "<td>1.5</td>" in html


def test_pdf_export_without_weasyprint_is_501(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "weasyprint":
            raise ImportError("no weasyprint")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    from dashboard.app import app
    r = TestClient(app).post("/api/export", json={"format": "pdf", "title": "t", "headers": [], "rows": []})
    assert r.status_code == 501
    assert "weasyprint" in r.json()["detail"]
