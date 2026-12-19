"""
Alternative Finder Tool - Find better alternatives for underperforming holdings.

This module finds alternatives by:
- Matching sector/exposure for similar holdings
- Prioritizing A+ candidates from discovery crew
- Comparing key metrics (expense ratios, fundamentals, liquidity)
- Generating transition strategies (immediate/gradual/tax-optimized)
- Calculating expected grade improvements
"""

import json
from pathlib import Path
from typing import Any, Literal, cast

from pydantic import BaseModel, Field

from finwiz.quantitative.etf.etf_expense_fallback import get_fallback_expense_ratio
from finwiz.schemas.portfolio_review import Alternative, AssetClass, Grade
from finwiz.scoring.grading_system import REVIEW_GRADES, score_to_grade
from finwiz.tools.logger import get_logger

# Type alias for swap timing
SwapTiming = Literal["immediate", "gradual", "tax_optimized"]

logger = get_logger(__name__)

# Grades eligible for "A-band" alternative sourcing from consolidated_discovery.json's
# flat `opportunities` list. Matches the top two tiers of the Grade vocabulary that
# finwiz.scoring.grading_system.score_to_grade actually emits (A+, A, B+, B, C+, C, D, F
# — the sole grader behind discovery opportunities; see finwiz.discovery.candidate_scorer).
# Broader than "A+ only" so this isn't perpetually empty: A+ alone requires a >=95%
# composite score, which is rare in practice.
_A_BAND_GRADES: frozenset[str] = frozenset({"A+", "A"})

# Grade hierarchy for comparison; its keys are the grades a holding can usefully carry.
GRADE_VALUES: dict[str, int] = {"A+": 10, "A": 9, "B+": 8, "B": 7, "C+": 6, "C": 5, "D": 4, "F": 3}


def _coerce_expense_ratio(value: Any) -> float | None:
    """Return an expense ratio as a fraction, or None when absent or unusable.

    Discovery items carry no expense ratio today, so this mostly guards the
    ``None`` case. It also refuses a negative or absurd value rather than letting
    it flow into a comparison: anything at or above 1.0 is not a fraction, and
    silently treating 0.07 (a percent) as 7% would invert every comparison.
    """
    if value is None:
        return None
    try:
        ratio = float(value)
    except (TypeError, ValueError):
        return None
    if ratio < 0.0 or ratio >= 1.0:
        return None
    return ratio


class HoldingProfile(BaseModel):
    """Profile of a holding for matching alternatives."""

    ticker: str
    name: str
    asset_class: AssetClass
    grade: Grade
    composite_score: float = Field(ge=0.0, le=1.0)
    sector: str | None = None
    expense_ratio: float | None = None  # For ETFs
    market_cap: float | None = None  # For stocks/crypto
    risk_score: float = Field(ge=0.0, le=5.0, default=2.5)


class AlternativeFinder:
    """Find better alternatives for underperforming holdings."""

    def __init__(self, output_dir: Path = Path("output")) -> None:
        """
        Initialize the alternative finder.

        Args:
            output_dir: Base output directory for crew outputs

        """
        self.output_dir = output_dir
        self.discovery_output_dir = output_dir / "discovery"
        self.logger = logger

        # Grade hierarchy for comparison
        self.grade_values = GRADE_VALUES

    def find_alternatives(
        self,
        holding: HoldingProfile,
        max_alternatives: int = 3,
    ) -> list[Alternative]:
        """
        Find better alternatives for a holding.

        Prioritizes:
        1. A+ candidates from discovery crew
        2. Same sector/exposure with better metrics
        3. Lower cost alternatives (ETFs)

        Args:
            holding: Profile of the current holding
            max_alternatives: Maximum number of alternatives to return

        Returns:
            List of Alternative objects

        """
        self.logger.info(
            "Finding alternatives",
            extra={
                "ticker": holding.ticker,
                "grade": holding.grade,
                "asset_class": holding.asset_class,
            },
        )

        # Only the review set (D, F) looks for alternatives -- the same rule as every other reader
        if holding.grade not in REVIEW_GRADES:
            self.logger.info(
                "Holding grade is outside the review set, no alternatives needed",
                extra={"ticker": holding.ticker, "grade": holding.grade},
            )
            return []

        alternatives = []

        # Step 1: Check A+ discovery crew outputs
        self.logger.info(f"Step 1: Searching for A+ alternatives for {holding.ticker} (grade: {holding.grade})")
        aplus_alternatives = self._find_aplus_alternatives(holding)
        if aplus_alternatives:
            self.logger.info(f"Found {len(aplus_alternatives)} A+ alternatives for {holding.ticker}")
            alternatives.extend(aplus_alternatives)
        else:
            self.logger.warning(
                f"No A+ alternatives found for {holding.ticker} from discovery crew. Check if discovery crew has run and generated A+ candidates for {holding.asset_class}."
            )

        # Step 2: Find same-sector alternatives (if not enough A+ found)
        if len(alternatives) < max_alternatives:
            self.logger.info(f"Step 2: Searching for sector alternatives for {holding.ticker} (need {max_alternatives - len(alternatives)} more)")
            sector_alternatives = self._find_sector_alternatives(holding)
            if sector_alternatives:
                self.logger.info(f"Found {len(sector_alternatives)} sector alternatives for {holding.ticker}")
                alternatives.extend(sector_alternatives)
            else:
                self.logger.info(f"No sector alternatives found for {holding.ticker}")

        # Step 3: Find lower-cost alternatives for ETFs
        if holding.asset_class == "etf" and len(alternatives) < max_alternatives:
            self.logger.info(f"Step 3: Searching for lower-cost ETF alternatives for {holding.ticker}")
            cost_alternatives = self._find_lower_cost_etf_alternatives(holding)
            if cost_alternatives:
                self.logger.info(f"Found {len(cost_alternatives)} lower-cost alternatives for {holding.ticker}")
                alternatives.extend(cost_alternatives)
            else:
                self.logger.info(f"No lower-cost alternatives found for {holding.ticker}")

        # Remove duplicates and limit to max
        seen_tickers = set()
        unique_alternatives = []
        for alt in alternatives:
            if alt.ticker not in seen_tickers:
                seen_tickers.add(alt.ticker)
                unique_alternatives.append(alt)
                if len(unique_alternatives) >= max_alternatives:
                    break

        # Log final result with detailed information
        if unique_alternatives:
            self.logger.info(
                f"✅ Found {len(unique_alternatives)} alternatives for {holding.ticker}",
                extra={
                    "ticker": holding.ticker,
                    "grade": holding.grade,
                    "alternatives_count": len(unique_alternatives),
                    "alternatives": [alt.ticker for alt in unique_alternatives],
                },
            )
        else:
            self.logger.warning(
                f"⚠️ No alternatives found for {holding.ticker} (grade: {holding.grade}). "
                f"Possible reasons: no A+ candidates match this asset class in the current "
                f"discovery output, or sector/cost matching has no eligible pairs.",
                extra={
                    "ticker": holding.ticker,
                    "grade": holding.grade,
                    "asset_class": holding.asset_class,
                },
            )

        return unique_alternatives

    def _find_aplus_alternatives(self, holding: HoldingProfile) -> list[Alternative]:
        """Find A-band alternatives from the consolidated discovery output.

        ``consolidated_discovery.json`` is the only file the discovery pipeline
        actually writes (see ``discovery_orchestrator.py``). It holds a flat
        ``opportunities`` list spanning every asset class and every grade —
        unlike the array this reader used to look for, nothing pre-filters it
        to A-band candidates, so filtering by asset class and grade happens here.
        """
        alternatives = []

        opportunities = self._load_opportunities()
        if not opportunities:
            return alternatives

        try:
            aplus_items = [item for item in opportunities if isinstance(item, dict) and item.get("asset_class") == holding.asset_class and item.get("grade") in _A_BAND_GRADES]

            if not aplus_items:
                self.logger.info(f"No A-band {holding.asset_class}s found in discovery output for {holding.ticker}.")
                return alternatives

            self.logger.info(f"Found {len(aplus_items)} A-band {holding.asset_class}s in discovery output, filtering for alternatives to {holding.ticker}")

            for item in aplus_items:
                ticker = item.get("ticker", "")
                if ticker and ticker != holding.ticker:
                    alternative = self._create_alternative_from_aplus(
                        item=item,
                        holding=holding,
                    )
                    if alternative:
                        alternatives.append(alternative)
                        self.logger.info(f"Created alternative: {ticker} (grade: {item.get('grade', 'N/A')}) for {holding.ticker}")
                elif ticker == holding.ticker:
                    self.logger.debug(f"Skipping {ticker} as it's the same as current holding")

            if not alternatives:
                self.logger.warning(
                    f"Found {len(aplus_items)} A-band {holding.asset_class}s but none are suitable alternatives for {holding.ticker} (all may be the same ticker or failed validation)"
                )

        except Exception as e:
            self.logger.error(
                f"Error building A-band alternatives for {holding.ticker}: {e}",
                extra={"error": str(e), "ticker": holding.ticker},
                exc_info=True,
            )

        return alternatives

    def _load_opportunities(self) -> list[dict]:
        """Read the flat ``opportunities`` list from ``consolidated_discovery.json``.

        This is the single candidate universe behind all three search steps. It is
        read once per step rather than cached, because a run writes it during
        discovery and reads it during matching, in that order.
        """
        discovery_file = self.discovery_output_dir / "consolidated_discovery.json"
        if not discovery_file.exists():
            self.logger.warning(f"No discovery output found at {discovery_file}; no alternatives can be sourced this run.")
            return []

        try:
            with open(discovery_file) as f:
                discovery_data = json.load(f)
        except Exception as e:
            self.logger.error(
                f"Error reading discovery output from {discovery_file}: {e}",
                extra={"error": str(e), "file": str(discovery_file)},
                exc_info=True,
            )
            return []

        opportunities = discovery_data.get("opportunities", [])
        if not opportunities:
            self.logger.warning(f"Discovery output exists but has no opportunities. File: {discovery_file}")
            return []

        return [item for item in opportunities if isinstance(item, dict)]

    def _create_alternative_from_aplus(
        self,
        item: dict,
        holding: HoldingProfile,
        *,
        is_a_plus: bool = True,
        discovery_source: str = "python_discovery_a_band",
    ) -> Alternative | None:
        """Build an ``Alternative`` from one discovery opportunity.

        Shared by all three search steps; ``is_a_plus`` and ``discovery_source``
        record which step produced the candidate so the report can distinguish an
        A-band pick from a same-sector or cheaper-fund one.
        """
        from finwiz.exceptions.data_quality import MissingRequiredFieldError

        try:
            ticker = item.get("ticker", "")
            name = item.get("name", ticker)

            # NO DEFAULTS - require explicit values
            if "composite_score" not in item or item["composite_score"] is None:
                raise MissingRequiredFieldError(ticker=ticker, field="composite_score", context={"source": "aplus_discovery", "item_keys": list(item.keys())})

            if "grade" not in item or item["grade"] is None:
                raise MissingRequiredFieldError(ticker=ticker, field="grade", context={"source": "aplus_discovery", "item_keys": list(item.keys())})

            composite_score = float(item["composite_score"])
            grade = cast(Grade, str(item["grade"]))

            # Calculate expected improvement
            # Holding letters are relative ranks; the candidate's is absolute, so compare on the absolute scale
            current_grade_value = self.grade_values.get(score_to_grade(holding.composite_score).grade, 5)
            alternative_grade_value = self.grade_values.get(grade, 10)
            grade_improvement = alternative_grade_value - current_grade_value

            # Determine swap timing based on grade difference
            swap_timing: SwapTiming
            if grade_improvement >= 4:  # e.g., D to A+
                swap_timing = "immediate"
            elif grade_improvement >= 2:  # e.g., C to A
                swap_timing = "gradual"
            else:
                swap_timing = "tax_optimized"

            # Create transition strategy
            transition_strategy = self._create_transition_strategy(
                current_ticker=holding.ticker,
                alternative_ticker=ticker,
                swap_timing=swap_timing,
                grade_improvement=grade_improvement,
            )

            # Tax implications
            tax_implications = self._create_tax_implications(swap_timing)

            # Comparison metrics
            expense_ratio_savings = None
            fundamental_improvement = None
            liquidity_improvement = None

            if holding.asset_class == "etf":
                # Report a saving only when BOTH sides are known. The previous
                # defaults (0.50 held / 0.10 alternative) were fabricated AND on
                # the wrong scale: real expense ratios here are fractions
                # (data/etf_expense_ratios.yaml stores 0.0007 for 0.07%), so the
                # substituted numbers produced a "saving" of 0.40 -- a 40-point
                # fiction on a scale where a real gap is ~0.005. An omitted
                # saving reads as unknown; a fabricated one reads as measured.
                alternative_expense = _coerce_expense_ratio(item.get("expense_ratio"))
                if alternative_expense is None:
                    alternative_expense = get_fallback_expense_ratio(ticker)
                if holding.expense_ratio is not None and alternative_expense is not None:
                    expense_ratio_savings = holding.expense_ratio - alternative_expense

            elif holding.asset_class == "stock":
                # Fundamental improvements
                fundamental_improvement = {
                    "grade_improvement": grade_improvement,
                    "score_improvement": composite_score - holding.composite_score,
                }

            elif holding.asset_class == "crypto":
                # Same rule as expense ratios: an unknown market cap is left
                # unknown. The old 1e6 / 1e7 substitutes always yielded exactly
                # +900% "liquidity improvement" for any pair with missing data.
                alternative_market_cap = item.get("market_cap")
                if holding.market_cap and alternative_market_cap:
                    liquidity_improvement = (alternative_market_cap - holding.market_cap) / holding.market_cap

            return Alternative(
                ticker=ticker,
                name=name,
                asset_class=holding.asset_class,
                composite_score=composite_score,
                grade=grade,
                grade_description=self._get_grade_description(grade),
                recommended_action=self._get_recommended_action(grade),
                risk_score_standardized=item.get("risk_score", 2.0),
                key_metrics=item.get("key_metrics", {}),
                thesis_bullets=item.get("thesis_bullets", []),
                citations=item.get("citations", ["Python discovery scoring (A-band)"]),
                is_a_plus_candidate=is_a_plus,
                discovery_source=discovery_source,
                confidence_level=item.get("confidence_level", 0.85),
                expected_annual_benefit=item.get("expected_annual_benefit"),
                transition_strategy=transition_strategy,
                swap_timing=swap_timing,
                tax_implications=tax_implications,
                expense_ratio_savings=expense_ratio_savings,
                fundamental_improvement=fundamental_improvement,
                liquidity_improvement=liquidity_improvement,
            )

        except Exception as e:
            self.logger.error(
                "Error creating alternative from A+ item",
                extra={"ticker": item.get("ticker"), "error": str(e)},
            )
            return None

    def _find_sector_alternatives(self, holding: HoldingProfile) -> list[Alternative]:
        """Find same-sector candidates scored strictly better than the holding.

        Reads the same discovery opportunities as step 1 but without the A-band
        filter. That filter is why step 1 is usually empty: a real run graded only
        2 of 17 opportunities A-band, and both were stocks, so a portfolio of
        underperforming ETFs could never be matched. Here any composite score above
        the holding's own qualifies. Scores, not letters: the holding's letter is
        its rank within the portfolio, a candidate's letter is absolute.

        Requires ``holding.sector``. For an ETF that is the dominant sector of its
        fact-pack ``sector_weights``; when it is absent the step is skipped rather
        than matched on a guess, because a wrong sector pairs unrelated funds.
        """
        if not holding.sector:
            self.logger.info(
                f"No sector known for {holding.ticker}; skipping sector matching rather than pairing on a guess",
                extra={"ticker": holding.ticker, "asset_class": holding.asset_class},
            )
            return []

        opportunities = self._load_opportunities()
        if not opportunities:
            return []

        target_sector = holding.sector.strip().casefold()

        candidates = [
            item
            for item in opportunities
            if item.get("asset_class") == holding.asset_class
            and item.get("ticker")
            and item.get("ticker") != holding.ticker
            and str(item.get("sector") or "").strip().casefold() == target_sector
            # Scores, not letters: the holding's letter is its rank in the portfolio, a candidate's is absolute
            and (item.get("composite_score") or 0.0) > holding.composite_score
        ]

        if not candidates:
            self.logger.info(
                f"No {holding.asset_class} in sector {holding.sector!r} scored above {holding.composite_score:.2f} for {holding.ticker}",
                extra={"ticker": holding.ticker, "sector": holding.sector, "grade": holding.grade},
            )
            return []

        # Best score first, so the strongest swap leads.
        candidates.sort(key=lambda i: i.get("composite_score") or 0.0, reverse=True)

        alternatives = []
        for item in candidates:
            alternative = self._create_alternative_from_aplus(
                item=item,
                holding=holding,
                is_a_plus=str(item.get("grade")) in _A_BAND_GRADES,
                discovery_source="sector_match",
            )
            if alternative:
                alternatives.append(alternative)

        self.logger.info(
            f"Found {len(alternatives)} same-sector alternatives for {holding.ticker} in {holding.sector}",
            extra={"ticker": holding.ticker, "sector": holding.sector, "count": len(alternatives)},
        )
        return alternatives

    def _find_lower_cost_etf_alternatives(self, holding: HoldingProfile) -> list[Alternative]:
        """Find ETFs that are strictly cheaper and score no worse.

        Both sides must have a *known* expense ratio. Candidate ratios come from
        the discovery item when present, else the curated table
        (``data/etf_expense_ratios.yaml``); a candidate with no ratio is skipped,
        never assumed cheap. All ratios here are fractions (0.0007 = 0.07%), the
        same scale on both sides of the comparison.

        The curated table is small, so this step is often legitimately empty. That
        is reported as missing data, not as "no cheaper fund exists".
        """
        if holding.expense_ratio is None:
            self.logger.info(
                f"No expense ratio known for {holding.ticker}; cannot prove another fund is cheaper",
                extra={"ticker": holding.ticker},
            )
            return []

        opportunities = self._load_opportunities()
        if not opportunities:
            return []

        priced: list[tuple[dict, float]] = []
        unpriced = 0

        for item in opportunities:
            ticker = item.get("ticker")
            if item.get("asset_class") != "etf" or not ticker or ticker == holding.ticker:
                continue
            if (item.get("composite_score") or 0.0) < holding.composite_score:  # scores: the holding's letter is relative
                continue
            ratio = _coerce_expense_ratio(item.get("expense_ratio"))
            if ratio is None:
                ratio = get_fallback_expense_ratio(ticker)
            if ratio is None:
                unpriced += 1
                continue
            if ratio < holding.expense_ratio:
                priced.append((item, ratio))

        if not priced:
            self.logger.info(
                f"No cheaper ETF found for {holding.ticker} (its ratio {holding.expense_ratio:.4f}); "
                f"{unpriced} candidate(s) had no expense ratio in the discovery item or the curated table",
                extra={"ticker": holding.ticker, "unpriced_candidates": unpriced},
            )
            return []

        # Cheapest first -- this step exists to cut cost.
        priced.sort(key=lambda pair: pair[1])

        alternatives = []
        for item, _ratio in priced:
            alternative = self._create_alternative_from_aplus(
                item=item,
                holding=holding,
                is_a_plus=str(item.get("grade")) in _A_BAND_GRADES,
                discovery_source="lower_cost_etf",
            )
            if alternative:
                alternatives.append(alternative)

        self.logger.info(
            f"Found {len(alternatives)} cheaper ETF alternatives for {holding.ticker}",
            extra={"ticker": holding.ticker, "count": len(alternatives)},
        )
        return alternatives

    def _create_transition_strategy(
        self,
        current_ticker: str,
        alternative_ticker: str,
        swap_timing: str,
        grade_improvement: int,
    ) -> str:
        """Create transition strategy description in French."""
        if swap_timing == "immediate":
            return (
                f"Remplacer {current_ticker} par {alternative_ticker} immédiatement. "
                f"L'amélioration de note significative ({grade_improvement} niveaux) justifie une action rapide. "
                f"Vendre {current_ticker} et acheter {alternative_ticker} dans la même session."
            )
        elif swap_timing == "gradual":
            return (
                f"Transition progressive de {current_ticker} vers {alternative_ticker}. "
                f"Vendre 50% de {current_ticker} et acheter {alternative_ticker}, "
                f"puis compléter la transition sur 2-3 mois. "
                f"Permet de moyenner les prix d'entrée/sortie."
            )
        else:  # tax_optimized
            return (
                f"Transition optimisée fiscalement de {current_ticker} vers {alternative_ticker}. "
                f"Attendre une période fiscale favorable ou utiliser des pertes fiscales. "
                f"Transition sur 6-12 mois pour minimiser l'impact fiscal."
            )

    def _create_tax_implications(self, swap_timing: str) -> str:
        """Create tax implications description in French."""
        if swap_timing == "immediate":
            return "Réalisation immédiate des gains/pertes en capital. Considérer l'impact fiscal avant d'exécuter. Peut être avantageux si position en perte."
        elif swap_timing == "gradual":
            return "Réalisation progressive des gains/pertes. Impact fiscal étalé sur plusieurs périodes. Permet une meilleure planification fiscale."
        else:  # tax_optimized
            return (
                "Stratégie optimisée pour minimiser l'impôt. "
                "Attendre période fiscale favorable (nouvelle année, compensation pertes). "
                "Peut utiliser comptes fiscalement avantageux (PEA, assurance-vie)."
            )

    def _get_grade_description(self, grade: Grade) -> str:
        """Get French description for grade."""
        descriptions = {
            "A+": "Excellent - Opportunité exceptionnelle",
            "A": "Très bon - Fortement recommandé",
            "B+": "Bon - Recommandé",
            "B": "Satisfaisant - Acceptable",
            "C+": "Moyen - À surveiller",
            "C": "Passable - Minimum acceptable",
            "D": "Insuffisant - À améliorer rapidement",
            "F": "Très insuffisant - À remplacer",
        }
        return descriptions.get(grade, "Non évalué")

    def _get_recommended_action(self, grade: Grade) -> str:
        """Get French recommended action for grade."""
        actions = {
            "A+": "Acheter et renforcer",
            "A": "Acheter",
            "B+": "Conserver et surveiller",
            "B": "Conserver",
            "C+": "Surveiller de près",
            "C": "Maintenez mais ne renforcez pas",
            "D": "Réduisez progressivement la position",
            "F": "Vendez rapidement",
        }
        return actions.get(grade, "Évaluer")

    def compare_holdings(
        self,
        current: HoldingProfile,
        alternative: HoldingProfile,
    ) -> dict[str, Any]:
        """
        Compare two holdings and return comparison metrics.

        Args:
            current: Current holding profile
            alternative: Alternative holding profile

        Returns:
            Dictionary with comparison metrics

        """
        comparison = {
            "grade_improvement": self.grade_values.get(alternative.grade, 5) - self.grade_values.get(current.grade, 5),
            "score_improvement": alternative.composite_score - current.composite_score,
            "risk_change": alternative.risk_score - current.risk_score,
        }

        # Asset-specific comparisons
        if current.asset_class == "etf" and alternative.asset_class == "etf":
            if current.expense_ratio and alternative.expense_ratio:
                comparison["expense_ratio_savings"] = current.expense_ratio - alternative.expense_ratio

        elif current.asset_class == "stock" and alternative.asset_class == "stock":
            if current.market_cap and alternative.market_cap:
                comparison["market_cap_ratio"] = alternative.market_cap / current.market_cap

        return comparison
