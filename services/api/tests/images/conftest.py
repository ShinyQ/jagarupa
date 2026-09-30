from __future__ import annotations

import pytest

from tests.doubles import ScriptedAdapter


@pytest.fixture(autouse=True)
def _reset_scripts():
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []
    yield
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []
