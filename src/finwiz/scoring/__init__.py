"""
FinWiz Scoring Engine.

This module provides Python-based scoring engines for financial analysis,
replacing AI-based scoring with deterministic, testable calculations.
"""

from .deep_analysis_scorer import DeepAnalysisScorer

__all__ = ["DeepAnalysisScorer"]
