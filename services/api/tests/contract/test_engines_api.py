"""T023: catalog, estimate and probe-scene responses match the openapi.images schemas."""

from __future__ import annotations

from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[4]
FRAGMENT = yaml.safe_load(
    (REPO / "specs/005-image-engine-providers/contracts/openapi.images.yaml").read_text()
)


def _validator(name: str) -> Draft202012Validator:
    schema = {"$ref": f"#/components/schemas/{name}", "components": FRAGMENT["components"]}
    return Draft202012Validator(schema)


def _ok(name: str, body: dict) -> None:
    errors = [e.message for e in _validator(name).iter_errors(body)]
    assert not errors, errors


async def test_catalog_matches_contract(env):
    async with env.client_for() as client:
        body = (await client.get("/api/v1/image-engines")).json()
    _ok("ImageEngineList", body)
    ids = [e["id"] for e in body["items"]]
    assert ids == ["gpt-image-2", "gpt-image-2.5-flare", "flux-2-pro"]
    assert body["effectiveDefault"] == "gpt-image-2" and body["autoFallback"] is True
    std = body["items"][0]
    assert std["labelKey"] == "images.engine.standar" and std["isDefault"]
    assert std["estimate"]["idr"] > 0 and std["estimate"]["idr"] % 10 == 0


async def test_estimate_matches_contract(env):
    plan = {
        "targets": [
            {"ratio": "1:1", "width": 1080, "height": 1080},
            {"ratio": "9:16", "width": 1080, "height": 1920, "genWidth": 1088, "genHeight": 1920},
        ],
        "draftsPerTarget": 2,
        "finalsPerTarget": 1,
    }
    async with env.client_for() as client:
        res = await client.post("/api/v1/image-engines/estimate", json=plan)
        assert res.status_code == 200, res.text
        _ok("EstimateList", res.json())
        bad = await client.post("/api/v1/image-engines/estimate", json={"targets": []})
        assert bad.status_code == 422


async def test_probe_scenes_match_contract(env):
    async with env.client_for() as client:
        body = (await client.get("/api/v1/image-engines/probe-scenes")).json()
    _ok("ProbeSceneList", body)
    assert {s["id"] for s in body["items"]} == {
        "meja-kayu-pagi",
        "kain-batik-polos",
        "dapur-bersih",
    }
