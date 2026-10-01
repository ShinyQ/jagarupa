"""Approval test fixture: an api wired with the in-process campaign, approval and audit doubles
plus seeding helpers for a finished campaign run (run, result, composed assets, 007 verdicts)."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest

from app.approval.repository import approval_id_for
from app.approval.service import ApprovalService
from app.core.ids import iso, ulid
from app.runs.models import Run
from app.tenancy.context import TenantContext
from tests.campaign.doubles import MemCampaignRepository
from tests.conftest import TENANT_A, USER_A, Env, build_env


def _h(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def finding(rule: str, severity: str, **extra: Any) -> dict[str, Any]:
    return {
        "ruleId": rule,
        "severity": severity,
        "fix": "none",
        "targetAgent": "none",
        "messageKey": f"rules.{rule}.title",
        **extra,
    }


@dataclass
class ApprovalEnv:
    env: Env
    repo: MemCampaignRepository

    @property
    def service(self) -> ApprovalService:
        return self.env.services.approval.service

    def ctx(self, tenant_id: str = TENANT_A, user_id: str = USER_A) -> TenantContext:
        base = self.env.ctx(tenant_id)
        return TenantContext.for_member(base.tenant, user_id, ["owner"], False, "req-test")

    async def seed(
        self,
        tenant_id: str = TENANT_A,
        user_id: str = USER_A,
        channels: tuple[str, ...] = ("ig_feed_4x5", "wa_status_9x16"),
        findings: dict[str, list[dict[str, Any]]] | None = None,
        verdict: str = "pass",
        safety: dict[str, int] | None = None,
        missing_verdict: tuple[str, ...] = (),
        run_input: dict[str, Any] | None = None,
        kind: str = "campaign",
    ) -> dict[str, Any]:
        ctx = self.ctx(tenant_id, user_id)
        run_id = f"r-{ulid()}"
        result_id = f"cr-{ulid()}"
        now = iso()
        run = Run(
            id=run_id,
            tenantId=tenant_id,
            kind=kind,
            input=run_input
            or {
                "schemaVersion": 1,
                "productSkuClusterId": "sku-01JSKU000000000001",
                "goal": "promo",
                "channels": list(channels),
                "languages": ["id"],
            },
            requestedBy=user_id,
            state="succeeded",
            campaign={"structuredBrief": {"goal": "promo"}},
            createdAt=now,
            startedAt=now,
            endedAt=now,
        )
        self.env.runs.runs[(tenant_id, run_id)] = run.model_dump()
        await self.repo.put_doc(
            ctx,
            {
                "id": f"bs-{ulid()}",
                "type": "campaign_brand_snapshot",
                "runId": run_id,
                "brandId": "b-busari",
                "kitVersion": 1,
                "product": {"name": "Keripik Pedas"},
            },
        )
        asset_ids = []
        for channel in channels:
            asset_id = f"ca-{ulid()}"
            asset_ids.append(asset_id)
            await self.repo.put_doc(
                ctx,
                {
                    "id": asset_id,
                    "type": "composed_asset",
                    "composedAssetId": asset_id,
                    "runId": run_id,
                    "candidateId": None,
                    "channelId": channel,
                    "generationMode": "generate",
                    "status": "composed",
                    "file": {
                        "ref": f"runs/{run_id}/composed/{channel}.jpg",
                        "width": 1080,
                        "height": 1350,
                        "bytes": 1000,
                        "format": "jpg",
                        "contentHash": _h(asset_id),
                    },
                    "versions": {"catalogVersion": 1},
                    "safety": {"worstSeverity": (safety or {}).get(channel, 0)},
                    "lineage": {"rawGenerationIds": [], "c2paPresent": False},
                    "preflight": [],
                },
            )
            if channel in missing_verdict:
                continue
            await self.repo.put_doc(
                ctx,
                {
                    "id": f"gv-{run_id}-{asset_id}-final-1",
                    "type": "guardian_verdict",
                    "runId": run_id,
                    "subjectId": asset_id,
                    "stage": "final",
                    "attempt": 1,
                    "channelId": channel,
                    "verdict": {
                        "schemaVersion": 1,
                        "verdict": verdict,
                        "score": 82,
                        "judge": "final",
                        "findings": (findings or {}).get(channel, []),
                    },
                    "createdAt": now,
                },
            )
        result = {
            "resultId": result_id,
            "runId": run_id,
            "outcome": "passed",
            "loopsUsed": 0,
            "loopCap": 2,
            "composition": "done",
            "composedAssetIds": asset_ids,
            "approval": "pending_approval",
            "replay": kind == "campaign_replay",
        }
        await self.repo.put_doc(
            ctx, {**result, "id": result_id, "type": "campaign_result", "createdAt": now}
        )
        created = await self.service.create_for_result(ctx, result, {"models": []})
        return {
            "runId": run_id,
            "resultId": result_id,
            "approvalId": approval_id_for(result_id),
            "assetIds": dict(zip(channels, asset_ids, strict=True)),
            "request": created,
        }

    async def view(self, tenant_id: str, approval_id: str) -> dict[str, Any]:
        return await self.service.get(self.ctx(tenant_id), approval_id)


@pytest.fixture
async def aenv() -> AsyncIterator[ApprovalEnv]:
    repo = MemCampaignRepository()
    env = await build_env(campaign_repo=repo)
    yield ApprovalEnv(env=env, repo=repo)
    await env.services.runs.shutdown()


async def approve(aenv: ApprovalEnv, seeded: dict[str, Any], tenant_id: str = TENANT_A) -> dict:
    view = await aenv.view(tenant_id, seeded["approvalId"])
    return await aenv.service.decide(
        aenv.ctx(tenant_id, view["runStartedBy"]),
        seeded["approvalId"],
        {
            "action": "approve_by_export",
            "method": "zip",
            "etag": view["etag"],
            "round": view["round"],
        },
    )
