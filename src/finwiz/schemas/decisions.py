"""Explicit inputs for the local decision report. All percentages are fractions."""

from datetime import date as Date
from itertools import pairwise
from math import isclose
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Fraction = Annotated[float, Field(ge=0, le=1)]
Money = Annotated[float, Field(ge=0, multiple_of=0.01)]
Positive = Annotated[float, Field(gt=0)]
Text = Annotated[str, Field(min_length=1)]


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Mandate(DecisionInput):
    contribution_eur: Money
    reserve_eur: Money
    fee_eur: Money
    targets: dict[Text, Fraction]
    sleeves: dict[Text, Text]
    bands: dict[Text, Fraction] = Field(default_factory=dict)
    consumption_currency: Text | None = None
    horizon_years: Positive | None = None
    tax_constraints: Text | None = None
    benchmark: Text | None = None
    max_exposure: Fraction | None = None

    @model_validator(mode="after")
    def check_budget(self) -> Self:
        if not isclose(sum(self.targets.values()), 1.0, abs_tol=1e-8):
            raise ValueError("Target weights must sum to 1")
        if self.reserve_eur > self.contribution_eur:
            raise ValueError("Reserve exceeds contribution")
        if (set(self.sleeves.values()) | set(self.bands)) - self.targets.keys():
            raise ValueError("Unknown allocation sleeve")
        return self


class Fund(DecisionInput):
    as_of: Date
    source: Text
    weights: dict[Text, Fraction]

    @model_validator(mode="after")
    def check_weights(self) -> Self:
        if sum(self.weights.values()) > 1.00000001:
            raise ValueError("Underlying weights exceed 100%")
        return self


class FundOption(DecisionInput):
    """A verified share class for the selected benchmark, with an explicit source."""

    isin: Annotated[str, Field(pattern=r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")]
    benchmark: Text
    source: Text
    as_of: Date
    domicile: Text
    replication: Text
    currency: Text
    fee_rate: Fraction
    tracking_difference: float
    spread: Fraction
    available: bool


class Valuation(DecisionInput):
    ticker: Text
    source: Text
    as_of: Date
    currency: Text
    price: Positive
    next_fcff: Positive
    net_debt: float
    diluted_shares: Positive
    discount_rate: Positive
    terminal_growth: tuple[float, float, float]
    margin: Annotated[float, Field(ge=0, lt=1)]
    review_if: Text
    comparable_value: Positive | None = None
    benchmark_return_net: float | None = None
    trading_cost_rate: Fraction = 0

    @model_validator(mode="after")
    def check_growth(self) -> Self:
        low, base, high = self.terminal_growth
        if not -1 < low <= base <= high < self.discount_rate:
            raise ValueError("Require -1 < prudent growth <= central <= optimistic < discount rate")
        return self


class CashFlow(DecisionInput):
    date: Date
    value: Positive
    index_level: Positive
    flow: float = 0
    fees: Money = 0
    traded: Money = 0


class History(DecisionInput):
    kind: Literal["observed", "simulated"]
    currency: Text
    source: Text
    benchmark: Text
    points: list[CashFlow] = Field(min_length=2)

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if self.points[0].flow != 0:
            raise ValueError("Opening value must already include the initial contribution")
        for left, right in pairwise(self.points):
            if left.date >= right.date or right.value <= right.flow:
                raise ValueError("Use increasing dates and positive pre-flow wealth")
        return self


class BenchmarkGap(DecisionInput):
    ticker: Text
    benchmark: Text
    gaps: dict[int, float | None]


class MarketMood(DecisionInput):
    """Context signals only: VIX, world index versus its 200-day mean, share of positive headlines."""

    vix: float | None = None
    vix_label: str | None = None
    above_200d: bool | None = None
    index_return_3m: float | None = None
    bullish_share: float | None = None


class DecisionInputs(DecisionInput):
    mandate: Mandate | None = None
    funds: dict[Text, Fund] = Field(default_factory=dict)
    options: list[FundOption] = Field(default_factory=list)
    valuations: list[Valuation] = Field(default_factory=list)
    history: History | None = None
    benchmark_gaps: list[BenchmarkGap] = Field(default_factory=list)
    market: MarketMood | None = None
