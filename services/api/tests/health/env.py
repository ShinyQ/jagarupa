"""Health test environment: the api wired with the recording health sources seeded from
`tests/fixtures/health/records.json`, with "today" pinned to the fixture month."""

from __future__ import annotations

from datetime import date
from typing import Any
from urllib.parse import parse_qsl

from jsonschema import FormatChecker

from app.health.config import SNAPSHOT_SCHEMA, validator_for
from tests.conftest import Env, build_env, make_settings
from tests.health.doubles import RecordingHealthSources

TODAY = date(2026, 9, 30)
PERIOD = {"from": "2026-09-01", "to": "2026-09-30"}
OPS_USER = "u-ops-andi"


async def health_env(**overrides: Any) -> tuple[Env, RecordingHealthSources]:
    sources = RecordingHealthSources()
    overrides.setdefault("platform_ops_allowlist", f"{OPS_USER},u-ops-other")
    settings = make_settings(**overrides)
    env = await build_env(settings, health_sources=sources)
    env.services.health.today = lambda: TODAY
    sources.reset_calls()
    return env, sources


def validate(definition: str, payload: Any) -> None:
    validator = validator_for(SNAPSHOT_SCHEMA, definition)
    checker = FormatChecker()
    errors = sorted(
        type(validator)(
            validator.schema, registry=validator._registry, format_checker=checker
        ).iter_errors(payload),
        key=str,
    )
    assert not errors, [f"{list(e.path)}: {e.message}" for e in errors[:5]]


async def get(client: Any, path: str, params: dict[str, Any] | None = None) -> Any:
    """GET with query params merged into any query string already in `path`."""
    base, _, query = path.partition("?")
    return await client.get(base, params={**dict(parse_qsl(query)), **(params or {})})
