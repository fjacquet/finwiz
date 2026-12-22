# Templates Module

This directory contains Jinja2 HTML templates for report generation. Templates are used by Python (NOT AI) to generate consistent, styled reports.

## Major Entry Points

| Template | Purpose |
|----------|---------|
| `crew_reports/base.html` | Base layout with CSS, JS, navigation |
| `enriched_analysis_report.html` | Live per-holding report, rendered by `EnrichedAnalysisReportGenerator` |

## Notes

Templates render through `create_report_jinja_env()`; there is no `render_template()` helper.

## Template Inheritance

```html
{% extends "crew_reports/base.html" %}

{% block title %}Stock Analysis - {{ ticker }}{% endblock %}

{% block content %}
<div class="analysis-container">
    <h1>{{ ticker }} Analysis</h1>
    <!-- Content -->
</div>
{% endblock %}
```

## AI Minimalism

Templates are ALWAYS rendered by Python (Jinja2), NEVER by AI agents:

- Deterministic output
- Zero LLM cost
- 100% reliability
- Consistent styling
