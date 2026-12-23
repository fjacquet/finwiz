"""Qualify stage: AI-generated qualitative insights for one holding.

This stage is the only one allowed to emit a DEGRADED outcome — when the AI
returns null/empty, a Python proxy fallback is used and the outcome is labelled
DEGRADED with fallback_used="python_proxy_qualitative" (E1).
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from finwiz.analysis._helpers import _build_prompt_inputs
from finwiz.analysis.qualitative_request import _QualitativeInsightsRaw, request_qualitative
from finwiz.analysis.stages._qualify_fallbacks import (
    _create_python_qualitative,
)
from finwiz.analysis.stages._resilience import StageContext, stage
from finwiz.schemas.hybrid_analysis import (
    QualitativeInsights,
    QuantitativeAnalysis,
)
from finwiz.schemas.hybrid_analysis.fact_pack import FactPack
from finwiz.schemas.stage_contract import StageOutcome, StageProvenance, StageResult

if TYPE_CHECKING:
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

logger = logging.getLogger(__name__)


def _promote_to_qualitative(
    raw: _QualitativeInsightsRaw,
    fact_pack: FactPack | None = None,
) -> QualitativeInsights:
    """Promote a raw LLM-bridging payload to the canonical schema.

    Python attaches the deterministic ``fact_pack`` (if available) and a
    fresh ``analysis_timestamp``. Validation runs against the public schema
    so internal Python code paths still benefit from strict validation.
    """
    return QualitativeInsights.model_validate(
        {
            **raw.model_dump(),
            "fact_pack": fact_pack,
            "analysis_timestamp": datetime.now(UTC),
        },
    )


def _try_ai_qualify(
    ctx: AnalysisContext,
    quant: QuantitativeAnalysis,
    raw_data: dict[str, Any] | None = None,
    fact_pack: FactPack | None = None,
    strategic: Any = None,
) -> QualitativeInsights | None:
    """Ask the model. None means it answered nothing usable; an outage or a timeout raises.

    MAXIMUM_SPEED mode returns None without asking, which takes the DEGRADED branch.
    """
    from finwiz.config.performance.performance_config import is_maximum_speed_mode

    if is_maximum_speed_mode():
        logger.info(f"MAXIMUM_SPEED mode: no AI call for {ctx.ticker}")
        return None

    raw = request_qualitative(_build_prompt_inputs(ctx, quant, raw_data, fact_pack=fact_pack, strategic=strategic), ctx.asset_class)
    if raw is None:
        return None
    qual = _promote_to_qualitative(raw, fact_pack=fact_pack)
    if not _has_qualitative_content(qual):
        logger.warning(f"The model returned no qualitative content for {ctx.ticker}")
        return None
    return qual


def _python_proxy_qualify(ctx: AnalysisContext, quant: QuantitativeAnalysis) -> QualitativeInsights:
    """Return Python-template qualitative insights as a fallback proxy."""
    return _create_python_qualitative(ctx, quant)


def _generate_qualitative_inner(
    ctx: AnalysisContext,
    quant: QuantitativeAnalysis,
    raw_data: dict[str, Any] | None = None,
    fact_pack: Any = None,
) -> QualitativeInsights:
    """Silent-fallback path for legacy shim callers.

    Non-stage callers (generate_qualitative shim, parallel runner) get the
    traditional behaviour: AI on success, Python proxy on failure — no
    StageResult envelope, no DEGRADED label.
    """
    ai = _try_ai_qualify(ctx, quant, raw_data, fact_pack=fact_pack)
    if ai is not None:
        return ai
    return _python_proxy_qualify(ctx, quant)


# No stage retry: request_qualitative already retries, with backoff, inside one budget.
@stage(name="qualify", timeout_s=180, retries=0, allow_degrade=True)
def qualify(ctx: StageContext, quant: QuantitativeAnalysis, raw: dict[str, Any]) -> QualitativeInsights:
    """Qualitative stage. Returns OK on AI success, DEGRADED on Python fallback."""
    analysis_ctx: AnalysisContext = ctx.extras["analysis_ctx"]
    fact_pack = ctx.extras.get("fact_pack")
    strategic = ctx.extras.get("strategic")
    ai = _try_ai_qualify(analysis_ctx, quant, raw, fact_pack=fact_pack, strategic=strategic)
    if ai is not None:
        # Attach the fact_pack used for grounding to the qualitative payload
        if isinstance(ai, QualitativeInsights) and fact_pack is not None:
            ai = ai.model_copy(update={"fact_pack": fact_pack})
        result: Any = StageResult(
            payload=ai,
            provenance=StageProvenance(
                stage="qualify",
                outcome=StageOutcome.OK,
                duration_ms=0,  # decorator backfills
            ),
        )
        return result
    proxy = _python_proxy_qualify(analysis_ctx, quant)
    degraded: Any = StageResult(
        payload=proxy,
        provenance=StageProvenance(
            stage="qualify",
            outcome=StageOutcome.DEGRADED,
            fallback_used="python_proxy_qualitative",
            reason="AI provider returned null/empty after retries",
            duration_ms=0,
        ),
    )
    return degraded


# Legacy shim — preserves existing call sites
def generate_qualitative(
    ctx: AnalysisContext,
    quant: QuantitativeAnalysis,
    raw_data: dict[str, Any] | None = None,
) -> QualitativeInsights:
    """Legacy entry point. Uses silent fallback (no DEGRADED label)."""
    return _generate_qualitative_inner(ctx, quant, raw_data)


def _safe_strategic(ticker: str, sector: str, industry: str, description: str, *, asset_class: str = "stock", facts: str = "") -> Any:
    """Wrapper that swallows import-time/runtime issues with the strategic module."""
    try:
        from finwiz.analysis.strategic_research import gather_strategic_analysis_sync

        return gather_strategic_analysis_sync(
            ticker=ticker,
            sector=sector,
            industry=industry,
            description=description,
            asset_class=asset_class,
            facts=facts,
        )
    except Exception as exc:
        logger.warning(f"Strategic research skipped for {ticker}: {exc}")
        return None


def _has_qualitative_content(qual: QualitativeInsights | None) -> bool:
    """Check if QualitativeInsights has actual content (not just defaults)."""
    if qual is None:
        return False
    # Check if any of the main sections have content
    has_sec = qual.sec_insights is not None
    has_fundamental = qual.fundamental_context is not None
    has_technical = qual.technical_strategy is not None
    has_risks = qual.contextual_risks is not None
    has_synthesis = qual.investment_synthesis is not None
    # Also check ai_confidence - 0.5 is the default (no AI analysis)
    has_confidence = qual.ai_confidence != 0.5
    return any([has_sec, has_fundamental, has_technical, has_risks, has_synthesis, has_confidence])
