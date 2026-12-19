"""Grade holdings by rank within their asset class; SELL only with a stated reason.

The absolute composite stays the measure. The letter says where a holding ranks
among the run's holdings of the same asset class. SELL needs the bottom decile
plus absolute weakness or an AI sell, so a healthy portfolio is not sold by rank.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from finwiz.scoring.thresholds import DEFAULT_THRESHOLDS

MIN_RANKED_GROUP = 10
RANKED_BUY_FLOOR = 0.75
PENDING_GRADE = "N/A"

# (upper share bound from the top, letter): A+ top 5 %, A next 10 %, ...
_BUCKETS = ((0.05, "A+"), (0.15, "A"), (0.30, "B+"), (0.50, "B"), (0.70, "C+"), (0.85, "C"), (0.95, "D"))

REASON_WEAK_SCORE = "score absolu < 0,50"
REASON_AI_SELL = "analyse IA : vendre"


@dataclass(frozen=True)
class GradeInput:
    """One holding of the run, as graded on the absolute scale."""

    ticker: str
    asset_class: str
    composite_score: float
    absolute_grade: str  # "N/A" means pending
    ai_recommendation: str | None


@dataclass(frozen=True)
class GradeOutcome:
    """Letter, decision and its basis for one holding."""

    grade: str
    recommendation: Literal["BUY", "HOLD", "SELL"]
    basis: Literal["relative", "absolute"]
    reason: str | None  # set only for SELL


def _sell_reason(item: GradeInput) -> str | None:
    reasons = []
    if item.composite_score < DEFAULT_THRESHOLDS.sell_threshold:
        reasons.append(REASON_WEAK_SCORE)
    if item.ai_recommendation == "SELL":
        reasons.append(REASON_AI_SELL)
    return " ; ".join(reasons) or None


def _letter(share: float) -> str:
    return next((letter for bound, letter in _BUCKETS if share < bound), "F")


def _shares(group: list[GradeInput]) -> dict[str, float]:
    """Share of the class above each item: (average 1-based rank among equal scores - 1) / n."""
    ordered = sorted(group, key=lambda i: i.composite_score, reverse=True)
    n = len(ordered)
    shares: dict[str, float] = {}
    start = 0
    while start < n:
        end = start
        while end + 1 < n and ordered[end + 1].composite_score == ordered[start].composite_score:
            end += 1
        average_rank = (start + end) / 2 + 1
        for item in ordered[start : end + 1]:
            shares[item.ticker] = (average_rank - 1) / n
        start = end + 1
    return shares


def _ranked(group: list[GradeInput]) -> dict[str, GradeOutcome]:
    out = {}
    shares = _shares(group)
    for item in group:
        share = shares[item.ticker]
        reason = _sell_reason(item) if share >= 0.90 else None
        if reason:
            rec: Literal["BUY", "HOLD", "SELL"] = "SELL"
        elif share < 0.15 and item.composite_score >= RANKED_BUY_FLOOR:
            rec = "BUY"
        else:
            rec = "HOLD"
        out[item.ticker] = GradeOutcome(_letter(share), rec, "relative", reason)
    return out


def _absolute(group: list[GradeInput]) -> dict[str, GradeOutcome]:
    out = {}
    for item in group:
        weak = item.composite_score < DEFAULT_THRESHOLDS.sell_threshold
        reason = REASON_WEAK_SCORE if weak else None
        if weak:
            rec: Literal["BUY", "HOLD", "SELL"] = "SELL"
        elif item.composite_score >= DEFAULT_THRESHOLDS.buy_threshold:
            rec = "BUY"
        else:
            rec = "HOLD"
        out[item.ticker] = GradeOutcome(item.absolute_grade, rec, "absolute", reason)
    return out


def grade_portfolio(items: list[GradeInput]) -> dict[str, GradeOutcome]:
    """Relative letter, decision and SELL reason per graded ticker; pending tickers are absent."""
    groups: dict[str, list[GradeInput]] = defaultdict(list)
    for item in items:
        if item.absolute_grade != PENDING_GRADE:
            groups[item.asset_class].append(item)
    out: dict[str, GradeOutcome] = {}
    for group in groups.values():
        out.update(_ranked(group) if len(group) >= MIN_RANKED_GROUP else _absolute(group))
    return out
