# Python Scoring Engine Architecture

The Python Scoring Engine represents FinWiz's **AI Minimalism** approach: use deterministic Python calculations for scoring and reserve AI exclusively for analysis requiring reasoning.

## Overview

The Python Scoring Engine is a high-performance, deterministic alternative to AI-based scoring that provides:

- **10-20x faster execution** (10-30 seconds vs 5-10 minutes per ticker)
- **100% cost reduction** for calculations ($0 vs $0.05-0.10 per ticker)
- **Deterministic results** (same input = same output)
- **Full testability** with unit tests and validation

## Architecture Components

### Core Scoring Engine

```python
# src/finwiz/scoring/deep_analysis_scorer.py
class DeepAnalysisScorer:
    """Pure Python scoring engine for financial analysis."""

    def calculate_composite_score(self, data: dict) -> float:
        """Calculate weighted composite score (0.0-1.0)."""
        # calculate_risk_score returns (score, details) where the score is
        # already 0.0-1.0 with 1.0 = LOW risk. It enters the composite directly;
        # there is no 0-5 scale and no inversion.
        fundamental, _ = self.calculate_fundamental_score(data)
        technical, _ = self.calculate_technical_score(data)
        risk, _ = self.calculate_risk_score(data)
        return 0.40 * fundamental + 0.30 * technical + 0.30 * risk
```

### Portfolio Analyzer

```python
# src/finwiz/scoring/portfolio_deep_analyzer.py
class PortfolioDeepAnalyzer:
    """Concurrent portfolio analysis using Python scoring."""

    def analyze_portfolio_holdings(self, portfolio: Portfolio) -> dict:
        """Analyze all holdings concurrently with Python scoring."""
        # Process holdings in parallel for maximum performance
        # Export JSON files to proper output directories
        # Update portfolio with analysis results
```

### Report Generator

```python
# src/finwiz/reporting/python_report_generator.py
class PythonReportGenerator:
    """French HTML report generation (NO AI)."""

    def generate_family_financial_plan(self, data: dict) -> str:
        """Generate the family report.

        NOT Jinja2 — this module imports no template engine and loads no
        template file. `_generate_html_report` assembles the page from a Python
        f-string plus `self._get_css_styles()` and the `_generate_*_section()`
        helpers (see also finwiz/reporting/sections/).
        """
```

## Scoring Methodology

### Composite Score Calculation

The composite score combines three weighted components:

```
Composite Score = (Fundamental × 0.40) + (Technical × 0.30) + (Risk × 0.30)
```

#### Fundamental Score (40% weight)

Based on financial health metrics:

```python
def calculate_fundamental_score(self, data: dict) -> float:
    """Calculate fundamental score (0.0-1.0)."""
    base_score = 0.5

    # ROE bonus/penalty
    roe = data.get("roe", 0)
    if roe > 0.20:  # 20%+
        base_score += 0.3
    elif roe > 0.15:  # 15-20%
        base_score += 0.2
    elif roe < 0.05:  # <5%
        base_score -= 0.2

    # Debt-to-equity penalty
    debt_equity = data.get("debt_to_equity", 0)
    if debt_equity > 0.5:
        base_score -= 0.2
    elif debt_equity > 0.3:
        base_score -= 0.1

    # Growth bonus
    revenue_growth = data.get("revenue_growth", 0)
    if revenue_growth > 0.15:  # 15%+
        base_score += 0.2
    elif revenue_growth > 0.10:  # 10-15%
        base_score += 0.1

    return max(0.0, min(1.0, base_score))
```

#### Technical Score (30% weight)

Based on momentum and trend indicators:

```python
def calculate_technical_score(self, data: dict) -> float:
    """Calculate technical score (0.0-1.0)."""
    base_score = 0.5

    # RSI analysis
    rsi = data.get("rsi", 50)
    if 30 <= rsi <= 70:  # Neutral zone
        base_score += 0.2
    elif rsi < 30:  # Oversold
        base_score += 0.3
    elif rsi > 70:  # Overbought
        base_score -= 0.2

    # Trend analysis
    trend = data.get("trend_direction", "neutral")
    if trend == "bullish":
        base_score += 0.3
    elif trend == "bearish":
        base_score -= 0.3

    return max(0.0, min(1.0, base_score))
```

#### Risk Score (30% weight)

`RiskScorer` (`scoring/risk_scorer.py`) returns `risk_score` on a **0-1 scale where higher = safer**,
so it feeds the composite directly (no inversion). It is a weighted blend of three sub-scores, each
between 0.2 (worst) and 1.0 (best):

| Component | Weight |
|-----------|--------|
| Volatility | 0.5 |
| Max drawdown | 0.3 |
| Beta | 0.2 |

Reports show it as a percentage ("Solidité face au risque NN%").

### Grade Assignment

Grades are assigned based on composite score thresholds:

| Grade | Score Range | Description |
|-------|-------------|-------------|
| A+ | >= 0.95 | Exceptional opportunity |
| A | 0.85 - 0.95 | Strong buy candidate |
| B+ | 0.80 - 0.85 | Good, solid across dimensions |
| B | 0.75 - 0.80 | Attractive, minor weaknesses |
| C+ | 0.70 - 0.75 | Mixed signals |
| C | 0.65 - 0.70 | Minimum acceptable |
| D | 0.50 - 0.65 | Below average |
| F | < 0.50 | Poor investment |

### Recommendation Logic

Investment recommendations follow deterministic rules:

```python
def generate_recommendation(self, composite_score: float, grade: str) -> str:
    """Generate BUY/HOLD/SELL recommendation."""
    if grade in ["A+", "A"]:
        return "BUY"
    elif grade in ["B", "C"]:
        return "HOLD"
    else:  # D, F
        return "SELL"
```

## Integration Architecture

### Flow Integration

The Python scoring engine integrates with CrewAI Flow through convenience functions:

`scoring/__init__.py` exports exactly three names: `DeepAnalysisScorer`,
`PortfolioDeepAnalyzer` and `analyze_portfolio_with_python`.
`generate_python_report` is not among them — it lives in
`finwiz.reporting.python_report_generator`.

```python
# src/finwiz/scoring/__init__.py
def analyze_portfolio_with_python(holdings: list[HoldingDecision], session_id: str) -> dict:
    """Convenience function for Flow integration."""
    analyzer = PortfolioDeepAnalyzer()
    return analyzer.analyze_portfolio_holdings(holdings)


def generate_python_report(analysis_data: dict) -> str:
    """Convenience function for report generation."""
    generator = PythonReportGenerator()
    return generator.generate_family_financial_plan(analysis_data)
```

### Data Flow Architecture

```mermaid
graph TB
    A[Portfolio Data] --> B[PortfolioDeepAnalyzer]
    B --> C[DeepAnalysisScorer]
    C --> D[Composite Score Calculation]
    D --> E[Grade Assignment]
    E --> F[Recommendation Generation]
    F --> G[JSON Export]
    G --> H[PythonReportGenerator]
    H --> I[Jinja2 Templates]
    I --> J[HTML Report]

    K[A+ Discovery] --> L[APlusDiscoveryIntegrator]
    L --> G

    M[Backtesting] --> N[BacktestingPipelineConnector]
    N --> L

    O[Final Report] --> P[Template Consolidation]
    P --> J
```

### Performance Optimization

#### Sequential Processing

`analyze_portfolio_holdings` iterates holdings in a plain `for` loop. There is
no ThreadPoolExecutor — `portfolio_deep_analyzer.py` never imports
`concurrent.futures`, and nothing under `src/finwiz/scoring/` does. Scoring is
pure Python arithmetic on already-collected data, so it is fast enough
sequentially; the parallelism in this pipeline is at the deep-analysis
orchestrator level, where each holding gets its own thread and event loop.

```python
def analyze_portfolio_holdings(self, holdings: list[HoldingDecision]) -> dict:
    """Analyze holdings sequentially."""
    results = {}
    for holding in holdings:
        try:
            data = self._extract_holding_data(holding)
            results[holding.ticker] = self._analyze_single_holding(data)
        except Exception as e:
            logger.error(f"Analysis failed for {holding.ticker}: {e}")
            results[holding.ticker] = self._create_error_result(holding.ticker, str(e))

    return results
```

#### Memory Management

- Process holdings in batches to control memory usage
- Use generators for large datasets
- Implement proper cleanup after analysis
- Monitor memory consumption during execution

## Performance Characteristics

### Execution Time Comparison

| Component | AI Approach | Python Approach | Speedup |
|-----------|-------------|-----------------|---------|
| Single Ticker Analysis | 5-10 minutes | 10-30 seconds | 10-20x |
| 66-Holding Portfolio | 3-6 hours | 10-20 minutes | 10-18x |
| Report Generation | 30-60 seconds | <1 second | 30-60x |
| **Total Portfolio** | **3.5-6.5 hours** | **10-21 minutes** | **10-19x** |

### Cost Comparison

| Component | AI Cost | Python Cost | Savings |
|-----------|---------|-------------|---------|
| Scoring Calculations | $0.05-0.10 | $0.00 | 100% |
| Report Generation | $0.10-0.30 | $0.00 | 100% |
| Data Consolidation | $0.05-0.15 | $0.00 | 100% |
| **Per Ticker** | **$0.20-0.55** | **$0.00** | **100%** |
| **66-Holding Portfolio** | **$13.20-36.30** | **$0.00** | **100%** |

*Note: Data fetching costs (APIs) remain the same in both approaches*

### Quality Metrics

| Metric | AI Approach | Python Approach |
|--------|-------------|-----------------|
| Consistency | 95% (probabilistic) | 100% (deterministic) |
| Testability | Limited (prompt testing) | Full (unit tests) |
| Debuggability | Difficult (LLM black box) | Easy (stack traces) |
| Maintainability | Complex (prompt engineering) | Simple (code review) |
| Auditability | Limited (AI reasoning) | Complete (calculation steps) |

## Implementation Status

### ✅ Completed Components

- **DeepAnalysisScorer**: Complete Python scoring engine
- **PortfolioDeepAnalyzer**: Sequential portfolio analyzer
- **PythonReportGenerator**: f-string HTML report generation
- **Integration Functions**: Flow-compatible convenience functions
- **Flow Integration**: `FinwizFlow` Phase 3 calls
  `deep_analysis_orch.analyze_and_update_portfolio()`, which drives the
  deterministic collect/quantify stages. The AI crew runs only as the
  qualitative stage — the Python-first integration this document once listed as
  a gap has been closed.

## Benefits and Trade-offs

### Benefits

✅ **Performance**: 10-20x faster execution
✅ **Cost**: 100% reduction for calculations
✅ **Reliability**: Deterministic, consistent results
✅ **Testability**: Full unit test coverage
✅ **Maintainability**: Standard Python code review process
✅ **Auditability**: Complete calculation transparency
✅ **Scalability**: No LLM rate limits for calculations

### Trade-offs

⚠️ **Flexibility**: Less adaptable than AI reasoning
⚠️ **Complexity**: Requires manual formula updates
⚠️ **Coverage**: May miss nuanced analysis patterns
⚠️ **Innovation**: No automatic improvement from AI learning

### When to Use Each Approach

#### Use Python Scoring For

- High-volume portfolio analysis (66+ holdings)
- Production environments requiring consistency
- Cost-sensitive applications
- Regulatory environments requiring auditability
- Performance-critical workflows

#### Use AI Scoring For

- Single-ticker deep analysis requiring nuanced reasoning
- Research and development of new scoring methodologies
- Complex market condition analysis
- Qualitative factor integration
- Experimental analysis approaches

## Hybrid Approach

For maximum flexibility, FinWiz supports a hybrid approach:

```python
# Optional AI summary after Python scoring
if os.getenv("DEEP_ANALYSIS_AI_SUMMARY", "false").lower() == "true":
    # Python scoring (10-30 seconds, $0)
    python_result = scorer.calculate_composite_score(data)

    # Optional AI summary (5-10 seconds, $0.01)
    ai_summary = generate_ai_summary(python_result, data)

    # Total: 15-40 seconds, $0.01 (vs 5-10 minutes, $0.05-0.10)
```

This provides:

- **80-90% cost savings** ($0.01 vs $0.05-0.10 per ticker)
- **75-85% time savings** (15-40 seconds vs 5-10 minutes)
- **Best of both worlds**: Python reliability + AI insights

## Using the Engine

### Asset-Specific Scoring

#### Stock Scoring (40% Fundamental Weight)

**Fundamental Analysis Components:**

- **ROE (Return on Equity)** - 40% of fundamental score
  - Target: 15%+ (Excellent: 20%+)
  - Measures management efficiency in generating returns
- **Debt-to-Equity Ratio** - 30% of fundamental score
  - Target: ≤0.3 (Conservative: ≤0.5)
  - Lower ratios indicate financial stability
- **Revenue Growth** - 20% of fundamental score
  - Target: 10%+ annually (Strong: 25%+)
  - Indicates business expansion and market share gains
- **Profit Margin** - 10% of fundamental score
  - Target: 10%+ (Excellent: 20%+)
  - Measures operational efficiency

**Scoring Thresholds:**

```python
# ROE Scoring
if roe >= 0.20:
    score = 1.0  # 20%+
elif roe >= 0.15:
    score = 0.8  # 15-20%
elif roe >= 0.10:
    score = 0.6  # 10-15%
elif roe >= 0.05:
    score = 0.4  # 5-10%
else:
    score = 0.2  # <5%
```

#### ETF Scoring (40% Fundamental Weight)

**Fundamental Analysis Components:**

- **Expense Ratio** - 50% of fundamental score
  - Target: ≤0.25% (Excellent: ≤0.10%)
  - Lower fees improve long-term returns
- **Tracking Error** - 30% of fundamental score
  - Target: ≤0.50% (Excellent: ≤0.20%)
  - Measures how closely ETF follows benchmark
- **Assets Under Management (AUM)** - 20% of fundamental score
  - Target: ≥$1B (Excellent: ≥$5B)
  - Higher AUM indicates liquidity and stability

#### Crypto Scoring (40% Fundamental Weight)

**Fundamental Analysis Components:**

- **Market Capitalization** - 40% of fundamental score
  - Target: ≥$1B (Excellent: ≥$100B)
  - Higher market cap indicates stability and adoption
- **24-Hour Volume** - 30% of fundamental score
  - Target: ≥$100M (Excellent: ≥$1B)
  - Higher volume indicates liquidity
- **Age/Maturity** - 20% of fundamental score
  - Target: ≥2 years (Excellent: ≥5 years)
  - Older projects have proven track records
- **Supply Metrics** - 10% of fundamental score
  - Circulating vs max supply
  - Constrains future dilution

#### Technical Analysis (30% Weight)

**Universal Technical Components:**

- **RSI (Relative Strength Index)** - 40% of technical score
  - Target range: 30-70 (Optimal: 40-60)
  - Measures momentum and overbought/oversold conditions
- **Trend Analysis** - 40% of technical score
  - Based on price vs 50-day and 200-day moving averages
  - Strong uptrend: Price > MA50 > MA200
- **MACD Momentum** - 20% of technical score
  - Bullish: MACD > Signal line
  - Measures momentum convergence/divergence

#### Risk Assessment (30% Weight)

**Risk Components (Higher score = Lower risk):**

- **Volatility** - 50% of risk score
  - Target: ≤15% annually (Excellent: ≤10%)
  - Lower volatility indicates stability
- **Maximum Drawdown** - 30% of risk score
  - Target: ≤20% (Excellent: ≤10%)
  - Measures worst-case loss scenarios
- **Beta** - 20% of risk score
  - Target: 0.8-1.2 (Optimal: close to 1.0)
  - Measures market sensitivity

### Configuration Options

#### Optimization Modes

The Python scoring engine supports three optimization modes:

##### 1. Maximum Speed Mode (Default)

```bash
# Environment Variables
RISK_ASSESSMENT_USE_MINI=true
USE_MINIMAL_RISK_TOOLS=true
DEEP_ANALYSIS_AI_SUMMARY=false
```

**Characteristics:**

- **Execution Time**: 10-30 seconds per ticker
- **LLM Calls**: 0 for calculations
- **Cost**: \$0.00 per ticker
- **Components**: Python scoring + gpt-4o-mini + minimal tools

##### 2. Balanced Mode (Hybrid Approach)

```bash
# Environment Variables
RISK_ASSESSMENT_USE_MINI=true
USE_MINIMAL_RISK_TOOLS=true
DEEP_ANALYSIS_AI_SUMMARY=true
```

**Characteristics:**

- **Execution Time**: 15-40 seconds per ticker
- **LLM Calls**: 1 for optional AI summary
- **Cost**: \$0.01 per ticker
- **Components**: Python scoring + optional AI summary + gpt-4o-mini

##### 3. Baseline Mode (AI Comparison)

```bash
# Environment Variables
RISK_ASSESSMENT_USE_MINI=false
USE_MINIMAL_RISK_TOOLS=false
DEEP_ANALYSIS_AI_SUMMARY=true
```

**Characteristics:**

- **Execution Time**: 5-10 minutes per ticker
- **LLM Calls**: 5-10 for full AI analysis
- **Cost**: \$0.05-0.10 per ticker
- **Purpose**: Comparison and debugging baseline

#### Batch Processing Configuration

```bash
# Batch processing settings
DEEP_ANALYSIS_BATCH_SIZE=5        # Concurrent analysis batch size
BATCH_PREFETCH_ENABLED=true       # Enable batch data pre-fetching
```

### Usage Examples

#### Basic Usage

```python
from finwiz.scoring.deep_analysis_scorer import DeepAnalysisScorer

# Initialize scorer
scorer = DeepAnalysisScorer()

# Prepare data (from data collection task)
data = {
    "current_price": 150.0,
    "roe": 0.25,  # 25% ROE
    "debt_to_equity": 0.3,  # Low debt
    "revenue_growth": 0.15,  # 15% growth
    "rsi": 55.0,  # Neutral RSI
    "volatility": 0.18,  # 18% volatility
    "beta": 1.1,  # Slightly aggressive
    # ... additional metrics
}

# Calculate composite score
result = scorer.calculate_composite_score(ticker="AAPL", asset_class="stock", data=data)

print(f"Grade: {result.grade}")  # A
print(f"Score: {result.composite_score:.2f}")  # 0.78
print(f"Recommendation: {result.recommendation}")  # BUY
print(f"Confidence: {result.confidence:.1%}")  # 85%
```

#### Complete Analysis Pipeline

```python
# Complete analysis with export generation
result, crew_export = scorer.analyze_and_export(ticker="AAPL", asset_class="stock", collected_data=data, session_id="analysis_2025_01_25")

# Access detailed analysis
detailed = crew_export["detailed_analysis"]
print(f"Raw metrics preserved: {len(detailed['raw_metrics'])}")
print(f"Sentiment data: {detailed['sentiment_data']}")
print(f"Technical indicators: {detailed['technical_indicators']}")
```

#### Custom Scoring Thresholds

Thresholds are **injected, not assigned**. `DeepAnalysisScorer` has no
`GRADE_THRESHOLDS`, `BUY_THRESHOLD` or `SELL_THRESHOLD` attribute — setting
those names on the instance is a silent no-op that changes nothing. Build a
`ScoringThresholds` and pass it to the constructor:

```python
from dataclasses import replace

from finwiz.scoring.deep_analysis_scorer import DeepAnalysisScorer
from finwiz.scoring.thresholds import get_thresholds

custom = replace(
    get_thresholds(),
    grade_a_plus=0.97,  # stricter A+
    grade_a=0.90,  # stricter A
    buy_threshold=0.90,  # stricter buy
    sell_threshold=0.55,  # more aggressive sell
)

scorer = DeepAnalysisScorer(thresholds=custom)
```

### Data Preservation

#### Raw Metrics Preservation

The Python scoring engine preserves ALL raw data from the analysis:

```python
detailed_analysis = {
    # Raw metrics (Requirement 18.21)
    "raw_metrics": {
        "volatility": 0.18,
        "beta": 1.1,
        "max_drawdown": -0.15,
        "sharpe_ratio": 1.2,
        "rsi": 55.0,
        "macd": 0.05,
        # ... all original metrics
    },
    # Sentiment data (Requirement 18.22)
    "sentiment_data": {
        "sentiment_score": 0.65,
        "trending_topics": ["earnings", "growth"],
        "article_count": 25,
        "news_sources": ["Reuters", "Bloomberg"],
    },
    # Technical indicators (Requirement 18.23)
    "technical_indicators": {
        "support_levels": [145.0, 140.0],
        "resistance_levels": [155.0, 160.0],
        "trend_direction": "uptrend",
        "momentum_indicators": {...},
    },
    # Fundamental data (Requirement 18.24)
    "fundamental_data": {
        "revenue": 365000000000,
        "earnings": 95000000000,
        "sec_filings": {...},
        "financial_statements": {...},
    },
    # Calculation results (Requirement 18.25)
    "calculation_results": {
        "composite_score": 0.78,
        "fundamental_score": 0.82,
        "technical_score": 0.75,
        "risk_score": 0.77,
        "grade": "A",
        "recommendation": "BUY",
    },
}
```

### Error Handling

#### Graceful Degradation

```python
# Missing data handling
def _safe_get_float(self, data: Dict[str, Any], key: str, default: float) -> float:
    """Safely extract float value with fallback to default."""
    try:
        value = data.get(key, default)
        if value is None:
            return default
        return float(value)
    except (ValueError, TypeError):
        self.logger.warning(f"Invalid value for {key}, using default {default}")
        return default
```

#### Error Result Generation

```python
# Create default result for error cases
def _create_error_result(self, ticker: str, asset_class: str, error_msg: str) -> DeepAnalysisResult:
    """Create a default result when analysis fails."""
    return DeepAnalysisResult(
        ticker=ticker,
        asset_class=asset_class,
        fundamental_score=0.3,
        technical_score=0.3,
        risk_score=0.3,
        composite_score=0.3,
        grade="D",
        recommendation="SELL",
        confidence=0.1,
        rationale=f"Analysis failed: {error_msg}. Default low scores assigned.",
    )
```

### Testing

#### Unit Test Coverage

The Python scoring engine has comprehensive unit test coverage:

```python
# Test fundamental scoring
def test_should_calculate_stock_fundamental_score_with_excellent_metrics():
    scorer = FundamentalScorer()
    data = {
        "roe": 0.25,  # 25% ROE -> 1.0 score
        "debt_to_equity": 0.2,  # Low debt -> 1.0 score
        "revenue_growth": 0.30,  # 30% growth -> 1.0 score
        "profit_margin": 0.25,  # 25% margin -> 1.0 score
    }

    # Public entry point; delegates to the per-asset analyzers.
    score, details = scorer.calculate_fundamental_score("stock", data)

    # Weighted: 0.4*1.0 + 0.3*1.0 + 0.2*1.0 + 0.1*1.0 = 1.0
    assert score == 1.0
    assert details["roe_score"] == 1.0
    assert details["debt_score"] == 1.0
```

#### Performance Testing

```python
def test_should_complete_analysis_within_performance_targets():
    scorer = DeepAnalysisScorer()
    start_time = time.time()

    result = scorer.calculate_composite_score("AAPL", "stock", sample_data)

    execution_time = time.time() - start_time
    assert execution_time < 1.0  # Must complete in under 1 second
    assert result.composite_score >= 0.0
    assert result.composite_score <= 1.0
```

#### Deterministic Testing

```python
def test_should_produce_identical_results_for_same_input():
    scorer = DeepAnalysisScorer()

    # Run analysis multiple times with same input
    results = []
    for _ in range(5):
        result = scorer.calculate_composite_score("AAPL", "stock", sample_data)
        results.append(result)

    # All results should be identical
    for result in results[1:]:
        assert result.composite_score == results[0].composite_score
        assert result.grade == results[0].grade
        assert result.recommendation == results[0].recommendation
```

## Related Topics

- AI Minimalism - Decision framework for AI vs Python
- [Performance Configuration](../how-to/performance.md) - Optimization settings
- Testing Standards - Unit testing approaches

## Further Reading

- Implementation Tasks - Detailed implementation plan
- [Flow Architecture](ARCHITECTURE.md) - CrewAI Flow integration patterns
- [Validation Framework](design_principles.md) - Data quality assurance

---

**Version**: 2.0
**Last Updated**: 2025-10-26
**Status**: Core components implemented, integration in progress
