"""Pure portfolio calculations. No provider, crew or filesystem access."""

from collections import defaultdict
from itertools import accumulate, pairwise
from math import floor, isfinite, prod
from operator import mul

from finwiz.schemas.decisions import BenchmarkGap, CashFlow, Mandate, MarketMood, Valuation


def allocate(values: dict[str, float], mandate: Mandate) -> tuple[dict[str, float], float, float]:
    """Allocate a contribution in cents. One fee per funded sleeve, no sales."""
    budget = round(100 * (mandate.contribution_eur - mandate.reserve_eur))
    fee = round(100 * mandate.fee_eur)
    total = sum(values.values()) + budget / 100
    deficits = {}
    for name, target in mandate.targets.items():
        gap = target * total - values.get(name, 0)
        if gap > mandate.bands.get(name, 0) * total and gap >= 0.01:
            deficits[name] = round(100 * gap)
    # Avoid paying fees for allocations rounded down to zero cents.
    while deficits and budget > fee * len(deficits):
        available = budget - fee * len(deficits)
        scale = min(1.0, available / sum(deficits.values()))
        orders = {name: floor(gap * scale) for name, gap in deficits.items()}
        if all(orders.values()):
            fees = fee * len(orders)
            cash = round(100 * mandate.contribution_eur) - sum(orders.values()) - fees
            return {name: cents / 100 for name, cents in orders.items()}, fees / 100, cash / 100
        deficits = {name: gap for name, gap in deficits.items() if orders[name]}
    return {}, 0.0, mandate.contribution_eur


def exposure(weights: dict[str, float], funds: dict[str, dict[str, float]], etfs: set[str]) -> tuple[dict[str, float], float]:
    """Combine direct and first-level fund exposure. Leave unreported weights unresolved."""
    known: defaultdict[str, float] = defaultdict(float)
    for ticker, weight in weights.items():
        if ticker in etfs:
            for constituent, fraction in funds.get(ticker, {}).items():
                known[constituent] += weight * fraction
        else:
            known[ticker] += weight
    return dict(known), max(0.0, sum(weights.values()) - sum(known.values()))


def fair_values(v: Valuation) -> tuple[float, float, float, float]:
    """Steady-state enterprise DCF. FCFF, debt and share count must use consistent units."""
    low, central, high = (max(0.0, (v.next_fcff / (v.discount_rate - growth) - v.net_debt) / v.diluted_shares) for growth in v.terminal_growth)
    return low * (1 - v.margin), low, central, high


def compare_history(points: list[CashFlow]) -> dict[str, float]:
    """Time-weighted net performance with external flows at each period end."""
    wealth = peak = 1.0
    drawdown = 0.0
    index_value = points[0].value
    for previous, current in pairwise(points):
        wealth *= (current.value - current.flow) / previous.value
        index_value = index_value * current.index_level / previous.index_level + current.flow
        if index_value < 0:
            raise ValueError("Withdrawals exceed the benchmark portfolio")
        peak = max(peak, wealth)
        drawdown = min(drawdown, wealth / peak - 1)
    return {
        "return": wealth - 1,
        "index_return": points[-1].index_level / points[0].index_level - 1,
        "index_value": index_value,
        "drawdown": drawdown,
        "fees": sum(p.fees for p in points[1:]),
        "turnover": sum(p.traded for p in points[1:]) / (sum(p.value for p in points) / len(points)),
    }


def cumulative_return(daily: list[float], years: int, days_per_year: int = 252) -> float | None:
    """Compounded return over the last `years` of trading days; None under 90% of the window."""
    window = days_per_year * years
    if len(daily) < 0.9 * window:
        return None
    return prod(1 + r for r in daily[-window:]) - 1


def benchmark_gap(ticker: str, benchmark: str, line: list[float], index: list[float], days_per_year: int = 252) -> BenchmarkGap:
    """Line return minus index return per horizon, both over the same span; the index trades 252 days a year."""
    gaps: dict[int, float | None] = {}
    for years in (1, 3, 5):
        w_line, w_index = days_per_year * years, 252 * years
        f = min(len(line) / w_line, len(index) / w_index, 1.0)
        gap = None
        if f >= 0.9:
            gap = prod(1 + r for r in line[-round(f * w_line) :]) - prod(1 + r for r in index[-round(f * w_index) :])
        gaps[years] = gap if gap is not None and isfinite(gap) else None
    return BenchmarkGap(ticker=ticker, benchmark=benchmark, gaps=gaps)


def market_mood(vix: float | None, index_daily: list[float], bullish: int, bearish: int) -> MarketMood:
    """Context signals; any non-finite input or result becomes None."""
    vix = vix if vix is not None and isfinite(vix) else None
    label = None if vix is None else "calme" if vix < 15 else "normal" if vix < 25 else "tendu" if vix < 35 else "stress"
    above = None
    if len(index_daily) >= 200:
        levels = list(accumulate((1 + r for r in index_daily), mul, initial=1.0))
        mean = sum(levels[-200:]) / 200
        above = levels[-1] > mean if isfinite(mean) and isfinite(levels[-1]) else None
    ret = prod(1 + r for r in index_daily[-63:]) - 1 if len(index_daily) >= 63 else None
    total = bullish + bearish
    return MarketMood(
        vix=vix,
        vix_label=label,
        above_200d=above,
        index_return_3m=ret if ret is not None and isfinite(ret) else None,
        bullish_share=bullish / total if total and bullish >= 0 and bearish >= 0 else None,
    )
