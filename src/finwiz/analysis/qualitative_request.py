"""The holding analysis' one LLM call: prompt in, validated insights out.

A plain HTTP call, not an agent: there is one question, no tool and nothing to
iterate on (ADR-017).
"""

from __future__ import annotations

import asyncio
import os
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from finwiz.config.performance.performance_config import should_use_mini_model
from finwiz.infrastructure.research.openrouter_structured import ModelOptions, OpenRouterUnavailable, openrouter_request
from finwiz.infrastructure.resilience.research_retry import backoff_delay, record_cost, throttle_slot
from finwiz.schemas.hybrid_analysis import ContextualRiskInsights, FundamentalContextInsights, InvestmentSynthesis, SecAnalysisInsights, TechnicalStrategyInsights
from finwiz.tools.logger import get_logger

logger = get_logger(__name__)

_PROMPT = Path(__file__).parent / "prompts" / "qualitative.yaml"
_ATTEMPTS = 3
_EFFORTS = {"low", "medium", "high"}
# Largest measured reply is about 5 100 tokens; one reasoning-heavy run used 5 600 more.
_DEFAULT_MAX_TOKENS = 16_384

# Budget for all attempts on one holding. The variable keeps the name it had when
# this was a crew, so existing .env files still work.
AI_BUDGET_S = int(os.getenv("FINWIZ_CREW_TIMEOUT", "600"))


class _QualitativeInsightsRaw(BaseModel):
    """Bridging schema for the LLM's qualitative output.

    Mirrors :class:`QualitativeInsights` minus the Python-controlled fields
    that produced the 2026-04-28 LLM/Pydantic thrash:

    * ``fact_pack`` is dropped — Python fetches verified facts via
      :mod:`finwiz.analysis.fact_pack` and overlays them on
      promotion. The LLM never has to satisfy ``FactPack``'s freshness
      ``model_validator`` or its 200/1000-char string caps.
    * ``analysis_timestamp`` is dropped — Python sets it on promotion.
    * ``strategic_analysis`` is dropped — it is filled only by
      :func:`finwiz.analysis.strategic_research.gather_strategic_analysis`
      via ``stages/__init__.py``. The crew prompt now shows the researched
      SWOT/Porter as a read-only block ({strategic_block}) and tells the
      model the field is Python-owned; a field present in the schema handed
      to the model would still get filled from that block or from memory. A
      model-authored strategic analysis is indistinguishable downstream from
      a researched one and would silently count as full coverage.

    ``extra="ignore"`` so any of those keys the LLM still emits are dropped
    silently rather than triggering a retry loop.
    """

    investment_synthesis: InvestmentSynthesis | None = Field(default=None, description="Synthèse d'investissement et recommandation.")
    sec_insights: SecAnalysisInsights | None = Field(
        default=None,
        description="Modèle économique, avantages, risques et initiatives du holding.",
    )
    fundamental_context: FundamentalContextInsights | None = Field(
        default=None,
        description="Contexte sectoriel, moteurs de croissance, positionnement, direction.",
    )
    technical_strategy: TechnicalStrategyInsights | None = Field(
        default=None,
        description="Lecture technique et plan d'entrée/sortie.",
    )
    contextual_risks: ContextualRiskInsights | None = Field(
        default=None,
        description="Risques réglementaires, géopolitiques, concurrentiels, opérationnels et scénarios de stress.",
    )
    ai_confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confiance globale entre 0 et 1, fondée sur la couverture du FACT PACK et de la RECHERCHE STRATÉGIQUE.",
    )

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


@cache
def load_prompt() -> dict[str, str]:
    """Return the ``system`` and ``user`` templates."""
    prompt: dict[str, str] = yaml.safe_load(_PROMPT.read_text(encoding="utf-8"))
    return prompt


def _model_options() -> ModelOptions:
    """Read model, reply cap and reasoning effort from the environment."""
    size = "LLM_MODEL_MINI" if should_use_mini_model() else "LLM_MODEL_STANDARD"
    model = os.getenv("LLM_MODEL_DEEP_ANALYSIS") or os.getenv(size) or os.getenv("MODEL") or None
    raw_max = os.getenv("LLM_MAX_TOKENS_DEEP_ANALYSIS", "").strip()
    max_tokens = int(raw_max) if raw_max.isdigit() and int(raw_max) > 0 else _DEFAULT_MAX_TOKENS
    effort = os.getenv("LLM_REASONING_EFFORT", "").strip().lower() or "low"
    if effort not in _EFFORTS | {"none"}:
        logger.warning(f"Invalid LLM_REASONING_EFFORT={effort!r}, using 'low'")
        effort = "low"
    return ModelOptions(model=model, max_tokens=max_tokens, reasoning_effort=None if effort == "none" else effort)


async def _request(inputs: dict[str, Any], asset_class: str) -> _QualitativeInsightsRaw | None:
    prompt = load_prompt()
    user = prompt["user"].format(**inputs)
    outage: OpenRouterUnavailable | None = None
    for attempt in range(_ATTEMPTS):
        if attempt:
            await asyncio.sleep(backoff_delay(attempt - 1))
        try:
            async with throttle_slot():
                result = await openrouter_request(
                    prompt=user, schema=_QualitativeInsightsRaw, system=prompt["system"], options=_model_options(), timeout=float(os.getenv("OPENAI_TIMEOUT") or 300)
                )
        except OpenRouterUnavailable as exc:
            outage = exc
            logger.warning(f"Qualitative analysis of {inputs['ticker']}, attempt {attempt + 1}/{_ATTEMPTS}: {exc}")
            continue
        outage = None
        if result is not None:
            record_cost(f"deep_analysis_{asset_class}", result)
            return result.data
        logger.warning(f"Qualitative analysis of {inputs['ticker']}, attempt {attempt + 1}/{_ATTEMPTS}: unusable reply")
    if outage is not None:
        raise outage
    return None


def request_qualitative(inputs: dict[str, Any], asset_class: str) -> _QualitativeInsightsRaw | None:
    """Ask the model about one holding. Runs in the holding's own worker thread.

    Returns:
        The insights, or ``None`` when every reply was unusable.

    Raises:
        OpenRouterUnavailable: when the last attempt got no reply at all.
        TimeoutError: when the budget ran out. The request is cancelled, not orphaned.
    """
    return asyncio.run(asyncio.wait_for(_request(inputs, asset_class), timeout=AI_BUDGET_S))
