"""Approved assets into the library (T025, FR-031): two `approved_campaign` 003 records with the
011 campaign fields, valid for the 003 model, retried by the persisted indexing flag."""

from __future__ import annotations

from typing import Any

from app.composer.repository import ComposerRepository
from app.library.approved import ApprovedLibrary, ApprovedLibraryDeps
from app.library.models import LibraryAsset
from tests.conftest import TENANT_A


class FakeCampaignLibrary:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []
        self.search = None
        self.repo = self
        self.fail = 0

    async def put_approved(self, ctx, doc):
        if self.fail:
            self.fail -= 1
            raise RuntimeError("cosmos busy")
        self.records.append(doc)

    async def campaign_fields(self, ctx, composed_asset_id, role, approved_at):
        return {
            "kind": "approved_campaign",
            "approvedRole": role,
            "composedAssetId": composed_asset_id,
            "approvedAt": approved_at,
        }


async def test_approval_adds_composed_and_base_entries(aenv):
    seeded = await aenv.seed(channels=("ig_feed_4x5",))
    cl = FakeCampaignLibrary()
    cl.fail = 1  # first attempt fails, the retry succeeds
    service = aenv.service
    service.deps.library = ApprovedLibrary(
        ApprovedLibraryDeps(
            campaign_library=cl,
            composer_repo=ComposerRepository(aenv.repo),
            campaign_repo=aenv.repo,
        )
    )
    ctx = aenv.ctx()
    cand_id = "cand-01JCANDIDATE0000001"
    await aenv.repo.put_doc(
        ctx,
        {
            "id": cand_id,
            "type": "campaign_candidate",
            "runId": seeded["runId"],
            "workingRef": f"runs/{seeded['runId']}/candidates/{cand_id}.jpg",
        },
    )
    result = aenv.repo.of(TENANT_A, "campaign_result")[0]
    await aenv.repo.put_doc(ctx, {**result, "pickedCandidateId": cand_id})
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    view = await service.decide(
        ctx,
        seeded["approvalId"],
        {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
    )
    status = await service.index_library(ctx, seeded["approvalId"])
    assert status == "done"
    roles = sorted(r["approvedRole"] for r in cl.records)
    assert roles == ["base", "composed"]
    for record in cl.records:
        LibraryAsset.model_validate(record)
        assert record["kind"] == "approved_campaign" and "approved" not in record
    stored, _ = await service.deps.repo.get(ctx, seeded["approvalId"])
    assert stored["libraryIndexing"] == "done" and stored["libraryAttempts"] == 2
