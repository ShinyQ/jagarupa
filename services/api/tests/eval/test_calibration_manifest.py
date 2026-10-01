"""016 T083: calibration sets. Consent refusal, the two-label rule with a dispute queue, label
duplicates, export completeness, versioning, and an exported manifest that the 007
`calibrate_guardian` manifest reader parses."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from app.core.errors import JrError
from app.eval import calibration as cal
from scripts.calibrate_guardian import propose
from tests.conftest import USER_A, USER_B, build_env, make_settings
from tests.eval.doubles import eval_stores
from tests.eval.test_study_access import LinkBlobs, png

OPS = {"X-JR-Platform-Ops": "1"}
BASE = Path(__file__).resolve().parents[2] / "config" / "guardian_calibration.yaml"
CONSENT = {
    "photographer": "Tim JagaRupa",
    "consentDate": "2026-09-30",
    "license": "team_owned",
    "peoplePresent": "false",
}


def test_two_labels_agree_or_queue_a_third():
    a = {"labelerId": "u-a", "gates": [{"gateId": "SLP-G01", "result": "fail"}], "at": "t"}
    b = {"labelerId": "u-b", "gates": [{"gateId": "SLP-G01", "result": "pass"}], "at": "t"}
    c = {"labelerId": "u-c", "gates": [{"gateId": "SLP-G01", "result": "fail"}], "at": "t"}
    assert cal.label_status([]) == "unlabeled"
    assert cal.label_status([a]) == "needs_second"
    assert cal.label_status([a, dict(a, labelerId="u-x")]) == "agreed"
    assert cal.label_status([a, b]) == "disputed"
    assert cal.label_status([a, b, c]) == "agreed"
    assert cal.consensus([a, b, c]) == {"SLP-G01": "fail"}


def test_consent_rules():
    ok = cal.consent_block("Tim", "2026-09-30", "team_owned", False, None)
    assert ok["peopleConsentTag"] is None
    for args in (
        ("", "2026-09-30", "team_owned", False, None),
        ("Tim", "kemarin", "team_owned", False, None),
        ("Tim", "2026-09-30", "stolen", False, None),
        ("Tim", "2026-09-30", "team_owned", True, None),
    ):
        with pytest.raises(JrError) as err:
            cal.consent_block(*args)
        assert err.value.code == "CALIBRATION_CONSENT_MISSING"
    assert cal.consent_block("Tim", "2026-09-30", "written_consent", True, "KTP-OK-07")


@pytest.fixture
async def cenv():
    platform, results, log = eval_stores()
    blobs = LinkBlobs()
    env = await build_env(
        make_settings(platform_ops_allowlist=f"{USER_A},{USER_B}"),
        eval_platform_store=platform,
        eval_results_store=results,
        eval_blobs=blobs,
    )
    yield env, blobs, log
    await env.services.runs.shutdown()


async def _upload(client, set_id: str, image_class: str, **consent) -> dict:
    form = {**CONSENT, "class": image_class, **consent}
    res = await client.post(
        f"/api/v1/ops/calibration/sets/{set_id}/images",
        data=form,
        files={"file": ("x.png", png((90, 90, 90)), "image/png")},
    )
    return res


async def test_build_label_and_export_a_manifest_the_007_reader_parses(cenv):
    env, blobs, log = cenv
    set_id = "day1-2026-10"
    first = env.client_for(None, USER_A, extra=OPS)
    second = env.client_for(None, USER_B, extra=OPS)
    async with first, second:
        assert (
            await first.post("/api/v1/ops/calibration/sets", json={"setId": set_id})
        ).status_code == 201
        refused = await _upload(first, set_id, "real", peoplePresent="true")
        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "CALIBRATION_CONSENT_MISSING"
        missing = await first.post(
            f"/api/v1/ops/calibration/sets/{set_id}/images",
            data={"class": "real"},
            files={"file": ("x.png", png((1, 2, 3)), "image/png")},
        )
        assert missing.json()["error"]["code"] == "CALIBRATION_CONSENT_MISSING"
        assert (await _upload(first, set_id, "real")).status_code == 201
        res = await _upload(first, set_id, "hard_gate", peoplePresent="true", peopleConsentTag="ok")
        assert res.status_code == 201
        hard = res.json()["imageId"]
        dispute = (await _upload(first, set_id, "hard_gate")).json()["imageId"]

        label = f"/api/v1/ops/calibration/sets/{set_id}/images/{{}}/labels"
        fail = {"gates": [{"gateId": "SLP-G01", "result": "fail"}]}
        ok = {"gates": [{"gateId": "SLP-G01", "result": "pass"}]}
        assert (await first.post(label.format(hard), json=fail)).status_code == 201
        dup = await first.post(label.format(hard), json=fail)
        assert dup.status_code == 409
        assert dup.json()["error"]["code"] == "CALIBRATION_LABEL_DUPLICATE"
        incomplete = await first.post(f"/api/v1/ops/calibration/sets/{set_id}/export")
        assert incomplete.json()["error"]["code"] == "CALIBRATION_INCOMPLETE"
        assert (await second.post(label.format(hard), json=fail)).status_code == 201
        await first.post(label.format(dispute), json=fail)
        res = await second.post(label.format(dispute), json=ok)
        assert res.json()["labelStatus"] == "disputed"
        listed = (await first.get("/api/v1/ops/calibration/sets")).json()["items"]
        queue = [i for i in listed[0]["images"] if i["labelStatus"] == "disputed"]
        assert [i["imageId"] for i in queue] == [dispute]
        assert all(i["url"].startswith("https://blob.test/") for i in listed[0]["images"])
        assert (
            await first.post(f"/api/v1/ops/calibration/sets/{set_id}/export")
        ).status_code == 422

    # A third operator resolves the dispute.
    platform_ops = env.services.settings.platform_ops_allowlist
    platform_ops.append("u-charlie")
    async with env.client_for(None, "u-charlie", extra=OPS) as third:
        res = await third.post(label.format(dispute), json=fail)
        assert res.json()["labelStatus"] == "agreed"
        exported = await third.post(f"/api/v1/ops/calibration/sets/{set_id}/export")
        assert exported.status_code == 200, exported.text
    path = exported.json()["manifestPath"]
    assert path == f"platform/calibration/{set_id}/1/manifest.json"
    manifest = json.loads(blobs.blobs[path])
    assert manifest["consent"]["fictionalOnly"] is True
    items = {Path(i["path"]).name.split(".")[0]: i for i in manifest["items"]}
    assert items[hard]["gateLabels"] == {"SLP-G01": True}
    assert items[hard]["consent"]["peopleConsentTag"] == "ok"
    for item in manifest["items"]:
        resolved = (Path(path).parent / item["path"]).resolve().as_posix()
        assert resolved.endswith(Path(item["path"]).name)
        rel = f"platform/calibration/{set_id}/{item['path'][3:]}"
        assert rel in blobs.blobs
    base = yaml.safe_load(BASE.read_text(encoding="utf-8"))
    proposed, report = propose(manifest, base, operator="ops")
    assert proposed["provenance"]["setId"] == set_id
    assert "SLP-G01" in report["gates"]
    audit = [e for e in env.audit.entries if e["action"] == "eval.calibration_exported"]
    assert len(audit) == 1 and audit[0]["tenantId"] == "_platform"
    assert log.partitions() <= {"_platform", "t-jr-eval"}

    # Any change to an exported set creates a new version.
    async with env.client_for(None, USER_A, extra=OPS) as client:
        assert (await _upload(client, set_id, "real")).status_code == 201
        listed = (await client.get("/api/v1/ops/calibration/sets")).json()["items"]
    assert listed[0]["version"] == 2 and listed[0]["manifestPath"] is None
