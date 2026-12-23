"""Qualify fallback builders: Python-template and error-fallback QualitativeInsights.

Split from qualify.py to stay within the 300-line new-file limit.
These two functions are the largest in the qualify stage and are cohesive —
both produce QualitativeInsights without calling the AI crew.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import TYPE_CHECKING, Literal, cast

from finwiz.schemas.hybrid_analysis import QualitativeInsights, QuantitativeAnalysis
from finwiz.schemas.hybrid_analysis.qualitative import (
    ActionPlan,
    ContextualRiskInsights,
    FundamentalContextInsights,
    InvestmentSynthesis,
    ScenarioProbabilities,
    SecAnalysisInsights,
    TechnicalStrategyInsights,
)

if TYPE_CHECKING:
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

logger = logging.getLogger(__name__)


def _shown(metrics: dict[str, float], key: str, spec: str) -> str:
    """Format a measured value, or say that there is none; never a stand-in number."""
    return format(metrics[key], spec) if key in metrics else "indisponible"


def _create_python_qualitative(ctx: AnalysisContext, quant: QuantitativeAnalysis) -> QualitativeInsights:
    """Generate qualitative insights using Python templates (no AI).

    This is used in MAXIMUM_SPEED mode to avoid slow AI calls.
    Content is derived from quantitative metrics using rule-based templates.
    """
    ticker = ctx.ticker
    grade = quant.grade
    score = quant.composite_score
    rec = quant.preliminary_recommendation
    fund_score = quant.fundamental_score
    # None when no fundamental component survived (crypto only). fund_score_str is
    # for display — never formatted as a number, which would report "measured" for
    # a value that was never measured. fund_score_cmp is a neutral centering value
    # used only to pick a qualitative bucket ("solide"/"modéré"/...), never displayed
    # as if it were the missing measurement itself.
    fund_score_str = f"{fund_score:.2f}" if fund_score is not None else "indisponible"
    fund_score_cmp = fund_score if fund_score is not None else 0.5
    tech_score = quant.technical_score
    risk_score = quant.risk_score
    rationale = quant.python_rationale

    # Determine sentiment based on scores
    is_strong = score >= 0.7
    is_weak = score < 0.4
    sentiment = "positif" if is_strong else ("négatif" if is_weak else "neutre")

    # Build business model from metrics
    fund_metrics = quant.fundamental_metrics
    roe = _shown(fund_metrics, "roe", ".1%")
    debt_ratio = _shown(fund_metrics, "debt_to_equity", ".2f")
    revenue_growth = _shown(fund_metrics, "revenue_growth", ".1%")

    business_model = (
        f"{ticker} présente un profil fondamental avec un score de {fund_score_str}. "
        f"Le rendement sur capitaux propres (ROE) est de {roe}, "
        f"avec un ratio dette/capitaux propres de {debt_ratio}. "
        f"La croissance des revenus est de {revenue_growth}. "
        f"Ces métriques suggèrent un modèle d'affaires {'solide' if fund_score_cmp >= 0.6 else 'modéré' if fund_score_cmp >= 0.4 else 'à surveiller'}. "
        f"{rationale} "
        f"L'analyse quantitative Python a attribué la note {grade} avec un score composite de {score:.2f}."
    )

    # Build technical analysis from indicators
    tech_indicators = quant.technical_indicators
    rsi = _shown(tech_indicators, "rsi", ".1f")
    macd = _shown(tech_indicators, "macd", ".3f")
    rsi_value, macd_value = tech_indicators.get("rsi"), tech_indicators.get("macd")
    rsi_label = "" if rsi_value is None else f" ({'suracheté' if rsi_value > 70 else 'survendu' if rsi_value < 30 else 'neutre'})"
    macd_label = "" if macd_value is None else f" ({'signal haussier' if macd_value > 0 else 'signal baissier'})"

    support_resistance = (
        f"Analyse technique avec score {tech_score:.2f}. "
        f"RSI actuel: {rsi}{rsi_label}. "
        f"MACD: {macd}{macd_label}. "
        f"Les niveaux de support et résistance sont déterminés par l'analyse des moyennes mobiles."
    )

    entry_exit = (
        f"Stratégie d'entrée basée sur le score technique de {tech_score:.2f}. "
        f"Recommandation: {rec}. "
        f"{'Accumuler sur les replis' if rec == 'BUY' else 'Attendre confirmation' if rec == 'HOLD' else 'Réduire exposition'} "
        f"avec gestion du risque appropriée. "
        f"Le score de risque de {risk_score:.2f} suggère une volatilité {'élevée' if risk_score < 0.4 else 'modérée' if risk_score < 0.7 else 'faible'}."
    )

    # Build investment thesis
    risk_metrics = quant.risk_metrics
    volatility = _shown(risk_metrics, "volatility", ".1%")
    beta = _shown(risk_metrics, "beta", ".2f")
    max_drawdown = _shown(risk_metrics, "max_drawdown", ".1%")
    drawdown_trigger = [f"Drawdown > {abs(risk_metrics['max_drawdown']) * 1.5:.1%}"] if "max_drawdown" in risk_metrics else []

    investment_thesis = (
        f"Analyse quantitative complète pour {ticker} ({ctx.asset_class}). "
        f"Note quantitative, avant pondération stratégique et classement: {grade} avec score composite {score:.2f}. "
        f"Recommandation Python: {rec}. "
        f"Score fondamental: {fund_score_str} - ROE {roe}, ratio dette {debt_ratio}, croissance {revenue_growth}. "
        f"Score technique: {tech_score:.2f} - RSI {rsi}, MACD {macd}. "
        f"Score risque: {risk_score:.2f} - Volatilité {volatility}, Beta {beta}, Drawdown max {max_drawdown}. "
        f"Justification: {rationale} "
        f"Cette analyse est générée en mode MAXIMUM_SPEED sans appel AI pour optimiser les performances. "
        f"Pour une analyse qualitative approfondie avec contexte sectoriel et analyse des filings SEC, "
        f"désactivez le mode MAXIMUM_SPEED dans la configuration."
    )

    bull_case = (
        f"Scénario haussier: Si les fondamentaux s'améliorent au-delà du score actuel de {fund_score_str}, "
        f"et que les indicateurs techniques confirment avec RSI > 50 et MACD positif, "
        f"{ticker} pourrait surperformer. Catalyseurs potentiels: amélioration du ROE, réduction de la dette, "
        f"momentum technique positif. Probabilité estimée basée sur le grade {grade}."
    )

    base_case = (
        f"Scénario de base: Maintien du profil actuel avec score {score:.2f} et grade {grade}. "
        f"Les métriques fondamentales restent stables, les indicateurs techniques oscillent autour des niveaux actuels. "
        f"Performance alignée avec le secteur. Recommandation {rec} reste appropriée."
    )

    bear_case = (
        f"Scénario baissier: Détérioration des fondamentaux en dessous du score {fund_score_str}, "
        f"signaux techniques négatifs avec RSI < 30 et MACD négatif, "
        f"augmentation de la volatilité au-delà de {volatility}. "
        f"Risque de drawdown supérieur à {max_drawdown}."
    )

    # Scenario probabilities based on score
    if score >= 0.7:
        probs = ScenarioProbabilities(bull=0.40, base=0.45, bear=0.15)
    elif score >= 0.5:
        probs = ScenarioProbabilities(bull=0.25, base=0.50, bear=0.25)
    else:
        probs = ScenarioProbabilities(bull=0.15, base=0.45, bear=0.40)

    return QualitativeInsights(
        sec_insights=SecAnalysisInsights(
            business_model=business_model,
            competitive_advantages=[f"Score fondamental {fund_score_str}", f"Grade {grade}"],
            risk_factors=[f"Volatilité {volatility}", f"Beta {beta}", f"Drawdown max {max_drawdown}"],
            strategic_initiatives=["Analyse Python MAXIMUM_SPEED mode"],
        ),
        fundamental_context=FundamentalContextInsights(
            industry_analysis=f"Analyse sectorielle basée sur métriques quantitatives. Score fondamental: {fund_score_str}. {rationale}",
            growth_drivers=[f"ROE: {roe}", f"Croissance revenus: {revenue_growth}"],
            competitive_positioning=f"Position basée sur score {score:.2f} et grade {grade}. {sentiment.capitalize()} par rapport au marché.",
            management_assessment=f"Évaluation basée sur métriques quantitatives: ratio dette {debt_ratio}, ROE {roe}.",
        ),
        technical_strategy=TechnicalStrategyInsights(
            chart_patterns=[f"RSI: {rsi}", f"MACD: {macd}"],
            support_resistance=support_resistance,
            entry_exit_strategy=entry_exit,
            timing_assessment=f"Score technique {tech_score:.2f}. {'Timing favorable' if tech_score >= 0.6 else 'Attendre confirmation'}.",
        ),
        contextual_risks=ContextualRiskInsights(
            regulatory_risks=["Non évalué en mode MAXIMUM_SPEED"],
            geopolitical_risks=["Non évalué en mode MAXIMUM_SPEED"],
            competitive_risks=["Non évalué en mode MAXIMUM_SPEED"],
            operational_risks=[f"Volatilité: {volatility}"],
            stress_scenarios=[f"Drawdown max historique: {max_drawdown}"],
        ),
        investment_synthesis=InvestmentSynthesis(
            investment_thesis=investment_thesis,
            bull_case=bull_case,
            base_case=base_case,
            bear_case=bear_case,
            scenario_probabilities=probs,
            final_recommendation=cast(Literal["BUY", "HOLD", "SELL"], rec),
            recommendation_confidence="MEDIUM",
            action_plan=ActionPlan(
                immediate_actions=[f"Suivre recommandation {rec}", "Surveiller indicateurs techniques"],
                monitoring_points=["RSI", "MACD", "Volatilité"],
                exit_triggers=[*drawdown_trigger, "RSI > 80 ou < 20"],
            ),
        ),
        analysis_timestamp=datetime.now(),
        ai_confidence=0.7,  # Python analysis confidence
    )


def _create_fallback_qualitative(ctx: AnalysisContext, quant: QuantitativeAnalysis, error: str) -> QualitativeInsights:
    """Create fallback QualitativeInsights when AI fails.

    Raw exception details are logged internally but NOT embedded in the returned payload,
    which is persisted to JSON output and rendered in HTML reports.
    """
    logger.warning("Qualitative AI crew failed for %s — using Python fallback. Error: %s", ctx.ticker, error)
    fallback_text = "Analyse qualitative IA indisponible — proxy quantitatif Python utilisé."

    return QualitativeInsights(
        sec_insights=SecAnalysisInsights(
            business_model=fallback_text,
            competitive_advantages=["Analyse qualitative IA indisponible — proxy quantitatif Python utilisé"],
            risk_factors=["Analyse qualitative IA indisponible — se référer aux métriques Python"],
            strategic_initiatives=[],
        ),
        fundamental_context=FundamentalContextInsights(
            industry_analysis=fallback_text,
            growth_drivers=["Analyse qualitative IA indisponible — proxy quantitatif Python utilisé"],
            competitive_positioning=fallback_text,
            management_assessment=fallback_text,
        ),
        technical_strategy=TechnicalStrategyInsights(
            chart_patterns=["Analyse qualitative IA indisponible — proxy quantitatif Python utilisé"],
            support_resistance=fallback_text,
            entry_exit_strategy=fallback_text,
            timing_assessment=fallback_text,
        ),
        contextual_risks=ContextualRiskInsights(
            regulatory_risks=["Analyse indisponible (echec AI)"],
            geopolitical_risks=["Analyse indisponible (echec AI)"],
            competitive_risks=["Analyse indisponible (echec AI)"],
            operational_risks=["Analyse indisponible (echec AI)"],
            stress_scenarios=["Analyse indisponible (echec AI)"],
        ),
        investment_synthesis=InvestmentSynthesis(
            investment_thesis=(
                f"Analyse qualitative IA indisponible — proxy quantitatif Python utilisé. "
                f"Analyse Python pour {ctx.ticker}: Grade {quant.grade}, Score {quant.composite_score:.2f}, "
                f"Recommandation {quant.preliminary_recommendation}. "
                f"{quant.python_rationale}"
            ),
            bull_case="Analyse qualitative IA indisponible — proxy quantitatif Python utilisé.",
            base_case="Analyse qualitative IA indisponible — proxy quantitatif Python utilisé.",
            bear_case="Analyse qualitative IA indisponible — proxy quantitatif Python utilisé.",
            scenario_probabilities=ScenarioProbabilities(bull=0.0, base=1.0, bear=0.0),
            final_recommendation=cast(Literal["BUY", "HOLD", "SELL"], quant.preliminary_recommendation),
            recommendation_confidence="LOW",
            action_plan=ActionPlan(
                immediate_actions=["Consulter les métriques Python", "Relancer l'analyse quand l'IA est disponible"],
                monitoring_points=["Relancer l'analyse quand l'IA est disponible"],
                exit_triggers=["Mouvement de prix significatif"],
            ),
        ),
        analysis_timestamp=datetime.now(),
        ai_confidence=0.0,
    )
