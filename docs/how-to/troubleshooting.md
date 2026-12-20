# Troubleshooting Guide

Comprehensive troubleshooting guide for common FinWiz issues and their solutions.

## Prerequisites

- FinWiz installed and configured
- Basic familiarity with FinWiz concepts
- Access to log files and error messages

## Overview

This guide covers common issues you may encounter when using FinWiz, including CrewAI Flow errors, template rendering problems, schema mismatches, and data structure issues.

---

## CrewAI Flow Execution Errors

### Schema Validation Failures

**Problem**: Deep analysis results failing validation with schema mismatch errors

**Symptoms**:

```
Validation failed for output/stock/AAPL_default.json against DeepAnalysisCrewExport
```

**Root Cause**: Python analyzer output doesn't match CrewAI schema structure

**Solution**: Use the correct schema for Python-based analysis

The system now supports both schemas:

- `PythonDeepAnalysisResult` - For Python-based deep analysis
- `DeepAnalysisCrewExport` - For CrewAI crew analysis

The consolidator automatically detects which schema to use based on the `crew_name` field.

**Verification**:

```bash
# Check that all analyses validate
grep "Validation failed" logs/flow_execution.log
# Should return no results
```

---

### Investment Discovery Crew Initialization Failure

**Problem**: Discovery crew fails to initialize with `KeyError: True`

**Symptoms**:

```
KeyError: True
  in CrewAI task variable mapping
```

**Root Cause**: Invalid `output_json: true` in task configuration

**Explanation**:

- `output_json` should be a Pydantic model class name (e.g., `output_pydantic: FeedbackLearningResult`)
- OR omitted entirely for JSON file output
- Setting it to `true` (boolean) causes CrewAI to look for a model named `True`

**Solution**: Remove or fix the `output_json` configuration

```yaml
# WRONG
feedback_learning_task:
  output_json: true  # ❌ Invalid

# CORRECT (Option 1: Use Pydantic model)
feedback_learning_task:
  output_pydantic: FeedbackLearningResult

# CORRECT (Option 2: Omit for JSON file output)
feedback_learning_task:
  output_file: "output/discovery/feedback_learning_report.json"
```

---

### Consolidated Report Field Errors

**Problem**: Consolidator trying to set fields that don't exist in schema

**Symptoms**:

```
"ConsolidatedReportExport" object has no field "backtesting_data"
"ConsolidatedReportExport" object has no field "portfolio_data"
```

**Root Cause**: Schema missing optional fields for additional data

**Solution**: Schema has been updated with optional fields:

```python
class ConsolidatedReportExport(BaseModel):
    # ... existing fields ...
    portfolio_data: Optional[dict[str, Any]] = None
    aplus_opportunities: Optional[dict[str, Any]] = None
    backtesting_data: Optional[dict[str, Any]] = None
```

**Verification**:

```bash
# Check consolidated report generation
cat output/reports/*/consolidated_report.json | jq '.deep_analyses | length'
# Should show total number of holdings
```

---

## Template Rendering Issues

### Handling CrewAI Output Format Mismatches

**Problem**: HTML templates render with empty/default values despite having rich data in JSON

**Symptoms**:

- Discovery date shows as "N/A"
- Total opportunities shows as 0
- Candidate details are missing

**Root Cause**: Data structure mismatch between JSON format and template expectations

CrewAI outputs use nested structure:

```json
{
  "raw_output": "...",
  "json_dict": null,
  "pydantic": {
    "opportunities": [...],      // <-- Actual data here
    "analysis_date": "2025-10-27T00:00:00Z"
  }
}
```

Templates looking for data at root level instead of inside `pydantic` field.

**Solution**: Extract data from the `pydantic` field before use. There is
no `template_renderer.py` or `render_discovery_latest` method in the
codebase — the real unwrapping logic lives in
`src/finwiz/orchestrators/reporting/data_loading.py:78-94`, which
branches on cache format (`{"analysis": {...}}`), CrewAI format
(`{"pydantic": {...}}`), and direct/enriched format:

```python
# src/finwiz/orchestrators/reporting/data_loading.py (actual code, condensed)
if "analysis" in data and isinstance(data["analysis"], dict):
    analysis_data = data["analysis"]  # cache format
elif "pydantic" in data and isinstance(data["pydantic"], dict):
    analysis_data = data["pydantic"]  # CrewAI format
else:
    analysis_data = data  # direct or enriched format
```

**Field Mapping Fixes**:

- `discovery_date` → `analysis_date` (with fallback)
- `discovery_criteria` → `screening_criteria` (with fallback)
- Add `market_context` and `data_sources` fields

**Date Parsing**:

```python
# Parse discovery date if it's a string
discovery_date_str = data.get("analysis_date") or data.get("discovery_date")
if discovery_date_str and isinstance(discovery_date_str, str):
    from dateutil import parser

    discovery_date = parser.parse(discovery_date_str)
```

---

### Template Schema Compatibility

**Problem**: Template crashes when rendering different schema types

**Symptoms**:

```
jinja2.exceptions.UndefinedError: 'PythonDeepAnalysisResult object' has no attribute 'risk_assessment'
```

**Root Cause**: Templates trying to access nested objects that don't exist in Python schemas

**Schema Differences** (corrected — the class/field names below were
wrong in an earlier version of this doc):

`TenKInsight` (`src/finwiz/schemas/stock.py`) has no `risk_assessment`
field at all — its fields are `schema_version`, `ticker`, `filing_url`,
`filed_at`, `section`, `excerpt`, `sec_citation` (and it's
`extra="forbid"`, so an unlisted field would be rejected outright, not
silently absent). The schema that actually carries a `risk_assessment`
field is the crew export schema (`DeepAnalysisCrewExport` in `src/finwiz/schemas/crew_exports.py`):

```python
# Crew export schema
class DeepAnalysisCrewExport(CrewExportBase):
    risk_assessment: RiskAssessmentStandardized  # Nested object
    # RiskAssessmentStandardized.score is 0-5 scale, not 0-10 (see
    # src/finwiz/schemas/common.py:41 — there is no `risk_score` attribute)


# Python Schema (PythonDeepAnalysisResult)
class PythonDeepAnalysisResult(BaseModel):
    risk_score: float | None  # Direct field, 0-1 scale
    # No nested risk_assessment object
```

**Solution**: Template handles both schema types gracefully

{% raw %}

```html
<!-- Handle both CrewAI and Python schemas -->
<div class="metric-card">
    <h4>Risque</h4>
    {% if analysis.risk_assessment is defined and analysis.risk_assessment %}
    <!-- CrewAI schema: nested object, 0-5 scale (RiskAssessmentStandardized.score) -->
    <div class="metric-value risk-{{ 'low' if analysis.risk_assessment.score <= 1.5 else ('medium' if analysis.risk_assessment.score <= 3 else 'high') }}">
        {{ analysis.risk_assessment.score }}/5
    </div>
    {% elif analysis.risk_score is defined and analysis.risk_score is not none %}
    <!-- Python schema: direct field, 0-1 scale, convert to 0-5 to match the CrewAI scale above -->
    <div class="metric-value risk-{{ 'low' if analysis.risk_score <= 0.3 else ('medium' if analysis.risk_score <= 0.6 else 'high') }}">
        {{ "%.1f"|format(analysis.risk_score * 5) }}/5
    </div>
    {% else %}
    <!-- Fallback if neither exists -->
    <div class="metric-value">N/A</div>
    {% endif %}
</div>
```

{% endraw %}

**Key Techniques**:

1. **Conditional checks**: {% raw %}`{% if field is defined %}`{% endraw %}
2. **Fallback logic**: {% raw %}`{% elif alternative_field %}`{% endraw %}
3. **Scale conversion**: `risk_score * 5` (0-1 → 0-5, matching `RiskAssessmentStandardized.score`)
4. **Graceful degradation**: Show "N/A" if data unavailable

---

### Template Attribute vs Dict Access

**Problem**: Template fails with attribute access errors

**Symptoms**:

```
'dict' object has no attribute 'ticker'
```

**Root Cause**: Template using attribute access (`.`) on dict objects

**Solution**: Use dict access (`[]`) or `.get()` method

{% raw %}

```html
<!-- WRONG: Attribute access (fails on dicts) -->
{{ candidate.ticker }}

<!-- CORRECT: Dict access (works on dicts) -->
{{ candidate['ticker'] }}

<!-- BEST: Safe access with default -->
{{ candidate.get('ticker', 'N/A') }}
```

{% endraw %}

**Smart Rationale Generation — NOT IMPLEMENTED**:

An earlier version of this document showed a `_generate_rationale()`
function in a `template_renderer.py` that combined per-asset-class fields
(`competitive_moat`, `tokenomics_summary`, etc.) into a rationale string.
Neither that file nor that function exists anywhere in `src/` or `tests/`
— this was aspirational, not real. Rationale strings for discovery
candidates come from elsewhere in the pipeline (see
`src/finwiz/orchestrators/discovery/extractors/base.py` and
`src/finwiz/orchestrators/portfolio_review/decisions.py:build_rationale`
for the actual rationale-building code, which does not do this
moat/tokenomics field-combining).

---

## Data Structure Issues

### Missing Flow State Fields

**Problem**: Flow execution crashes with missing state fields

**Symptoms**:

```
AttributeError: 'StateWithId' object has no attribute 'errors'
```

**Root Cause**: Flow state Pydantic model missing fields that orchestrator tries to use

**Solution**: Add missing fields to state model

```python
# In flow_state.py
class FinwizState(BaseModel):
    # ... existing fields ...

    # Error tracking
    errors: list[str] = Field(default_factory=list, description="List of error messages from flow execution")
    failed_holdings: list[str] = Field(default_factory=list, description="List of tickers that failed analysis")
    retry_counts: dict[str, int] = Field(default_factory=dict, description="Retry count per ticker")
    timeout_holdings: list[str] = Field(default_factory=list, description="List of tickers that timed out")
```

**Usage in Flow**:

```python
# Now this works without AttributeError
self.state.errors.append(f"Analysis failed for {ticker}: {error}")
```

---

## Testing Issues

### Pre-commit Hook False Positives

**Problem**: Pre-commit hook blocks commits with false positive for `unittest.mock`

**Symptoms**:

```
❌ Check for unittest.mock usage........................Failed
- hook id: check-unittest-mock
- exit code: 1

scripts/fix_all_broken_links.py:
- **Testing**: pytest with pytest-mock (unittest.mock banned)
```

**Root Cause**: Regex pattern too broad, matching documentation strings

**Original Pattern** (too broad):

```bash
grep -r "from unittest.mock\|import unittest.mock" tests/
```

This matched:

- ✅ Actual imports: `from unittest.mock import Mock`
- ❌ Documentation: `"unittest.mock banned"`
- ❌ Comments: `# unittest.mock is not allowed`

**Solution**: Use precise regex for import statements only

```yaml
# In .pre-commit-config.yaml
entry: bash -c 'if grep -E "^[[:space:]]*(from unittest\.mock|import unittest\.mock)" tests/ -r 2>/dev/null; then ...'
```

**Pattern Breakdown**:

- `^[[:space:]]*` - Match start of line with optional whitespace
- `-E` - Use extended regex
- `\.` - Escaped dots for literal matching

**Testing**:

```bash
# Test on actual imports (should fail)
echo "from unittest.mock import Mock" > /tmp/test.py
grep -E "^[[:space:]]*(from unittest\.mock|import unittest\.mock)" /tmp/test.py
# Result: Match found ✅

# Test on documentation (should pass)
echo '- **Testing**: pytest with pytest-mock (unittest.mock banned)' > /tmp/test.py
grep -E "^[[:space:]]*(from unittest\.mock|import unittest\.mock)" /tmp/test.py
# Result: No match ✅
```

---

## Deep Analysis Issues

### Common Issue: Zero Deep Analyses

#### Problem Description

The deep analysis report shows:

- 🔬 **0 Successful Analyses**
- 🔬 **0 Failed Analyses**
- 🔬 **0.0% Success Rate**

#### Root Causes and Solutions

##### 1. Empty Portfolio

**Symptoms**: No positions in the portfolio
**Verification**: Check the "Detailed Position Analysis" section

**Solution**:

1. Add positions to the portfolio
2. Verify portfolio data is correctly loaded

##### 2. Deep Analysis Produced No Results (Always Investigate — Not Normal)

**There is no grade-based gate on deep analysis.** The deep-analysis
orchestrator takes `portfolio_review.get("holdings", [])` unfiltered and
passes the *entire* list to `run_deep_analysis_concurrent` — every holding
in the portfolio is analyzed regardless of grade
(`orchestrators/deep_analysis_orchestrator.py:228,234,249`). If the report
shows 0/0/0.0%, it means the phase failed to produce results for a
portfolio that does have holdings, not that all positions were "good
enough" to skip.

**Verification**: Check the run logs for errors during Phase 3 (Deep
Analysis & Portfolio Update); an all-zero result with a non-empty portfolio
indicates a failure, not skipped-by-design behavior.

**Note**: A report section may still render text like "No Deep Analysis
Required... only runs on positions requiring special attention" as a
fallback message when zero holdings were processed
(`reporting/sections/analysis.py`) — that wording is itself stale/misleading
and should not be read as confirming grade-based filtering exists.

##### 3. Analysis Process Error

**Symptoms**: Errors in execution logs
**Verification**: Check application logs

**Solutions**:

1. Review detailed logs
2. Verify API keys are configured
3. Check network connectivity

##### 4. Incorrect Configuration — NOT APPLICABLE (kill switch removed)

The `DEEP_PORTFOLIO_ANALYSIS` kill switch has been removed. Deep analysis
now **always runs**, with no env-var gate — the orchestrator's own comment
explains why: "this is a financial trust system. A '✅ completed' report on
zero analyses is worse than a hard failure. The previous
DEEP_PORTFOLIO_ANALYSIS kill switch defaulted to 'false' and silently
no-op'd the entire phase, producing reports with placeholder grades that
users mistook for real verdicts"
(`orchestrators/deep_analysis_orchestrator.py:216-221`). Setting this
variable has no effect on whether Phase 3 executes; if you're seeing zero
analyses, look at root causes #1 and #3 instead.

### Diagnostic Procedures

#### Step 1: Verify Portfolio Content

```bash
# Search for position count in the report
grep -A5 -B5 "positions" output/finwiz_family_financial_plan.html
```

#### Step 2: Check Position Grades

```bash
# Search for grades in the report
grep -A10 "Detailed Position Analysis" output/finwiz_family_financial_plan.html
```

#### Step 3: Check Error Logs

```bash
# Search for recent errors
find . -name "*.log" -exec grep -l "deep.*analysis\|analyse.*approfondie" {} \;
```

#### Step 4: Verify Configuration

`DEEP_PORTFOLIO_ANALYSIS` no longer exists — see root cause #4 above. There
is nothing to check here; skip this step.

### Deep Analysis Logic

**There is no grade-based gate.** Every holding in the portfolio runs
through deep analysis, regardless of grade (A+ through F) — see root cause
2 above for the exact code reference. A previous version of this guide
documented a grade cutoff (skip A+ through B, analyze B- and below); that
was never true of the code and should be disregarded.

### Message Improvements

#### Before (Misleading)

```html
✅ Deep Analysis Completed
Python deep analysis was successfully executed on 0 positions.
```

#### After (Clear) — this message text is still misleading

```html
✅ No Deep Analysis Needed
All your positions have satisfactory grades (>=B). Deep analysis only runs
on positions needing attention.
```

This exact string is still in `reporting/sections/analysis.py` today, but
it only fires when `successful == 0 and failed == 0` (i.e. the run
processed zero holdings) — it is not evidence of grade-based filtering,
which does not exist (see "Deep Analysis Logic" above). Read this message
as "the run produced no results," not "your portfolio was too good to
need analysis."

### Implementation Fix

`python_report_generator.py`'s `_generate_deep_analysis_section` is a 3-line
delegator, not the implementation shown in a previous version of this
guide — `_generate_no_deep_analysis_section()` and
`_render_deep_analysis_template(...)` don't exist anywhere in the codebase.
The real logic lives in
`finwiz.reporting.sections.analysis.generate_deep_analysis_section`:

```python
# src/finwiz/reporting/python_report_generator.py
def _generate_deep_analysis_section(self, deep_analysis_results: dict[str, Any] | None) -> str:
    """Generate deep analysis section (delegates to module)."""
    from finwiz.reporting.section_generators import generate_deep_analysis_section

    return generate_deep_analysis_section(deep_analysis_results)
```

```python
# src/finwiz/reporting/sections/analysis.py (the real implementation)
def generate_deep_analysis_section(deep_analysis_results: dict[str, Any] | None) -> str:
    """Generate deep analysis section."""
    if not deep_analysis_results:
        # "not deep_analysis_results" branch — a "Deep analysis not available" warning

    successful = deep_analysis_results.get("successful_analyses", 0)
    failed = deep_analysis_results.get("failed_analyses", 0)
    total = deep_analysis_results.get("total_holdings", 0)

    if successful > 0:
        status_title = "Deep Analysis Completed"
    elif failed > 0:
        # Don't dress a pure-failure run up as "no action needed"
        status_title = "Deep Analysis Failed"
    else:
        status_title = "No Deep Analysis Needed"
    # ...
```

There are three branches here, not two — the earlier version of this doc
omitted the "Deep Analysis Failed" case, which exists specifically so a
run that failed on every holding isn't dressed up as "nothing needed
attention."

### Verification Checklist

To verify the exact cause, check:

1. **Position table** in the report - how many positions and what grades?
2. **Recent logs** - are there any errors?
3. **Configuration** - is deep analysis enabled?
4. **Environment variables** - are all required API keys set?

---

**Version**: 1.0
**Last Updated**: 2025-10-28
**Source**: Integrated from analysis/DIAGNOSTIC_ANALYSE_APPROFONDIE.md and analysis/FIX_ANALYSE_APPROFONDIE_MESSAGE.md

## Analysis Pipeline Issues

### Common Issues

#### Issue: All Holdings Have Identical Scores

**Symptom:**

```
ValueError: Score validation failed: All holdings have identical scores (std=0.0000)
```

**Cause:**

The `QuantitativeAnalysisTool` is returning default values instead of real market data for all tickers.

**Diagnosis:**

1. Check if API keys are configured:

   ```bash
   echo $ALPHA_VANTAGE_API_KEY
   echo $TWELVE_DATA_API_KEY
   ```

2. Verify ticker symbols are valid:

   ```python
   from crewai_custom_tools import TickerExistenceValidationTool

   validator = TickerExistenceValidationTool()
   result = validator._run(ticker="AAPL")
   print(result)
   ```

3. Check network connectivity:

   ```bash
   curl -I https://www.alphavantage.co
   ```

**Solutions:**

1. **Configure API keys**:

   ```bash
   # Add to .env file
   ALPHA_VANTAGE_API_KEY=your_key_here
   TWELVE_DATA_API_KEY=your_key_here
   ```

2. **Verify ticker format**:

   ```python
   # Correct format
   ticker = "AAPL"  # Not "Apple" or "aapl"
   ```

3. **Check QuantitativeAnalysisTool logs**:

   ```python
   import logging

   logging.basicConfig(level=logging.DEBUG)

   # Run analysis and check logs
   results = analyze_portfolio_with_python(holdings, session_id)
   ```

4. **Test data fetching directly**:

   ```python
   from finwiz.tools.quantitative_analysis_tool import QuantitativeAnalysisTool

   tool = QuantitativeAnalysisTool()
   data = tool._run(symbol="AAPL", asset_class="stock", analysis_type="performance")
   print(data)
   ```

#### Issue: No A+ Opportunities Found

**Symptom:**

```python
discovery_results["has_a_plus_analysis"] == False
discovery_results["total_opportunities_found"] == 0
```

**Possible Causes:**

1. Deep analysis not completed successfully
2. No holdings achieved A+ or A grade
3. JSON files not in expected directories
4. Session ID mismatch between analysis and discovery

**Diagnosis:**

1. Check deep analysis results:

   ```python
   print(f"Successful: {analysis_results['successful_analyses']}")
   print(f"Failed: {analysis_results['failed_analyses']}")
   ```

2. Check grades in analysis results:

   ```python
   for ticker, result in analysis_results["deep_analysis_results"].items():
       print(f"{ticker}: Grade {result.grade}, Score {result.composite_score:.3f}")
   ```

3. Verify output directory structure:

   ```bash
   ls -la output/stock/
   ls -la output/etf/
   ls -la output/crypto/
   ```

4. Check session ID consistency:

   ```python
   print(f"Analysis session: {session_id}")
   print(f"Discovery session: {session_id}")  # Should match
   ```

**Solutions:**

1. **Verify deep analysis completed**:

   ```python
   if analysis_results["successful_analyses"] == 0:
       print("❌ Deep analysis failed - check logs")
   ```

2. **Check analysis grades**:

   ```python
   # Look for A+ or A grades
   aplus_count = sum(1 for r in analysis_results["deep_analysis_results"].values() if r.grade in ["A+", "A"])
   print(f"Found {aplus_count} A+/A grade holdings")
   ```

3. **Verify directory structure**:

   ```python
   from pathlib import Path

   output_dir = Path("output")
   for asset_class in ["stock", "etf", "crypto"]:
       dir_path = output_dir / asset_class
       if not dir_path.exists():
           print(f"❌ Missing directory: {dir_path}")
           dir_path.mkdir(parents=True, exist_ok=True)
   ```

4. **Use consistent session ID**:

   ```python
   # Generate once, use everywhere
   session_id = f"analysis_{int(time.time())}"

   analysis_results = analyze_portfolio_with_python(holdings, session_id)
   discovery_results = integrate_aplus_discovery_with_deep_analysis(session_id)
   ```

#### Issue: Backtesting Not Executing

**Symptom:**

```python
backtesting_results["backtesting_executed"] == False
backtesting_results["reason"] == "No A+ candidates available"
```

**Possible Causes:**

1. A+ discovery found no opportunities
2. Discovery integration failed
3. Candidate list is empty

**Diagnosis:**

1. Check discovery results:

   ```python
   print(f"Has A+ analysis: {discovery_results['has_a_plus_analysis']}")
   print(f"Opportunities: {discovery_results['total_opportunities_found']}")
   ```

2. Check candidate list:

   ```python
   if discovery_results["has_a_plus_analysis"]:
       for holding in discovery_results["aplus_holdings"]:
           print(f"Candidate: {holding['ticker']} (Grade {holding['grade']})")
   ```

3. **This diagnostic can never succeed.** No file matching
   `output/aplus_discovery_*.json` is ever written —
   `integrate_aplus_discovery_with_deep_analysis()` returns its results
   in-memory only (`aplus_discovery_integrator.py:110-126`). Check the
   in-memory return value instead, as in step 2 above.

**Solutions:**

1. **Run A+ discovery first**:

   ```python
   # Ensure discovery runs before backtesting
   discovery_results = integrate_aplus_discovery_with_deep_analysis(session_id)

   if discovery_results["has_a_plus_analysis"]:
       backtesting_results = connect_backtesting_to_discovery_results(session_id)
   else:
       print("ℹ️ No A+ opportunities - skipping backtesting")
   ```

2. **Check discovery results**:

   ```python
   if not discovery_results["has_a_plus_analysis"]:
       print("No A+ opportunities found")
       print(f"Total analyzed: {discovery_results['total_analyzed']}")
   ```

3. **There is no discovery JSON file to verify.** Nothing writes
   `output/aplus_discovery_{session_id}.json` — this always finds nothing.
   Re-call `integrate_aplus_discovery_with_deep_analysis(session_id)` and
   inspect its return value directly instead of looking for a file on
   disk.

#### Issue: JSON Export Files Not Found

**Symptom:**

```
FileNotFoundError: [Errno 2] No such file or directory: 'output/stock/AAPL_session_123.json'
```

**Possible Causes:**

1. Deep analysis failed to export files
2. Incorrect output directory path
3. File permissions issue
4. Session ID mismatch

**Diagnosis:**

1. Check if files were created:

   ```bash
   find output -name "*.json" -type f
   ```

2. Check file permissions:

   ```bash
   ls -la output/
   ls -la output/stock/
   ```

3. Check export logs:

   ```python
   # Look for export messages in logs
   # "📄 Exported AAPL analysis to output/stock/AAPL_session_123.json"
   ```

**Solutions:**

1. **Verify export completed**:

   ```python
   if "export_info" in analysis_results:
       print(f"Exported files: {analysis_results['export_info']['exported_files']}")
   ```

2. **Check directory permissions**:

   ```bash
   chmod 755 output/
   chmod 755 output/stock/
   chmod 755 output/etf/
   chmod 755 output/crypto/
   ```

3. **Create directories if missing**:

   ```python
   from pathlib import Path

   for dir_name in ["stock", "etf", "crypto"]:
       dir_path = Path("output") / dir_name
       dir_path.mkdir(parents=True, exist_ok=True)
   ```

#### Issue: Report Generation Fails

**Symptom:**

```
Exception: Failed to generate report: ...
```

**`PythonReportGenerator` uses no template file and no Jinja2** —
`_generate_html_report` assembles the document from an f-string with
inline CSS (`python_report_generator.py:267`). "Missing template" and
"Jinja2 template error" cannot be the cause for this generator; the only
`.j2` file in the templates tree is the unrelated
`crew_reports/deep_analysis_report.html.j2`.

**Possible Causes:**

1. Invalid data structure
2. Unhandled exception inside the f-string assembly (e.g. a missing/None field)
3. File write permissions

**Diagnosis:**

1. Validate input data:

   ```python
   print(f"Portfolio review: {portfolio_review}")
   print(f"Analysis results: {analysis_results}")
   ```

2. Check HTML assembly directly:

   ```python
   from finwiz.reporting.python_report_generator import PythonReportGenerator

   generator = PythonReportGenerator()
   # Call _generate_html_report directly and inspect the exception/traceback
   ```

**Solutions:**

1. **There is no template file to verify** — see the note above. Focus on
   the input data instead.

2. **Validate data structure**:

   ```python
   from finwiz.schemas.portfolio_review import PortfolioReview

   # Ensure portfolio_review is valid
   assert isinstance(portfolio_review, PortfolioReview)
   assert len(portfolio_review.holdings) > 0
   ```

3. **Check output permissions**:

   ```bash
   chmod 755 output/
   touch output/test.html
   rm output/test.html
   ```

### Performance Issues

#### Issue: Slow Analysis Execution

**Symptom:**

Analysis takes longer than expected (> 2 seconds per holding).

**Possible Causes:**

1. Network latency for API calls
2. API rate limiting
3. Large portfolio size
4. Inefficient data fetching

**Solutions:**

1. **Enable caching**:

   ```python
   # Cache market data to avoid redundant API calls
   from functools import lru_cache


   @lru_cache(maxsize=1000)
   def get_cached_data(ticker, date):
       return fetch_market_data(ticker, date)
   ```

2. **Batch processing**:

   ```python
   # Process holdings in batches
   BATCH_SIZE = 10
   for i in range(0, len(holdings), BATCH_SIZE):
       batch = holdings[i : i + BATCH_SIZE]
       process_batch(batch)
   ```

3. **Monitor API calls**:

   ```python
   import time

   start = time.time()
   data = fetch_data(ticker)
   elapsed = time.time() - start

   if elapsed > 1.0:
       logger.warning(f"Slow API call for {ticker}: {elapsed:.2f}s")
   ```

#### Issue: High Memory Usage

**Symptom:**

Memory usage increases significantly during analysis.

**Solutions:**

1. **Process in batches**:

   ```python
   # Clear memory after each batch
   for batch in batches:
       results = process_batch(batch)
       export_results(results)
       del results  # Free memory
   ```

2. **Use generators**:

   ```python
   def analyze_holdings_generator(holdings):
       for holding in holdings:
           yield analyze_holding(holding)


   # Process one at a time
   for result in analyze_holdings_generator(holdings):
       export_result(result)
   ```

3. **Monitor memory** (requires `psutil`, which FinWiz does not install):

   ```python
   import psutil

   process = psutil.Process()
   memory_mb = process.memory_info().rss / 1024 / 1024
   print(f"Memory usage: {memory_mb:.1f} MB")
   ```

### Debugging Tips

#### Enable Debug Logging

```python
import logging

logging.basicConfig(level=logging.DEBUG, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# Run analysis with debug logging
results = analyze_portfolio_with_python(holdings, session_id)
```

#### Inspect Intermediate Results

```python
# Check analysis results
for ticker, result in analysis_results["deep_analysis_results"].items():
    print(f"{ticker}:")
    print(f"  Grade: {result.grade}")
    print(f"  Score: {result.composite_score:.3f}")
    print(f"  Fundamental: {result.fundamental_score:.3f}")
    print(f"  Technical: {result.technical_score:.3f}")
    print(f"  Risk: {result.risk_score:.3f}")
```

#### Validate JSON Exports

```python
import json
from pathlib import Path

# Read and validate JSON export
export_file = Path(f"output/stock/AAPL_{session_id}.json")
with open(export_file) as f:
    data = json.load(f)

# Validate structure
assert "ticker" in data
assert "composite_score" in data
assert "grade" in data
print("✅ JSON export valid")
```

## Advanced Troubleshooting

## Next Steps

- [Related How-to Guide](setup_environment.md)
- [Reference Documentation](../reference/index.md)
- [Tutorials](../tutorials/index.md)

## See Also

- Related documentation links
- External resources
