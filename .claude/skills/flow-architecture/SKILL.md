---
name: flow-architecture
description: "Order of the FinWiz phases and why. Use when changing FinwizFlow, a phase order, or what one phase reads from another."
---

# FinWiz Flow Architecture

`FinwizFlow.kickoff()` calls the phases in order. No framework, no listeners (ADR-017).

## Follow the business order

1. Analyse what you own.
2. Discover new candidates.
3. Match alternatives to weak holdings.
4. Report.

Alternatives need this run's discovery, so they are matched after it
(`AlternativesMatchingOrchestrator.match_alternatives_after_discovery`).

## Update each thing once

Deep analysis and the portfolio update are one step. When they were separate, the
portfolio was generated twice and discovery could start on the old one.

## Test what you control

Test order, state, error handling and parsing. Never test what a model writes: see the
`testing` skill.
