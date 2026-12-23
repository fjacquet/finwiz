"""The holding prompt: a long static prefix for the provider's cache, and no unknown placeholder.

OpenRouter serves a cached prefix (10x cheaper input) when two requests share
more than about 1 024 tokens, so per-holding data must not move above the `---`.
"""

import re
from pathlib import Path

from finwiz.analysis._helpers import _build_prompt_inputs
from finwiz.analysis.deep_analysis_pipeline import AnalysisContext
from finwiz.analysis.qualitative_request import load_prompt
from tests.unit.analysis.test_helpers import _make_quant

_PLACEHOLDER = re.compile(r"\{(\w+)\}")
# Measured 2026-12-23: 4 000 characters, about 1 100 tokens of French.
_MIN_STATIC_PREFIX_CHARS = 3600


def test_nothing_per_holding_before_the_separator() -> None:
    prompt = load_prompt()
    static, separator, dynamic = prompt["user"].partition("\n---\n")
    assert separator
    assert "{" not in prompt["system"] and "{" not in static
    assert len(static) >= _MIN_STATIC_PREFIX_CHARS
    assert dynamic.index("{fact_pack_block}") < dynamic.index("{strategic_block}") < dynamic.index("{missing_metrics}")


def test_every_placeholder_has_an_input() -> None:
    inputs = _build_prompt_inputs(AnalysisContext(ticker="TEST", asset_class="stock", company_name="Test Co"), _make_quant())
    assert set(_PLACEHOLDER.findall(load_prompt()["user"])) <= set(inputs)


def test_rules_that_earlier_incidents_paid_for() -> None:
    """DELL/VMware (stale facts), Python-owned fields re-emitted by the model, percentages invented by it."""
    user = load_prompt()["user"]
    assert "AUTORITAIRE" in user
    assert "`fact_pack`, `strategic_analysis`" in user
    assert "sans pourcentages" in user
    assert "Perplexity" not in user


def test_the_prompt_file_ships_with_the_package() -> None:
    import finwiz.analysis.qualitative_request as module

    assert Path(module._PROMPT).is_relative_to(Path(module.__file__).parent)
