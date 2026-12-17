# -*- coding: utf-8 -*-
"""
YAML Persona Loader - define custom agent personas via YAML config files.

Each YAML file describes a persona with factors and scoring rules.

Usage:
    from augur.persona_loader import load_persona_yaml, load_personas_from_dir
    from augur.registry import get_registry

    agent = load_persona_yaml("personas/my_quant.yaml")
    get_registry().register(agent)

    # or bulk-load a directory
    for agent in load_personas_from_dir("personas/custom/"):
        get_registry().register(agent)
"""

from __future__ import annotations

import logging
import math
import re
from pathlib import Path
from typing import Dict, List

from augur.personas.base import AgentResponse, BaseAgent, MarketContext, SignalType
from augur.rounding import ScoreFloat

logger = logging.getLogger(__name__)

# Fields of MarketContext that rules may reference
_CTX_FIELDS = {
    f.name for f in MarketContext.__dataclass_fields__.values()  # type: ignore[attr-defined]
} if hasattr(MarketContext, "__dataclass_fields__") else set()


def _eval_rule_condition(condition: str, ctx: MarketContext) -> bool:
    """Safely evaluate a boolean rule condition string against a MarketContext.

    Uses AST-based validation to prevent arbitrary code execution.
    Only allows comparisons, boolean ops, arithmetic, constants, and
    names from the MarketContext namespace.
    """
    import ast

    ns = {field: getattr(ctx, field, 0) for field in _CTX_FIELDS}
    ns.update({"True": True, "False": False})

    # Allowed AST node types for safe evaluation
    _ALLOWED_NODES = (
        ast.Expression,
        ast.Compare,
        ast.BoolOp,
        ast.BinOp,
        ast.UnaryOp,
        ast.Constant,
        ast.Name,
        ast.Load,
        # List/tuple literals for membership tests (``sector in ['A', 'B']``);
        # their elements are vetted by the same walk below.
        ast.List,
        ast.Tuple,
        # Comparison operators
        ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
        ast.Is, ast.IsNot, ast.In, ast.NotIn,
        # Boolean operators
        ast.And, ast.Or, ast.Not,
        # Arithmetic operators
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
        ast.USub, ast.UAdd,
    )

    try:
        tree = ast.parse(condition, mode="eval")
    except SyntaxError:
        logger.warning("Invalid condition syntax: %s", condition)
        return False

    # Walk the AST and reject unsafe nodes
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            logger.warning(
                "Blocked unsafe AST node %s in condition: %s",
                type(node).__name__, condition,
            )
            return False
        # Only allow Name nodes that reference the allowed namespace
        if isinstance(node, ast.Name) and node.id not in ns:
            logger.warning(
                "Blocked unknown name '%s' in condition: %s",
                node.id, condition,
            )
            return False

    try:
        code = compile(tree, "<condition>", "eval")
        return bool(eval(code, {"__builtins__": {}}, ns))  # noqa: S307
    except Exception:
        return False


def _sanitize_threshold(value: object, default: float) -> float:
    """Reject bool/NaN YAML threshold values that would skew signals."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    if not math.isfinite(float(value)):
        return default
    return float(value)


def _normalize_factor_weights(
    factors: Dict[str, float], scoring_weights: Dict[str, float]
) -> Dict[str, float]:
    """Normalize scoring weights to factor keys so totals stay in [0, 10]."""
    weights = {}
    for key in factors:
        raw = scoring_weights.get(key, 0.0)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            weights[key] = 0.0
        else:
            weights[key] = max(0.0, float(raw))
    total = sum(weights.values())
    if total <= 0:
        share = 1.0 / len(factors)
        return {key: share for key in factors}
    return {key: value / total for key, value in weights.items()}


def _compute_factor(factor_def: Dict, ctx: MarketContext) -> float:
    base = factor_def.get("base", 5)
    if isinstance(base, bool) or not isinstance(base, (int, float)):
        score = 5.0
    else:
        score = float(base)
    for rule in factor_def.get("rules", []):
        condition = rule.get("if", "False")
        delta_raw = rule.get("add", 0)
        if isinstance(delta_raw, bool) or not isinstance(delta_raw, (int, float)):
            delta = 0.0
        else:
            delta = float(delta_raw)
        if _eval_rule_condition(condition, ctx):
            score += delta
    return min(max(score, 0.0), 10.0)


class YamlAgent(BaseAgent):
    """A dynamically-defined agent loaded from a YAML persona file."""

    def __init__(self, spec: Dict):
        super().__init__(
            agent_id=spec["agent_id"],
            name=spec["name"],
            identity=spec.get("identity", ""),
            philosophy=spec.get("philosophy", []),
            scoring_weights=spec.get("scoring_weights", {}),
            thresholds=spec.get("thresholds", {"bullish_threshold": 7.0, "bearish_threshold": 4.0}),
            biases=spec.get("biases", {}),
        )
        self._factor_defs: Dict[str, Dict] = spec.get("factors", {})
        self._spec = spec
        raw_thresholds = spec.get("thresholds", {})
        self.thresholds = {
            "bullish_threshold": _sanitize_threshold(
                raw_thresholds.get("bullish_threshold"), 7.0
            ),
            "bearish_threshold": _sanitize_threshold(
                raw_thresholds.get("bearish_threshold"), 4.0
            ),
        }

    def get_system_prompt(self, lang=None) -> str:
        # YAML personas are written in English; ``lang`` is accepted for API parity.
        return f"""You are a {self.name}-style investor (YAML custom persona).
Identity: {self.identity}
Philosophy: {', '.join(self.philosophy)}
"""

    def analyze(self, context: MarketContext) -> AgentResponse:
        factors: Dict[str, float] = {}
        for factor_name, factor_def in self._factor_defs.items():
            factors[factor_name] = _compute_factor(factor_def, context)

        # Fallback: if no factors defined, return neutral
        if not factors:
            return AgentResponse(
                agent_id=self.agent_id,
                agent_name=self.name,
                signal=SignalType.NEUTRAL,
                confidence=0.3,
                score=5.0,
                reasoning=f"## {self.name}\nNo factor rules defined.",
                key_findings=[],
                risks=["YAML persona has no factor rules - using neutral default"],
                metadata={"philosophy": self.philosophy},
                coverage_confidence=0.3,
            )

        norm_weights = _normalize_factor_weights(factors, self.scoring_weights)
        total_score = sum(factors[k] * norm_weights[k] for k in factors)
        total_score = max(0.0, min(10.0, total_score))
        avg_score = sum(factors.values()) / len(factors)
        signal = self._calculate_signal(total_score)
        confidence = min(0.80, 0.4 + avg_score / 20.0)

        bullish_th = self.thresholds.get("bullish_threshold", 7.0)
        bearish_th = self.thresholds.get("bearish_threshold", 4.0)

        factor_lines = "\n".join(
            f"- {k}: {ScoreFloat(v):.1f}/10" for k, v in factors.items()
        )
        reasoning = f"""## {self.name} Analysis for {context.ticker}

{factor_lines}

**Score: {ScoreFloat(total_score):.1f}/10**
Signal: {'Bullish' if total_score >= bullish_th else 'Bearish' if total_score <= bearish_th else 'Neutral'}
"""
        coverage_confidence = min(1.0, len(self._factor_defs) / max(1, len(self.scoring_weights)))

        return AgentResponse(
            agent_id=self.agent_id,
            agent_name=self.name,
            signal=signal,
            confidence=confidence,
            score=total_score,
            reasoning=reasoning,
            key_findings=[],
            risks=[],
            metadata={"factors": factors, "philosophy": self.philosophy},
            coverage_confidence=coverage_confidence,
        )


AGENT_ID_RE = re.compile(r"\A[a-z0-9_-]{1,50}\Z")  # \Z: "$" would accept a trailing newline
MAX_NAME_LEN = 80
_FORBIDDEN_NAME_CHARS = set("<>\"`")
MAX_PERSONA_YAML_BYTES = 10240


def _check_plain_text(spec: Dict) -> None:
    """Name and weight keys of a persona submitted through the dashboard or
    MCP: plain text (no ``< > " ` `` or control characters). Pages escape
    them too; this is defence in depth. Files already on disk are not held
    to it (``_validate_spec``), so existing personas keep loading."""
    def bad(text: str, limit: int) -> bool:
        return (not text.strip() or len(text) > limit
                or any(c in _FORBIDDEN_NAME_CHARS or ord(c) < 32 for c in text))

    if bad(spec["name"], MAX_NAME_LEN):
        raise ValueError(
            f"name must be 1-{MAX_NAME_LEN} characters of plain text "
            "(no < > \" ` or control characters)")
    for key in spec["scoring_weights"]:
        if bad(key, 64):
            raise ValueError(
                f"scoring_weights key {key!r} is invalid "
                "(1-64 characters, no < > \" ` or control characters)")


def validate_custom_persona(yaml_content: str, agent_id: str | None = None) -> Dict:
    """Validate user-supplied persona YAML (dashboard and MCP) and return the spec.

    Raises ``ValueError`` with a user-facing message when the YAML is not a
    valid persona, its ``agent_id`` does not match ``agent_id`` (when given),
    or the id is a built-in persona's.
    """
    import yaml

    if agent_id is not None and (not isinstance(agent_id, str) or not AGENT_ID_RE.match(agent_id)):
        raise ValueError(
            "Invalid agent_id: 1-50 lowercase letters, digits, hyphens or underscores")
    if not yaml_content or not yaml_content.strip():
        raise ValueError("YAML content cannot be empty")
    if len(yaml_content.encode("utf-8")) > MAX_PERSONA_YAML_BYTES:
        raise ValueError("YAML content too large (max 10KB)")
    try:
        spec = yaml.safe_load(yaml_content)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML content: {exc}") from exc
    if not isinstance(spec, dict):
        raise ValueError("YAML content must be a mapping")
    if agent_id is not None:
        spec_id = spec.get("agent_id", agent_id)
        if spec_id != agent_id:
            raise ValueError(
                f"agent_id in the YAML ({spec_id!r}) does not match the requested id ({agent_id!r})")
        spec["agent_id"] = agent_id
    _validate_spec(spec, Path("<input>"))
    _check_plain_text(spec)
    from augur.registry import builtin_persona_ids
    if spec["agent_id"] in builtin_persona_ids():
        raise ValueError(
            f"agent_id '{spec['agent_id']}' is a built-in persona; choose another id")
    return spec


def load_persona_yaml(path: str | Path) -> YamlAgent:
    """Load a single YAML persona file and return a YamlAgent instance."""
    try:
        import yaml
    except ImportError as exc:
        raise ImportError("pyyaml is required for YAML persona loading: pip install pyyaml") from exc

    path = Path(path)
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    _validate_spec(spec, path)
    logger.debug("Loaded YAML persona: %s from %s", spec.get("agent_id"), path)
    agent = YamlAgent(spec)
    agent.source_path = str(path)
    return agent


def load_personas_from_dir(directory: str | Path) -> List[YamlAgent]:
    """Load all *.yaml / *.yml persona files from a directory."""
    directory = Path(directory)
    agents = []
    for p in sorted(directory.glob("*.yaml")) + sorted(directory.glob("*.yml")):
        try:
            agents.append(load_persona_yaml(p))
        except Exception as exc:
            logger.warning("Failed to load persona from %s: %s", p, exc)
    return agents


def _validate_spec(spec: Dict, path: Path) -> None:
    if not isinstance(spec, dict):
        raise ValueError(f"YAML persona {path} must be a mapping")
    required = ["agent_id", "name", "scoring_weights"]
    missing = [k for k in required if k not in spec]
    if missing:
        raise ValueError(f"YAML persona {path} is missing required keys: {missing}")

    # Validate agent_id format
    agent_id = spec["agent_id"]
    if not isinstance(agent_id, str) or not AGENT_ID_RE.match(agent_id):
        raise ValueError(
            f"YAML persona {path}: agent_id '{agent_id}' is invalid. "
            "Only lowercase letters, digits, underscores, and hyphens are allowed "
            "(at most 50 characters)."
        )

    if not isinstance(spec["name"], str) or not spec["name"].strip():
        raise ValueError(f"YAML persona {path}: name must be a non-empty string")
    if not isinstance(spec["scoring_weights"], dict) or not spec["scoring_weights"]:
        raise ValueError(f"YAML persona {path}: scoring_weights must be a non-empty mapping")
    for key in spec["scoring_weights"]:
        if not isinstance(key, str) or not key:
            raise ValueError(f"YAML persona {path}: scoring_weights key {key!r} must be a string")

    # Validate scoring_weights values are between 0 and 1.0
    for key, val in spec["scoring_weights"].items():
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(
                f"YAML persona {path}: scoring_weights['{key}'] must be numeric, got {type(val).__name__}"
            )
        if not math.isfinite(val) or val < 0 or val > 1.0:
            raise ValueError(
                f"YAML persona {path}: scoring_weights['{key}']={val} is out of range [0, 1.0]"
            )

    # Validate philosophy is a list
    if "philosophy" in spec and not isinstance(spec["philosophy"], list):
        logger.warning(
            "Persona %s: 'philosophy' should be a list, got %s",
            agent_id, type(spec["philosophy"]).__name__,
        )

    # Validate thresholds: bullish_threshold > bearish_threshold
    if "thresholds" in spec:
        thresholds = spec["thresholds"]
        bullish_th = thresholds.get("bullish_threshold")
        bearish_th = thresholds.get("bearish_threshold")
        if bullish_th is not None and bearish_th is not None:
            if bullish_th <= bearish_th:
                logger.warning(
                    "Persona %s: bullish_threshold (%.2f) should be > bearish_threshold (%.2f)",
                    agent_id, bullish_th, bearish_th,
                )

    total_w = sum(spec["scoring_weights"].values())
    if abs(total_w - 1.0) > 0.05:
        logger.warning(
            "Persona %s scoring_weights sum to %.3f (expected ~1.0) - will be used as-is",
            spec["agent_id"], total_w,
        )
