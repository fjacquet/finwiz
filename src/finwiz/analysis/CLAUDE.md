# Analysis Module

This module provides the functional programming pipeline for per-holding deep analysis. It combines Python quantitative scoring ($0 cost) with AI qualitative insights.

## Notes

`stages/` is where the pipeline actually lives (`run_pipeline()` is the real orchestrator).
`deep_analysis_pipeline.py` is a facade: edit the stage modules, not the facade.
In `fact_pack/`, `compose_fact_pack()` is the only entry point and `render.py` is the only place labels live.
Crypto supply: `maxSupply == 0` means uncapped, not zero.

## Architecture

The analysis pipeline follows functional programming principles with pure function composition:

```
┌──────────────────────────────────────────────────────────────────┐
│  analyze_holding(ticker, asset_class, company_name)              │
│  │                                                               │
│  │  Six @stage steps, in finwiz.analysis.stages, plus one plain    │
│  │  call between fact_pack and qualify:                          │
│  │  ├── collect     -> RawData                   [Python tools]  │
│  │  ├── quantify    -> Quant                        [$0 Python]  │
│  │  ├── fact_pack   -> FactPack           [yfinance + gap-fill]  │
│  │  ├── strategic   -> StrategicAnalysis  [plain call, no        │
│  │  │                  @stage: no timeout, provenance or ledger  │
│  │  │                  entry -- web research]                    │
│  │  ├── qualify     -> Qual                          [1 LLM call]│
│  │  ├── synthesize  -> Enriched                       [Python]   │
│  │  └── emit        -> artifacts + RunLedger          [Python]   │
│  │                                                               │
│  └── Output: (DeepAnalysisResult, EnrichedAnalysis)              │
└──────────────────────────────────────────────────────────────────┘
```

Strategic research runs before qualify so the prompt carries it
(`{strategic_block}`); its result is still attached to
`qualitative.strategic_analysis` after qualify.

## Major Entry Points

| Function | Purpose |
|----------|---------|
| `analyze_holding()` | Main entry point - composes entire pipeline |
| `collect_raw_data()` | Collect raw financial data using Python tools |
| `calculate_quantitative()` | Deterministic Python scoring ($0 cost) |
| `generate_qualitative()` | The LLM call (`qualitative_request.py`), Python text as fallback |
| `synthesize_enriched_analysis()` | Combine quantitative + qualitative |

## Key Design Decisions

### AI Minimalism

- **Python for deterministic tasks**: Data collection, scoring, synthesis
- **AI only for reasoning**: Qualitative insights requiring contextual analysis
- **Cost efficiency**: Python steps are $0, the LLM call is under $0.01, web research about $0.05

### Python Wins on Conflicts

When AI and Python disagree on recommendations:

```python
# In synthesize_enriched_analysis()
final_recommendation = quant.preliminary_recommendation  # Python wins
```

This prevents AI hallucination from overriding deterministic calculations.

### Fallback Handling

- No reply (outage, timeout): `qualify` FAILS, the holding stays pending with its reason.
- A reply that cannot be used: `qualify` is DEGRADED, Python text replaces the prose, the
  page says so and the Python grade stands.

## Output Schemas

### DeepAnalysisResult

Used for caching and flow state. A Pydantic model (`flow_state_models.py:14`),
**not** a dataclass. Required fields are listed below; a partial shape raises
`ValidationError`:

```python
class DeepAnalysisResult(BaseModel):
    # required
    ticker: str
    asset_class: str
    crew_name: str
    composite_score: float  # 0.0-1.0
    grade: str  # A+ to F
    recommendation: str  # BUY, HOLD, SELL
    rationale: str
    data_freshness_hours: float  # >= 0.0
    confidence_level: float  # 0.0-1.0

    # optional component scores
    fundamental_score: float | None  # 0.0-1.0
    technical_score: float | None  # 0.0-1.0
    risk_score: float | None  # 0.0-1.0, higher = safer
```

### EnrichedAnalysis (Pydantic)

Used for HTML report generation:

```python
class EnrichedAnalysis(BaseModel):
    ticker: str
    quantitative: QuantitativeAnalysis  # Python-calculated
    qualitative: QualitativeInsights  # AI-generated
    final_grade: str
    final_score: float
    final_recommendation: str
    executive_summary: str
    # ... other fields
```

## Testing

```bash
# Unit tests
uv run pytest tests/unit/analysis/ -v

# Integration tests (requires API keys)
uv run pytest tests/integration/analysis/ -v
```

## Research and fact-pack environment

```bash
# Web-grounded research (SWOT/Porter, posture, fact-pack gap-fill, sentiment
#   news) runs on OpenRouter's web plugin via
#   infrastructure/resilience/research_retry.py (RESEARCH_MODEL,
#   RESEARCH_CONCURRENCY, RESEARCH_WEB_MAX_RESULTS). Exact cost is recorded
#   under research_<kind> in output/run_summary.json. PERPLEXITY_API_KEY /
#   PPLX_API_KEY only enable a one-attempt Perplexity fallback (ADR-012).
# SWOT/Porter (72 h) and news (24 h) answers are cached in cache/research/
#   (ADR-015); a hit is free and counted as "cache hits" in the cost summary.
#   rm -rf cache/research forces fresh research; make clean keeps it.
# FF_PERPLEXITY_RESEARCH=false makes fact packs fully deterministic: they are
#   built entirely from structured sources (yfinance, curated expense-ratio
#   table), with no research call at all. The flag name predates the provider
#   swap and is kept for env stability. stages/fact_pack.py calls
#   analysis/fact_pack/composer.py's compose_fact_pack(), which consults this
#   flag itself, narrowly, in the equity path only (analysis/fact_pack/
#   sources/research_source.py) — funds and crypto never call research
#   regardless of the flag. Fact packs never fail a holding for want of
#   research either way — it is a gap-filler for equity recent_events when
#   neither SEC filings nor allowlisted wire news covered the company
#   (measured at 6 of 67 holdings), not a dependency.
```
