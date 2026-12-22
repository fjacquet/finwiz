# CLI Module

Command-line interface utilities for configuring and launching FinWiz.

## Notes

**There is no argument parsing here, despite the module name.** FinWiz does not
use argparse; flow parameters travel through CrewAI's `inputs={...}` into
`FinwizState`. See the root `CLAUDE.md` section "Parameterizing a flow run".

## Entry Points

| File | Function | Purpose |
|------|----------|---------|
| `argument_parser.py` | `initialize_configuration()` | Load and validate configuration |
| `argument_parser.py` | `initialize_environment()` | Set up environment |

These two are the whole module-level surface.
