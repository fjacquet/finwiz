"""The per-holding timeout must exceed the AI budget, or a slow model costs the finished scores too.

2026-06-11: both read the same variable, so holdings were given up with their
quantitative scores already computed.
"""

import importlib

import pytest

import finwiz.analysis.qualitative_request as request_mod
import finwiz.orchestrators.deep_analysis_orchestrator as orchestrator_mod


@pytest.fixture(autouse=True)
def _restore():
    yield
    importlib.reload(request_mod)
    importlib.reload(orchestrator_mod)


@pytest.mark.parametrize(("holding", "ai", "effective"), [(None, None, 900), ("600", "600", 900), ("600", "123", 600), ("1200", "600", 1200)])
def test_effective_timeout_leaves_headroom(monkeypatch, holding, ai, effective):
    for name, value in (("FINWIZ_HOLDING_TIMEOUT", holding), ("FINWIZ_CREW_TIMEOUT", ai)):
        monkeypatch.setenv(name, value) if value else monkeypatch.delenv(name, raising=False)
    importlib.reload(request_mod)
    importlib.reload(orchestrator_mod)

    assert orchestrator_mod._effective_holding_timeout() == effective
