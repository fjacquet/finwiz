"""
Performance analysis and reporting system for FinWiz quantitative analysis.

This module provides comprehensive performance analysis capabilities including:
- Performance metrics calculation (Sharpe ratio, maximum drawdown, returns)
- Risk-adjusted return analysis and benchmarking
"""

import pandas as pd
from pydantic import BaseModel, Field

from finwiz.quantitative.config import BacktestConfig, get_backtest_config
from finwiz.quantitative.performance_metrics import MetricsCalculator, PerformanceMetrics
from finwiz.tools.logger import get_logger

logger = get_logger(__name__)


class PerformanceReport(BaseModel):
    """Comprehensive performance analysis report."""

    # Strategy performance
    strategy_metrics: PerformanceMetrics = Field(..., description="Strategy performance metrics")
    benchmark_metrics: PerformanceMetrics | None = Field(None, description="Benchmark performance metrics")

    # Relative performance
    relative_performance: dict[str, float] | None = Field(None, description="Relative performance vs benchmark")

    # Visualization data
    equity_curve_data: dict[str, list] = Field(default_factory=dict, description="Equity curve visualization data")
    drawdown_data: dict[str, list] = Field(default_factory=dict, description="Drawdown visualization data")
    returns_distribution_data: dict[str, list] = Field(default_factory=dict, description="Returns distribution data")

    # Analysis metadata
    strategy_name: str = Field(default="Strategy", description="Name of the strategy")
    benchmark_name: str | None = Field(None, description="Name of the benchmark")
    analysis_period: str = Field(..., description="Analysis period")
    total_observations: int = Field(..., description="Total number of observations")


class PerformanceAnalyzer:
    """
    Comprehensive performance analysis engine for trading strategies and portfolios.

    Provides calculation of performance metrics and risk analysis
    using industry-standard methodologies and professional-grade libraries.
    """

    def __init__(self, config: BacktestConfig | None = None) -> None:
        """
        Initialize performance analyzer.

        Args:
            config: Backtesting configuration with performance parameters

        """
        self.config = config or get_backtest_config()
        self.logger = get_logger(f"{__name__}.{self.__class__.__name__}")

        # Initialize component analyzers
        self.metrics_calculator = MetricsCalculator()

    def analyze_performance(
        self,
        returns: pd.Series,
        benchmark_returns: pd.Series | None = None,
        trades: pd.DataFrame | None = None,
        strategy_name: str = "Strategy",
        benchmark_name: str | None = None,
    ) -> PerformanceReport:
        """
        Perform comprehensive performance analysis.

        Args:
            returns: Series of strategy returns
            benchmark_returns: Optional benchmark returns for comparison
            trades: Optional DataFrame with trade information
            strategy_name: Name of the strategy
            benchmark_name: Name of the benchmark

        Returns:
            PerformanceReport with comprehensive analysis results

        """
        self.logger.info(f"Starting performance analysis for {strategy_name}")

        try:
            # Calculate strategy metrics
            strategy_metrics = self.metrics_calculator.calculate_performance_metrics(returns, trades)

            # Calculate benchmark metrics if provided
            benchmark_metrics = None
            relative_performance = None
            if benchmark_returns is not None:
                benchmark_metrics = self.metrics_calculator.calculate_performance_metrics(benchmark_returns)
                relative_performance = self.metrics_calculator.calculate_relative_performance(strategy_metrics, benchmark_metrics)

            # Generate visualization data
            equity_curve_data = self.metrics_calculator.generate_equity_curve_data(returns, benchmark_returns)
            drawdown_data = self.metrics_calculator.generate_drawdown_data(returns)
            returns_distribution_data = self.metrics_calculator.generate_returns_distribution_data(returns, benchmark_returns)

            # Create performance report
            report = PerformanceReport(
                strategy_metrics=strategy_metrics,
                benchmark_metrics=benchmark_metrics,
                relative_performance=relative_performance,
                equity_curve_data=equity_curve_data,
                drawdown_data=drawdown_data,
                returns_distribution_data=returns_distribution_data,
                strategy_name=strategy_name,
                benchmark_name=benchmark_name,
                analysis_period=f"{returns.index[0]} to {returns.index[-1]}",
                total_observations=len(returns),
            )

            self.logger.info(f"Performance analysis completed for {strategy_name}")
            return report

        except Exception as e:
            self.logger.error(f"Performance analysis failed for {strategy_name}: {e}")
            raise


# Factory function for easy instantiation
def get_performance_analyzer(config: BacktestConfig | None = None) -> PerformanceAnalyzer:
    """
    Get a performance analyzer instance.

    Args:
        config: Optional backtest configuration

    Returns:
        PerformanceAnalyzer instance

    """
    return PerformanceAnalyzer(config)
