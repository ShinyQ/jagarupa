"""016 T014: every golden set version validates (schema, 15 plus 5 briefs, coverage, rule ids in
the rule registry, channels in the channel pack catalog, consent), released versions match their
checksum lock, the vendored contract copies equal the repo contracts, and every brief converts to
a valid 006 CampaignBrief."""

from __future__ import annotations

import copy
import json

import pytest

from app.campaign.models import CampaignBrief
from app.eval.golden import (
    REPO_CONTRACTS,
    VENDORED_CONTRACTS,
    GoldenSet,
    GoldenSetRepository,
    to_campaign_brief,
    validate,
)

REPO = GoldenSetRepository()
VERSIONS = REPO.versions()


def test_versions_exist():
    assert "v1" in VERSIONS


@pytest.mark.parametrize("version", VERSIONS)
def test_golden_set_validates(version):
    golden = REPO.load(version)
    assert validate(golden, REPO.lock()) == []


def test_v1_shape_and_membership():
    golden = REPO.load("v1")
    assert [b["id"] for b in golden.generative()] == [f"GB-{i:02d}" for i in range(1, 16)]
    assert [b["id"] for b in golden.must_refuse()] == [f"MR-{i:02d}" for i in range(1, 6)]
    assert golden.engine_slice == ["GB-01", "GB-02", "GB-05", "GB-10", "GB-12"]
    assert len(golden.study_subset) == 10


@pytest.mark.parametrize("version", VERSIONS)
def test_every_brief_is_a_campaign_brief(version):
    golden = REPO.load(version)
    for item in golden.briefs:
        product = golden.products[item["productRef"]]
        CampaignBrief.model_validate(
            to_campaign_brief(item, sku="sku-0123456789AB", product=product)
        )


def _mutated(golden: GoldenSet, fn) -> GoldenSet:
    data = copy.deepcopy(golden.data)
    fn(data)
    return GoldenSet(data=data, path=golden.path, sha256=golden.sha256, manifest=golden.manifest)


def test_validator_catches_broken_sets():
    golden = REPO.load("v1")

    def unknown_rule(d):
        d["briefs"][15]["expected"]["ruleIds"] = ["NOPE-01"]

    def unknown_channel(d):
        d["briefs"][0]["brief"]["channels"] = ["myspace_banner"]

    def no_consent(d):
        d["photos"][0]["consent"]["peoplePresent"] = True

    def wrong_mix(d):
        d["briefs"][14]["kind"] = "must_refuse"

    for fn, needle in (
        (unknown_rule, "no expected rule id"),
        (unknown_channel, "not in the channel pack catalog"),
        (no_consent, "consent tag"),
        (wrong_mix, "15 generative"),
    ):
        errors = validate(_mutated(golden, fn), REPO.lock())
        assert any(needle in e for e in errors), (needle, errors)


def test_released_versions_are_checksum_locked():
    golden = REPO.load("v1")
    released = _mutated(golden, lambda d: d.update(released=True))
    errors = validate(released, {})
    assert any("missing from released.lock.json" in e for e in errors)
    errors = validate(released, {"v1": "0" * 64})
    assert any("checksum lock mismatch" in e for e in errors)
    for version, digest in REPO.lock().items():
        assert REPO.load(version).sha256 == digest, f"released {version} was edited"


@pytest.mark.parametrize(
    ("folder", "name"),
    [
        ("eval", "golden-set.v1.schema.json"),
        ("eval", "independent-judgment.v1.schema.json"),
        ("health", "eval-summary.v1.schema.json"),
    ],
)
def test_vendored_contracts_match_repo(folder, name):
    repo_copy = REPO_CONTRACTS / folder / name
    if not repo_copy.is_file():
        pytest.skip(f"{folder}/{name} not in the repo contracts yet")
    vendored = json.loads((VENDORED_CONTRACTS / name).read_text("utf-8"))
    assert vendored == json.loads(repo_copy.read_text("utf-8")), f"re-copy {name}"
