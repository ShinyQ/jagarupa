"""T010 (014): the merged CampaignBrief gains twin dates, local events, `occasionLabel` and
`candidateCount` (1, 2, 4 only), and `POST /api/v1/runs` carries no plan linkage field."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from app.campaign.models import CampaignBrief

REPO = Path(__file__).resolve().parents[4]
BRIEF = REPO / "contracts" / "campaign" / "campaign-brief.v1.schema.json"
BRIEF_EXAMPLES = sorted((REPO / "contracts" / "campaign" / "examples").glob("campaign-brief*.json"))
SNAPSHOT = REPO / "contracts" / "openapi" / "api.snapshot.json"
PLAN_FIELDS = {"plan", "planId", "planLink"}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def schema() -> dict:
    return _load(BRIEF)


@pytest.fixture(scope="module")
def validator(schema) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _base() -> dict:
    return _load(BRIEF_EXAMPLES[0])


def test_occasion_and_new_fields(schema):
    props = schema["properties"]
    assert {"twin_9_9", "twin_10_10", "local_event"} <= set(props["occasion"]["enum"])
    assert props["candidateCount"]["enum"] == [1, 2, 4]
    assert props["occasionLabel"]["maxLength"] == 40


@pytest.mark.parametrize("path", BRIEF_EXAMPLES, ids=lambda p: p.name)
def test_brief_examples_validate(validator, path):
    assert [e.message for e in validator.iter_errors(_load(path))] == []


def test_candidate_count_three_rejected(validator):
    brief = {**_base(), "candidateCount": 3}
    assert list(validator.iter_errors(brief))
    ok = {**_base(), "candidateCount": 1}
    assert not list(validator.iter_errors(ok))


def test_pydantic_brief_local_event_and_candidate_count():
    brief = CampaignBrief.model_validate(
        {**_base(), "occasion": "local_event", "occasionLabel": "Nyepi", "candidateCount": 1}
    )
    assert brief.occasion == "local_event"
    assert brief.occasionLabel == "Nyepi"
    with pytest.raises(ValidationError):
        CampaignBrief.model_validate({**_base(), "candidateCount": 3})


def _reachable(spec: dict, node, seen: set[str]):
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            name = ref.rsplit("/", 1)[-1]
            if name not in seen:
                seen.add(name)
                yield from _reachable(spec, spec["components"]["schemas"][name], seen)
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                yield from value.keys()
            yield from _reachable(spec, value, seen)
    elif isinstance(node, list):
        for value in node:
            yield from _reachable(spec, value, seen)


def test_create_run_request_has_no_plan_linkage():
    spec = _load(SNAPSHOT)
    body = spec["paths"]["/api/v1/runs"]["post"]["requestBody"]
    names = set(_reachable(spec, body, set()))
    assert names, "no properties resolved for POST /api/v1/runs"
    assert not names & PLAN_FIELDS
