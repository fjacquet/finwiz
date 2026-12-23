"""`.env` must be read before the modules that read the environment when imported."""

import os
import subprocess
import sys

_SCRIPT = """
import os
import dotenv

def fake_load(*args, **kwargs):
    os.environ.update(FINWIZ_CREW_TIMEOUT="77", RESEARCH_CONCURRENCY="2", RESEARCH_BASE_URL="https://proxy.example/v1")

dotenv.load_dotenv = fake_load
import finwiz.main
from finwiz.analysis.qualitative_request import AI_BUDGET_S
from finwiz.config.endpoints import OPENROUTER_CHAT
from finwiz.infrastructure.resilience.research_retry import RESEARCH_CONCURRENCY
import socket
print("SOCKET", socket.getdefaulttimeout())
print("RESULT", AI_BUDGET_S, RESEARCH_CONCURRENCY, OPENROUTER_CHAT)
"""
_READ_AT_IMPORT = {"FINWIZ_CREW_TIMEOUT", "RESEARCH_CONCURRENCY", "RESEARCH_BASE_URL"}


def test_settings_read_at_import_come_from_dotenv():
    """A fresh interpreter, because the other tests have already imported these modules."""
    env = {k: v for k, v in os.environ.items() if k not in _READ_AT_IMPORT}
    done = subprocess.run([sys.executable, "-c", _SCRIPT], capture_output=True, text=True, timeout=60, check=True, env=env)

    assert "RESULT 77 2 https://proxy.example/v1/chat/completions" in done.stdout


def test_silent_connections_are_given_up():
    """Google News, RSS and FRED set no limit of their own: a dead connection once blocked a holding for 15 minutes."""
    done = subprocess.run([sys.executable, "-c", _SCRIPT], capture_output=True, text=True, timeout=60, check=True)

    assert "SOCKET 15" in done.stdout
