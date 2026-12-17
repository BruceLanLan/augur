# -*- coding: utf-8 -*-
"""
Agent Registry and Decision Coordinator

Contains:
  - AgentRegistry (Agent registration center)
  - DecisionCoordinator (Multi-agent coordinator)
  - DebateProtocol (Agent debate protocol)
  - Global instances and convenience functions
"""

import logging
import time
from typing import Dict, List, Optional
from threading import RLock
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FutureTimeoutError

from augur.personas.base import BaseAgent, MarketContext, AgentResponse, SignalType, DebateMessage

logger = logging.getLogger(__name__)

# ============ v8: Learning + Sentiment singletons ============
_singleton_lock = RLock()
_learning_engine = None
_sentiment_analyzer = None

def _get_learning_engine():
    global _learning_engine
    with _singleton_lock:
        if _learning_engine is None:
            from augur.learning import LearningEngine
            _learning_engine = LearningEngine()
        return _learning_engine


def _check_and_record_outcomes(le, ticker: str) -> Dict[str, object]:
    """
    For any unresolved predictions on `ticker` whose 30-day horizon may have
    passed, fetch price history and resolve each one at its own horizon
    (LearningEngine.resolve_from_prices). Runs silently — never raises.

    Returns {"attempted": bool, "resolved": int}. attempted=True means there
    were eligible (30+ calendar days old) pending predictions and a resolve was
    tried; resolved is how many predictions actually got an outcome (0 if
    nothing was eligible, or if the fetch/computation failed after an
    eligible attempt — those two cases are distinguished by "attempted").
    Used by resolve_pending_outcomes() below for sweep-wide accounting.
    """
    try:
        # Day-granular: a prediction made at 09:00:07 is eligible at 09:00
        # thirty days later; resolve_from_prices applies the exact rule.
        cutoff = time.time() - 29 * 86400
        pending = [
            p for p in le._predictions
            if p.get("ticker") == ticker
            and p.get("outcome") is None
            and p.get("timestamp", 0) <= cutoff
        ]
        if not pending:
            return {"attempted": False, "resolved": 0}

        # Long enough to find the entry close of any pending prediction; v1
        # fetched 2mo and applied one "latest 30-day return" to all of them.
        from augur.data import fetch_history
        # Must reach back to the oldest pending prediction: a "1y" window
        # left older ones with no nearby entry close forever.
        oldest = min(float(p.get("timestamp", 0) or 0) for p in pending)
        age_days = (time.time() - oldest) / 86400
        period = next((p for d, p in ((330, "1y"), (690, "2y"), (1780, "5y"), (3600, "10y"))
                       if age_days <= d), "max")
        hist = fetch_history(ticker, period=period)
        if not hist or len(hist) < 5:
            return {"attempted": True, "resolved": 0}
        closes = [(h.get("date"), h.get("close")) for h in hist if h.get("date") and h.get("close")]
        resolved = le.resolve_from_prices(ticker, closes, horizon_days=30)
        return {"attempted": True, "resolved": max(0, resolved)}
    except Exception:
        return {"attempted": True, "resolved": 0}


def resolve_pending_outcomes(le) -> Dict[str, int]:
    """Sweep every ticker with unresolved predictions and attempt to resolve
    any whose 30-day horizon has passed (see _check_and_record_outcomes /
    LearningEngine.resolve_from_prices). Nothing ages out.

    This is the scheduled-resolution counterpart to the existing per-ticker
    trigger in ConsensusEngine.compute() (which only fires for whatever
    ticker happens to be re-analyzed) — without it, a ticker that's never
    manually re-analyzed after 30+ days can never resolve, and its
    predictions eventually age past the 60-day cutoff and become
    permanently unresolvable. Intended to be called from a daily cron job
    (see augur.cron.run_watchlist_analysis) so pending predictions are
    swept regardless of whether their ticker is on the watchlist.

    Never raises. Returns {"resolved": total predictions resolved across
    all tickers, "failed": count of tickers that had eligible pending
    predictions but couldn't be resolved (fetch/compute failure),
    "still_pending": total pending predictions remaining after the sweep}.
    """
    try:
        tickers = le.get_pending_tickers()
    except Exception:
        tickers = []

    resolved_total = 0
    failed_total = 0
    for ticker in tickers:
        outcome = _check_and_record_outcomes(le, ticker)
        if outcome["attempted"]:
            if outcome["resolved"] > 0:
                resolved_total += outcome["resolved"]
            else:
                failed_total += 1

    still_pending = le.pending_count
    try:
        le.record_resolution_run(resolved_total, failed_total)
    except Exception:
        pass

    return {"resolved": resolved_total, "failed": failed_total, "still_pending": still_pending}


def _get_sentiment_analyzer():
    global _sentiment_analyzer
    with _singleton_lock:
        if _sentiment_analyzer is None:
            from augur.sentiment import SentimentAnalyzer
            _sentiment_analyzer = SentimentAnalyzer()
        return _sentiment_analyzer


# ============ Builtin agent manifest ============
# Maps agent_id -> (module_path, class_name) for lazy per-profile loading.
_BUILTIN_AGENTS: Dict[str, tuple] = {
    "arps":          ("augur.personas.arps",          "ArpsAgent"),
    "aschenbrenner": ("augur.personas.aschenbrenner", "AschenbrennerAgent"),
    "buffett":       ("augur.personas.buffett",        "BuffettAgent"),
    "cathie_wood":   ("augur.personas.cathie_wood",    "CathieWoodAgent"),
    "dalio":         ("augur.personas.dalio",          "DalioAgent"),
    "dan_bin":       ("augur.personas.dan_bin",        "DanBinAgent"),
    "dayu":          ("augur.personas.dayu",           "DayuAgent"),
    "duan_yongping": ("augur.personas.duan_yongping",  "DuanYongpingAgent"),
    "fisher":        ("augur.personas.fisher",         "FisherAgent"),
    "graham":        ("augur.personas.graham",         "GrahamAgent"),
    "li_lu":         ("augur.personas.li_lu",          "LiLuAgent"),
    "lynch":         ("augur.personas.lynch",          "LynchAgent"),
    "marks":         ("augur.personas.marks",          "MarksAgent"),
    "munger":        ("augur.personas.munger",         "MungerAgent"),
    "serenity":      ("augur.personas.serenity",       "SerenityAgent"),
    "soros":         ("augur.personas.soros",          "SorosAgent"),
    "thiel":         ("augur.personas.thiel",          "ThielAgent"),
    "zhang_lei":     ("augur.personas.zhang_lei",      "ZhangLeiAgent"),
}

# YAML personas whose id a built-in already uses: (agent_id, file name).
# Logged once per process at info level (the repo ships two shadowed
# examples, so a warning on every command would be noise); `augur
# list-personas` and `augur skill profiles` print the note explicitly.
_warned_shadowed: set = set()


def custom_persona_write_dir() -> Path:
    """Where new custom personas are saved: ``<data dir>/personas/custom``.

    Never the package / repo directory (read-only in a pip install, and a
    write there would leak into a git checkout)."""
    from augur.data_dir import get_data_dir
    return get_data_dir() / "personas" / "custom"


def custom_persona_dirs() -> List[Path]:
    """Existing directories the registry loads YAML personas from, highest
    precedence first: the data dir, then the legacy ``<repo>/personas/custom``,
    ``<package parent>/personas/custom`` (the pre-v15.0.1 dashboard location)
    and ``<cwd>/personas/custom``, kept so existing setups still load.
    On an id clash the first directory wins."""
    out: List[Path] = []
    for candidate in (
        custom_persona_write_dir(),
        Path(__file__).parent.parent.parent / "personas" / "custom",
        # where the dashboard saved personas before v15.0.1 (next to the
        # ``augur`` / ``dashboard`` packages)
        Path(__file__).parent.parent / "personas" / "custom",
        Path.cwd() / "personas" / "custom",
    ):
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if candidate.is_dir() and all(resolved != d.resolve() for d in out):
            out.append(candidate)
    return out


def _custom_persona_dir() -> Optional[Path]:
    """The highest-precedence existing custom persona directory (legacy helper)."""
    dirs = custom_persona_dirs()
    return dirs[0] if dirs else None


def _custom_persona_files() -> List[Path]:
    """YAML persona files across :func:`custom_persona_dirs`, in precedence order."""
    files: List[Path] = []
    for d in custom_persona_dirs():
        files.extend(sorted(d.glob("*.yaml")) + sorted(d.glob("*.yml")))
    return files


def builtin_persona_ids() -> List[str]:
    """Ids of the built-in (Python) personas. Custom personas may not reuse them."""
    return sorted(_BUILTIN_AGENTS)


# Personas registered at runtime (MCP ``augur_create_persona``). Every
# AgentRegistry built afterwards includes them, so tools that build a fresh
# registry see the same personas as ``get_registry()``.
_RUNTIME_PERSONAS: Dict[str, BaseAgent] = {}


def register_runtime_persona(agent: BaseAgent) -> None:
    """Register ``agent`` for this process (all registries, current and future).

    Raises ``ValueError`` when the id is a built-in persona's."""
    if agent.agent_id in _BUILTIN_AGENTS:
        raise ValueError(f"agent_id '{agent.agent_id}' is a built-in persona; choose another id")
    _RUNTIME_PERSONAS[agent.agent_id] = agent
    if _global_registry is not None:
        _global_registry.register(agent)


def _warn_shadowed(shadowed: List[tuple]) -> None:
    new = [s for s in shadowed if s not in _warned_shadowed]
    if not new:
        return
    _warned_shadowed.update(new)
    logger.info(
        "YAML persona(s) ignored, a built-in persona has the same id: %s. "
        "Rename agent_id in the YAML file to use it alongside the built-in.",
        ", ".join(f"{aid} ({name})" for aid, name in new),
    )


def shadowed_yaml_personas() -> List[tuple]:
    """``(agent_id, file name)`` of YAML personas a built-in shadows.

    Reads only the ``agent_id`` of each file (no persona import), honouring
    the active profile's ``enabled_personas`` like the registry does: a
    built-in that is not loaded does not shadow anything.
    """
    files = _custom_persona_files()
    if not files:
        return []
    try:
        import yaml
        from augur.workspace import get_enabled_personas
        enabled = set(get_enabled_personas())
    except Exception:
        return []
    builtin = {aid for aid in _BUILTIN_AGENTS if not enabled or aid in enabled}
    out = []
    for p in files:
        try:
            aid = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("agent_id")
        except Exception:
            continue
        if aid in builtin:
            out.append((aid, p.name))
    return out


def shadowed_yaml_note() -> str:
    """One-line CLI note for shadowed YAML personas, '' when there are none."""
    shadowed = shadowed_yaml_personas()
    if not shadowed:
        return ""
    return ("Note: YAML persona(s) not loaded, a built-in has the same id: "
            + ", ".join(f"{aid} ({name})" for aid, name in shadowed)
            + ". Rename agent_id in the YAML file to use it.")


def known_persona_ids() -> List[str]:
    """Every persona id that can run: built-ins, YAML personas in
    personas/custom/ and personas registered at runtime (MCP
    ``augur_create_persona``), regardless of the active profile's
    ``enabled_personas``. Reads only the YAML ``agent_id`` fields."""
    ids = set(_BUILTIN_AGENTS)
    files = _custom_persona_files()
    if files:
        try:
            import yaml
            for p in files:
                try:
                    aid = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("agent_id")
                except Exception:
                    continue
                if isinstance(aid, str) and aid:
                    ids.add(aid)
        except ImportError:
            pass
    ids.update(_RUNTIME_PERSONAS)
    if _global_registry is not None:
        ids.update(a.agent_id for a in _global_registry.get_all())
    return sorted(ids)


# ============ AgentRegistry ============

class AgentRegistry:
    """Agent registration center - manages and discovers agents"""

    def __init__(self):
        self._agents: Dict[str, BaseAgent] = {}
        self._lock = RLock()
        self.shadowed_yaml: List[tuple] = []
        self._register_default_agents()

    def _register_default_agents(self):
        """Register builtin agents, filtered to the active profile's enabled_personas.

        An empty enabled_personas list means "use all" (default behaviour).
        """
        import importlib
        try:
            from augur.workspace import get_enabled_personas
            enabled = set(get_enabled_personas())
        except Exception:
            enabled = set()

        to_load = (
            {aid: spec for aid, spec in _BUILTIN_AGENTS.items() if aid in enabled}
            if enabled
            else _BUILTIN_AGENTS
        )

        for agent_id, (module_path, class_name) in to_load.items():
            try:
                mod = importlib.import_module(module_path)
                cls = getattr(mod, class_name)
                self._agents[agent_id] = cls()
            except Exception as exc:
                logger.error("Failed to register builtin agent %s: %s", agent_id, exc)

        self._register_yaml_personas()

    def _register_yaml_personas(self):
        """Auto-load YAML personas from personas/custom/ next to repo root.

        Surface errors via logging so silent persona load failures are visible
        to operators. Per-file failures are already logged inside
        ``load_personas_from_dir``; we only log top-level (import / dir discovery)
        failures here.
        """
        try:
            from augur.persona_loader import load_personas_from_dir
            loaded = 0
            shadowed = []
            for custom_dir in custom_persona_dirs():
                for agent in load_personas_from_dir(custom_dir):
                    with self._lock:
                        # never overwrite built-in Python personas, nor a
                        # persona from a higher-precedence directory
                        if agent.agent_id not in self._agents:
                            self._agents[agent.agent_id] = agent
                            loaded += 1
                        elif agent.agent_id in _BUILTIN_AGENTS:
                            name = Path(getattr(agent, "source_path", "") or "?").name
                            shadowed.append((agent.agent_id, name))
            if loaded:
                logger.info("Loaded %d YAML persona(s)", loaded)
            self.shadowed_yaml = shadowed
            _warn_shadowed(shadowed)
            with self._lock:
                for aid, agent in _RUNTIME_PERSONAS.items():
                    if aid not in _BUILTIN_AGENTS:
                        self._agents[aid] = agent
        except Exception as exc:  # pragma: no cover - defensive top-level guard
            logger.error(
                "Failed to register YAML personas: %s: %s",
                type(exc).__name__, exc,
                exc_info=True,
            )

    def register(self, agent: BaseAgent) -> bool:
        """Register an agent"""
        with self._lock:
            self._agents[agent.agent_id] = agent
            return True

    def unregister(self, agent_id: str) -> bool:
        """Unregister an agent"""
        with self._lock:
            if agent_id in self._agents:
                del self._agents[agent_id]
                return True
            return False

    def get(self, agent_id: str) -> Optional[BaseAgent]:
        """Get an agent by ID"""
        with self._lock:
            return self._agents.get(agent_id)

    def get_all(self) -> List[BaseAgent]:
        """Get all agents"""
        with self._lock:
            return list(self._agents.values())

    def list_agents(self) -> List[Dict]:
        """List all agents info"""
        with self._lock:
            return [agent.to_dict() for agent in self._agents.values()]


# ============ DecisionCoordinator ============

class DecisionCoordinator:
    """
    Multi-agent decision coordinator

    Coordinates analysis from multiple agents, forms consensus or reports dissent.
    """

    def __init__(self, registry: AgentRegistry = None):
        self.registry = registry or get_registry()
        self._debate_history: List[DebateMessage] = []
        self._last_analysis_ms: float = 0.0

    def analyze_with_all(
        self,
        context: MarketContext,
        enabled_personas: Optional[List[str]] = None,
    ) -> Dict[str, AgentResponse]:
        """Analyze with all agents in parallel using ThreadPoolExecutor.

        When ``enabled_personas`` is non-empty, only those agent IDs are run.
        An empty list or ``None`` runs every registered agent.
        """
        agents = self.registry.get_all()
        if enabled_personas:
            allowed = set(enabled_personas)
            agents = [a for a in agents if a.agent_id in allowed]
        return self._run_agents(context, agents)

    def analyze_selected(self, context: MarketContext, agent_ids: List[str]) -> Dict[str, AgentResponse]:
        """Run exactly the personas in ``agent_ids`` (unknown ids are skipped).

        Unlike ``analyze_with_all``, an empty list runs nobody: the consensus
        is then withheld with ``withheld_code="no_personas"``. Same no-data
        gate as ``analyze_with_all``. Surfaces that let the user pick
        personas (committee, debate, compare, a single persona's opinion)
        go through here instead of calling ``agent.analyze`` themselves.
        """
        wanted = list(dict.fromkeys(agent_ids or []))
        by_id = {a.agent_id: a for a in self.registry.get_all()}
        return self._run_agents(context, [by_id[a] for a in wanted if a in by_id])

    def _run_agents(self, context: MarketContext, agents: List['BaseAgent']) -> Dict[str, AgentResponse]:
        """The persona-running choke point (v14.5.2).

        A context without analysable data (fetch failed, bare price quote, or
        a blank untagged context: ``context_lacks_analysis_data``) runs no
        persona at all: there are no persona scores to show anywhere, and
        ``get_consensus`` withholds with ``withheld_code="no_data"``.
        """
        from augur.consensus_display import context_lacks_analysis_data

        t0 = time.perf_counter()
        results = {}
        if context_lacks_analysis_data(context):
            self._last_analysis_ms = 0.0
            logger.debug("no analysable data for %s: no persona run",
                         getattr(context, "ticker", "?"))
            return results

        if not agents:
            self._last_analysis_ms = 0.0
            return results

        try:
            with ThreadPoolExecutor(max_workers=min(len(agents), 8)) as executor:
                future_to_agent = {
                    executor.submit(self._analyze_single, agent, context): agent
                    for agent in agents
                }
                for future in as_completed(future_to_agent):
                    agent = future_to_agent[future]
                    try:
                        results[agent.agent_id] = future.result(timeout=30)
                    except (TimeoutError, FutureTimeoutError):
                        results[agent.agent_id] = AgentResponse(
                            agent_id=agent.agent_id,
                            agent_name=agent.name,
                            signal=SignalType.ERROR,
                            confidence=0,
                            score=0,
                            reasoning="Analysis timed out"
                        )
                    except Exception as e:
                        err_msg = str(e).split('\n', 1)[0][:200]
                        results[agent.agent_id] = AgentResponse(
                            agent_id=agent.agent_id,
                            agent_name=agent.name,
                            signal=SignalType.ERROR,
                            confidence=0,
                            score=0,
                            reasoning=f"Analysis failed: {err_msg}"
                        )
        except Exception:
            # Fallback to sequential if threading fails
            for agent in agents:
                results[agent.agent_id] = self._analyze_single(agent, context)

        elapsed_ms = (time.perf_counter() - t0) * 1000
        # NOTE: _last_analysis_ms is stored on the instance and read by get_consensus.
        # Under concurrent requests on a singleton coordinator, this value may reflect
        # a different request's analysis time. This is acceptable because the timing is
        # informational telemetry (not a correctness concern). The consensus_ms value
        # in get_consensus is always accurate since it uses a local variable.
        self._last_analysis_ms = elapsed_ms
        logger.debug("analyze_with_all completed in %.1fms", elapsed_ms)
        return results

    def _analyze_single(self, agent: 'BaseAgent', context: MarketContext) -> AgentResponse:
        """Analyze with a single agent, handling exceptions."""
        try:
            return agent.analyze(context)
        except Exception as e:
            err_msg = str(e).split('\n', 1)[0][:200]
            return AgentResponse(
                agent_id=agent.agent_id,
                agent_name=agent.name,
                signal=SignalType.ERROR,
                confidence=0,
                score=0,
                reasoning=f"Analysis failed: {err_msg}"
            )

    def get_consensus(self, results: Dict[str, AgentResponse], ticker: str = "", date_str: str = None, context: MarketContext = None) -> AgentResponse:
        """Compute consensus signal with industry weighting."""
        from augur.consensus.engine import ConsensusEngine
        return ConsensusEngine().compute(
            results,
            ticker=ticker,
            date_str=date_str,
            context=context,
            analysis_ms=self._last_analysis_ms,
        )

    def add_debate_message(self, msg: DebateMessage) -> None:
        """Add a debate message to the history."""
        self._debate_history.append(msg)

    def get_debate_history(self) -> List[DebateMessage]:
        """Get debate history"""
        return self._debate_history

    def run_debate(
        self,
        context: MarketContext,
        rounds: int = 2,
        initial_results: Optional[Dict[str, AgentResponse]] = None,
        enabled_personas: Optional[List[str]] = None,
    ) -> Dict[str, AgentResponse]:
        """
        Run multi-round debate

        Args:
            context: Market context
            rounds: Number of debate rounds
            initial_results: Optional pre-computed agent responses to debate from
            enabled_personas: When initial_results is None, filter agents for first round

        Returns:
            Final agent positions
        """
        if initial_results is not None:
            current_results = initial_results
        else:
            current_results = self.analyze_with_all(context, enabled_personas=enabled_personas)

        for round_num in range(rounds - 1):
            debate_summary = self._build_debate_summary(current_results)

            for agent_id, result in current_results.items():
                if result.signal == SignalType.ERROR:
                    continue
                dissent = self._find_disagreement(current_results, agent_id)
                result.key_findings.append(
                    f"[Debate {round_num+1}] {debate_summary.splitlines()[0]}; "
                    f"considering {dissent} viewpoint"
                )

        # Minority report
        valid_results = {k: v for k, v in current_results.items() if v.signal != SignalType.ERROR}
        bearish_agents = [aid for aid, r in valid_results.items() if r.signal == SignalType.BEARISH]
        if 1 <= len(bearish_agents) <= 2 and len(valid_results) >= 4:
            minority_report = {
                "minority_agents": bearish_agents,
                "minority_report": "Minority dissent: " + "; ".join(
                    current_results[aid].reasoning[:200] for aid in bearish_agents
                )
            }
            for r in current_results.values():
                r.metadata["minority_report"] = minority_report

        return current_results

    def _build_debate_summary(self, results: Dict[str, AgentResponse]) -> str:
        """Build debate summary"""
        from augur.consensus_display import score_fixed
        lines = ["=== Agent Positions ==="]
        for agent_id, result in results.items():
            if result.signal != SignalType.ERROR:
                lines.append(f"{result.agent_name}: {result.signal.value} ({score_fixed(result.score)}/10)")
        return "\n".join(lines)

    def _find_disagreement(self, results: Dict[str, AgentResponse], agent_id: str) -> str:
        """Find the agent with maximum disagreement"""
        target = results.get(agent_id)
        if not target:
            return "other agents"

        max_diff = 0
        max_diff_agent = "other agents"

        for other_id, other in results.items():
            if other_id == agent_id or other.signal == SignalType.ERROR:
                continue
            diff = abs(target.score - other.score)
            if diff > max_diff:
                max_diff = diff
                max_diff_agent = other.agent_name

        return max_diff_agent


# ============ DebateProtocol ============

class DebateProtocol:
    """Agent debate protocol"""

    def __init__(self, coordinator: DecisionCoordinator):
        self.coordinator = coordinator
        self.debate_rounds = 0

    def initiate_debate(self, context: MarketContext, topic: str = "investment_decision") -> Dict[str, AgentResponse]:
        """Initiate a debate"""
        self.debate_rounds += 1
        initial_positions = self.coordinator.analyze_with_all(context)
        messages = self._generate_debate_messages(initial_positions, topic)
        final_positions = self._collect_responses(context, messages)
        return final_positions

    def _generate_debate_messages(self, positions: Dict[str, AgentResponse], topic: str) -> List[DebateMessage]:
        """Generate debate messages"""
        from augur.consensus_display import score_fixed
        messages = []
        for agent_id, position in positions.items():
            if position.signal == SignalType.ERROR:
                continue
            msg = DebateMessage(
                from_agent=position.agent_name,
                topic=topic,
                content=f"My position is {position.signal.value} ({score_fixed(position.score)}/10): {position.reasoning[:200]}..."
            )
            messages.append(msg)
            self.coordinator.add_debate_message(msg)
        return messages

    def _collect_responses(self, context: MarketContext, messages: List[DebateMessage]) -> Dict[str, AgentResponse]:
        """Collect agent responses to debate"""
        return self.coordinator.analyze_with_all(context)

    def get_debate_summary(self) -> str:
        """Get debate summary"""
        history = self.coordinator.get_debate_history()
        if not history:
            return "No debate records"
        lines = [f"Debate rounds: {self.debate_rounds}", "=" * 40]
        for msg in history[-5:]:
            lines.append(f"[{msg.from_agent}] {msg.content[:100]}...")
        return "\n".join(lines)


# ============ Global instances and convenience functions ============

_global_registry: Optional[AgentRegistry] = None
_global_coordinator: Optional[DecisionCoordinator] = None


def get_registry() -> AgentRegistry:
    """Get global agent registry"""
    global _global_registry
    with _singleton_lock:
        if _global_registry is None:
            _global_registry = AgentRegistry()
        return _global_registry


def get_coordinator() -> DecisionCoordinator:
    """Get global coordinator"""
    global _global_coordinator
    with _singleton_lock:
        if _global_coordinator is None:
            _global_coordinator = DecisionCoordinator(get_registry())
        return _global_coordinator


def get_agent(agent_id: str) -> Optional[BaseAgent]:
    """Get a specific agent"""
    return get_registry().get(agent_id)


def analyze_with_agents(context: MarketContext) -> Dict[str, AgentResponse]:
    """Analyze with all agents"""
    return get_coordinator().analyze_with_all(context)
