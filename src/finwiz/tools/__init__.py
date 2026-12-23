"""
The tools sub-package for the FinWiz application.

Data retrieval and analysis helpers called directly by the pipeline, plus those
imported from ``crewai-custom-tools``.
"""

# Removed quantitative_analysis_tool import to avoid circular dependency
# Import directly from the module when needed

# Lazy imports to avoid circular dependencies
# Import directly from the modules when needed

__all__ = ["BacktestingTool"]


def __getattr__(name: str) -> type:
    """Lazy import for tools to avoid circular imports."""
    if name == "BacktestingTool":
        from .backtesting_tool import BacktestingTool

        return BacktestingTool
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
