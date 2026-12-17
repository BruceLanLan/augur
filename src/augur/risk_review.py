# -*- coding: utf-8 -*-
"""
Risk Review — structured risk-factor review and covenant compliance analysis.

Identifies new, removed, and escalated risk factors between consecutive
SEC filings, and evaluates covenant compliance against financial data.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Risk Review Models
# ---------------------------------------------------------------------------

@dataclass
class RiskItem:
    """A single risk factor extracted from a filing."""

    risk_id: str
    category: str           # "market" | "operational" | "financial" | "legal" | "competitive" | "regulatory"
    description: str
    severity: str           # "critical" | "high" | "medium" | "low"
    is_new: bool = False
    is_escalated: bool = False  # 措辞升级 (e.g. "may" → "will likely")
    is_removed: bool = False
    previous_description: str = ""
    source_section: str = ""    # "Item 1A", etc.
    is_modified: bool = False   # matched a prior risk whose text changed
    similarity: float = 0.0     # 0-1 text similarity to the matched prior risk (0 = unmatched)


@dataclass
class RiskReviewReport:
    """Complete risk-factor review report comparing two filings."""

    ticker: str
    filing_accession: str
    total_risks: int
    new_risks: List[RiskItem] = field(default_factory=list)
    escalated_risks: List[RiskItem] = field(default_factory=list)
    removed_risks: List[RiskItem] = field(default_factory=list)
    unchanged_risks: int = 0
    critical_risks: List[RiskItem] = field(default_factory=list)
    summary: str = ""
    # Matched to a prior risk but reworded (similarity < UNCHANGED_SIMILARITY)
    # or escalated. new + modified + unchanged = total; escalated ⊆ modified.
    modified_risks: List[RiskItem] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Risk Reviewer
# ---------------------------------------------------------------------------

class RiskReviewer:
    """Review and compare risk factors between SEC filings.

    Extracts risk items from filing text, categorizes them, and compares
    against a previous filing to identify new, removed, and escalated risks.
    """

    # Severity from wording, most severe first (v15 recalibration). Before
    # v15 "critical" fired on any "critical" / "severe" / "catastrophic" /
    # "could materially adversely": on 1,026 risks of 37 large US filers
    # (latest 10-Ks) 176 were critical, mostly from "critical to",
    # "critical infrastructure", "critical accounting", "severe weather" and
    # "catastrophic events", while the equivalent boilerplate "could have a
    # material adverse effect" scored low. Now:
    # * critical -- the filer says the risk threatens the company itself
    #   (going concern, substantial doubt, existential, survival, losing the
    #   investment, a severe / catastrophic effect on us). None of the 37
    #   large filers uses such words, so they get no critical risks.
    # * high -- every form of the material / significant / substantial /
    #   severe / serious adverse-effect boilerplate, treated alike.
    # * medium -- any other adverse or negative effect, or harm.
    # * low -- none of these.
    # It measures how strongly the filing words a risk, not its impact.
    _SEVERITY_PATTERNS = [
        (re.compile(
            r"\b(?:going\s+concern|substantial\s+doubt|existential"
            r"|threaten(?:s|ed)?\s+(?:our|its|the\s+company['’]s)\s+(?:survival|viability|existence|ability\s+to\s+continue)"
            r"|(?:lose|loss\s+of)\s+(?:all|substantially\s+all|some\s+or\s+all|all\s+or\s+(?:part|a\s+portion)|part\s+or\s+all)"
            r"\s+of\s+(?:your|their|the(?:ir)?|an?)\s+investment"
            r"|(?:severe|catastrophic)\s+(?:adverse\s+)?(?:effect|impact|consequences|harm)\s+on\s+(?:us|our|the\s+company))",
            re.IGNORECASE), "critical"),
        (re.compile(
            r"\b(?:material(?:ly)?(?:\s+and)?\s+advers|significant(?:ly)?(?:\s+and)?\s+advers"
            r"|substantial(?:ly)?(?:\s+and)?\s+advers"
            r"|severe(?:ly)?\s+(?:advers|harm|damag|impact|affect)|serious(?:ly)?\s+(?:advers|harm|damag|impact|affect))",
            re.IGNORECASE), "high"),
        (re.compile(r"\b(?:advers(?:e|ely)|negative(?:ly)?\s+(?:affect|impact|effect)|harm)", re.IGNORECASE), "medium"),
    ]

    # Escalation keyword pairs: tentative → definite
    _ESCALATION_PAIRS = [
        ("may", "will"),
        ("might", "will"),
        ("could", "likely"),
        ("possible", "probable"),
        ("uncertain", "expected"),
        ("potential", "anticipated"),
        ("may adversely", "will adversely"),
        ("could adversely", "will likely adversely"),
        ("could", "is expected to"),
        ("subject to", "exposed to"),
    ]

    # Category keyword mappings
    _CATEGORY_KEYWORDS = {
        "market": [
            "market condition", "interest rate", "inflation", "recession",
            "commodity price", "currency exchange", "stock price",
            "market volatility", "economic downturn", "economic condition",
            "demand fluctuation", "pricing pressure", "market disruption",
        ],
        "operational": [
            "supply chain", "manufacturing", "production", "logistics",
            "information technology", "cybersecurity", "system failure",
            "data breach", "business continuity", "key personnel",
            "labor", "workforce", "retention", "outsourcing",
            "infrastructure", "capacity constraint", "quality control",
            "defect", "product recall", "warranty",
            "cyber", "cyberattack", "unauthorized access",
        ],
        "financial": [
            "liquidity", "credit", "debt", "leverage", "cash flow",
            "impairment", "write-down", "goodwill", "tax rate",
            "capital requirement", "financing", "refinancing",
            "credit rating", "counterparty", "default", "credit risk",
            "pension", "hedging", "derivative",
        ],
        "legal": [
            "litigation", "lawsuit", "litigate", "legal proceeding",
            "intellectual property", "patent", "trademark", "copyright",
            "contractual dispute", "indemnification", "liability",
            "settlement", "arbitration", "class action",
        ],
        "competitive": [
            "competition", "competitor", "competitive pressure",
            "market share", "industry consolidation", "disruptive technology",
            "new entrant", "substitute product", "pricing competition",
            "competitive advantage", "barriers to entry",
        ],
        "regulatory": [
            "regulation", "regulatory", "compliance", "government",
            "legislation", "policy change", "trade restriction",
            "tariff", "export control", "antitrust", "environmental regulation",
            "data privacy", "gdpr", "sec", "fda", "epa",
            "licensing", "permit", "sanction", "anti-corruption",
            "climate change", "governmental",
        ],
    }
    # A keyword in the risk's opening sentence (its heading) counts this many
    # times: the heading says what the risk is about, the body lists
    # consequences ("... could result in litigation and liability").
    _HEADING_WEIGHT = 3

    # Two risk factors are the same risk when the word-sequence similarity of
    # their full text (heading + body, difflib ratio) reaches MATCH_SIMILARITY.
    # On AAPL's FY2025 -> FY2026 Item 1A, every true pair scored >= 0.51 and
    # every other pair <= 0.24 (a genuinely new AI risk peaked at 0.14).
    MATCH_SIMILARITY = 0.40
    # At or above this the text is treated as unchanged (date / number edits).
    UNCHANGED_SIMILARITY = 0.95

    # The section's opening paragraph is usually boilerplate ("The following
    # summarizes factors that could have a material adverse effect ...") and
    # contains strong words, so it must not be scored as a (critical) risk.
    _INTRO_START = re.compile(
        r"^(?:the following (?:summarizes|summary|describes|discussion|risk factors|is a)"
        r"|(?:you|investors|readers) should (?:carefully )?consider"
        r"|in addition to the other information"
        r"|investing in (?:our|the company'?s?) (?:securities|common stock|shares|stock) involves"
        r"|this (?:section|item) (?:describes|summarizes|discusses))",
        re.IGNORECASE,
    )
    _INTRO_ANYWHERE = re.compile(
        r"(?:risks?|factors?)(?: and uncertainties)? (?:described|set forth|discussed|outlined|summarized) below"
        r"|(?:not|are not) (?:exhaustive|the only risks)",
        re.IGNORECASE,
    )

    def __init__(self, ticker: str = "", lang=None):
        self._ticker = ticker.upper()
        self._lang = lang  # summary language (augur.i18n: explicit > AUGUR_LANG > zh)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def review(
        self,
        new_filing_text: str,
        prev_filing_text: str = "",
        filing_accession: str = "",
        source_section: str = "Item 1A",
    ) -> RiskReviewReport:
        """Compare risk factors between two filings and produce a review report.

        Args:
            new_filing_text: Full text (or risk-factor section) of the newer filing.
            prev_filing_text: Full text (or risk-factor section) of the older filing.
            filing_accession: SEC accession number for the new filing.
            source_section: Section identifier (e.g. "Item 1A").

        Returns:
            A RiskReviewReport summarizing all changes.
        """
        new_pairs = self._extract_with_text(new_filing_text)
        prev_pairs = self._extract_with_text(prev_filing_text) if prev_filing_text else []
        new_risks = [r for r, _ in new_pairs]
        prev_risks = [r for r, _ in prev_pairs]

        matches = self._assign_matches([t for _, t in new_pairs], [t for _, t in prev_pairs])

        new_risk_items: List[RiskItem] = []
        modified: List[RiskItem] = []
        escalated: List[RiskItem] = []
        unchanged = 0
        matched_prev = set()

        for i, risk in enumerate(new_risks):
            if i not in matches:
                risk.is_new = True
                new_risk_items.append(risk)
                continue
            j, score = matches[i]
            prev = prev_risks[j]
            matched_prev.add(j)
            risk.similarity = round(score, 3)
            risk.previous_description = prev.description
            if self._is_escalated(risk.description, prev.description):
                risk.is_escalated = True
                escalated.append(risk)
            if risk.is_escalated or score < self.UNCHANGED_SIMILARITY:
                risk.is_modified = True
                modified.append(risk)
            else:
                unchanged += 1

        removed: List[RiskItem] = []
        for j, prev_risk in enumerate(prev_risks):
            if j not in matched_prev:
                prev_risk.is_removed = True
                removed.append(prev_risk)

        # Most-changed first: that is where a reader should look.
        modified.sort(key=lambda r: r.similarity)
        critical = [r for r in new_risks if r.severity == "critical"]

        return RiskReviewReport(
            ticker=self._ticker,
            filing_accession=filing_accession,
            total_risks=len(new_risks),
            new_risks=new_risk_items,
            escalated_risks=escalated,
            removed_risks=removed,
            unchanged_risks=unchanged,
            critical_risks=critical,
            summary=self._build_summary(
                len(new_risks), len(new_risk_items), len(escalated),
                len(removed), len(critical), len(modified), lang=self._lang,
            ),
            modified_risks=modified,
        )

    def extract_risks(self, filing_text: str) -> List[RiskItem]:
        """Extract risk items from a filing text.

        Splits the risk-factor section into individual risk paragraphs,
        then categorizes and scores each one.

        Args:
            filing_text: Raw filing text or risk-factor section.

        Returns:
            List of RiskItem objects extracted from the text.
        """
        return [risk for risk, _ in self._extract_with_text(filing_text)]

    def _extract_with_text(self, filing_text: str) -> List[Tuple[RiskItem, str]]:
        """``extract_risks`` plus each risk's full paragraph text (for matching)."""
        if not filing_text or not filing_text.strip():
            return []

        # Split into risk paragraphs using common section delimiters
        paragraphs = [p.strip() for p in self._split_into_risks(filing_text)]
        paragraphs = [p for p in paragraphs if len(p) >= 30]
        # Drop leading boilerplate (at most two paragraphs, only at the start).
        for _ in range(2):
            if paragraphs and self._is_intro(paragraphs[0]):
                paragraphs = paragraphs[1:]
        out: List[Tuple[RiskItem, str]] = []

        for i, text in enumerate(paragraphs):
            # Extract a concise description (first sentence or first 200 chars)
            description = self._extract_description(text)
            category = self.categorize_risk(text)
            severity = self._assess_severity(text)

            out.append((RiskItem(
                risk_id=f"risk-{i + 1:03d}",
                category=category,
                description=description,
                severity=severity,
                source_section="Item 1A",
            ), text))

        return out

    @classmethod
    def _is_intro(cls, paragraph: str) -> bool:
        """True for the section's boilerplate opening paragraph."""
        head = " ".join(paragraph.split())
        if re.match(r"(?i)(?:item\s+1a\.?\s*)?risk factors\.?$", head):
            return True
        head = re.sub(r"(?i)^(?:item\s+1a\.?\s*)?(?:risk factors\.?\s*)?", "", head)
        return bool(cls._INTRO_START.match(head) or cls._INTRO_ANYWHERE.search(head[:600]))

    _PATTERNS: Optional[Dict[str, List["re.Pattern[str]"]]] = None

    @classmethod
    def _category_patterns(cls) -> Dict[str, List["re.Pattern[str]"]]:
        if cls._PATTERNS is None:
            cls._PATTERNS = {
                cat: [re.compile(r"\b" + re.escape(kw) + r"(?:s|es)?\b") for kw in kws]
                for cat, kws in cls._CATEGORY_KEYWORDS.items()
            }
        return cls._PATTERNS

    def categorize_risk(self, description: str) -> str:
        """Classify a risk description into a category.

        Uses keyword matching across six categories:
        market, operational, financial, legal, competitive, regulatory.
        Keywords match whole words (plural allowed): "sec" must not match
        "security", "epa" not "separate", "labor" not "collaboration".
        Keywords in the opening sentence weigh more (``_HEADING_WEIGHT``).

        Args:
            description: The risk description text.

        Returns:
            One of: "market", "operational", "financial", "legal",
            "competitive", "regulatory".
        """
        text_lower = " ".join(description.lower().split())
        head = re.split(r"(?<=[.!?])\s", text_lower, maxsplit=1)[0][:300]
        scores: Dict[str, int] = {}

        for category, patterns in self._category_patterns().items():
            score = sum(1 + (self._HEADING_WEIGHT if p.search(head) else 0)
                        for p in patterns if p.search(text_lower))
            if score > 0:
                scores[category] = score

        if not scores:
            return "operational"  # Default category

        return max(scores, key=lambda k: scores[k])

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _split_into_risks(self, text: str) -> List[str]:
        """Split risk-factor text into individual risk paragraphs.

        Blank lines separate risks (``group_risk_paragraphs`` emits exactly
        that). Numbered or bulleted markers ("Risk 1:", "(1)", "1.", "•")
        are used instead when they find at least as many risks (the marker
        is then dropped from the text), e.g. text pasted without blank
        lines. A marker must never cut a blank-line split short: a risk that
        merely starts with "Risk Factors Related to ..." (IBM) or "Risk
        Factors The risks below ..." (MRK, NKE) used to split the whole
        section into two "risks".
        """
        blank = [p.strip() for p in re.split(r'\n\s*\n', text) if len(p.strip()) > 30]
        patterns = [
            r'\n\s*(?:Risk\s*(?:Factor\s*)?\d+[\.:\)])',  # "Risk Factor 1." or "Risk 1:"
            r'\n\s*\(\d+\)\s',                              # "(1) ..."
            r'\n\s*\d+\.[\s]+(?=[A-Z])',                    # "1. Competition..."
            r'\n\s*[•\-\*]\s+(?=[A-Z])',                    # Bullet points
        ]
        for pattern in patterns:
            parts = [p.strip() for p in re.split(pattern, text) if len(p.strip()) > 30]
            if len(parts) > 1 and len(parts) >= len(blank):
                return parts
        return blank

    def _extract_description(self, text: str) -> str:
        """Extract a concise description from risk text."""
        # Try to get the first complete sentence
        sentences = re.split(r'(?<=[.!?])\s+', text)
        if sentences:
            # Use first 1-2 sentences, capped at 300 chars
            desc = ""
            for s in sentences[:2]:
                if len(desc) + len(s) <= 300:
                    desc += s + " "
                else:
                    break
            desc = desc.strip()
            if desc:
                return desc

        # Fallback: first 200 chars
        return text[:200].strip()

    def _assess_severity(self, text: str) -> str:
        """Assess severity from risk language."""
        for pattern, severity in self._SEVERITY_PATTERNS:
            if pattern.search(text):
                return severity
        return "low"

    @staticmethod
    def _tokens(text: str) -> List[str]:
        """Lowercase word tokens; curly quotes folded, punctuation dropped."""
        text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
        return re.sub(r"[^\w\s]", " ", text).split()

    @classmethod
    def similarity(cls, a: str, b: str) -> float:
        """0-1 word-sequence similarity of two risk texts (difflib ratio)."""
        ta, tb = cls._tokens(a), cls._tokens(b)
        if not ta or not tb:
            return 0.0
        return difflib.SequenceMatcher(None, ta, tb, autojunk=False).ratio()

    @classmethod
    def _title_key(cls, text: str) -> str:
        """Normalised heading (first sentence) of a risk, or "" when too short to trust."""
        # Running page headers ("Table of Contents") leak in front of some risks.
        body = re.sub(r"(?i)^(?:table of contents\s*)+", "", text.strip())
        tokens = cls._tokens(re.split(r"(?<=[.!?])\s+", body, maxsplit=1)[0])
        return " ".join(tokens) if len(tokens) >= 6 else ""

    def _assign_matches(self, new_texts: List[str], prev_texts: List[str]) -> Dict[int, Tuple[int, float]]:
        """One-to-one best-match assignment: ``{new index: (prev index, score)}``.

        Every pair is scored on full-text similarity; a pair with the same
        normalised heading ranks at 0.5 + 0.5 * body similarity (the returned
        score is still the body similarity, so it can sit below the
        threshold). Pairs are then taken in descending rank order,
        each risk used at most once, down to ``MATCH_SIMILARITY``. Unlike a
        first-hit threshold this cannot pair a risk with a weaker candidate
        while its real counterpart is still available.
        """
        new_tok = [self._tokens(t) for t in new_texts]
        prev_tok = [self._tokens(t) for t in prev_texts]
        new_title = [self._title_key(t) for t in new_texts]
        prev_title = [self._title_key(t) for t in prev_texts]
        scored: List[Tuple[float, int, int]] = []
        for i, a in enumerate(new_tok):
            if not a:
                continue
            sm = difflib.SequenceMatcher(None, autojunk=False)
            sm.set_seq2(a)
            for j, b in enumerate(prev_tok):
                if not b:
                    continue
                same_title = bool(new_title[i]) and new_title[i] == prev_title[j]
                sm.set_seq1(b)
                # Cheap upper bounds first; ratio() is the expensive part.
                if not same_title and (sm.real_quick_ratio() < self.MATCH_SIMILARITY
                                       or sm.quick_ratio() < self.MATCH_SIMILARITY):
                    continue
                body = sm.ratio()
                # Same heading, rewritten body: the same risk, ranked below
                # pairs whose bodies also agree. Only the ranking uses this;
                # the reported similarity stays the body similarity.
                rank = max(body, 0.5 + 0.5 * body) if same_title else body
                if rank >= self.MATCH_SIMILARITY:
                    scored.append((rank, body, i, j))
        scored.sort(key=lambda x: (-x[0], x[2], x[3]))
        out: Dict[int, Tuple[int, float]] = {}
        used_prev = set()
        for _rank, body, i, j in scored:
            if i in out or j in used_prev:
                continue
            out[i] = (j, body)
            used_prev.add(j)
        return out

    def _is_escalated(self, new_desc: str, prev_desc: str) -> bool:
        """Check whether risk language has escalated in severity."""
        new_lower = new_desc.lower()
        prev_lower = prev_desc.lower()

        for tentative, definite in self._ESCALATION_PAIRS:
            # Previous used tentative language, new uses definite
            if tentative in prev_lower and definite in new_lower:
                # Check that the tentative term was replaced (not just both present)
                if tentative not in new_lower:
                    return True

        # Also check: severity increased between descriptions
        new_sev = self._assess_severity(new_desc)
        prev_sev = self._assess_severity(prev_desc)
        severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        if severity_order.get(new_sev, 0) > severity_order.get(prev_sev, 0):
            return True

        return False

    @staticmethod
    def _build_summary(
        total: int,
        new_count: int,
        escalated_count: int,
        removed_count: int,
        critical_count: int,
        modified_count: int = 0,
        lang=None,
    ) -> str:
        """Build a human-readable summary string in ``lang`` (augur.i18n)."""
        from augur.i18n import t

        parts = [t("risk_review.summary_total", lang, n=total)]
        for key, n in (("new", new_count), ("modified", modified_count), ("escalated", escalated_count),
                       ("removed", removed_count), ("critical", critical_count)):
            if n:
                parts.append(t(f"risk_review.summary_{key}", lang, n=n))
        return t("risk_review.summary_sep", lang).join(parts) + t("risk_review.summary_end", lang)


# ---------------------------------------------------------------------------
# Covenant Review Models
# ---------------------------------------------------------------------------

@dataclass
class CovenantItem:
    """A single financial covenant extracted from a credit agreement or filing."""

    covenant_id: str
    type: str               # "financial" | "affirmative" | "negative" | "reporting"
    description: str
    threshold: Optional[float] = None   # e.g. debt/EBITDA < 3.5x
    current_value: Optional[float] = None
    in_compliance: Optional[bool] = None
    trend: str = ""         # "improving" | "stable" | "deteriorating"


# ---------------------------------------------------------------------------
# Covenant Reviewer
# ---------------------------------------------------------------------------

class CovenantReviewer:
    """Extract and evaluate covenant compliance from filing text and financials.

    Parses covenant descriptions from credit-agreement references in filings
    and checks current compliance against provided financial data.
    """

    # Known covenant patterns
    _COVENANT_PATTERNS = [
        # Financial covenants
        (re.compile(
            r'(debt[-\s]to[-\s](?:ebitda|equity)|leverage\s*ratio|'
            r'interest\s*coverage|fixed\s*charge\s*coverage|'
            r'current\s*ratio|debt\s*service\s*coverage)',
            re.IGNORECASE,
        ), "financial"),
        # Affirmative covenants
        (re.compile(
            r'(maintain|preserve|keep\s*in\s*good\s*standing|'
            r'comply\s*with\s*laws|pay\s*taxes|insure|'
            r'furnish\s*financial\s*statement)',
            re.IGNORECASE,
        ), "affirmative"),
        # Negative covenants
        (re.compile(
            r'(shall\s*not|cannot|restricted\s*from|prohibited\s*from|'
            r'limitation\s*on|restriction\s*on|'
            r'incur\s*additional\s*debt|pay\s*dividend|'
            r'make\s*acquisition|sell\s*asset|merge|'
            r'change\s*of\s*control)',
            re.IGNORECASE,
        ), "negative"),
        # Reporting covenants
        (re.compile(
            r'(deliver\s*(?:audited|quarterly|monthly)\s*financial|'
            r'compliance\s*certificate|notice\s*of\s*default|'
            r'report\s*(?:quarterly|annually)|'
            r'provide\s*(?:financial|compliance)\s*(?:statement|report))',
            re.IGNORECASE,
        ), "reporting"),
    ]

    # Threshold extraction: "not exceed 3.5x", "less than 2.0", "minimum of 1.25"
    _THRESHOLD_PATTERN = re.compile(
        r'(?:not\s+exceed|less\s+than|greater\s+than|minimum\s+of|'
        r'maximum\s+of|at\s+least|not\s+less\s+than|not\s+greater\s+than|'
        r'below|above|maintain\s+(?:a\s+)?(?:minimum\s+)?)'
        r'\s*([\d]+\.?[\d]*)\s*x?',
        re.IGNORECASE,
    )

    def review(
        self,
        filing_text: str,
        financials: Optional[Dict[str, float]] = None,
    ) -> List[CovenantItem]:
        """Extract covenants from filing text and check compliance.

        Args:
            filing_text: Filing text (credit agreement, MD&A, or full filing).
            financials: Dict mapping metric names to current values
                        (e.g. {"debt_to_ebitda": 2.8, "current_ratio": 1.5}).

        Returns:
            List of CovenantItem objects with compliance status.
        """
        covenants = self._extract_covenants(filing_text)

        if financials:
            covenants = self.check_compliance(covenants, financials)

        return covenants

    def check_compliance(
        self,
        covenants: List[CovenantItem],
        financials: Dict[str, float],
    ) -> List[CovenantItem]:
        """Check covenant compliance against current financial data.

        Args:
            covenants: List of CovenantItem objects to evaluate.
            financials: Dict mapping metric names to current values.

        Returns:
            The same covenant list with in_compliance and current_value populated.
        """
        # Map covenant types/descriptions to financial keys
        metric_map = self._build_metric_map(financials)

        for covenant in covenants:
            if covenant.type != "financial":
                # Non-financial covenants are reported as compliant by default
                # unless specific evidence of breach is found
                covenant.in_compliance = True
                continue

            # Find matching financial metric
            matched_value = self._match_financial_metric(covenant, metric_map)
            if matched_value is not None:
                covenant.current_value = matched_value
                covenant.in_compliance = self._evaluate_threshold(
                    covenant.threshold, matched_value, covenant.description,
                )
            else:
                # Cannot determine without data
                covenant.in_compliance = None

        return covenants

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _extract_covenants(self, text: str) -> List[CovenantItem]:
        """Parse covenant items from filing text."""
        if not text or not text.strip():
            return []

        covenants: List[CovenantItem] = []
        seen_descriptions = set()

        for pattern, ctype in self._COVENANT_PATTERNS:
            for match in pattern.finditer(text):
                # Extract context: find enclosing sentence boundaries
                before = text[:match.start()]
                sentence_start = 0
                for delim in ('. ', '.\n', ': ', ':\n'):
                    pos = before.rfind(delim)
                    if pos > sentence_start:
                        sentence_start = pos + len(delim)

                end = min(len(text), match.end() + 300)
                after = text[match.end():end]
                for delim in ('. ', '.\n'):
                    pos = after.find(delim)
                    if pos > 20:
                        end = match.end() + pos + 1
                        break

                context = text[sentence_start:end].strip()

                # Clean up context to a readable description
                description = self._clean_context(context)

                # Deduplicate
                norm = self._normalize(description)
                if norm in seen_descriptions:
                    continue
                seen_descriptions.add(norm)

                # Try to extract a numerical threshold — search the
                # 300-char window right after the match for tighter scoping
                window = text[match.start():min(len(text), match.end() + 300)]
                threshold = self._extract_threshold(window)
                if threshold is None:
                    threshold = self._extract_threshold(context)

                covenants.append(CovenantItem(
                    covenant_id=f"cov-{len(covenants) + 1:03d}",
                    type=ctype,
                    description=description,
                    threshold=threshold,
                ))

        return covenants

    @staticmethod
    def _clean_context(text: str) -> str:
        """Clean extracted context into a readable description."""
        # Collapse whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        # Truncate to reasonable length
        if len(text) > 250:
            # Try to break at sentence boundary
            truncated = text[:250]
            last_period = max(truncated.rfind('.'), truncated.rfind(';'))
            if last_period > 100:
                text = truncated[:last_period + 1]
            else:
                text = truncated + "..."
        return text

    @staticmethod
    def _extract_threshold(text: str) -> Optional[float]:
        """Extract a numerical threshold from covenant text."""
        pattern = re.compile(
            r'(?:not\s+(?:to\s+)?exceed|less\s+than|greater\s+than|minimum\s+of|'
            r'maximum\s+of|at\s+least|not\s+less\s+than|not\s+greater\s+than|'
            r'below|above|maintain\s+(?:a\s+)?(?:minimum\s+)?)'
            r'\s*([\d]+\.?[\d]*)\s*x?',
            re.IGNORECASE,
        )
        match = pattern.search(text)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                pass
        return None

    @staticmethod
    def _build_metric_map(financials: Dict[str, float]) -> Dict[str, float]:
        """Build a normalised metric name → value map."""
        metric_map: Dict[str, float] = {}
        for key, value in financials.items():
            normalised = key.lower().replace('_', ' ').replace('-', ' ')
            normalised = re.sub(r'\s+', ' ', normalised).strip()
            metric_map[normalised] = value
            # Also add without spaces
            metric_map[normalised.replace(' ', '')] = value
        return metric_map

    def _match_financial_metric(
        self,
        covenant: CovenantItem,
        metric_map: Dict[str, float],
    ) -> Optional[float]:
        """Match a covenant description to a financial metric value."""
        desc_lower = covenant.description.lower()

        # Common metric name aliases
        aliases = {
            "debt to ebitda": ["debt to ebitda", "debttoebitda", "leverage ratio", "leverageratio", "total debt to ebitda"],
            "debt to equity": ["debt to equity", "debttoequity", "d e ratio"],
            "interest coverage": ["interest coverage", "interestcoverage", "interest coverage ratio", "ebit interest"],
            "current ratio": ["current ratio", "currentratio", "working capital ratio"],
            "fixed charge coverage": ["fixed charge coverage", "fixedchargecoverage", "fixed charge coverage ratio"],
            "debt service coverage": ["debt service coverage", "debtservicecoverage", "dscr"],
        }

        for base_name, alias_list in aliases.items():
            if base_name.replace(' ', '') in desc_lower.replace(' ', ''):
                for alias in alias_list:
                    if alias in metric_map:
                        return metric_map[alias]
                    # Also check if covenant description mentions the metric
                    if alias.replace(' ', '') in desc_lower.replace(' ', ''):
                        # Try all values in metric_map
                        for mk, mv in metric_map.items():
                            if mk.replace(' ', '').startswith(alias.replace(' ', '')[:5]):
                                return mv

        # Broad search: any metric key that appears in the description
        for mk, mv in metric_map.items():
            if len(mk) > 5 and mk in desc_lower.replace(' ', ''):
                return mv

        return None

    def _evaluate_threshold(
        self,
        threshold: Optional[float],
        current: float,
        description: str,
    ) -> Optional[bool]:
        """Evaluate whether current value satisfies the covenant threshold."""
        if threshold is None:
            return None

        desc_lower = description.lower()

        # "must not exceed", "less than", "below", "maximum of" → value must be ≤ threshold
        if any(phrase in desc_lower for phrase in [
            "not exceed", "not to exceed", "less than", "below", "maximum of",
            "not greater than", "not be greater",
        ]):
            return current <= threshold

        # "must be at least", "greater than", "above", "minimum of" → value must be ≥ threshold
        if any(phrase in desc_lower for phrase in [
            "at least", "greater than", "above", "minimum of",
            "not less than", "not be less",
        ]):
            return current >= threshold

        # Default: assume "not exceed" for leverage ratios, "at least" for coverage ratios
        if any(term in desc_lower for term in ["leverage", "debt to", "debtto"]):
            return current <= threshold
        if any(term in desc_lower for term in ["coverage", "current ratio"]):
            return current >= threshold

        return None

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize text for deduplication."""
        text = text.lower()
        text = re.sub(r'[^\w\s]', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:120]

    def analyze_trend(
        self,
        covenant: CovenantItem,
        historical_values: List[float],
    ) -> str:
        """Analyze the trend of a covenant metric over time.

        Args:
            covenant: The covenant to analyze.
            historical_values: Ordered list of past values (oldest first).

        Returns:
            One of: "improving", "stable", "deteriorating".
        """
        if len(historical_values) < 2:
            return "stable"

        recent = historical_values[-2:]
        if covenant.threshold is not None and covenant.in_compliance is not None:
            # Determine if higher or lower is better based on covenant language
            desc_lower = covenant.description.lower()
            higher_is_better = any(phrase in desc_lower for phrase in [
                "at least", "greater than", "above", "minimum of",
                "not less than", "coverage", "current ratio",
            ])

            if higher_is_better:
                if recent[1] > recent[0] * 1.02:
                    return "improving"
                elif recent[1] < recent[0] * 0.98:
                    return "deteriorating"
            else:
                if recent[1] < recent[0] * 0.98:
                    return "improving"
                elif recent[1] > recent[0] * 1.02:
                    return "deteriorating"

        return "stable"


# ---------------------------------------------------------------------------
# SEC EDGAR source: the two most recent 10-K risk-factor sections
# ---------------------------------------------------------------------------

_RISK_SECTION_START = r"Item\s+1A\.?"
_RISK_SECTION_ENDS = (r"Item\s+1B\.?", r"Item\s+1C\.?", r"Item\s+2\.?")
# Line-start headings, used once page artifacts are gone. "Item 1A" inside a
# sentence ("refer to Part I, Item 1A of this Form 10-K") never matches.
_HEADING_START = re.compile(r"(?im)^item\s+1a\b")
_HEADING_END = re.compile(r"(?im)^item\s+(?:1b|1c|2)\b")
# Marks where page furniture (header / footer / page number) was removed, so
# a sentence or list split by the page break can be rejoined.
PAGE_BREAK = "\x0c"
_BULLET = re.compile(r"^[•●◦▪■□➢►✓·\-–—*]\s*")
_PAGE_NUMBER = re.compile(r"(?i)^(?:page\s+)?(?:\d{1,3}|[ivxlc]{1,6})(?:\s+of\s+\d{1,3})?$")
_TOC_LINE = re.compile(r"(?i)^(?:table\s+of\s+contents|index|back\s+to\s+contents)$")
# "PART I", "Parts I and II" running headers (not "Part I, Item 1A of ...").
_PART_HEADER = re.compile(r"(?i)^parts?\s+[ivx]+(?:\s*(?:,|and|&)\s*[ivx]+)*$")
_FOOTER_10K = re.compile(r"(?i)\|\s*(19|20)\d\d\s+form\s+10-k\s*\|\s*\d+\s*")
_SUMMARY_HEADING = re.compile(r"(?i)^(?:risk\s+factors?\s+summary|summary\s+(?:of\s+)?(?:the\s+)?(?:principal\s+)?risk\s+factors?|summary)\.?:?$")
_DEFINITION = re.compile(r"^[“\"][^”\"]{1,60}[”\"]\s+(?:means|include|includes|refers\s+to)\b")
_RUNNING_MIN_REPEATS = 5  # a short line seen this often is a running page header


def _filing_html_to_text(html: str) -> str:
    """Convert filing HTML to text with one blank line between blocks.

    Inline markup (``<span>``, ``<sup>®</sup>``…) must not break lines, and
    block elements must: RiskReviewer splits risks on blank lines.
    """
    import html as _html

    text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|li|tr|table|h[1-6])\s*>", "\n\n", text)
    text = re.sub(r"(?s)<[^>]+>", "", text)
    text = _html.unescape(text).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


_BLOCK_TAGS = {"p", "div", "li", "tr", "table", "h1", "h2", "h3", "h4", "h5", "h6"}
_BOLD_STYLE = re.compile(r"font-weight\s*:\s*(?:bold|bolder|[6-9]00)\b")
_NOT_BOLD_STYLE = re.compile(r"font-weight\s*:\s*(?:normal|lighter|[1-5]00)\b")
_ITALIC_STYLE = re.compile(r"font-style\s*:\s*(?:italic|oblique)\b")
_NOT_ITALIC_STYLE = re.compile(r"font-style\s*:\s*normal\b")
_UNDERLINE_STYLE = re.compile(r"text-decoration(?:-line)?\s*:[^;]*\bunderline\b")
_MIN_RUN_IN = 20          # a bold lead-in shorter than this is a label, not a heading
_ALIGN_WINDOW = 60        # styled blocks searched ahead of the last match
_MIN_STYLED_HEADINGS = 5  # fewer styled paragraphs than this: use the paragraph heuristic


def _norm_ws(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").split())


def styled_blocks(html: str) -> List[Tuple[str, str, bool]]:
    """Block-level paragraphs of ``html`` that open with emphasized text.

    Returns ``(lead, style, whole)`` in document order: ``lead`` is the
    emphasized opening text (whitespace collapsed, as in
    ``_filing_html_to_text``), ``style`` a combination of ``b`` (bold),
    ``i`` (italic) and ``u`` (underline) from inline CSS or ``<b>/<i>/<u>``
    tags, and ``whole`` is True when the emphasis covers the paragraph
    (otherwise it is a run-in heading followed by plain body text, as in
    MSFT's 10-K). Used by ``group_risk_paragraphs`` to find risk headings by
    their styling; filers whose HTML carries no styling yield no blocks.
    """
    from html.parser import HTMLParser

    blocks: List[Tuple[str, str, bool]] = []

    class _Parser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack: List[Tuple[str, str]] = []
            self.runs: List[Tuple[str, str]] = []

        def _style(self) -> str:
            b = i = u = False
            for tag, css in self.stack:
                if tag in ("b", "strong") or _BOLD_STYLE.search(css):
                    b = True
                elif _NOT_BOLD_STYLE.search(css):
                    b = False
                if tag in ("i", "em") or _ITALIC_STYLE.search(css):
                    i = True
                elif _NOT_ITALIC_STYLE.search(css):
                    i = False
                if tag == "u" or _UNDERLINE_STYLE.search(css):
                    u = True
            return ("b" if b else "") + ("i" if i else "") + ("u" if u else "")

        def _flush(self):
            runs, self.runs = self.runs, []
            total = sum(len("".join(t.split())) for t, _ in runs)
            if not total:
                return
            # Skip leading whitespace runs; the first visible run sets the style.
            k = 0
            while k < len(runs) and not runs[k][0].strip():
                k += 1
            style = runs[k][1] if k < len(runs) else ""
            if not style:
                return
            lead = []
            for text, st in runs[k:]:
                # Whitespace / punctuation between two emphasized spans keeps
                # the lead going (MSFT splits words across spans).
                if st == style or not re.sub(r"[\s.,:;\u2014\u2013-]", "", text):
                    lead.append(text)
                else:
                    break
            lead_text = _norm_ws("".join(lead))
            lead_chars = len("".join(lead_text.split()))
            if not lead_text:
                return
            blocks.append((lead_text, style, lead_chars >= 0.95 * total))

        def handle_starttag(self, tag, attrs):
            if tag in _BLOCK_TAGS:
                self._flush()
            if tag in ("br", "img", "hr", "meta", "link", "input"):
                return
            self.stack.append((tag, (dict(attrs).get("style") or "").lower()))

        def handle_endtag(self, tag):
            if tag in _BLOCK_TAGS:
                self._flush()
            for k in range(len(self.stack) - 1, -1, -1):
                if self.stack[k][0] == tag:
                    del self.stack[k:]
                    break

        def handle_data(self, data):
            if self.stack and self.stack[-1][0] in ("script", "style"):
                return
            self.runs.append((data, self._style()))

    parser = _Parser()
    try:
        parser.feed(html)
        parser.close()
        parser._flush()
    except Exception:  # malformed markup: fall back to the paragraph heuristic
        return []
    return blocks


def risk_section_from_html(html: str, mode: Optional[str] = None) -> str:
    """Item 1A of a 10-K's HTML, one blank line between risk factors.

    Text conversion, section location and grouping in one place; risk
    headings are taken from the HTML styling when the filing has it
    (``styled_blocks``), from the paragraph heuristic otherwise. ``mode``
    forces a segmentation (see ``group_risk_paragraphs``).
    """
    return group_risk_paragraphs(extract_risk_factor_section(_filing_html_to_text(html)),
                                 styled=styled_blocks(html), mode=mode)


PARAGRAPH_MODE = "paragraph"
UNALIGNED_MODE = "unaligned"  # each year kept its own split (alignment failed)
# After re-splitting two years with a common mode, the smaller risk count must
# be at least this share of the larger one; otherwise the re-split is not used.
_ALIGN_MIN_RATIO = 0.5
_STYLE_NAMES = {"b": "bold", "i": "italic", "u": "underline"}


def style_mode(style: str) -> str:
    """Segmentation mode for risk headings set in ``style`` (``"style:bi"``)."""
    return f"style:{style}"


def describe_mode(mode: str, lang=None) -> str:
    """``"style:bi"`` -> "bold-italic headings" / "粗体斜体标题"; ``"paragraph"`` -> "paragraph rule"."""
    from augur.i18n import t

    if mode == UNALIGNED_MODE:
        return t("risk_review.mode_unaligned", lang)
    if not mode or not mode.startswith("style:"):
        return t("risk_review.mode_paragraph", lang)
    names = [t(f"risk_review.style_{c}", lang) for c in mode.split(":", 1)[1] if c in _STYLE_NAMES]
    return t("risk_review.mode_style", lang, style=t("risk_review.style_sep", lang).join(names))


def segmentation_note(src: Dict, lang=None) -> Optional[str]:
    """Why two years were re-split with a common mode (``fetch_10k_risk_sections``), or None."""
    from augur.i18n import t

    reason = src.get("segmentation_reason")
    if not reason:
        return None
    modes = src.get("segmentation_modes") or {}
    counts = src.get("segmentation_realigned_counts") or {}
    return t(f"risk_review.note_{reason}", lang, new=describe_mode(modes.get("new", ""), lang),
             prev=describe_mode(modes.get("prev", ""), lang),
             n_new=counts.get("new", 0), n_prev=counts.get("prev", 0))


def segmentation_mode(section: str, styled: Optional[List[Tuple[str, str, bool]]] = None) -> str:
    """How ``group_risk_paragraphs(section, styled)`` splits risks by itself.

    ``"style:<b|i|u...>"`` when at least ``_MIN_STYLED_HEADINGS`` section
    paragraphs open in one emphasis (the most common one is the heading
    style), ``"paragraph"`` when the paragraph heuristic is used.
    """
    if not styled:
        return PARAGRAPH_MODE
    style = _heading_style(_style_counts(_section_paragraphs(section), styled))
    return style_mode(style) if style else PARAGRAPH_MODE


def align_segmentation(new_mode: str, prev_mode: str) -> Tuple[str, Optional[str]]:
    """Common segmentation for two years of Item 1A, and why it was chosen.

    Each 10-K is split on its own; when one year's headings are styled and
    the other's are not, or the heading styles differ, the two lists are
    cut at different places and the comparison shows risks as "modified"
    only because they were split differently. Returns ``(mode, reason)``:
    the shared mode when both years agree (``reason`` None), otherwise the
    paragraph heuristic for both. A style both years merely contain is not
    tried first: a year's second emphasis is its sub-section titles or
    sub-topics (AAPL: 5 bold titles beside 27 bold-italic headings; MSFT: 8
    bold-italic sub-topics), so only a year's own heading style is trusted.
    ``fetch_10k_risk_sections`` drops the re-split when it leaves the two
    years with very different risk counts (``_ALIGN_MIN_RATIO``).
    """
    if not prev_mode or new_mode == prev_mode:
        return new_mode, None
    if new_mode != PARAGRAPH_MODE and prev_mode != PARAGRAPH_MODE:
        return PARAGRAPH_MODE, "styles_differ"
    return PARAGRAPH_MODE, "one_unstyled"


def _strip_page_artifacts(text: str) -> str:
    """Drop page numbers, "Table of Contents" links and running headers.

    Running headers are found by frequency, not by a per-company pattern: a
    short line (digits ignored) that repeats on many pages — MSFT's
    "PART I / Item 1A" on every page of its risk factors, AAPL's
    "Apple Inc. | 2025 Form 10-K | 6". Each removed run becomes one
    ``PAGE_BREAK`` paragraph so the text split by the break can be rejoined.
    """
    lines = text.split("\n")
    norm = [re.sub(r"\d+", "#", ln.strip().lower()) for ln in lines]
    counts: Dict[str, int] = {}
    for n in norm:
        if n and len(n) <= 80:
            counts[n] = counts.get(n, 0) + 1

    out: List[str] = []
    in_break = False
    for ln, n in zip(lines, norm):
        stripped = ln.strip()
        if not stripped:
            if not in_break:
                out.append(ln)
            continue
        is_artifact = bool(
            _PAGE_NUMBER.match(stripped)
            or _TOC_LINE.match(stripped)
            or _PART_HEADER.match(stripped)
            or _FOOTER_10K.search(stripped) and len(stripped) <= 120
            or (len(n) <= 80 and counts.get(n, 0) >= _RUNNING_MIN_REPEATS
                and not re.search(r"[.!?]$", stripped))
        )
        if is_artifact:
            if not in_break:
                out.append(PAGE_BREAK)
                in_break = True
            continue
        in_break = False
        out.append(ln)
    return "\n".join(out)


def _locate_risk_section(text: str) -> str:
    """Line-start "Item 1A" -> first line-start "Item 1B/1C/2" after it.

    Every "Item 1A" line opens a candidate span that ends at the next
    end heading; the longest wins. The table-of-contents entry ends a line
    later at "Item 1B", so the real heading wins without a TOC special case.
    """
    ends = [m.start() for m in _HEADING_END.finditer(text)]
    best = (0, 0)
    for m in _HEADING_START.finditer(text):
        end = next((e for e in ends if e > m.start()), None)
        if end is not None and end - m.start() > best[1] - best[0]:
            best = (m.start(), end)
    return text[best[0]:best[1]].strip()


# Filers that lay out the 10-K as an annual report (INTC, MCD, GE, ...) title
# the section "Risk Factors" without "Item 1A" and map items to pages in a
# cross-reference index at the end. The section then ends at the next
# standard 10-K section title.
# The title alone on its line, or run in ahead of the first sentence
# ("RISK FACTORS. The following discussion ...", GE).
_RUN_IN = r"(?:\.?[ \t]*$|\.[ \t]+(?=\S))"
_TITLE_START = re.compile(r"(?im)^[ \t]*(?:item\s*1a\.?[ \t]*)?risk\s+factors" + _RUN_IN)
_TITLE_END = re.compile(
    r"(?im)^[ \t]*(?:(?:item\s*(?:1b|1c|2|3|4|5|6|7|7a)\.?[ \t]*)?"
    r"(?:unresolved\s+staff\s+comments|cybersecurity|properties|legal\s+proceedings"
    r"|mine\s+safety\s+disclosures|quantitative\s+and\s+qualitative\s+disclosures?\s+about\s+market\s+risks?"
    r"|management['’]s\s+discussion\s+and\s+analysis\b[^\n]{0,100}"
    r"|(?:information\s+about\s+(?:our\s+)?)?executive\s+officers(?:\s+of\s+(?:the\s+)?(?:registrant|company))?"
    r"|market\s+for\s+(?:the\s+)?(?:registrant['’]s|our)\s+common\s+(?:equity|stock)\b[^\n]{0,120}"
    r"|selected\s+financial\s+data|(?:disclosure\s+)?controls\s+and\s+procedures)" + _RUN_IN +
    r"|item\s+(?:1b|1c|2)\b)"
)
_TITLE_PROSE_MIN = 200    # a real section title is followed by prose, a TOC entry is not
_SECTION_MIN_CHARS = 2000
_SECTION_START_MARK, _SECTION_END_MARK = "\x02", "\x03"
_PREAMBLE_MAX_SHARE = 0.3  # a preamble before a "Risk Factors" title is at most this share of the section


_TOC_RISK_ENTRY = re.compile(r"(?im)^[ \t]*(?:item\s*1a\.?[ \t]*)?risk\s+factors[ \t]*(\d{1,3})?[ \t]*$")
_TOC_PAGE_SUFFIX = re.compile(r"(?i)\s*(?:pages?\s*)?\d{1,3}(?:\s*[-–]\s*\d{1,3})?(?:\s*,\s*\d{1,3}(?:\s*[-–]\s*\d{1,3})?)*$")


def _toc_next_titles(raw: str) -> List[Tuple[int, str]]:
    """``(position, title)``: titles a table of contents lists after "Risk Factors".

    A TOC entry carries a page number, on the same line ("Risk Factors31")
    or the next one ("Risk Factors" / "37"); the next line holding letters
    is the following section's title, page number removed. A running page
    footer ("Risk Factors" / "37" at the bottom of each page, INTC) looks
    the same, so callers use only entries ahead of the section start.
    """
    titles: List[Tuple[int, str]] = []
    for m in _TOC_RISK_ENTRY.finditer(raw):
        lines = [ln.strip() for ln in raw[m.end():m.end() + 400].split("\n")]
        lines = [ln for ln in lines if ln and ln != PAGE_BREAK]
        if not m.group(1):
            if not lines or not re.fullmatch(r"\d{1,3}", lines[0]):
                continue
            lines = lines[1:]
        nxt = _TOC_PAGE_SUFFIX.sub("", lines[0]).strip() if lines else ""
        if (5 <= len(nxt) <= 80 and re.search(r"[A-Za-z]{3}", nxt) and not re.match(r"(?i)item\b", nxt)
                and not _TITLE_START.match(nxt)):
            titles.append((m.start(), nxt))
    return titles


def _locate_by_title(raw: str) -> Optional[Tuple[int, int]]:
    """``(start, end)`` of a "Risk Factors" section titled without "Item 1A".

    Works on the text *before* page furniture is removed: a filer that
    prints "Risk Factors" in the footer of every page of the section
    (INTC) would otherwise lose the title with the footers. A title line
    counts only when prose (a line of ``_TITLE_PROSE_MIN`` characters)
    follows within the next few lines, which rules out table-of-contents
    entries. Each title opens a span to the next standard section title,
    or to the title the table of contents lists right after "Risk Factors"
    (INTC FY2024: "Risk Factors 31 / Sales and Marketing 45", a heading no
    standard list knows); the longest span wins (the repeated footers end
    at the same place).
    """
    std_ends = [m.start() for m in _TITLE_END.finditer(raw)]
    toc = [(pos, [t.start() for t in re.finditer(r"(?im)^[ \t]*" + re.escape(title) + _RUN_IN, raw)])
           for pos, title in _toc_next_titles(raw)]
    best: Optional[Tuple[int, int]] = None
    for m in _TITLE_START.finditer(raw):
        ends = sorted(std_ends + [e for pos, found in toc if pos < m.start() for e in found])
        following = [ln.strip() for ln in raw[m.end():m.end() + 6000].split("\n")]
        following = [ln for ln in following if ln and ln != PAGE_BREAK and not _PAGE_NUMBER.match(ln)][:3]
        if not any(len(ln) >= _TITLE_PROSE_MIN for ln in following):
            continue
        end = next((e for e in ends if e > m.end()), None)
        if end is not None and (best is None or end - m.start() > best[1] - best[0]):
            best = (m.start(), end)
    return best


def extract_risk_factor_section(text: str) -> str:
    """Return the body of Item 1A.

    Page furniture is removed first (see ``_strip_page_artifacts``), then the
    section is located from line-start headings (``_locate_risk_section``).
    When no "Item 1A" heading opens a real section, the section is found by
    its "Risk Factors" title instead (``_locate_by_title``). If neither
    works, fall back to matching "Item 1A"
    anywhere: for each "Item 1B/1C/2" boundary take the *closest* preceding
    "Item 1A" (so a cross-reference in Item 1 cannot swallow the whole
    business section), then keep the longest such span.
    """
    raw = text
    text = _strip_page_artifacts(text)
    section = _locate_risk_section(text)
    if len(section) >= _SECTION_MIN_CHARS:
        return section
    span = _locate_by_title(raw)
    if span:
        s, e = span
        marked = _strip_page_artifacts(
            f"{raw[:s]}\n\n{_SECTION_START_MARK}\n\n{raw[s:e]}\n\n{_SECTION_END_MARK}\n\n{raw[e:]}")
        titled = marked.split(_SECTION_START_MARK, 1)[-1].split(_SECTION_END_MARK, 1)[0].strip()
        titled = titled.strip(PAGE_BREAK + "\n ").strip()
        if len(titled) >= _SECTION_MIN_CHARS:
            return titled
    starts = [m.start() for m in re.finditer(_RISK_SECTION_START, text, re.IGNORECASE)]
    ends = sorted(m.start() for pat in _RISK_SECTION_ENDS for m in re.finditer(pat, text, re.IGNORECASE))
    best = (0, 0)
    for end in ends:
        start = max((s_ for s_ in starts if s_ < end), default=None)
        if start is not None and end - start > best[1] - best[0]:
            best = (start, end)
    fallback = text[best[0]:best[1]].strip()
    return fallback if len(fallback) > len(section) else section


def _ends_sentence(para: str) -> bool:
    return bool(re.search(r"[.!?:;”\"’)]$", para))


def _join_fragments(paragraphs: List[str], breaks: List[bool]) -> List[str]:
    """Rejoin text split by a page break and fold bullets into their body.

    ``breaks[i]`` is True when a page break preceded ``paragraphs[i]``.
    A paragraph continues the previous one when it starts lowercase (a
    sentence cut mid-way), when a page break cut a long body paragraph that
    did not end its sentence, or when it is a bullet item (bullets list
    examples inside a risk; alone they are fragments, not risk factors).
    """
    out: List[str] = []
    for para, brk in zip(paragraphs, breaks):
        if out:
            prev = out[-1]
            bullet = bool(_BULLET.match(para))
            lower = re.sub(r"^[“\"‘'(\[]+", "", para)[:1].islower()
            cut_body = brk and not _ends_sentence(prev) and len(prev) > 350
            if bullet or (lower and not _ends_sentence(prev)) or cut_body:
                body = _BULLET.sub("", para) if bullet else para
                sep = "; " if bullet and not re.search(r"[.:;,]$", prev) else " "
                out[-1] = prev + sep + body
                continue
        out.append(para)
    return out


def _drop_summary(paragraphs: List[str], breaks: List[bool]) -> Tuple[List[str], List[bool]]:
    """Remove a "Risk Factors Summary" block (NVDA, JPM, …).

    The summary restates every risk heading as a bullet; kept, each bullet
    would count as a separate risk factor. It runs from its heading through
    the bullets, short sub-section titles and "include:" lead-ins that follow.
    """
    out: List[str] = []
    out_breaks: List[bool] = []
    skipping = False
    for i, (para, brk) in enumerate(zip(paragraphs, breaks)):
        if _SUMMARY_HEADING.match(para):
            skipping = True
            continue
        if skipping:
            nxt = paragraphs[i + 1] if i + 1 < len(paragraphs) else ""
            # A short title or "include:" lead-in belongs to the summary only
            # when bullets follow it; otherwise it opens the full section.
            lead_in = (len(para) <= 160 and (not _ends_sentence(para) or para.endswith(":"))
                       and bool(_BULLET.match(nxt)))
            if _BULLET.match(para) or lead_in:
                continue
            skipping = False
        out.append(para)
        out_breaks.append(brk)
    return out, out_breaks


def _section_paragraphs(section: str) -> List[str]:
    """Item 1A text -> flat list of body paragraphs, page breaks rejoined.

    Running page headers/footers, the "Item 1A" heading, the risk summary
    and glossary definitions are removed; see ``group_risk_paragraphs``.
    """
    # Running page headers/footers ("Apple Inc. | 2025 Form 10-K | 6") and
    # bare page numbers leak into the text between blocks; left in, they
    # differ by year and show up as spurious new/removed risks.
    # (extract_risk_factor_section already strips them; this keeps callers
    # that pass raw section text working.)
    footer = re.compile(r"(?i)^[^\n]{0,80}\|\s*(19|20)\d\d\s+form\s+10-k\s*\|\s*\d+\s*|^\d{1,3}$")
    paragraphs: List[str] = []
    breaks: List[bool] = []
    pending_break = False
    for p in section.split("\n\n"):
        if p.strip() == PAGE_BREAK:
            pending_break = True
            continue
        lines = [ln for ln in p.split("\n")
                 if ln.strip() and ln.strip() != PAGE_BREAK and not footer.match(ln.strip())]
        if len(lines) < len([ln for ln in p.split("\n") if ln.strip()]):
            pending_break = True
        p = footer.sub("", " ".join(lines)).strip()
        if p:
            paragraphs.append(" ".join(p.split()))
            breaks.append(pending_break)
            pending_break = False
    if not paragraphs:
        return []
    if re.match(r"(?i)item\s+1a", paragraphs[0]) or _TITLE_START.match(paragraphs[0]):
        paragraphs, breaks = paragraphs[1:], breaks[1:]
    # A preamble ahead of a lone "Risk Factors" title near the top of the
    # section (MCD's "Cautionary Statement Regarding Forward-Looking
    # Statements", NKE's "Special Note ...", MRK's prose overview) is not a
    # risk factor. A title seen more than once is a running header the
    # artifact filter missed, so nothing is dropped then.
    titles = [i for i, p in enumerate(paragraphs) if _TITLE_START.match(p)]
    if len(titles) == 1 and paragraphs:
        k = titles[0]
        head_chars = sum(len(p) for p in paragraphs[:k])
        if head_chars <= _PREAMBLE_MAX_SHARE * sum(len(p) for p in paragraphs):
            paragraphs, breaks = paragraphs[k + 1:], breaks[k + 1:]
    flat = _join_fragments(*_drop_summary(paragraphs, breaks))
    # Glossary entries ahead of the risks (JPM: "“applicable law” means ...").
    return [p for p in flat if not _DEFINITION.match(p)]


def group_risk_paragraphs(section: str, styled: Optional[List[Tuple[str, str, bool]]] = None,
                          mode: Optional[str] = None) -> str:
    """Merge each risk heading with the body paragraphs that follow it.

    10-K risk factors are a short heading sentence (no terminal period, or a
    one-line summary) followed by one or more body paragraphs. Returns the
    section with exactly one blank line between complete risk factors.

    ``styled`` (from ``styled_blocks``) lets the filing's own formatting say
    which paragraphs are headings; see ``_group_by_style``. Without it, or
    when too few section paragraphs carry a heading style, a paragraph is a
    heading when it is short and followed by a longer one.

    ``mode`` forces the segmentation (``segmentation_mode`` says which one
    would be chosen): ``"paragraph"`` for the paragraph heuristic,
    ``"style:<style>"`` for headings in that emphasis (paragraph heuristic
    when the filing has fewer such paragraphs). Used to split two years of
    the same filer the same way (``align_segmentation``).
    """
    flat = _section_paragraphs(section)
    if not flat:
        return ""
    if mode != PARAGRAPH_MODE and styled:
        forced = mode.split(":", 1)[1] if mode and mode.startswith("style:") else None
        by_style = _group_by_style(flat, styled, heading_style=forced)
        if by_style is not None:
            return by_style
    return _group_by_paragraph(flat)


def _group_by_paragraph(flat: List[str]) -> str:
    """The paragraph heuristic: a short statement before a longer body is a heading."""
    groups: List[List[str]] = []
    for i, para in enumerate(flat):
        nxt = flat[i + 1] if i + 1 < len(flat) else ""
        sentences = len(re.findall(r"[.!?](\s|$)", para))
        # A heading is one short statement introducing a longer body.
        is_heading = bool(nxt) and len(para) <= 350 and sentences <= 2 and len(para) < len(nxt)
        if is_heading or not groups:
            groups.append([para])
        else:
            groups[-1].append(para)
    # A heading with no body is a sub-section title ("Macroeconomic and
    # Industry Risks"), not a risk factor. One exception: a full sentence
    # right after such a title is the first risk of the sub-section, split
    # from its short first body paragraph by the heading rule (NVDA: "Risks
    # Related to Our Industry and Markets" / "Failure to meet ... results." /
    # "Our accelerated computing platforms experience rapid changes ...."); it
    # opens the next group instead of being dropped.
    merged: List[List[str]] = []
    carry: List[str] = []
    after_title = False
    for g in groups:
        if len(g) == 1 and len(g[0]) <= 400:
            sentence = bool(re.search(r"[.!?]$", g[0]))
            carry = g if sentence and after_title else []
            after_title = not sentence
            continue
        merged.append(carry + g)
        carry, after_title = [], False
    return "\n\n".join(" ".join(g) for g in merged)


def _align_styles(paragraphs: List[str], styled: List[Tuple[str, str, bool]]) -> List[Optional[Tuple[str, bool]]]:
    """Style of each paragraph's opening, matched to ``styled`` in order.

    Walks both lists forward together, so a styled block outside Item 1A (a
    table-of-contents entry, a heading in Item 1) cannot be matched to a
    paragraph of the section. Bullets never get a style: JPM's summary
    bullets open with a bold label.
    """
    out: List[Optional[Tuple[str, bool]]] = []
    pos = 0
    for para in paragraphs:
        found = None
        if not _BULLET.match(para):
            # After the first match, look only a short way ahead: consecutive
            # section paragraphs are close together in the HTML, and a plain
            # paragraph that happens to start like a bold label far away (JPM:
            # "JPMorgan Chase & Co." in a later table) must not move ``pos``.
            stop = len(styled) if pos == 0 else min(len(styled), pos + _ALIGN_WINDOW)
            for k in range(pos, stop):
                lead, style, whole = styled[k]
                if whole and lead == para or (
                        whole and para.startswith(lead) and len(lead) >= _MIN_RUN_IN) or (
                        not whole and len(lead) >= _MIN_RUN_IN and para.startswith(lead)):
                    # A whole-block heading can absorb a following fragment
                    # (_join_fragments), so a prefix match still counts.
                    found, pos = (style, whole and lead == para), k + 1
                    break
        out.append(found)
    return out


def _style_counts(paragraphs: List[str], styled: List[Tuple[str, str, bool]]) -> Dict[str, int]:
    """How many section paragraphs open in each emphasis."""
    counts: Dict[str, int] = {}
    for st in _align_styles(paragraphs, styled):
        if st:
            counts[st[0]] = counts.get(st[0], 0) + 1
    return counts


def _heading_style(counts: Dict[str, int]) -> Optional[str]:
    """The most common emphasis, if it opens enough paragraphs to be the headings."""
    if not counts:
        return None
    style = max(counts, key=lambda k: counts[k])
    return style if counts[style] >= _MIN_STYLED_HEADINGS else None


def _group_by_style(paragraphs: List[str], styled: List[Tuple[str, str, bool]],
                    heading_style: Optional[str] = None) -> Optional[str]:
    """Group risk factors at the paragraphs set in the filing's heading style.

    The heading style is the emphasis (bold, bold-italic, ...) that opens
    the most paragraphs of the section, whole or run-in. Each of those
    paragraphs starts a risk factor; nothing else does, so closing body
    paragraphs stay with their risk (JPM). Paragraphs in another emphasis
    are titles: a sub-topic inside a risk when body text follows (MSFT's
    bold-italic "Competition in the technology sector" under its bold
    competition risk), a section title when the next paragraph is a heading
    (dropped). A heading with no body is a section title set in the same
    style as the headings (NVDA, JPM) and is dropped too.

    ``heading_style`` forces the heading emphasis instead of the most common
    one. Returns ``None`` when fewer than ``_MIN_STYLED_HEADINGS`` paragraphs
    are in the heading style, so the caller falls back to the paragraph
    heuristic.
    """
    styles = _align_styles(paragraphs, styled)
    counts: Dict[str, int] = {}
    for st in styles:
        if st:
            counts[st[0]] = counts.get(st[0], 0) + 1
    if heading_style is None:
        heading_style = _heading_style(counts)
    if heading_style is None or counts.get(heading_style, 0) < _MIN_STYLED_HEADINGS:
        return None

    def is_heading(i: int) -> bool:
        return bool(styles[i]) and styles[i][0] == heading_style

    groups: List[List[str]] = []
    run_in: List[bool] = []  # heading and body share the first paragraph
    for i, para in enumerate(paragraphs):
        if is_heading(i):
            groups.append([para])
            run_in.append(not styles[i][1])
            continue
        st = styles[i]
        if st and st[1] and len(para) <= 200:
            nxt_heading = i + 1 >= len(paragraphs) or is_heading(i + 1)
            if nxt_heading or not groups:
                continue  # section title
        # Text before the first heading is the section's introduction ("Our
        # operations ... are subject to various risks ... including those
        # described below"), not a risk factor: dropped.
        if groups:
            groups[-1].append(para)
    # Heading without a body: a title in the heading style.
    groups = [g for g, r in zip(groups, run_in) if len(g) > 1 or r]
    return "\n\n".join(" ".join(g) for g in groups)


def _tenk_rows(table: Dict) -> List[Tuple[str, str, str, str]]:
    try:
        rows = zip(table["form"], table["accessionNumber"], table["primaryDocument"], table["filingDate"])
    except (KeyError, TypeError):
        return []
    return [r for r in rows if r[0] == "10-K"]


# Item 1A that only points elsewhere ("Information in response to this Item 1A
# can be found ... in the 2025 Annual Report ... incorporated into this item
# by reference", WFC).
_INCORPORATED = re.compile(r"(?i)incorporated\s+(?:herein\s+|in\s+this\s+item\s+|into\s+this\s+item\s+)?by\s+reference")
_EX13 = re.compile(r"(?i)^ex-?13(?:\.\d+)?$")


def _exhibit_documents(client, cik: int, accession: str, kind=_EX13) -> List[str]:
    """Documents of a filing whose EDGAR type matches ``kind`` (EX-13 by default).

    The type is read from the filing's ``-index.html`` (Seq / Description /
    Document / Type / Size table); file names alone do not say which
    document is the annual report (WFC files it as ``wfc-20251231.htm``
    and the 10-K wrapper as ``wfc-20251231_d2.htm``).
    """
    index = client.get_filing_document(cik, accession, f"{accession}-index.html")
    if not index:
        return []
    docs = []
    for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", index):
        cells = [_norm_ws(re.sub(r"<[^>]+>", " ", c)) for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", row)]
        if len(cells) >= 4 and kind.match(cells[3]):
            name = cells[2].split()[0] if cells[2].split() else ""
            if re.fullmatch(r"[\w.\-]+\.html?", name):
                docs.append(name)
    return docs


def _exhibit_risk_section(client, cik: int, accession: str) -> Optional[Tuple[str, str, str]]:
    """``(html, section, document)`` of "Risk Factors" in the filing's Exhibit 13, or None."""
    for doc in _exhibit_documents(client, cik, accession):
        html = client.get_filing_document(cik, accession, doc)
        if not html:
            continue
        section = extract_risk_factor_section(_filing_html_to_text(html))
        if len(section) >= _SECTION_MIN_CHARS:
            return html, section, doc
    return None


def fetch_10k_risk_sections(ticker: str, client=None) -> Dict[str, str]:
    """Fetch Item 1A from the two most recent 10-K filings on SEC EDGAR.

    Returns ``{"new_text", "prev_text", "new_accession", "new_filed",
    "prev_accession", "prev_filed"}``; ``prev_*`` are empty when only one
    10-K exists. Raises ``LookupError`` when nothing usable is found, with a
    message that says whether the download failed or the filing has no
    Item 1A heading.
    """
    from augur.consensus.edgar_fundamentals import describe_entity, sec_entities
    from augur.i18n import t

    if client is None:
        from augur.consensus.edgar_fundamentals import _get_client

        client = _get_client()
    entities = sec_entities(client, ticker)
    if not entities:
        raise LookupError(t("risk_review.err_no_cik", None, ticker=ticker.upper()))
    cik = entities[0]["cik"]
    # The mapped entity first, then any predecessor (holding-company
    # reorganisation: the ticker's new CIK has no 10-K yet, its history is
    # under the old one). Each 10-K is fetched under the CIK that filed it.
    tenks: List[Tuple[str, str, str, str, Dict]] = []
    names = []
    for ent in entities:
        submissions = client.get_submissions(ent["cik"]) or {}
        filings = submissions.get("filings") if isinstance(submissions, dict) else None
        if not isinstance(filings, dict) or "recent" not in filings:
            if ent is entities[0]:
                raise LookupError(t("risk_review.err_submissions", None, ticker=ticker.upper()))
            continue
        names.append(f"CIK {ent['cik']}" + (f", {submissions.get('name')}" if submissions.get("name") else ""))
        mine = _tenk_rows(filings["recent"])[:2]
        # Heavy filers (banks) roll the previous 10-K out of "recent" (~1000
        # filings); it is in the older pages listed under filings.files.
        get_page = getattr(client, "get_submissions_page", None)
        for page in (filings.get("files") or []) if len(mine) < 2 and get_page else []:
            older = get_page(page.get("name", "")) if isinstance(page, dict) else None
            mine += _tenk_rows(older or {})[: 2 - len(mine)]
            if len(mine) >= 2:
                break
        tenks += [row + (ent,) for row in mine if row[1] not in {k[1] for k in tenks}]
        if len(tenks) >= 2:
            break
    tenks = sorted(tenks, key=lambda r: r[3], reverse=True)[:2]
    if not tenks:
        raise LookupError(t("risk_review.err_no_10k", None, ticker=ticker.upper(),
                            entities="; ".join(names) or f"CIK {cik}"))

    sections = []
    sources: List[str] = []
    for _form, accession, document, filed, ent in tenks:
        html = client.get_filing_document(ent["cik"], accession, document)
        if not html:
            raise LookupError(t("risk_review.err_download", None, ticker=ticker.upper(),
                                accession=accession, document=document))
        section = extract_risk_factor_section(_filing_html_to_text(html))
        source = ""
        if len(section) < _SECTION_MIN_CHARS and _INCORPORATED.search(section):
            # Item 1A only points to the annual report filed as Exhibit 13
            # (WFC): read the section there, or say it was not read.
            exhibit = _exhibit_risk_section(client, ent["cik"], accession)
            if exhibit is None:
                raise LookupError(t("risk_review.err_incorporated", None, ticker=ticker.upper(),
                                    accession=accession))
            html, section, source = exhibit
        styled = styled_blocks(html)
        sections.append([group_risk_paragraphs(section, styled), accession, filed, ent,
                         section, styled, segmentation_mode(section, styled)])
        sources.append(source)
    for section, accession, *_rest in sections:
        if not section:
            raise LookupError(t("risk_review.err_no_item1a", None, ticker=ticker.upper(), accession=accession))
    prev = sections[1] if len(sections) > 1 else ["", "", "", None, "", None, ""]
    # Split both years the same way (ROADMAP 28): a styled year compared with
    # a paragraph-rule year shows risks as "modified" only because the two
    # lists are cut at different places.
    mode, reason = align_segmentation(sections[0][6], prev[6])
    realigned = {}
    if reason:
        texts = [group_risk_paragraphs(sec[4], sec[5], mode=mode) for sec in (sections[0], prev)]
        # Count risks the way the comparison will (RiskReviewer drops intros and fragments).
        n_new, n_prev = (len(RiskReviewer().extract_risks(tx)) for tx in texts)
        realigned = {"new": n_new, "prev": n_prev}
        if min(n_new, n_prev) >= _ALIGN_MIN_RATIO * max(n_new, n_prev):
            sections[0][0], prev[0] = texts
        else:
            # The paragraph rule failed on one year (GOOGL FY2025: 2 risks
            # against 28 styled ones): a common split would be worse than two
            # different ones, so each year keeps its own and the note says so.
            mode, reason = UNALIGNED_MODE, "align_failed"
    out = {
        "new_text": sections[0][0], "new_accession": sections[0][1], "new_filed": sections[0][2],
        "prev_text": prev[0], "prev_accession": prev[1], "prev_filed": prev[2],
        "segmentation_mode": mode,
        "segmentation_modes": {"new": sections[0][6], "prev": prev[6]},
        "segmentation_reason": reason,
        "segmentation_realigned_counts": realigned,
        # The exhibit (EX-13 annual report) a year's risk factors were read
        # from when its 10-K incorporates them by reference; "" = main document.
        "new_source": sources[0], "prev_source": sources[1] if len(sources) > 1 else "",
    }
    # Name the filer when a 10-K came from a predecessor entity.
    for key, ent in (("new_entity", sections[0][3]), ("prev_entity", prev[3])):
        if ent is not None and ent.get("role") == "predecessor":
            out[key] = describe_entity(ent, entities[0])
    return out
