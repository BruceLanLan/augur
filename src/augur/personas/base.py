# -*- coding: utf-8 -*-
"""
Agent人格系统 — 基类与类型定义

包含:
  - SignalType (Enum)
  - AgentResponse (dataclass)
  - MarketContext (dataclass)
  - DebateMessage (dataclass)
  - BaseAgent (基类)
  - DebateProtocol (辩论协议)
"""

import functools
from typing import Dict, List, Any, Optional
import re
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

from augur.i18n import Translator, lang_of, resolve_lang, t as _t, t_list as _t_list


class FundTranslator(Translator):
    """``Translator`` that fills the asset-kind words of a fund-path reading
    (v15): ``asset`` (基金 / 指数 / 加密资产), ``reading`` (基金读数 /
    Fund reading ...), ``reading_title`` (en heading case) and ``basis``
    (the persona's ``fund_basis_<kind>`` line). Explicit kwargs win."""

    __slots__ = ("defaults",)

    def __init__(self, lang: Any, namespace: str, context: Any):
        super().__init__(lang, namespace)
        from augur.etf import reading_kind
        from augur.i18n import has
        kind = reading_kind(context)
        self.defaults = {
            "asset": _t(f"common.asset_{kind}", self.lang),
            "reading": _t(f"common.reading_{kind}", self.lang),
            "reading_title": _t(f"common.reading_title_{kind}", self.lang),
        }
        basis_key = self.key(f"fund_basis_{kind}")
        if has(basis_key, self.lang):
            self.defaults["basis"] = _t(basis_key, self.lang)

    def __call__(self, name: str, /, **kwargs: Any) -> str:
        return _t(self.key(name), self.lang, **{**self.defaults, **kwargs})


# ============ 类型定义 ============

class SignalType(Enum):
    """信号类型"""
    BULLISH = "bullish"
    NEUTRAL = "neutral"
    BEARISH = "bearish"
    ERROR = "error"


#: Default persona signal thresholds on the 0-10 score (a persona may
#: override them in ``thresholds``). The consensus signal uses the same pair.
BULLISH_THRESHOLD = 7.0
BEARISH_THRESHOLD = 4.0


def signal_from_score(score: float) -> SignalType:
    """Signal for a 0-10 score: >= 7.0 bullish, <= 4.0 bearish, else neutral."""
    if score >= BULLISH_THRESHOLD:
        return SignalType.BULLISH
    if score <= BEARISH_THRESHOLD:
        return SignalType.BEARISH
    return SignalType.NEUTRAL


#: Midpoint of the 0-10 persona score scale.
SCORE_MIDPOINT = 5.0


def centered_score(score: float) -> float:
    """Score on a scale centred at 0 (``score - 5``), for IC / rank work.

    v15: the IC used ``+score`` for bullish, ``-score`` for bearish and 0 for
    neutral. That mapping is not monotonic in the score: a bearish 3.9 became
    -3.9, below a bearish 1.0 (-1.0), and a neutral 6.5 (0) sat below a
    bullish 7.0 (7.0) but above every bearish call. Ranks (and so Spearman
    IC) came out inverted for bearish calls, which is why ``eval ic`` and
    ``eval personas`` (raw score) disagreed in sign. ``score - 5`` keeps the
    score's order.
    """
    return float(score) - SCORE_MIDPOINT


#: Sector / industry keywords that only count as a whole word ("ai" is
#: inside "retail" and "railroads", "gene" starts "general").
WHOLE_WORD_KEYWORDS = frozenset({"ai", "gene"})


def has_word(text: str, keyword: str) -> bool:
    """Whether ``keyword`` occurs in ``text`` starting at a word boundary.

    v15 replacement for ``keyword in text`` on sector / industry strings:
    "tech" still matches "Technology" and "semiconductor" "Semiconductors",
    but "tech" no longer matches "Biotechnology" and "oil" no longer matches
    "Toilet". Keywords in ``WHOLE_WORD_KEYWORDS`` must also end at a word
    boundary. Case-insensitive.
    """
    if not text or not keyword:
        return False
    kw = keyword.lower()
    pattern = r"\b" + re.escape(kw) + (r"\b" if kw in WHOLE_WORD_KEYWORDS else "")
    return re.search(pattern, text.lower()) is not None


@dataclass
class AgentResponse:
    """Agent分析结果"""
    agent_id: str
    agent_name: str
    signal: SignalType
    confidence: float  # 0-1
    score: float       # 0-10
    reasoning: str
    key_findings: List[str] = field(default_factory=list)
    risks: List[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))
    metadata: Dict[str, Any] = field(default_factory=dict)
    # 扩展: 风险调整后指标
    risk_adjusted_score: float = 0  # 卡尔马比率调整后评分
    alpha: float = 0               # 阿尔法
    beta: float = 1.0             # 贝塔
    coverage_confidence: float = 1.0  # 模型适用性置信度，1.0=完全适用

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "signal": self.signal.value,
            "confidence": self.confidence,
            "score": self.score,
            "reasoning": self.reasoning,
            "key_findings": self.key_findings,
            "risks": self.risks,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
            "risk_adjusted_score": self.risk_adjusted_score,
            "alpha": self.alpha,
            "beta": self.beta,
            "coverage_confidence": self.coverage_confidence,
        }


@dataclass
class MarketContext:
    """市场上下文 - 包含所有Agent分析所需的数据"""
    ticker: str
    price: float = 0
    change_pct: float = 0  # 当日涨跌幅，小数（0.015 = +1.5%），所有 provider 均按此单位填写
    market_cap: float = 0
    pe: float = 0
    pb: float = 0
    ps: float = 0
    fcf: float = 0
    revenue: float = 0
    revenue_growth: float = 0
    earnings_growth: float = 0
    gross_margins: float = 0
    operating_margins: float = 0
    roe: float = 0
    roa: float = 0
    debt_ratio: float = 0
    current_ratio: float = 0
    quick_ratio: float = 0
    institutional_ownership: Optional[float] = None
    insider_ownership: Optional[float] = None
    price_vs_52w_high: float = 0
    price_vs_52w_low: float = 0
    sector: str = ""
    industry: str = ""
    business_summary: str = ""  # yfinance longBusinessSummary，用于判断公司真实业务

    # ---- data provenance / missingness ----
    field_availability: Dict[str, str] = field(default_factory=dict)
    # ^ per-field availability status: "live" | "replay" | "missing" | "unknown"
    as_of_date: Optional[str] = None
    # ^ snapshot date of the data (ISO format); None when not known
    evidence_items: List[Any] = field(default_factory=list)
    # ^ minimal EvidenceItem list attached after provider fetch

    # 技术指标
    volume: float = 0           # 成交量
    rsi: float = 50
    macd: float = 0
    macd_signal: float = 0
    macd_histogram: float = 0
    sma20: float = 0
    sma50: float = 0
    atr: float = 0
    stoch_k: Optional[float] = None  # fast %K(14), None = not computed
    # v15: bb_upper / bb_middle / bb_lower (never computed by any provider)
    # and stoch_d (a fixed placeholder 50, read by no persona) were removed.

    # 南向资金（港股）
    southbound_hold_pct: float = 0

    # ============ 新增: 专业风险指标 ============
    # 波动率指标
    volatility_20d: float = 0    # 20日波动率
    volatility_60d: float = 0    # 60日波动率
    volatility_252d: float = 0   # 年化波动率

    # 风险调整收益
    sharpe_ratio: float = 0      # 夏普比率
    sortino_ratio: float = 0      # 索提诺比率
    calmar_ratio: float = 0       # 卡尔马比率
    information_ratio: float = 0   # 信息比率
    max_drawdown: float = 0       # 最大回撤

    # VAR指标
    var_95: float = 0           # 95% VAR
    cvar_95: float = 0          # 条件VAR

    # 相对表现
    alpha_1y: float = 0         # 1年阿尔法
    beta_1y: float = 1.0         # 1年贝塔
    correlation_market: float = 0 # 与市场相关性

    # 资金流指标
    fund_flow_1m: float = 0      # 1个月资金流
    short_interest: float = 0    # 做空利息

    # Kronos K-line prediction fields
    kronos_prediction_5d: float = 0.0      # 5日预测变化%
    kronos_prediction_20d: float = 0.0     # 20日预测变化%
    kronos_prediction_60d: float = 0.0     # 60日预测变化%
    kronos_confidence: float = 0.0         # 预测置信度 0-1
    kronos_trend: str = ""                 # 'up'|'down'|'sideways'
    kronos_signal: str = ""                # 'strong'|'moderate'|'weak'

    # MCP data enrichment fields
    industry_peers: list = field(default_factory=list)   # 行业同行列表
    mcp_metrics: dict = field(default_factory=dict)       # MCP 附加指标

    # ============ 新增: 公司元信息 / 行情扩展 ============
    company_name: str = ""        # 公司全称
    currency: str = ""            # 计价货币
    exchange: str = ""            # 交易所
    day_open: float = 0           # 今日开盘
    day_high: float = 0           # 今日最高
    day_low: float = 0            # 今日最低
    fifty_two_week_high: float = 0  # 52周最高（绝对值）
    fifty_two_week_low: float = 0   # 52周最低（绝对值）
    avg_volume: float = 0         # 平均成交量
    sma200: float = 0             # 200日均线

    # ============ 新增: 估值 / 盈利扩展 ============
    forward_pe: float = 0         # 远期市盈率
    peg_ratio: float = 0          # PEG
    eps: float = 0                # 每股收益（TTM）
    forward_eps: float = 0        # 远期每股收益
    profit_margins: float = 0     # 净利率（0-1 小数）
    ebitda: float = 0             # EBITDA（十亿 USD）
    enterprise_value: float = 0   # 企业价值（十亿 USD）
    total_cash: float = 0         # 现金及等价物（十亿 USD）
    total_debt: float = 0         # 总负债（十亿 USD）

    # ============ 新增: 股息 ============
    dividend_yield: float = 0     # 股息率（0-1 小数）
    dividend_rate: float = 0      # 每股年度股息（货币单位）
    payout_ratio: float = 0       # 派息率（0-1 小数）

    # ============ 新增: 分析师一致预期（华尔街共识，可作参考维度）============
    target_mean_price: float = 0  # 分析师目标均价
    target_high_price: float = 0  # 目标最高价
    target_low_price: float = 0   # 目标最低价
    recommendation_key: str = ""  # 评级关键词 strong_buy/buy/hold/sell
    num_analyst_opinions: int = 0  # 覆盖分析师数量

    # ============ v14: 资产类型 / 基金画像 / 货币 ============
    asset_type: str = "equity"    # "equity" | "etf" | "fund"
    etf: Dict = field(default_factory=dict)  # 基金画像，键见 augur.etf
    financial_currency: str = ""  # 财报货币（可能与交易货币 currency 不同）

    # ============ v14.2: 市况（实盘取自 consensus.macro_features，进程内缓存）============
    vix: Optional[float] = None   # VIX 收盘；None = 未知（离线 / 测试 / 回放）
    market_regime: str = ""       # BULL_LOW_VOL / BULL_HIGH_VOL / BEAR_* / SIDEWAYS；"" = 未知
    market_trend: str = ""        # bull / bear / sideways（SPY 对 10 日均线）；"" = 未知
    fx_rate_usd: float = 0.0      # 交易货币兑美元汇率，0 = 未知

    # ============ v14.2: 输出语言 ============
    # Language of persona text ("zh" | "en"). Defaults to AUGUR_LANG, else
    # "zh"; CLI --lang / dashboard / MCP set it per request. See augur.i18n.
    lang: str = field(default_factory=resolve_lang)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def to_dict(self) -> dict:
        """转换为字典，包含所有字段"""
        return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}


@dataclass
class DebateMessage:
    """辩论消息"""
    from_agent: str
    to_agent: str = "all"
    topic: str = ""
    content: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))


# ============ BaseAgent - 人格基类 ============

class BaseAgent:
    """
    Agent人格基类

    每个Agent拥有人格特征：
    1. identity - 身份描述（ Buffett/Graham/Lynch等）
    2. philosophy - 投资哲学关键词
    3. scoring_weights - 因子权重
    4. thresholds - 判断阈值
    5. biases - 认知偏差倾向
    """

    def __init_subclass__(cls, **kwargs):
        """Wrap every subclass ``analyze`` with the fund-abstention guard.

        This is the single choke point for ETF / fund contexts: callers reach
        personas through many paths (registry, MCP, dashboard, bots,
        backtests) that all end in ``agent.analyze(ctx)``. Only classes that
        define ``analyze`` themselves are wrapped, so inheritance never
        double-wraps; the original is kept as ``analyze.__wrapped__``.
        """
        super().__init_subclass__(**kwargs)
        raw = cls.__dict__.get("analyze")
        if raw is None or not callable(raw) or getattr(raw, "_augur_fund_guard", False):
            return

        @functools.wraps(raw)
        def analyze(self, context, *args, **kw):
            from augur.etf import (FUND_APPLICABLE_PERSONAS, is_crypto, is_non_company,
                                   is_technical_half)
            half = is_technical_half(context)
            if not half and not is_non_company(context):
                return self._localize_meta(raw(self, context, *args, **kw), context)
            if getattr(self, "agent_id", "") not in FUND_APPLICABLE_PERSONAS:
                # v15: crypto (BTC-USD) has no company financials either;
                # company-rule personas used to score its zeros as strengths
                # ("debt 0%, financial strength 8/10").
                # v15.1: a company replayed without point-in-time filings
                # (time machine, A-share / HK) abstains the same way.
                return self._fund_not_applicable(
                    context, reason="crypto" if is_crypto(context)
                    else "no_pit_filings" if half else "fund")
            # v14.1: a persona with a dedicated fund path (``analyze_fund``)
            # reads only technical / macro / ETF-profile fields; one without
            # (dalio) runs its own rules, which are already technical-only.
            fund_path = getattr(self, "analyze_fund", None)
            resp = fund_path(context) if callable(fund_path) else raw(self, context, *args, **kw)
            if isinstance(resp, AgentResponse) and not resp.metadata.get("not_applicable"):
                resp.metadata["fund_reading"] = True
                resp.metadata.setdefault("asset_type", str(getattr(context, "asset_type", "") or "fund").lower())
            return self._localize_meta(resp, context)

        analyze._augur_fund_guard = True
        cls.analyze = analyze

    def _localize_meta(self, resp: Any, context: Any) -> Any:
        """Swap ``metadata["philosophy"]`` keywords for the context language."""
        meta = getattr(resp, "metadata", None)
        if isinstance(meta, dict) and "philosophy" in meta:
            lang = lang_of(getattr(context, "lang", None))
            if lang != "zh":
                meta["philosophy"] = self.philosophy_text(lang)
        return resp

    def _fund_not_applicable(self, context: "MarketContext", reason: str = "fund") -> AgentResponse:
        """Neutral abstention returned for funds instead of running company rules.

        ``reason="fund"``: the persona's rules are company rules.
        ``reason="fund_data_missing"``: the persona has a fund path but the
        technical inputs it needs (price, moving averages) are missing.
        ``reason="no_pit_filings"`` (v15.1): a company replayed without
        point-in-time filings; its rules need them. An abstention, not a
        neutral reading (``metadata["not_applicable"]``).
        """
        lang = lang_of(context)
        name = getattr(self, "name", "") or getattr(self, "agent_id", "")
        if lang != "zh" and getattr(self, "agent_id", ""):
            name = self.display_name(lang) or name
        asset_type = str(getattr(context, "asset_type", "") or "fund").lower()
        from augur.etf import reading_kind
        kind = reading_kind(context)
        if reason == "fund_data_missing":
            text = _t(f"common.{kind}_data_missing", lang, name=name)
        elif reason == "no_pit_filings":
            text = _t("common.no_pit_filings_not_applicable", lang, name=name)
        elif reason == "crypto":
            text = _t("common.crypto_not_applicable", lang, name=name)
        elif kind == "index":
            text = _t("common.index_not_applicable", lang, name=name)
        else:
            text = _t("common.fund_not_applicable", lang, name=name, asset=asset_type.upper())
        return AgentResponse(
            agent_id=getattr(self, "agent_id", ""),
            agent_name=name,
            signal=SignalType.NEUTRAL,
            confidence=0.0,
            score=5.0,
            reasoning=text,
            coverage_confidence=0.0,
            metadata={"not_applicable": True, "reason": reason, "asset_type": asset_type},
        )

    @staticmethod
    def _fund_technicals_missing(context: "MarketContext", need_macd: bool = False) -> bool:
        """True when a fund context lacks the minimum technical inputs.

        ``rsi`` defaults to 50 and cannot signal absence, so the zero
        sentinels of price and the 50/200-day averages are used instead.
        With ``need_macd``, MACD line, signal and histogram all at 0 also
        count as missing (they come from price history, which can fail
        while the quote still arrives).
        """
        price = getattr(context, "price", 0) or 0
        sma50 = getattr(context, "sma50", 0) or 0
        sma200 = getattr(context, "sma200", 0) or 0
        if not (price > 0 and sma50 > 0 and sma200 > 0):
            return True
        if need_macd and not any(
            getattr(context, k, 0) for k in ("macd", "macd_signal", "macd_histogram")
        ):
            return True
        return False

    def __init__(
        self,
        agent_id: str,
        name: str,
        identity: str,
        philosophy: List[str],
        scoring_weights: Dict[str, float],
        thresholds: Dict[str, float],
        biases: Dict[str, Any] = None
    ):
        self.agent_id = agent_id
        self.name = name
        self.identity = identity
        self.philosophy = philosophy
        self.scoring_weights = scoring_weights
        self.thresholds = thresholds
        self.biases = biases or {}
        self._merge_saved_thresholds()

    def _merge_saved_thresholds(self):
        """V5: overlay optimized thresholds from feedback/agent_hyperparams.json."""
        try:
            from augur.agent_hyperparams import load_optimized_thresholds
            saved = load_optimized_thresholds(self.agent_id)
            if saved:
                self.thresholds.update(saved)
        except Exception:
            pass

    def analyze(self, context: MarketContext) -> AgentResponse:
        """分析市场上下文并返回结果"""
        raise NotImplementedError

    # ---- v14.2 i18n helpers (see augur.i18n, docs/I18N.md) ----
    def tr(self, context: Any) -> Translator:
        """Translator bound to the context's language and this persona's
        catalog namespace (``augur/locales/<agent_id>.py``)."""
        return Translator(lang_of(context), self.agent_id)

    def fund_tr(self, context: Any) -> Translator:
        """Translator for a fund-path reading (v15): every message also gets
        ``asset`` / ``reading`` / ``reading_title`` / ``basis`` for the asset
        actually read (fund, index or crypto), so "基金读数" / "Fund reading"
        only appears for funds. ETF text is unchanged."""
        return FundTranslator(lang_of(context), self.agent_id, context)

    def display_name(self, lang: Any = None) -> str:
        """Persona name in ``lang``: the catalog ``<agent_id>.name`` entry when
        present (Chinese-named masters), else ``self.name``."""
        from augur.i18n import has
        lang = lang_of(lang)
        key = f"{getattr(self, 'agent_id', '')}.name"
        if lang != "zh" and has(key, lang):
            return _t(key, lang)
        return getattr(self, "name", "")

    def philosophy_text(self, lang: Any = None) -> List[str]:
        """Philosophy keywords in ``lang``; ``self.philosophy`` for zh or when
        the catalog has no ``<agent_id>.philosophy`` entry."""
        from augur.i18n import has
        lang = lang_of(lang)
        key = f"{getattr(self, 'agent_id', '')}.philosophy"
        if lang != "zh" and has(key, lang):
            return _t_list(key, lang)
        return list(getattr(self, "philosophy", []) or [])

    def identity_text(self, lang: Any = None) -> str:
        """Identity in ``lang``: ``self.identity`` for zh or when the catalog
        has no ``persona.identity_<agent_id>`` entry (YAML personas)."""
        from augur.i18n import has, template
        lang = lang_of(lang)
        key = f"persona.identity_{getattr(self, 'agent_id', '')}"
        if lang != "zh" and has(key, lang):
            return template(key, lang)
        return getattr(self, "identity", "") or ""

    def get_system_prompt(self, lang: Any = None) -> str:
        """System prompt in ``lang`` (default: ``AUGUR_LANG`` or zh).

        Personas with their own prompt keep it in the catalog as
        ``persona.prompt_<agent_id>``; the rest use ``persona.prompt_generic``.
        """
        from augur.i18n import has, template
        lang = lang_of(lang)
        own = f"persona.prompt_{getattr(self, 'agent_id', '')}"
        if has(own, lang) or has(own, "zh"):
            return template(own, lang)
        philosophy = self.philosophy_text(lang)
        return _t(
            "persona.prompt_generic", lang,
            name=self.display_name(lang) if lang != "zh" else self.name,
            identity=self.identity_text(lang),
            philosophy=_t("persona.philosophy_sep", lang).join(philosophy),
            focus=philosophy[0] if philosophy else _t("persona.focus_default", lang),
        )

    def _get_factor_score(self, factor: str, value: float, thresholds: Dict[str, float]) -> float:
        """根据阈值计算机因子评分 (0-10)"""
        return 5.0  # 默认中性

    def _calculate_signal(self, avg_score: float) -> SignalType:
        """根据评分计算信号"""
        bullish_threshold = self.thresholds.get("bullish_threshold", BULLISH_THRESHOLD)
        bearish_threshold = self.thresholds.get("bearish_threshold", BEARISH_THRESHOLD)

        if avg_score >= bullish_threshold:
            return SignalType.BULLISH
        elif avg_score <= bearish_threshold:
            return SignalType.BEARISH
        else:
            return SignalType.NEUTRAL

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "identity": self.identity,
            "philosophy": self.philosophy,
            "scoring_weights": self.scoring_weights,
            "thresholds": self.thresholds,
        }
