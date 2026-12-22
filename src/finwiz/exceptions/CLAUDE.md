# Exceptions Module

This directory contains custom exception classes for FinWiz error handling.

## Major Entry Points

| File | Class | Purpose |
|------|-------|---------|
| `data_quality.py` | `DataQualityError` | Base class for data quality issues |
| `data_quality.py` | `MissingRequiredFieldError` | Required data field is missing |
| `data_quality.py` | `GradeScoreMismatchError` | Grade doesn't match score |

## Exception Hierarchy

```
Exception
└── DataQualityError
    ├── MissingRequiredFieldError
    └── GradeScoreMismatchError
```
