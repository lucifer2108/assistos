"""A06: the local workstation must not listen on non-loopback interfaces."""
from pathlib import Path
import re

import pytest


BACKEND = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("launcher", ["start_local.sh", "start_local.bat"])
def test_workstation_http_server_binds_loopback(launcher):
    source = (BACKEND / launcher).read_text(encoding="utf-8")
    commands = [
        line for line in source.splitlines()
        if re.search(r"\s-m\s+http\.server\s", line)
    ]
    assert len(commands) == 1
    assert re.search(r"\s--bind\s+127\.0\.0\.1(?:\s|$)", commands[0])


@pytest.mark.parametrize("launcher", ["start_local.sh", "start_local.bat"])
def test_api_listener_remains_loopback(launcher):
    source = (BACKEND / launcher).read_text(encoding="utf-8")
    assert "uvicorn src.main:app --reload --host 127.0.0.1 --port 8000" in source
