from __future__ import annotations

from collections.abc import Iterator

import pytest
from starlette.testclient import TestClient

from app.main import create_app
from app.settings import Settings


@pytest.fixture
def client() -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        mcp_api_keys="new,old",
        mcp_require_api_key=True,
        mcp_allowed_hosts="testserver",
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client
