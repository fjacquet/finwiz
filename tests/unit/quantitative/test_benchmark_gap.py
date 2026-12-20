"""Cumulative return and gap of a holding against a benchmark index."""

import pytest

from finwiz.quantitative.decisions import benchmark_gap, cumulative_return


def test_cumulative_return_one_year():
    assert cumulative_return([0.001] * 252, 1) == pytest.approx(1.001**252 - 1)


def test_short_history_is_none():
    assert cumulative_return([0.001] * 200, 1) is None


def test_gap_is_line_minus_index():
    line = [1.10 ** (1 / 252) - 1] * 252
    index = [1.04 ** (1 / 252) - 1] * 252
    gap = benchmark_gap("AAA", "WORLD", line, index)
    assert gap.gaps[1] == pytest.approx(0.06, abs=1e-9)
    assert gap.gaps[3] is None and gap.gaps[5] is None


def test_gap_none_when_either_side_short():
    full = [0.0004] * 252
    assert benchmark_gap("AAA", "WORLD", full, full[:100]).gaps[1] is None
    assert benchmark_gap("AAA", "WORLD", full[:100], full).gaps[1] is None


def test_crypto_line_uses_365_days_index_uses_252():
    line = [0.001] * 365
    index = [0.0004] * 252
    gap = benchmark_gap("BTC", "WORLD", line, index, days_per_year=365)
    assert gap.gaps[1] == pytest.approx(1.001**365 - 1.0004**252)
    assert benchmark_gap("BTC", "WORLD", line[:300], index, days_per_year=365).gaps[1] is None


def test_non_finite_return_gives_none():
    gap = benchmark_gap("X", "VWRA.L", [0.001] * 300 + [-1.0, float("inf")] + [0.0] * 10, [0.0004] * 400)
    assert gap.gaps[1] is None


def test_short_line_compared_on_same_span():
    line = [0.0] * 1160
    index = [0.01] * 97 + [0.0] * 1160
    assert benchmark_gap("X", "W", line, index).gaps[5] == pytest.approx(0.0, abs=1e-9)


def test_three_and_five_year_gaps_populated():
    line, index = [0.0006] * 1260, [0.0003] * 1260
    gap = benchmark_gap("X", "W", line, index)
    assert gap.gaps[3] == pytest.approx(1.0006**756 - 1.0003**756, abs=1e-9)
    assert gap.gaps[5] == pytest.approx(1.0006**1260 - 1.0003**1260, abs=1e-9)


def test_crypto_five_years_against_index_slightly_short():
    gap = benchmark_gap("BTC", "W", [0.001] * 1825, [0.0004] * 1257, days_per_year=365)
    assert gap.gaps[5] is not None
