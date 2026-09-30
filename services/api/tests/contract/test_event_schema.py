"""FR-042, FR-056: example events and events produced by a self-test run validate against the
frozen run-event.v1 schema; unknown types and bad payloads fail."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.runs.models import EVENT_TYPES
from tests.conftest import TENANT_A, parse_sse, wait_terminal

REPO = Path(__file__).resolve().parents[4]
SCHEMA_PATH = REPO / "contracts" / "events" / "run-event.v1.schema.json"
EXAMPLES = sorted((REPO / "contracts" / "events" / "examples").glob("*.json"))


@pytest.fixture(scope="module")
def validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _errors(validator, event) -> list[str]:
    return [e.message for e in validator.iter_errors(event)]


def test_schema_is_flat():
    text = SCHEMA_PATH.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


def test_schema_registers_exactly_the_code_event_types():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert tuple(schema["properties"]["type"]["enum"]) == EVENT_TYPES


def test_one_valid_example_per_core_type(validator):
    seen = set()
    for path in EXAMPLES:
        event = json.loads(path.read_text(encoding="utf-8"))
        assert not _errors(validator, event), f"{path.name}: {_errors(validator, event)}"
        seen.add(event["type"])
    assert seen == set(EVENT_TYPES)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.update(type="run.exploded"),
        lambda e: e["data"].update(unexpected=True),
        lambda e: e.update(seq=0),
        lambda e: e.update(tenantId="t-umkm-bravo"),
        lambda e: e["data"].pop("messageKey"),
    ],
    ids=["unknown-type", "extra-payload-field", "seq-zero", "tenant-leak", "missing-field"],
)
def test_invalid_events_fail(validator, mutate):
    base = json.loads((SCHEMA_PATH.parent / "examples" / "run.progress.json").read_text())
    event = copy.deepcopy(base)
    mutate(event)
    assert _errors(validator, event)


async def test_self_test_run_events_validate(env, validator):
    async with env.client_for() as client:
        run_id = (
            await client.post(
                "/api/v1/runs", json={"kind": "self_test", "input": {"durationSeconds": 5}}
            )
        ).json()["runId"]
        await wait_terminal(env, TENANT_A, run_id)
        cancelled = (
            await client.post("/api/v1/runs", json={"kind": "self_test", "input": {}})
        ).json()["runId"]
        await client.post(f"/api/v1/runs/{cancelled}/cancel")
        await wait_terminal(env, TENANT_A, cancelled)
        for rid in (run_id, cancelled):
            events = parse_sse((await client.get(f"/api/v1/runs/{rid}/events")).text)
            assert events
            for event in events:
                assert not _errors(validator, event), (event, _errors(validator, event))
