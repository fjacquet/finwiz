"""The process exit code is the gate's verdict, not a constant 0.

The flow here is the real ``FinwizFlow`` with its pipeline replaced, so the state
the verdict is written to is the one ``kickoff()`` reads.
"""

from __future__ import annotations

import logging
from typing import Any

import pytest

from finwiz.core import app_initializer
from finwiz.flows.orchestrator import FinwizFlow
from finwiz.orchestrators.portfolio_holdings_processor import PortfolioInputError


def _gate_flow(verdict: str | None) -> type[FinwizFlow]:
    """The real flow, whose pipeline only leaves a verdict on state, like the gate does."""

    class _GateFlow(FinwizFlow):
        async def run_sequential_workflow(self) -> dict[str, Any]:
            self.state.gate_verdict = verdict
            return {"status": "completed"}

    return _GateFlow


@pytest.fixture()
def quiet_startup(mocker):
    mocker.patch.object(app_initializer, "initialize_configuration")
    mocker.patch.object(app_initializer, "initialize_environment")
    mocker.patch.object(app_initializer, "sync_positions")
    mocker.patch.object(app_initializer.logging, "shutdown")
    return mocker.patch.object(app_initializer.os, "_exit")


class TestExitCodeFollowsTheVerdict:
    @pytest.mark.parametrize(("verdict", "code"), [("PASS", 0), ("WARN", 0), ("FAIL", 1), ("ERROR", 2), (None, 2)])
    def test_exit_code(self, mocker, quiet_startup, verdict, code) -> None:
        mocker.patch.object(app_initializer, "FinwizFlow", _gate_flow(verdict))

        app_initializer.kickoff()

        quiet_startup.assert_called_once_with(code)


def _exploding_flow(exc: BaseException) -> type[FinwizFlow]:
    """A flow that dies inside kickoff(), before the run gate ever runs."""

    class _Boom(FinwizFlow):
        async def run_sequential_workflow(self) -> dict[str, Any]:
            raise exc

    return _Boom


class TestAnUnjudgedRunIsExitTwo:
    """Exit 1 is the gate's FAIL. A run the gate never judged must not borrow it."""

    def test_a_crash_before_the_gate_exits_2_not_1(self, mocker, quiet_startup) -> None:
        mocker.patch.object(app_initializer, "FinwizFlow", _exploding_flow(RuntimeError("phase 3 exploded")))

        app_initializer.kickoff()

        quiet_startup.assert_called_once_with(2)

    def test_an_unusable_positions_table_stops_before_the_flow(self, mocker, quiet_startup) -> None:
        mocker.patch.object(app_initializer, "sync_positions", side_effect=PortfolioInputError("Positions table is empty"))
        flow = mocker.patch.object(app_initializer, "FinwizFlow")

        app_initializer.kickoff()

        flow.assert_not_called()
        quiet_startup.assert_called_once_with(2)

    def test_the_crash_keeps_its_traceback(self, mocker, quiet_startup, caplog) -> None:
        mocker.patch.object(app_initializer, "FinwizFlow", _exploding_flow(RuntimeError("phase 3 exploded")))

        with caplog.at_level(logging.CRITICAL):
            app_initializer.kickoff()

        assert any(r.exc_info is not None for r in caplog.records if r.levelno >= logging.CRITICAL)

    def test_system_exit_still_propagates(self, mocker, quiet_startup) -> None:
        """`sys.exit()` from inside the flow is a deliberate termination, not a verdict."""
        mocker.patch.object(app_initializer, "FinwizFlow", _exploding_flow(SystemExit(3)))

        with pytest.raises(SystemExit):
            app_initializer.kickoff()

        quiet_startup.assert_not_called()
