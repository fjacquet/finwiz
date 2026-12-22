# Validation Module

Data quality, contract compliance, and runtime validation for the FinWiz platform.

## Notes

`consolidation.py` and `report_data.py` had stopped running silently before their deletion;
#202 tracks whether either should be reinstated.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `manager.py` | `ValidationManager` | Central validation coordinator |
| `registry.py` | `SchemaRegistry` | Schema registration and lookup |
| `contract.py` | `ContractValidator` | Validate against Pydantic schemas |
| `ai_output.py` | `validate_ai_output_structure()` | Validate LLM output structure |
| `template.py` | `validate_template_variables_at_startup()` | Validate Jinja2 template vars |
