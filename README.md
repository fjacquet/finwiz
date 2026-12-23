# FinWiz: AI-Powered Financial Analysis Platform

[![CI](https://github.com/fjacquet/finwiz/actions/workflows/ci.yml/badge.svg)](https://github.com/fjacquet/finwiz/actions/workflows/ci.yml)
[![Docs](https://github.com/fjacquet/finwiz/actions/workflows/docs.yml/badge.svg)](https://github.com/fjacquet/finwiz/actions/workflows/docs.yml)
[![Security](https://github.com/fjacquet/finwiz/actions/workflows/security.yml/badge.svg)](https://github.com/fjacquet/finwiz/actions/workflows/security.yml)
[![Release](https://img.shields.io/github/v/release/fjacquet/finwiz?sort=semver)](https://github.com/fjacquet/finwiz/releases/latest)
[![Python](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![Coverage](https://img.shields.io/badge/coverage-77%25%20(gate%2065%25)-brightgreen.svg)](https://github.com/fjacquet/finwiz/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-success)](https://pre-commit.com/)

FinWiz analyzes portfolios of stocks, ETFs, and crypto using a hybrid approach: deterministic Python scoring ($0, <100ms) for quantitative analysis and one LLM call per holding for the qualitative part, plus web-grounded research. Each holding is graded A+ to F with a composite score (40% fundamental, 30% technical, 30% risk) and an honest trust banner that shows exactly how much of the analysis succeeded.

## Quick Start

```bash
# Install
git clone https://github.com/fjacquet/finwiz.git && cd finwiz
uv sync

# Configure
cp .env.example .env   # add OPENROUTER_API_KEY at minimum

# Run a full portfolio analysis.
# Exit code: 0 the run gate passed, 1 it failed, 2 nobody could judge the run.
uv run kickoff
```

Reports are written to `output/` as styled HTML files, one per phase.

## Documentation

**For users / operators** — running FinWiz on your portfolio:

- [Getting Started](docs/tutorials/getting_started.md) — setup, configuration, and your first analysis
- [Operations Guide](docs/how-to/OPERATIONS_GUIDE.md) — deployment, operations, migration, troubleshooting
- [Tutorials](docs/tutorials/) — step-by-step: [first analysis](docs/tutorials/first_analysis.md), [portfolio analysis](docs/tutorials/portfolio_analysis.md)
- [How-to guides](docs/how-to/) — focused recipes (API keys, deployment, batch processing)
- [Reference](docs/reference/) — env vars, CLI flags, schema definitions
- [CHANGELOG](CHANGELOG.md) — version history (current: **v5.18.2** — pillow 13 and filelock 4.2 security refresh, Gemini cost-tracking fix)

**For contributors / extenders** — modifying FinWiz:

- [Developer Guide](docs/development/DEVELOPER_GUIDE.md) — architecture, code organization, core patterns, testing, performance, deployment, contributing
- [Architecture Decision Records](docs/adr/) — start with [ADR-003](docs/adr/ADR-003-ai-minimalism.md) (what the AI may do), [ADR-014](docs/adr/ADR-014-crypto-market-data-sources.md) (missing data stays missing) and [ADR-017](docs/adr/ADR-017-direct-llm-call-instead-of-crewai.md) (why there is no agent framework)
- [PRD](docs/PRD.md) — product requirements and scope boundaries
- [CLAUDE.md](CLAUDE.md) — Claude Code conventions, MCP usage, coding standards

## License

MIT — see [LICENSE](LICENSE).
