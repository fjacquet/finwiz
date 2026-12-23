"""What the run's LLM calls cost, per kind of call.

OpenRouter returns the exact cost of every request, so nothing is estimated. A
call answered by the Perplexity fallback has no known cost and says so.
"""

from typing import Any

from finwiz.tools.logger import get_logger

logger = get_logger(__name__)


class CostMonitor:
    """Adds up calls, tokens and cost under names such as ``deep_analysis_stock`` or ``research_swot``."""

    def __init__(self) -> None:
        self.call_count = 0
        self.total_cost: float = 0.0
        self.crew_costs: dict[str, float] = {}
        self.crew_tokens: dict[str, dict[str, int]] = {}
        self.crew_calls: dict[str, int] = {}
        # False once any call under that name had no known cost: the summary then
        # shows "cost n/a" instead of implying $0.
        self.crew_cost_known: dict[str, bool] = {}
        # Research answers served from ResearchCache: no request, no cost, just a count.
        self.cache_hits: dict[str, int] = {}

    def record_cache_hit(self, name: str) -> None:
        """Count one answer served from cache under ``name`` (e.g. ``research_swot``)."""
        self.cache_hits[name] = self.cache_hits.get(name, 0) + 1

    def record_usage(self, name: str, token_usage: Any, *, cost_usd: float | None = None) -> None:
        """Record one call.

        Args:
            name: Attribution key.
            token_usage: Object with ``prompt_tokens``, ``completion_tokens``,
                ``successful_requests`` and optionally ``cached_prompt_tokens``.
            cost_usd: Cost reported by the provider, or None when unknown.
        """
        prompt_tokens = int(getattr(token_usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(token_usage, "completion_tokens", 0) or 0)
        requests = int(getattr(token_usage, "successful_requests", 0) or 0)
        cached_tokens = int(getattr(token_usage, "cached_prompt_tokens", 0) or 0)
        if prompt_tokens == 0 and completion_tokens == 0 and requests == 0:
            return  # nothing measurable: don't fabricate a call

        calls = requests if requests > 0 else 1
        self.call_count += calls
        self.crew_calls[name] = self.crew_calls.get(name, 0) + calls
        tokens = self.crew_tokens.setdefault(name, {"prompt": 0, "completion": 0, "cached": 0})
        tokens["prompt"] += prompt_tokens
        tokens["completion"] += completion_tokens
        tokens["cached"] += cached_tokens

        self.crew_cost_known[name] = self.crew_cost_known.get(name, True) and cost_usd is not None
        if cost_usd is not None:
            self.crew_costs[name] = self.crew_costs.get(name, 0.0) + float(cost_usd)
            self.total_cost += float(cost_usd)

    def get_cost_summary(self) -> dict[str, Any]:
        """Get the totals and the figures per name."""
        per_crew: dict[str, dict[str, Any]] = {}
        for crew_name in set(list(self.crew_costs.keys()) + list(self.crew_tokens.keys())):
            tokens = self.crew_tokens.get(crew_name, {"prompt": 0, "completion": 0})
            per_crew[crew_name] = {
                "cost": self.crew_costs.get(crew_name, 0.0),
                "calls": self.crew_calls.get(crew_name, 0),
                "tokens": tokens,
                "cost_known": self.crew_cost_known.get(crew_name, True),
            }
        return {
            "total_cost": self.total_cost,
            "call_count": self.call_count,
            "per_crew": per_crew,
        }

    def log_cost_summary(self) -> None:
        """Log what was measured. An unmeasured run is reported as such, not as zero usage."""
        summary = self.get_cost_summary()
        hits_line = "  cache hits (no request, $0): " + ", ".join(f"{name} {count}" for name, count in self.cache_hits.items()) if self.cache_hits else None
        if summary["call_count"] == 0:
            logger.info("LLM Cost Summary: no LLM usage measured this run" + (f"\n{hits_line}" if hits_line else ""))
            return

        lines = ["LLM Cost Summary:"]
        any_unpriced = False
        for crew_name, data in summary["per_crew"].items():
            total_tokens = data["tokens"]["prompt"] + data["tokens"]["completion"]
            if data.get("cost_known", True):
                cost_str = f"${data['cost']:.4f}"
            else:
                cost_str = "cost n/a"
                any_unpriced = True
            lines.append(f"  {crew_name}: {cost_str} ({data['calls']} calls, {total_tokens} tokens, {data['tokens'].get('cached', 0)} cached)")
        lines.append(f"  TOTAL: ${summary['total_cost']:.4f} across {summary['call_count']} calls")
        if any_unpriced:
            lines.append("  (some calls have no known cost; they are counted but not priced)")
        if hits_line:
            lines.append(hits_line)
        logger.info("\n".join(lines))


# Global instance
_token_monitor: CostMonitor | None = None


def enable_token_monitoring() -> None:
    """Create the run's cost monitor."""
    global _token_monitor

    if _token_monitor is not None:
        logger.debug("Token monitoring already enabled")
        return

    _token_monitor = CostMonitor()
    logger.info("Cost monitoring enabled")


def get_token_monitor() -> CostMonitor | None:
    """Get the global token monitor instance (or None if not enabled)."""
    return _token_monitor
