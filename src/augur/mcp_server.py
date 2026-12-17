# -*- coding: utf-8 -*-
"""
augur.mcp_server - MCP Server for Augur (stdio mode)

Provides 13 tools (stdio; no HTTP auth — runs locally beside the analyst):
  - augur_analyze
  - augur_consensus
  - augur_committee
  - augur_debate
  - augur_fetch
  - augur_sentiment
  - augur_list_personas
  - augur_configure
  - augur_create_persona
  - augur_workflow
  - augur_workspace_get
  - augur_workspace_set
  - augur_workspace_profiles

MCP tools do not use AUGUR_API_TOKEN (that applies to the Dashboard/REST API only).
Live market data requires optional deps (`pip install 'augur-agents[data]'`) and,
for premium sources, env keys such as FINNHUB_API_KEY / ALPHAVANTAGE_API_KEY.
Without them, augur_fetch / auto-fetch falls back to yfinance or returns a clear error.
"""

import json
import logging
import re
from typing import Optional
from augur.cli_format import ljust_display, plural
from augur.consensus_display import not_applicable_text, score_fixed, score_text
from augur.persona_names import name_of

logger = logging.getLogger(__name__)

# Ticker validation pattern: 1-15 alphanumeric chars, dots, or hyphens
_TICKER_PATTERN = re.compile(r'^\^?[A-Za-z0-9.\-]{1,15}$')
_PERSONA_ID_PATTERN = re.compile(r'^[A-Za-z0-9_\-]{1,64}$')
_MODEL_NAME_PATTERN = re.compile(r'^[A-Za-z0-9._\-+:/]{1,128}$')


def _validate_ticker(ticker: str) -> Optional[str]:
    """Validate ticker format. Returns error message string if invalid, None if valid."""
    if not ticker or not _TICKER_PATTERN.match(ticker):
        return "Error: Invalid ticker format. Use 1-15 alphanumeric characters, dots, or hyphens."
    return None


def _validate_persona_id(persona_id: str) -> Optional[str]:
    """Validate persona_id for configure/create tools."""
    if not isinstance(persona_id, str) or not persona_id:
        return "Error: persona_id must be a non-empty string"
    if not _PERSONA_ID_PATTERN.match(persona_id):
        return (
            "Error: Invalid persona_id format. "
            "Use 1-64 alphanumeric characters, underscores, or hyphens."
        )
    return None


def _validate_model_name(model: str) -> Optional[str]:
    """Validate model name for configure tool."""
    if not isinstance(model, str) or not model:
        return "Error: model must be a non-empty string"
    if len(model) > 128:
        return "Error: model name too long (max 128 characters)"
    if not _MODEL_NAME_PATTERN.match(model):
        return (
            "Error: Invalid model format. "
            "Use alphanumeric characters, dots, hyphens, underscores, colons, or slashes."
        )
    return None


def _run_workflow_tool(
    ticker: str,
    steps: str = "",
    agents: str = "",
    question: str = "",
    lang: str = "",
) -> str:
    """Execute augur_workflow MCP tool logic (testable without FastMCP)."""
    err = _validate_ticker(ticker)
    if err:
        return err
    try:
        from augur.workflow import run_workflow, VALID_STEPS
        result = run_workflow(ticker, steps=steps, agents=agents, question=question,
                              lang=lang)
        summary = result.get("summary", "")
        ran = ", ".join(result.get("steps", []))
        # Canonical symbol (600519 -> 600519.SS). The summary already ends
        # with the provenance block; it used to be printed twice (v15).
        shown = result.get("ticker") or ticker.upper()
        header = f"Workflow complete ({ran}) for {shown}\n\n"
        return header + summary if summary else header + str(result)
    except ValueError as e:
        msg = str(e)
        if "Valid" not in msg:
            msg += f"\nValid steps: {', '.join(VALID_STEPS)}"
        return f"Error: {msg}"
    except Exception as e:
        return f"Workflow failed for {ticker}: {e}"


def _format_workspace(name: str, cfg: dict, active_name: str) -> list:
    lines = [
        f"Profile: {name}" + (" (active)" if name == active_name else ""),
        f"  Layout preset:     {cfg.get('layout_preset', 'analyst')}",
        f"  Default page:      {cfg.get('default_page', '/')}",
        f"  Default ticker:    {cfg.get('default_ticker') or '(none)'}",
        f"  Show ticker tape:  {cfg.get('show_ticker_tape', True)}",
        f"  Committee preset:  {cfg.get('committee_preset', 'all')}",
        f"  Hidden nav:        {', '.join(cfg.get('hidden_nav', [])) or '(none)'}",
        f"  Enabled personas:  {', '.join(cfg.get('enabled_personas', [])) or '(all)'}",
    ]
    return lines


def _run_workspace_get_tool(profile: str = "") -> str:
    """Execute augur_workspace_get MCP tool logic (testable without FastMCP)."""
    from augur.workspace import get_workspace_state, list_profiles

    state = get_workspace_state()
    active = state["active_profile"]

    if profile.strip():
        slug = profile.strip().lower()
        cfg = state["profiles"].get(slug)
        if cfg is None:
            names = ", ".join(p["name"] for p in list_profiles())
            return f"Error: profile '{profile}' not found. Available: {names}"
        lines = _format_workspace(slug, cfg, active)
    else:
        lines = _format_workspace(active, state["profiles"][active], active)

    other_names = [n for n in sorted(state["profiles"]) if n != (profile.strip().lower() or active)]
    if other_names:
        lines.append(f"\nOther profiles: {', '.join(other_names)}")
    return "\n".join(lines)


def _run_workspace_set_tool(
    profile: str = "",
    layout_preset: str = "",
    default_page: str = "",
    default_ticker: str = "",
    show_ticker_tape: Optional[bool] = None,
    committee_preset: str = "",
    hidden_nav: str = "",
    enabled_personas: str = "",
) -> str:
    """Execute augur_workspace_set MCP tool logic (testable without FastMCP).

    Only fields explicitly provided are changed; everything else in the target
    profile is left untouched. Pass the literal value "none" to hidden_nav or
    enabled_personas to clear that list.
    """
    from augur.workspace import get_workspace_state, save_profile, save_workspace, normalize_profile_name

    state = get_workspace_state()
    active = state["active_profile"]
    target = normalize_profile_name(profile) if profile.strip() else active
    if target is None:
        return f"Error: invalid profile name '{profile}'"
    if target not in state["profiles"]:
        return f"Error: profile '{profile}' not found. Use augur_workspace_profiles to list or create profiles."

    merged = dict(state["profiles"][target])
    if layout_preset.strip():
        merged["layout_preset"] = layout_preset.strip()
    if default_page.strip():
        merged["default_page"] = default_page.strip()
    if default_ticker.strip():
        merged["default_ticker"] = default_ticker.strip()
    if show_ticker_tape is not None:
        merged["show_ticker_tape"] = show_ticker_tape
    if committee_preset.strip():
        merged["committee_preset"] = committee_preset.strip()
    if hidden_nav.strip():
        merged["hidden_nav"] = [] if hidden_nav.strip().lower() == "none" else [
            x.strip() for x in hidden_nav.split(",") if x.strip()
        ]
    if enabled_personas.strip():
        merged["enabled_personas"] = [] if enabled_personas.strip().lower() == "none" else [
            x.strip() for x in enabled_personas.split(",") if x.strip()
        ]

    requested = {k: v for k, v in merged.items() if state["profiles"][target].get(k) != v}
    try:
        if target == active:
            saved = save_workspace(merged)
        else:
            saved = save_profile(target, merged)
    except ValueError as e:
        return f"Error: {e}"

    # save_* drops values it does not accept: say which instead of "Saved."
    rejected = []
    for key, want in requested.items():
        got = saved.get(key)
        if isinstance(want, list) and isinstance(got, list):
            dropped = [x for x in want if x not in got]
            if dropped:
                rejected.append(f"{key}: {', '.join(map(str, dropped))}")
        elif got != want:
            rejected.append(f"{key}: {want}")
    head = "Saved."
    if rejected:
        head = ("Saved, but these values were rejected (unknown or invalid) and not applied: "
                + "; ".join(rejected))
    return head + "\n" + "\n".join(_format_workspace(target, saved, active))


def _run_workspace_profiles_tool(
    action: str = "list",
    name: str = "",
    copy_from: str = "",
) -> str:
    """Execute augur_workspace_profiles MCP tool logic (testable without FastMCP)."""
    from augur.workspace import (
        get_workspace_state, list_profiles, create_profile, delete_profile, set_active_profile,
    )

    action = (action or "").strip().lower()
    if action == "list":
        state = get_workspace_state()
        lines = [f"Workspace profiles (active: {state['active_profile']}):"]
        for p in list_profiles():
            marker = " *" if p["active"] else ""
            lines.append(f"  {p['name']}{marker} — preset={p['layout_preset']}, page={p['default_page']}")
        return "\n".join(lines)

    if action not in ("create", "delete", "switch"):
        return "Error: action must be one of: list, create, delete, switch"
    if not name.strip():
        return "Error: 'name' is required for action=create/delete/switch"

    try:
        if action == "create":
            cfg = create_profile(name, copy_from=copy_from.strip() or None)
            active = get_workspace_state()["active_profile"]
            return "Created.\n" + "\n".join(_format_workspace(name.strip().lower(), cfg, active))
        elif action == "delete":
            delete_profile(name)
            return f"Deleted profile '{name.strip().lower()}'."
        elif action == "switch":
            cfg = set_active_profile(name)
            return "Switched.\n" + "\n".join(_format_workspace(name.strip().lower(), cfg, name.strip().lower()))
        else:
            return "Error: action must be one of: list, create, delete, switch"
    except ValueError as e:
        return f"Error: {e}"


def _run_decision_resource(decision_id: str) -> str:
    """Execute augur://decisions/{decision_id} resource logic (testable without FastMCP)."""
    from dataclasses import asdict

    from augur.thesis import DecisionLog

    decision = DecisionLog().get(decision_id)
    if decision is None:
        return json.dumps({"error": "decision not found", "decision_id": decision_id})
    return json.dumps(asdict(decision), indent=2, ensure_ascii=False)


def _metrics_error(values) -> Optional[str]:
    """MCP error text for unusable manual metrics (NaN / inf / negative
    price, P/E ...), the REST API's rule; None when they are fine."""
    import math

    from augur.context_builder import manual_metrics_error
    bad = manual_metrics_error(values)
    if not bad:
        # MCP-only technical inputs: finite, not negative, RSI within 0-100.
        for name in ("rsi", "volatility_20d", "short_interest", "volume"):
            value = values.get(name)
            if value is None or isinstance(value, bool):
                continue
            try:
                num = float(value)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(num):
                bad = f"{name} must be a finite number"
            elif num < 0 or (name == "rsi" and num > 100):
                bad = f"{name} must be between 0 and 100" if name == "rsi" else f"{name} must not be negative"
            if bad:
                break
    return f"Error: Invalid metric: {bad}" if bad else None


def _has_manual_metrics(pe=0, pb=0, roe=0, gross_margins=0, revenue_growth=0,
                        debt_ratio=0, fcf=0, market_cap=0, price=0) -> bool:
    """True when the caller passed any manual metric (non-zero).

    v15.1: ``debt_ratio`` and ``fcf`` count too; given alone they used to be
    dropped in favour of a live fetch."""
    return any([pe, pb, roe, gross_margins, revenue_growth, debt_ratio, fcf, market_cap, price])


def _build_context(ticker: str, pe: float = 0, pb: float = 0, roe: float = 0,
                   gross_margins: float = 0, revenue_growth: float = 0,
                   debt_ratio: float = 0, fcf: float = 0, market_cap: float = 0,
                   price: float = 0, institutional_ownership: float = 0,
                   insider_ownership: float = 0, rsi: float = 50,
                   volatility_20d: float = 0, short_interest: float = 0,
                   volume: float = 0, sector: str = "", industry: str = "",
                   auto_fetch: bool = True, asset_type: str = "", lang: str = ""):
    """Build a MarketContext from parameters, with optional auto-fetch from yfinance.

    ``asset_type`` ("equity" | "etf" | "fund" | "index" | "crypto"; empty =
    auto) marks a manual context as a non-company so company-rule personas
    abstain. On an auto-fetched
    context an explicit value overrides the detected type.
    """
    from augur.i18n import resolve_lang
    from augur.personas.base import MarketContext

    asset_type = (asset_type or "").strip().lower()

    # Auto-fetch if no core metrics provided
    has_metrics = _has_manual_metrics(pe, pb, roe, gross_margins, revenue_growth,
                                      debt_ratio, fcf, market_cap, price)
    if not has_metrics and auto_fetch:
        # One context builder (v14.5.2): a fetch that raises is tagged
        # data_source="none"; the copy is per call (shared fetch cache).
        from augur.context_builder import fetch_or_no_data
        ctx = fetch_or_no_data(ticker, lang)
        if asset_type:
            ctx.asset_type = asset_type
        return ctx

    from augur.consensus_display import canonical_ticker
    from augur.datasources.fund_profile import asset_type_for
    ticker = canonical_ticker(ticker)
    return MarketContext(
        lang=resolve_lang(lang),
        # v15.0.1: the ticker decides when not given (^GSPC is an index,
        # BTC-USD crypto, 510300.SS an ETF); was always "equity"
        asset_type=asset_type or asset_type_for(ticker),
        ticker=ticker,
        pe=pe, pb=pb, roe=roe,
        gross_margins=gross_margins,
        revenue_growth=revenue_growth,
        debt_ratio=debt_ratio,
        fcf=fcf,
        market_cap=market_cap,
        price=price,
        # 0 = not given (the tool default): unknown, not "0% owned"
        institutional_ownership=institutional_ownership or None,
        insider_ownership=insider_ownership or None,
        rsi=rsi,
        volatility_20d=volatility_20d,
        short_interest=short_interest,
        volume=volume,
        sector=sector,
        industry=industry,
    )


_ASSET_TYPES = ("", "equity", "etf", "fund", "index", "crypto")


def _validate_asset_type(asset_type: str) -> Optional[str]:
    if (asset_type or "").strip().lower() not in _ASSET_TYPES:
        return "Error: asset_type must be one of: equity, etf, fund, index, crypto (or empty for auto)"
    return None


def _non_company_kind(ctx, meta) -> str:
    """``"crypto"``, ``"index"`` or ``"fund"`` for the wording of a
    non-company consensus (v15.0.1: an index is not called a fund)."""
    from augur.etf import is_crypto, is_index

    asset_class = (meta.get("fund_basis") or {}).get("asset_class")
    if is_crypto(ctx) or asset_class == "crypto":
        return "crypto"
    if is_index(ctx) or asset_class == "index":
        return "index"
    return "fund"


def _fund_consensus_text(ticker: str, ctx, results, consensus, source: str, freshness: str) -> str:
    """MCP text for a fund consensus: ETF profile, health check, applicable personas."""
    from augur.etf import MIN_APPLICABLE_FOR_CONSENSUS, etf_overview_lines

    meta = consensus.metadata or {}
    # v15: crypto and indices take the fund path (company rules abstain) but
    # are not funds.
    kind = _non_company_kind(ctx, meta)
    kinds = {"crypto": "crypto", "index": "indices"}.get(kind, "funds")
    from augur.consensus_display import split_abstained

    no_rules, no_data = split_abstained(results)
    abstained = no_rules + no_data
    applicable = {aid: r for aid, r in results.items() if aid not in abstained}
    lines = [f"Consensus for {ticker} ({str(ctx.asset_type).upper()}):"]
    if meta.get("consensus_withheld"):
        lines.append("  Signal: WITHHELD (no consensus signal)")
        why = f"{len(no_rules)} have rules that do not apply to {kinds}"
        if no_data:
            why += f", {len(no_data)} abstained because {kind} technicals are missing"
        lines.append(f"  Reason: only {len(applicable)} of {len(results)} personas gave a {kind} "
                     f"reading (at least {MIN_APPLICABLE_FOR_CONSENSUS} are needed); {why}")
    else:
        lines.append(f"  Signal: {consensus.signal.value.upper()}")
        lines.append(f"  Score: {score_text(consensus.score, consensus.signal)}/10")
        lines.append(f"  Confidence: {consensus.confidence:.0%}")
        lines.append(f"  Basis: {kind} consensus of {len(applicable)} personas' technical/market "
                     "readings; no company fundamentals, not recorded for learning")
    lines.append(f"  Position Size: n/a ({kind})")
    lines.append(f"  Source: {source}  Freshness: {freshness}")
    if kind == "fund":
        lines.extend("  " + ln for ln in etf_overview_lines(ctx))
    lines.append(f"  Applicable personas ({len(applicable)}):")
    for r in applicable.values():
        lines.append(f"    {ljust_display(name_of(r, ctx.lang), 20)} | {r.signal.value:8s} | {score_fixed(r.score)}/10")
    if no_rules:
        lines.append(f"  Abstained ({len(no_rules)}, rules not applicable to {kinds}): {', '.join(no_rules)}")
    if no_data:
        lines.append(f"  Abstained ({len(no_data)}, {kind} technicals missing): {', '.join(no_data)}")
    return "\n".join(lines)


def _configure_deprecated_message() -> str:
    return (
        "augur_configure is deprecated: Augur does not call models; this setting has no effect. "
        "Persona scores come from deterministic rules. The MCP host you are using is the "
        "language model that interprets them. Nothing was saved."
    )


def _no_data_text(ctx) -> Optional[str]:
    """MCP answer when no market data could be fetched; None when there is data.

    v14.5: the tools used to return a full analysis scored on all-zero
    metrics. They now say so and give no verdict.
    """
    from augur.consensus_display import context_lacks_analysis_data
    if not context_lacks_analysis_data(ctx):
        return None
    from augur.cli_helpers import no_data_lines
    return "\n".join(no_data_lines(ctx) + [
        "  Signal: WITHHELD (no data) -- no consensus, no position (withheld_code: no_data)"])


def _fetch_text(ctx) -> str:
    """augur_fetch text: ETF profile for funds; USD amounts with currency labels."""
    from augur.cli_helpers import amount_currency, format_amount_bn, trading_currency
    from augur.consensus_display import MISSING_TEXT, field_missing, fmt_field
    from augur.etf import etf_overview_lines, is_fund

    def _amt(name, ccy, decimals):
        if field_missing(ctx, name):
            return MISSING_TEXT
        return format_amount_bn(getattr(ctx, name), ccy, decimals)

    ccy = trading_currency(ctx)
    price = f"{ctx.price:.2f}" + (f" {ccy}" if ccy else "")
    source = getattr(ctx, "data_source", None) or "yfinance"
    lines = [f"Market data for {ctx.ticker} (via {source}):",
             f"  Price:        {price}"]
    if is_fund(ctx):
        lines.append(f"  Type:         {str(ctx.asset_type).upper()}")
        lines.extend("  " + ln for ln in etf_overview_lines(ctx))
        lines += [
            f"  RSI:          {ctx.rsi:.0f}",
            f"  Beta:         {fmt_field(ctx, 'beta_1y')}",
        ]
        return "\n".join(lines)
    mcap_ccy = amount_currency(ctx, "market")
    fin_ccy = amount_currency(ctx, "financial")
    mcap_label = "Market Cap:" if mcap_ccy == "USD" else f"Market Cap ({mcap_ccy}):"
    fcf_label = "FCF:" if fin_ccy == "USD" else f"FCF ({fin_ccy}):"
    lines += [
        f"  PE:           {fmt_field(ctx, 'pe', '{:.1f}')}",
        f"  PB:           {fmt_field(ctx, 'pb')}",
        f"  {mcap_label:<13s} {_amt('market_cap', mcap_ccy, 0)}",
        f"  ROE:          {fmt_field(ctx, 'roe', '{:.1%}')}",
        f"  Gross Margin: {fmt_field(ctx, 'gross_margins', '{:.1%}')}",
        f"  Op. Margin:   {fmt_field(ctx, 'operating_margins', '{:.1%}')}",
        f"  Rev Growth:   {fmt_field(ctx, 'revenue_growth', '{:.1%}')}",
        f"  Debt Ratio:   {fmt_field(ctx, 'debt_ratio', '{:.1%}')}",
        f"  {fcf_label:<13s} {_amt('fcf', fin_ccy, 1)}",
        f"  RSI:          {ctx.rsi:.0f}",
        f"  Beta:         {fmt_field(ctx, 'beta_1y')}",
        f"  Sector:       {ctx.sector}",
        f"  Industry:     {ctx.industry}",
    ]
    return "\n".join(lines)


_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _timemachine_tool(ticker: str, date: str, compare: str = "", benchmark: str = "",
                      lang: str = "", structured: bool = False) -> str:
    """``augur_timemachine``: same text as ``augur timemachine``; JSON
    (schema augur.timemachine/1) with ``structured=True``."""
    from augur.i18n import resolve_lang
    from augur.timemachine import TimeMachineError, render_text, require_data_extra, timemachine

    err = _validate_ticker(ticker) or (benchmark and _validate_ticker(benchmark))
    if err:
        return err
    for value in (date, compare):
        if value and not _DATE_PATTERN.match(value):
            return "Error: Invalid date format. Use YYYY-MM-DD."
    if not date:
        return "Error: date is required (YYYY-MM-DD)."
    lang = resolve_lang(lang or None)
    try:
        require_data_extra()
        result = timemachine(ticker, date, compare or None, benchmark=benchmark, lang=lang)
    except TimeMachineError as exc:
        return "Error: " + exc.localized(lang)
    if structured:
        return json.dumps(result, ensure_ascii=False, indent=2, default=str)
    return render_text(result, lang)


def _run_skill_tool(skill_id: str, ticker: str, inputs_json: str = "") -> str:
    """Execute augur_run_skill MCP tool logic (testable without an MCP runtime)."""
    import dataclasses

    from augur.skills.permissions import SkillPermissionError
    from augur.skills.runner import SkillNotRunnable, run_skill

    err = _validate_ticker(ticker)
    if err:
        return json.dumps({"error": err})
    try:
        extra = json.loads(inputs_json) if inputs_json.strip() else {}
        if not isinstance(extra, dict):
            raise ValueError("inputs_json must be a JSON object")
        result = run_skill(skill_id, {**extra, "ticker": ticker})
    except (SkillNotRunnable, SkillPermissionError, ValueError) as e:
        return json.dumps({"error": str(e)})
    return json.dumps(dataclasses.asdict(result), ensure_ascii=False, default=str)


def create_server():
    """Create and configure the MCP server."""
    try:
        # mcp 2.x renamed FastMCP -> MCPServer. Everything this module uses
        # (keyword ``instructions``, tool/resource/prompt decorators, stdio
        # ``run``) is source-compatible across both majors.
        from mcp.server.mcpserver import MCPServer as _Server
    except ImportError:
        try:
            from mcp.server.fastmcp import FastMCP as _Server
        except ImportError:
            raise ImportError(
                "The 'mcp' package is required for the MCP server. "
                "Install it with: pip install 'augur-agents[mcp]' (requires Python 3.10+)"
            )

    from augur import __version__ as _augur_version

    def _make_server(**kw):
        # serverInfo.version was '' (v15.0.1). mcp 2.x takes ``version``;
        # mcp 1.x FastMCP may reject it or ignore it as an unknown setting,
        # so the low-level server's version is also set directly.
        try:
            server = _Server("augur", version=_augur_version, **kw)
        except TypeError:
            server = _Server("augur", **kw)
        for attr in ("_mcp_server", "_lowlevel_server"):
            low = getattr(server, attr, None)
            if low is not None and hasattr(low, "version") and not low.version:
                try:
                    low.version = _augur_version
                except Exception:  # pragma: no cover - read-only attribute
                    pass
        return server

    mcp = _make_server(
        instructions=(
            "Multi-agent investment analysis with 18 investor personas. "
            "Tools: analyze, consensus, committee, debate, fetch, sentiment, list_personas, "
            "configure, create_persona, workflow, workspace_get, workspace_set, workspace_profiles, "
            "timemachine (today's rules on the data known on a past date, with what happened next). "
            "Use workspace_get/workspace_profiles to read the user's Dashboard layout and enabled "
            "personas before analyzing, so this agent stays consistent with their terminal setup. "
            "Omit financial metrics to auto-fetch via yfinance; install augur-agents[data] if fetch fails."
        ),
    )

    @mcp.tool()
    def augur_analyze(ticker: str, persona: Optional[str] = None, pe: float = 0,
                      pb: float = 0, roe: float = 0, gross_margins: float = 0,
                      revenue_growth: float = 0, debt_ratio: float = 0,
                      fcf: float = 0, market_cap: float = 0, price: float = 0,
                      institutional_ownership: float = 0, insider_ownership: float = 0,
                      rsi: float = 50, sector: str = "", industry: str = "",
                      asset_type: str = "", lang: str = "") -> str:
        """Analyze a ticker with one or all agents. Auto-fetches live data if no metrics given.

        Args:
            ticker: Stock ticker symbol (e.g. AAPL, NVDA, 0700.HK)
            persona: Optional specific persona ID (e.g. buffett, graham). If None, uses all agents.
            pe: PE ratio
            pb: PB ratio
            roe: Return on equity (decimal, e.g. 0.15 for 15%)
            gross_margins: Gross margins (decimal, e.g. 0.45 for 45%)
            revenue_growth: Revenue growth rate (decimal)
            debt_ratio: Debt ratio as fraction of total assets (decimal, e.g. 0.35 for 35%)
            fcf: Free cash flow in billions USD
            market_cap: Market cap in billions USD
            price: Current stock price
            institutional_ownership: Institutional ownership percentage (0-100)
            insider_ownership: Insider ownership percentage (0-100)
            rsi: RSI indicator (default 50 = neutral)
            sector: Sector name (e.g. Technology)
            industry: Industry name
            asset_type: "equity", "etf", "fund", "index" or "crypto" (empty = auto). Company-rule
                personas abstain on funds.
            lang: Language of the analysis text, "zh" or "en" (empty = AUGUR_LANG, else zh)
        """
        from augur.registry import AgentRegistry

        err = (_validate_ticker(ticker) or _validate_asset_type(asset_type)
               or _metrics_error(locals()))
        if err:
            return err

        has_metrics = _has_manual_metrics(pe, pb, roe, gross_margins, revenue_growth,
                                          debt_ratio, fcf, market_cap, price)
        ctx = _build_context(ticker, pe, pb, roe, gross_margins, revenue_growth, debt_ratio,
                             fcf, market_cap, price, institutional_ownership, insider_ownership,
                             rsi, sector=sector, industry=industry, asset_type=asset_type,
                             lang=lang)
        no_data = _no_data_text(ctx)
        if no_data:
            return no_data
        registry = AgentRegistry()

        source = "demo" if has_metrics else "live"
        freshness = "fresh" if not has_metrics else "unknown"

        from augur.registry import DecisionCoordinator
        coordinator = DecisionCoordinator(registry)
        if persona:
            agent = registry.get(persona)
            if not agent:
                return f"Error: Persona '{persona}' not found. Available: {', '.join(a.agent_id for a in registry.get_all())}"
            result = coordinator.analyze_selected(ctx, [persona]).get(persona)
            if result is None:
                return f"Agent: {agent.name}\nError: analysis failed"
            if result.metadata.get("not_applicable"):
                return (f"Agent: {name_of(result, ctx.lang)}\nSignal: N/A ({not_applicable_text(result)})\n"
                        f"Reason: {result.reasoning}")
            lines = [
                f"Agent: {name_of(result, ctx.lang)}",
                f"Signal: {result.signal.value.upper()}",
                f"Score: {score_fixed(result.score)}/10",
                f"Confidence: {result.confidence:.0%}",
                f"Source: {source}  Freshness: {freshness}",
            ]
            if result.key_findings:
                lines.append("Key Findings:")
                for f in result.key_findings[:4]:
                    lines.append(f"  - {f}")
            if result.risks:
                lines.append("Risks:")
                for r in result.risks[:3]:
                    lines.append(f"  - {r}")
            lines.append(f"\nReasoning:\n{result.reasoning}")
            return "\n".join(lines)
        else:
            results = coordinator.analyze_with_all(ctx)
            lines = [f"Analysis of {ctx.ticker} with {plural(len(results), 'agent')} (source: {source}, freshness: {freshness}):\n"]
            for aid in sorted(results):
                result = results[aid]
                if result.metadata.get("not_applicable"):
                    lines.append(f"  {ljust_display(name_of(result, ctx.lang), 20)} | N/A      | {not_applicable_text(result)}")
                    continue
                if result.signal.value == "error":
                    lines.append(f"  {ljust_display(name_of(result, ctx.lang), 20)} | ERROR    | {result.reasoning}")
                    continue
                lines.append(f"  {ljust_display(name_of(result, ctx.lang), 20)} | {result.signal.value:8s} | {score_fixed(result.score)}/10")
            return "\n".join(lines)

    @mcp.tool()
    def augur_consensus(ticker: str, pe: float = 0, pb: float = 0, roe: float = 0,
                        gross_margins: float = 0, revenue_growth: float = 0,
                        debt_ratio: float = 0, fcf: float = 0, market_cap: float = 0,
                        price: float = 0, institutional_ownership: float = 0,
                        insider_ownership: float = 0, rsi: float = 50,
                        sector: str = "", industry: str = "",
                        asset_type: str = "", lang: str = "") -> str:
        """Get multi-agent consensus on a ticker. Auto-fetches live data if no metrics given.

        Funds (ETFs) get an ETF profile + health check; company-rule personas
        abstain and, with fewer than 3 applicable personas, no consensus
        signal or position is given.

        Args:
            ticker: Stock ticker symbol
            pe: PE ratio
            pb: PB ratio
            roe: Return on equity (decimal)
            gross_margins: Gross margins (decimal)
            revenue_growth: Revenue growth rate (decimal)
            debt_ratio: Debt ratio as fraction (decimal, e.g. 0.35)
            fcf: Free cash flow in billions USD
            market_cap: Market cap in billions USD
            price: Current stock price
            institutional_ownership: Institutional ownership % (0-100)
            insider_ownership: Insider ownership % (0-100)
            rsi: RSI indicator (default 50)
            sector: Sector name
            industry: Industry name
            asset_type: "equity", "etf", "fund", "index" or "crypto" (empty = auto)
            lang: Language of the analysis text, "zh" or "en" (empty = AUGUR_LANG, else zh)
        """
        from augur.registry import AgentRegistry, DecisionCoordinator

        err = (_validate_ticker(ticker) or _validate_asset_type(asset_type)
               or _metrics_error(locals()))
        if err:
            return err

        has_metrics = _has_manual_metrics(pe, pb, roe, gross_margins, revenue_growth,
                                          debt_ratio, fcf, market_cap, price)
        ctx = _build_context(ticker, pe, pb, roe, gross_margins, revenue_growth, debt_ratio,
                             fcf, market_cap, price, institutional_ownership, insider_ownership,
                             rsi, sector=sector, industry=industry, asset_type=asset_type,
                             lang=lang)
        no_data = _no_data_text(ctx)
        if no_data:
            return no_data
        registry = AgentRegistry()
        coordinator = DecisionCoordinator(registry)

        source = "demo" if has_metrics else "live"
        freshness = "fresh" if not has_metrics else "unknown"

        results = coordinator.analyze_with_all(ctx)
        consensus = coordinator.get_consensus(results, ticker=ctx.ticker, context=ctx)

        from augur.consensus_display import (
            WITHHELD_CODE_FUND, display_signal, withheld_code, withheld_position_text,
        )
        code = withheld_code(consensus)
        if code and code != WITHHELD_CODE_FUND:
            # no_data / no_personas / no_usable_weight: no score, no position, no persona list.
            return "\n".join([
                f"Consensus for {ctx.ticker}:",
                f"  Signal: {display_signal(consensus)}",
                f"  Reason: {consensus.metadata.get('withheld_reason', consensus.reasoning)}",
                f"  Position Size: {withheld_position_text(consensus)}",
                f"  withheld_code: {code}",
            ])

        from augur.etf import is_fund
        if is_fund(ctx) or consensus.metadata.get("abstained_agents"):
            return _fund_consensus_text(ctx.ticker, ctx, results, consensus, source, freshness)

        pos = consensus.metadata.get("position_sizing", {})
        position = pos.get("position_pct", None)
        lines = [
            f"Consensus for {ctx.ticker}:",
            f"  Signal: {consensus.signal.value.upper()}",
            f"  Score: {score_text(consensus.score, consensus.signal)}/10",
            f"  Confidence: {consensus.confidence:.0%}",
            f"  Source: {source}  Freshness: {freshness}",
        ]
        if position is not None:
            lines.append(f"  Position Size: {position:.1f}%")
        lines.append(f"  Reasoning: {consensus.reasoning}")
        if consensus.key_findings:
            lines.append("  Key Findings:")
            for f in consensus.key_findings:
                lines.append(f"    - {f}")
        if consensus.risks:
            lines.append("  Risks:")
            for r in consensus.risks:
                lines.append(f"    - {r}")
        return "\n".join(lines)

    @mcp.tool()
    def augur_list_personas() -> str:
        """List all available investor personas."""
        from augur.registry import AgentRegistry

        registry = AgentRegistry()
        agents = registry.get_all()

        lines = [f"Available Personas ({len(agents)} total):\n"]
        for agent in agents:
            philosophy = ", ".join(agent.philosophy[:2]) if agent.philosophy else ""
            lines.append(f"  {agent.agent_id:<20s} {agent.name:<25s} {philosophy}")
        return "\n".join(lines)

    @mcp.tool()
    def augur_configure(persona_id: str, model: str) -> str:
        """[Deprecated] Has no effect: Augur does not call models.

        Persona analysis is deterministic rule scoring. The MCP host (the
        agent calling these tools) is the language model; Augur never routes
        a persona to a model, so there is nothing to configure. Kept so old
        clients get a clear answer instead of an unknown-tool error.

        Args:
            persona_id: Ignored.
            model: Ignored.
        """
        return _configure_deprecated_message()

    @mcp.tool()
    def augur_create_persona(yaml_content: str) -> str:
        """Create a new persona from YAML content.

        Args:
            yaml_content: YAML content defining the persona (must include agent_id, name, scoring_weights)
        """
        from augur.persona_loader import YamlAgent, validate_custom_persona
        from augur.registry import register_runtime_persona

        try:
            spec = validate_custom_persona(yaml_content)
            agent = YamlAgent(spec)
            # registered for this process: every tool (each builds its own
            # AgentRegistry) and get_registry() see it
            register_runtime_persona(agent)
        except Exception as e:
            return f"Error creating persona: {e}"
        return f"Created and registered persona: {agent.agent_id} ({agent.name})"

    @mcp.tool()
    def augur_debate(ticker: str, rounds: int = 2, pe: float = 0, pb: float = 0,
                     roe: float = 0, gross_margins: float = 0, revenue_growth: float = 0,
                     debt_ratio: float = 0, fcf: float = 0, market_cap: float = 0,
                     price: float = 0, sector: str = "", industry: str = "",
                     asset_type: str = "", lang: str = "") -> str:
        """Run a multi-round debate among agents on a ticker. Auto-fetches live data if no metrics given.

        Args:
            ticker: Stock ticker symbol
            rounds: Number of debate rounds (default 2)
            pe, pb, roe, gross_margins, revenue_growth, debt_ratio, fcf, market_cap, price: Financial metrics
            sector: Sector name
            industry: Industry name
            asset_type: "equity", "etf", "fund", "index" or "crypto" (empty = auto)
            lang: Language of the analysis text, "zh" or "en" (empty = AUGUR_LANG, else zh)
        """
        from augur.registry import AgentRegistry, DecisionCoordinator

        err = (_validate_ticker(ticker) or _validate_asset_type(asset_type)
               or _metrics_error(locals()))
        if err:
            return err
        rounds = max(1, min(5, rounds))

        ctx = _build_context(ticker, pe, pb, roe, gross_margins, revenue_growth, debt_ratio,
                             fcf, market_cap, price, sector=sector, industry=industry,
                             asset_type=asset_type, lang=lang)

        no_data = _no_data_text(ctx)

        if no_data:

            return no_data
        registry = AgentRegistry()
        coordinator = DecisionCoordinator(registry)

        results = coordinator.run_debate(ctx, rounds=rounds)
        consensus = coordinator.get_consensus(results, ticker=ctx.ticker, context=ctx)
        from augur.consensus_display import (
            consensus_withheld, display_confidence, display_score, display_signal,
        )

        from augur.consensus_display import count_votes, persona_abstained

        votes = count_votes(results)
        lines = [
            f"Debate Results for {ctx.ticker} ({plural(rounds, 'round')}, {plural(len(results), 'agent')}):",
            f"  Consensus Signal: {display_signal(consensus) if consensus_withheld(consensus) else consensus.signal.value}",
            f"  Score: {display_score(consensus)}",
            f"  Confidence: {display_confidence(consensus)}",
        ]
        if consensus_withheld(consensus):
            lines.append(f"  Reason: {consensus.metadata.get('withheld_reason', consensus.reasoning)}")
        lines.append(f"  Vote: Bullish {votes['bullish']} / Neutral {votes['neutral']} / "
                     f"Bearish {votes['bearish']}" + (f" / Abstain {votes['abstain']}" if votes['abstain'] else ""))
        lines += ["", "Agent Positions After Debate:"]
        for agent_id in sorted(results, key=lambda a: (persona_abstained(results[a]), a)):
            result = results[agent_id]
            if persona_abstained(result):
                # Abstained (fund): not a neutral 5.0 reading, not a vote.
                lines.append(f"  {ljust_display(name_of(result, ctx.lang), 20)} | N/A      | {not_applicable_text(result)}")
                continue
            lines.append(f"  {ljust_display(name_of(result, ctx.lang), 20)} | {result.signal.value:8s} | {score_fixed(result.score)}/10")
        return "\n".join(lines)

    @mcp.tool()
    def augur_committee(
        ticker: str,
        question: str,
        agents: str = "",
        pe: float = 0,
        pb: float = 0,
        roe: float = 0,
        gross_margins: float = 0,
        revenue_growth: float = 0,
        debt_ratio: float = 0,
        fcf: float = 0,
        market_cap: float = 0,
        price: float = 0,
        sector: str = "",
        asset_type: str = "",
        lang: str = "",
    ) -> str:
        """Convene an investment committee: multiple masters analyze independently then yield a verdict.

        More structured than debate — each master speaks first without seeing others' opinions,
        then dissents are recorded, and a weighted verdict is produced.

        Args:
            ticker: Stock ticker symbol (e.g. AAPL, NVDA, 0700.HK)
            question: The specific question for the committee (e.g. "Is the moat real at this valuation?")
            agents: Comma-separated agent IDs to include (empty = all 18, e.g. "buffett,munger,dalio")
            pe, pb, roe, gross_margins, revenue_growth, debt_ratio, fcf, market_cap, price, sector:
                Optional financial metrics (auto-fetched via yfinance if omitted)
            asset_type: "equity", "etf", "fund", "index" or "crypto" (empty = auto)
            lang: Language of the analysis text, "zh" or "en" (empty = AUGUR_LANG, else zh)

        Returns:
            Structured committee report: independent opinions, dissents, and weighted verdict
        """
        err = (_validate_ticker(ticker) or _validate_asset_type(asset_type)
               or _metrics_error(locals()))
        if err:
            return err
        ctx = _build_context(ticker, pe, pb, roe, gross_margins, revenue_growth, debt_ratio,
                             fcf, market_cap, price, sector=sector, asset_type=asset_type,
                             lang=lang)
        no_data = _no_data_text(ctx)
        if no_data:
            return no_data

        from augur.registry import AgentRegistry, DecisionCoordinator
        registry = AgentRegistry()
        coordinator = DecisionCoordinator(registry)

        # Resolve agent list
        selected_ids = None
        if agents.strip():
            all_ids = {a.agent_id for a in registry.get_all()}
            selected_ids = [a.strip() for a in agents.split(",") if a.strip() in all_ids]
            if not selected_ids:
                return f"No valid agents found in: {agents}. Use augur_list_personas to see available IDs."

        # Run independent analysis (no cross-contamination)
        if selected_ids:
            responses = coordinator.analyze_selected(ctx, selected_ids)
        else:
            responses = coordinator.analyze_with_all(ctx)

        consensus = coordinator.get_consensus(responses, ticker=ctx.ticker, context=ctx)

        # Build committee report (fund abstentions do not vote)
        abstain = {aid for aid, r in responses.items() if (r.metadata or {}).get("not_applicable")}
        voters = {aid: r for aid, r in responses.items() if aid not in abstain}
        bullish = [(aid, r) for aid, r in voters.items() if r.signal.value == "bullish"]
        bearish = [(aid, r) for aid, r in voters.items() if r.signal.value == "bearish"]
        neutral = [(aid, r) for aid, r in voters.items() if r.signal.value == "neutral"]

        lines = [
            f"═══ Investment Committee: {ctx.ticker} ═══",
            f"Question: {question}",
            f"Attendees: {len(responses)} masters",
            "",
            "─── Independent Opinions ───",
        ]
        for aid, r in sorted(responses.items(), key=lambda x: (x[0] in abstain, -x[1].score)):
            if aid in abstain:
                lines.append(f"  {ljust_display(name_of(r, ctx.lang), 22)} │ {'ABSTAIN':8s} │ n/a ({not_applicable_text(r)})")
                continue
            stance = r.signal.value.upper()
            lines.append(f"  {ljust_display(name_of(r, ctx.lang), 22)} │ {stance:8s} │ {score_fixed(r.score)}/10")
            if r.key_findings:
                lines.append(f"    → {r.key_findings[0]}")

        lines += [
            "",
            "─── Dissents & Concerns ───",
        ]
        if bearish:
            lines.append(f"  BEARISH ({len(bearish)}): " + ", ".join(name_of(r, ctx.lang) for _, r in bearish))
        if len(bullish) > 0 and len(bearish) > 0:
            for aid, r in bearish:
                if r.risks:
                    lines.append(f"    ⚠ {name_of(r, ctx.lang)}: {r.risks[0]}")
        if not bearish:
            lines.append("  No bearish dissents.")

        position = consensus.metadata.get("position_sizing", {}).get("position_pct", 0)
        if consensus.metadata.get("consensus_withheld"):
            from augur.consensus_display import display_signal, withheld_position_text
            lines += [
                "",
                "─── Committee Verdict ───",
                f"  Signal:     {display_signal(consensus)}",
                f"  Reason:     {consensus.metadata.get('withheld_reason', consensus.reasoning)}",
                f"  Position Size: {withheld_position_text(consensus)}",
            ]
            return "\n".join(lines)
        lines += [
            "",
            "─── Committee Verdict ───",
            f"  Signal:     {consensus.signal.value.upper()}",
            f"  Score:      {score_text(consensus.score, consensus.signal)}/10",
            f"  Confidence: {consensus.confidence:.0%}",
            (f"  Position Size: n/a ({_non_company_kind(ctx, consensus.metadata)})"
             if consensus.metadata.get("fund_basis")
             else f"  Position Size: {position:.1f}%" if position else "  Position Size: N/A (signal not bullish)"),
            f"  Vote:       Bullish {len(bullish)} / Neutral {len(neutral)} / Bearish {len(bearish)}"
            + (f" / Abstain {len(abstain)}" if abstain else ""),
        ]
        if consensus.metadata.get("fund_basis"):
            lines.append(f"  Basis:      {_non_company_kind(ctx, consensus.metadata)} consensus of "
                         f"{len(voters)} personas' technical/market "
                         "readings; no company fundamentals")
        return "\n".join(lines)

    @mcp.tool()
    def augur_sentiment(ticker: str) -> str:
        """Fetch social sentiment for a ticker (StockTwits + Reddit; Reddit needs API keys).

        Args:
            ticker: Stock ticker symbol (e.g. AAPL, NVDA, BTC-USD)

        Returns:
            Sentiment score (-1.0 very bearish to +1.0 very bullish), volume, trending status.
        """
        err = _validate_ticker(ticker)
        if err:
            return err
        try:
            from augur.sentiment import SentimentAnalyzer
            analyzer = SentimentAnalyzer()
            result = analyzer.get_sentiment(ticker.upper())
            if not result.available and not result.demo:
                # v15: never print placeholder numbers as data.
                return (f"No sentiment data for {ticker.upper()}: StockTwits and Reddit "
                        "returned nothing (Reddit needs REDDIT_CLIENT_ID / "
                        "REDDIT_CLIENT_SECRET).")
            score_label = (
                "Very Bullish" if result.overall_score > 0.5 else
                "Bullish" if result.overall_score > 0.1 else
                "Neutral" if result.overall_score > -0.1 else
                "Bearish" if result.overall_score > -0.5 else
                "Very Bearish"
            )
            lines = [
                f"Social Sentiment for {result.ticker}:",
                f"  Score:    {result.overall_score:+.2f}  ({score_label})",
                f"  Volume:   {result.volume} messages",
                f"  Trending: {'Yes' if result.trending else 'No'}",
                f"  Source:   {result.data_source}"
                + ("  (DEMO placeholders, not data)" if result.demo else ""),
            ]
            if result.sources:
                lines.append("  By source:")
                for src, score in result.sources.items():
                    lines.append(f"    {src}: {score:+.2f}")
            return "\n".join(lines)
        except Exception as e:
            return f"Sentiment unavailable for {ticker}: {e}"

    @mcp.tool()
    def augur_fetch(ticker: str) -> str:
        """Fetch real-time market data for a ticker without running analysis.

        Args:
            ticker: Stock ticker symbol (e.g. AAPL, NVDA, 0700.HK)

        Returns:
            Key market metrics: price, PE, gross margin, ROE, debt ratio, market cap, etc.
        """
        err = _validate_ticker(ticker)
        if err:
            return err
        try:
            from augur.data import fetch_market_context
            ctx = fetch_market_context(ticker)
            return _no_data_text(ctx) or _fetch_text(ctx)
        except Exception as e:
            return f"Error fetching data for {ticker}: {e}\nMake sure yfinance is installed: pip install 'augur-agents[data]'"

    @mcp.tool()
    def augur_workflow(
        ticker: str,
        steps: str = "",
        agents: str = "",
        question: str = "",
        lang: str = "",
    ) -> str:
        """Run a multi-step agentic analysis workflow.

        Args:
            ticker: Stock ticker symbol (e.g. AAPL, NVDA)
            steps: Comma-separated steps: fetch, analyze, consensus, committee, debate, sentiment.
                Leave empty to follow the user's active terminal layout preset
                (analyst=fetch,analyze,consensus; trader/minimal=fetch,consensus;
                committee=fetch,analyze,consensus,committee).
            agents: Optional comma-separated agent IDs (empty = all personas)
            question: Optional question for committee step
            lang: Language of the analysis text, "zh" or "en" (empty = AUGUR_LANG, else zh)

        Returns:
            Structured workflow report with fetch data, consensus, committee verdict, sentiment
        """
        return _run_workflow_tool(ticker, steps=steps, agents=agents, question=question,
                                  lang=lang)

    @mcp.tool()
    def augur_workspace_get(profile: str = "") -> str:
        """Read the Terminal Workspace layout/persona configuration set up in the Dashboard.

        Lets an agent host see what the user has customized (layout preset, default
        page/ticker, enabled personas, committee preset) instead of guessing.

        Args:
            profile: Optional named profile to read. Empty = the currently active profile.
        """
        return _run_workspace_get_tool(profile=profile)

    @mcp.tool()
    def augur_workspace_set(
        profile: str = "",
        layout_preset: str = "",
        default_page: str = "",
        default_ticker: str = "",
        show_ticker_tape: Optional[bool] = None,
        committee_preset: str = "",
        hidden_nav: str = "",
        enabled_personas: str = "",
    ) -> str:
        """Update the Terminal Workspace configuration from an agent host.

        Only the fields you pass are changed; everything else in the target profile
        is left as-is. This is the write side of the customizable-Bloomberg story:
        an agent can apply layout/persona preferences on the user's behalf instead
        of only reading them via the Dashboard UI.

        Args:
            profile: Named profile to update. Empty = the currently active profile.
            layout_preset: One of analyst, trader, committee, minimal, custom.
            default_page: Landing page path, e.g. /stocks, /committee.
            default_ticker: Ticker to land on (combined with default_page).
            show_ticker_tape: Whether to show the scrolling ticker tape.
            committee_preset: Default committee preset name, e.g. all, value.
            hidden_nav: Comma-separated nav items to hide, or "none" to clear.
            enabled_personas: Comma-separated persona IDs to restrict analysis/consensus
                to (weights are renormalized), or "none" to clear (use all personas).
        """
        return _run_workspace_set_tool(
            profile=profile, layout_preset=layout_preset, default_page=default_page,
            default_ticker=default_ticker, show_ticker_tape=show_ticker_tape,
            committee_preset=committee_preset, hidden_nav=hidden_nav,
            enabled_personas=enabled_personas,
        )

    @mcp.tool()
    def augur_workspace_profiles(action: str = "list", name: str = "", copy_from: str = "") -> str:
        """List, create, delete, or switch named Terminal Workspace profiles.

        Args:
            action: One of list, create, delete, switch.
            name: Profile name (required for create/delete/switch).
            copy_from: For action=create, an existing profile to copy settings from.
        """
        return _run_workspace_profiles_tool(action=action, name=name, copy_from=copy_from)

    @mcp.tool()
    def augur_timemachine(ticker: str, date: str, compare: str = "", benchmark: str = "",
                          lang: str = "", structured: bool = False) -> str:
        """Time machine: today's 18 rules applied to the data known on a past date.

        Shows the price actually traded that day, each master's reading and
        the consensus (default weights; no learning record, sentiment or
        position sizing), the fields that were not visible that day, and the
        total return 1/3/6/12 months later against a benchmark (or the date
        it becomes known). Not what augur said at the time; no hit rate.
        Non-SEC equities (A-share / HK / 20-F) get price and returns only.

        Args:
            ticker: Ticker symbol, e.g. MSFT, SPY, 600519.SS, 0700.HK
            date: The past date, YYYY-MM-DD (last trading day on or before it)
            compare: Optional second date (default: today on the same basis)
            benchmark: Optional benchmark ticker (default SPY / 510300.SS / 2800.HK)
            lang: "zh" or "en" (empty = AUGUR_LANG, else zh)
            structured: Return the augur.timemachine/1 JSON instead of text
        """
        return _timemachine_tool(ticker, date, compare=compare, benchmark=benchmark,
                                 lang=lang, structured=structured)

    @mcp.tool()
    def augur_run_skill(skill_id: str, ticker: str, inputs_json: str = "") -> str:
        """Run a built-in research skill and return its outputs as JSON.

        Skills: earnings-prep, filing-delta, debt-covenant-review,
        insider-cluster-review. Permissions are checked before any step runs;
        the RunBundle is saved and readable via augur://runs/{run_id}.

        Args:
            skill_id: Built-in skill id.
            ticker: Stock ticker.
            inputs_json: Optional JSON object of extra inputs, e.g. {"debt_ebitda_max": 3.0}.
        """
        return _run_skill_tool(skill_id=skill_id, ticker=ticker, inputs_json=inputs_json)

    # ---- MCP Resources: Evidence & RunBundle (E1.5) ----

    @mcp.resource("augur://evidence/{evidence_id}")
    def get_evidence_resource(evidence_id: str) -> str:
        """Read-only access to a specific EvidenceItem by ID.

        Searches the local evidence store under get_data_dir()/evidence/.
        Returns a JSON string of the matching EvidenceItem, or a
        human-readable error when not found.
        """
        from augur.data_dir import get_data_dir

        ev_dir = get_data_dir() / "evidence"
        if not ev_dir.exists():
            return json.dumps({"error": "evidence store not found", "evidence_id": evidence_id})

        # Search for evidence file matching the ID
        for f in ev_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if data.get("evidence_id") == evidence_id:
                    return json.dumps(data, indent=2, ensure_ascii=False)
            except Exception:
                continue

        return json.dumps({"error": "evidence not found", "evidence_id": evidence_id})

    @mcp.resource("augur://runs/{run_id}")
    def get_run_resource(run_id: str) -> str:
        """Read-only access to a RunBundle by run_id.

        Looks up the run bundle file under get_data_dir()/runs/{run_id}.json.
        Returns the full RunBundle as JSON, or an error if not found.
        """
        from augur.data_dir import get_data_dir

        runs_dir = get_data_dir() / "runs"
        run_path = runs_dir / f"{run_id}.json"
        if not run_path.exists():
            return json.dumps({"error": "run not found", "run_id": run_id})

        return run_path.read_text(encoding="utf-8")

    @mcp.resource("augur://thesis/{thesis_id}")
    def get_thesis_resource(thesis_id: str) -> str:
        """Read-only access to a Thesis by ID."""
        from augur.data_dir import get_data_dir
        from pathlib import Path
        thesis_dir = get_data_dir() / "thesis"
        for f in Path(thesis_dir).glob("*.json") if Path(thesis_dir).exists() else []:
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    for t in data:
                        if t.get("thesis_id") == thesis_id:
                            return json.dumps(t, indent=2)
                elif data.get("thesis_id") == thesis_id:
                    return json.dumps(data, indent=2)
            except Exception:
                continue
        return json.dumps({"error": "thesis not found", "thesis_id": thesis_id})

    @mcp.resource("augur://decisions/{decision_id}")
    def get_decision_resource(decision_id: str) -> str:
        """Read-only access to a Decision by ID."""
        return _run_decision_resource(decision_id)

    @mcp.resource("augur://ledger/{ticker}/{quarter}")
    def get_ledger_resource(ticker: str, quarter: str) -> str:
        """Read-only access to a cross-quarter change ledger."""
        from pathlib import Path
        from augur.data_dir import get_data_dir
        ledger_dir = get_data_dir() / "ledgers"
        path = Path(ledger_dir) / f"{ticker}_{quarter}.json"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return json.dumps({"error": "ledger not found", "ticker": ticker, "quarter": quarter})

    # ---- MCP Prompts (G03) ----

    @mcp.prompt()
    def earnings_prep_prompt(ticker: str) -> str:
        """Generate a pre-earnings research dossier prompt."""
        return (
            f"Build a point-in-time pre-earnings research dossier for {ticker}. "
            f"Include: prior guidance, key KPI changes, recent filing/insider/institutional "
            f"activity, major risks, persona disagreement, and unanswered questions. "
            f"Every factual claim must cite its SEC filing source."
        )

    @mcp.prompt()
    def filing_delta_prompt(ticker: str, new_accession: str, previous_accession: str = "") -> str:
        """Generate a filing delta comparison prompt."""
        return (
            f"Compare the latest SEC filing ({new_accession}) for {ticker} "
            f"against the previous one. Identify material changes in: "
            f"financial metrics (20+ key items), risk factors (new/escalated/removed), "
            f"management guidance (raised/lowered/withdrawn), and MD&A language shifts. "
            f"Only report changes that exceed the 5% materiality threshold."
        )

    @mcp.prompt()
    def thesis_review_prompt(ticker: str, thesis_statement: str = "") -> str:
        """Generate a thesis review prompt."""
        base = f"Review the investment thesis for {ticker}."
        if thesis_statement:
            base += f" Thesis: '{thesis_statement}'."
        return (
            base + " Compare the most recent RunBundle against the previous one. "
            "Identify: fact changes, valuation changes, language changes, "
            "and any triggered falsification conditions. "
            "Output: intact / weakened / strengthened / refuted with evidence."
        )

    @mcp.prompt()
    def debt_covenant_review_prompt(ticker: str) -> str:
        """Generate a debt covenant review prompt."""
        return (
            f"Review all debt covenants for {ticker}. Check: debt/EBITDA ratio, "
            f"interest coverage ratio, current ratio, and any affirmative/negative "
            f"covenants disclosed in the latest 10-K/10-Q. Flag any near-breach "
            f"or in-breach conditions. Distinguish facts from inferences."
        )

    @mcp.prompt()
    def insider_cluster_review_prompt(ticker: str) -> str:
        """Generate an insider cluster review prompt."""
        return (
            f"Analyze the last 90 days of insider trading for {ticker}. "
            f"Identify: cluster buying or selling by executives/directors, "
            f"net insider sentiment, and any unusual transaction patterns. "
            f"Compare against historical insider behavior for this company."
        )

    @mcp.prompt()
    def capital_allocation_review_prompt(ticker: str) -> str:
        """Generate a capital allocation review prompt."""
        return (
            f"Review capital allocation for {ticker}: buyback history, dividend "
            f"growth, M&A activity, capex trends, and how free cash flow is deployed. "
            f"Assess whether management is shareholder-friendly and capital-disciplined."
        )

    @mcp.prompt()
    def accounting_quality_review_prompt(ticker: str) -> str:
        """Generate an accounting quality review prompt."""
        return (
            f"Assess accounting quality for {ticker}. Check: accruals vs cash flow, "
            f"revenue recognition policies, one-time items, Beneish M-Score signals, "
            f"and Altman Z-Score. Flag any red flags with specific filing citations."
        )

    return mcp


def run_server():
    """Run the MCP server in stdio mode (the ``augur-mcp`` command)."""
    try:
        mcp = create_server()
    except ImportError as exc:
        # without the mcp extra: one line and exit 1, not a traceback
        import sys
        print(f"augur-mcp: {exc}", file=sys.stderr)
        raise SystemExit(1)
    mcp.run(transport="stdio")


# Alias for backward-compatibility with augur-mcp entry point
main = run_server


if __name__ == "__main__":
    run_server()
