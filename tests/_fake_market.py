# -*- coding: utf-8 -*-
"""Hermetic market data for surface tests (v14.5.2).

Since v14.5.2 a context without data runs no persona, so tests that need
persona readings must supply data instead of relying on a failed fetch.
"""

import augur.data as augur_data

EQUITY = {"price": 210.0, "pe": 30.0, "pb": 40.0, "roe": 1.5, "gross_margins": 0.46,
          "operating_margins": 0.30, "revenue_growth": 0.06, "market_cap": 3200.0,
          "fcf": 100.0, "debt_ratio": 0.3, "sma20": 205.0, "sma50": 200.0, "rsi": 58.0,
          "sector": "Technology", "industry": "Consumer Electronics"}


class FakeProvider:
    """Answers every ticker with the same equity fundamentals."""

    name = "mock_api"

    def __init__(self, fields=None):
        self.fields = dict(fields or EQUITY)
        self.seen = []

    def fetch(self, ticker):
        self.seen.append(ticker)
        return {"data_source": self.name, **self.fields}


def use_fake_market(monkeypatch, fields=None) -> FakeProvider:
    """Route ``augur.data`` to a single fake provider (cache cleared)."""
    provider = FakeProvider(fields)
    monkeypatch.setattr(augur_data, "_get_providers", lambda: [provider])
    # A private cache for this test: fake contexts never leak to later tests.
    monkeypatch.setattr(augur_data, "_cache", {})
    return provider
