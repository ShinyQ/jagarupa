"""Cross-tenant harness for the 011 tools and campaign library (T028, research R20).

Two fixture tenants (A and B from `tests.conftest`) each own a finished campaign run, a composed
asset, a final gate verdict and approved campaign assets (composed and base). The recording test
doubles for the record store and the search index assert the tenant on every call and keep a log
of the tenant filters they saw. Not a runtime mock mode: doubles live only in tests.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

from app.campaign_library.search import CampaignHit, CampaignSearchQuery
from app.core.errors import JrError
from app.db.errors import Conflict, PreconditionFailed
from app.mcp_client.token_issuer import TenantTokenIssuer
from tests.conftest import TENANT_A, TENANT_B, build_env, make_settings

MCP_OID = "00000000-0000-0000-0000-0000000000mc"
MCP_TOKEN = "trusted-mcp-token"
WEB_TOKEN = "trusted-web-token"
KID = "https://kv-jr-test.vault.azure.net/keys/mcp-tenant-context-signer/v1"

FIXTURES: dict[str, dict[str, str]] = {
    TENANT_A: {
        "run": "r-01JRUNAAAAAAAAAAAAAAAA01",
        "composed": "ca-01JCOMPAAAAAAAAAAAAAA01",
        "verdict": "gv-a-final",
        "campaign": "cr-01JCAMPAAAAAAAAAAAAAA01",
        "snapshot": "cbs-a",
        "approved_composed": "la-01JAPPCAAAAAAAAAAAAAA01",
        "approved_base": "la-01JAPPBAAAAAAAAAAAAAA01",
        "brand": "brand-a",
        "sku": "sku-01JSKUAAAAAAAAAAAAAAA01",
    },
    TENANT_B: {
        "run": "r-01JRUNBBBBBBBBBBBBBBBB01",
        "composed": "ca-01JCOMPBBBBBBBBBBBBBB01",
        "verdict": "gv-b-final",
        "campaign": "cr-01JCAMPBBBBBBBBBBBBBB01",
        "snapshot": "cbs-b",
        "approved_composed": "la-01JAPPCBBBBBBBBBBBBBB01",
        "approved_base": "la-01JAPPBBBBBBBBBBBBBBB01",
        "brand": "brand-b",
        "sku": "sku-01JSKUBBBBBBBBBBBBBBB01",
    },
}


class TwoIdentityVerifier:
    """Web identity for `WEB_TOKEN`, MCP identity (`id-jr-mcp`) for `MCP_TOKEN`."""

    def verify(self, token: str) -> dict[str, Any]:
        if token == WEB_TOKEN:
            return {"oid": "00000000-0000-0000-0000-00000000web1"}
        if token == MCP_TOKEN:
            return {"oid": MCP_OID}
        raise JrError("UNAUTHENTICATED")


class LocalSigner:
    """EC P-256 signer standing in for the Key Vault key (tests only)."""

    def __init__(self, kid: str = KID) -> None:
        self.private = ec.generate_private_key(ec.SECP256R1())
        self.kid = kid

    async def key_id(self) -> str:
        return self.kid

    async def sign(self, digest: bytes) -> bytes:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric.utils import (
            Prehashed,
            decode_dss_signature,
        )

        der = self.private.sign(digest, ec.ECDSA(Prehashed(hashes.SHA256())))
        r, s = decode_dss_signature(der)
        return r.to_bytes(32, "big") + s.to_bytes(32, "big")


class StaticKeys:
    def __init__(self, signer: LocalSigner) -> None:
        self.keys = {signer.kid: signer.private.public_key()}

    async def get(self, kid: str) -> Any:
        return self.keys.get(kid)


def forge_token(signer: LocalSigner, **claims: Any) -> str:
    """Hand-built token for negative cases (wrong audience, class, lifetime...)."""
    import time

    now = int(time.time())
    body = {
        "iss": "jr-api",
        "aud": "jr-mcp",
        "cls": "workflow",
        "tid": TENANT_A,
        "iat": now,
        "nbf": now,
        "exp": now + 300,
        "jti": "x",
    }
    body.update(claims)
    header = {"alg": "ES256", "kid": signer.kid, "typ": "jr-tct+jwt"}
    return jwt.encode(body, signer.private, algorithm="ES256", headers=header)


@dataclass
class MemCampaignLibraryRepository:
    """Records keyed by (tenant, id); every call records the tenant it was keyed with."""

    runs: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    assets: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    etags: dict[tuple[str, str], int] = field(default_factory=dict)
    tenants_seen: list[str] = field(default_factory=list)

    def _seen(self, ctx: Any) -> str:
        self.tenants_seen.append(ctx.tenant_id)
        return ctx.tenant_id

    async def get_run_doc(self, ctx, doc_id: str, doc_type: str):
        doc = self.runs.get((self._seen(ctx), doc_id))
        return copy.deepcopy(doc) if doc and doc.get("type") == doc_type else None

    async def list_run_docs(self, ctx, run_id: str, doc_type: str):
        tenant = self._seen(ctx)
        return [
            copy.deepcopy(d)
            for (t, _), d in self.runs.items()
            if t == tenant and d.get("type") == doc_type and d.get("runId") == run_id
        ]

    async def get_final_asset(self, ctx, final_id: str):
        key = (self._seen(ctx), final_id)
        doc = self.assets.get(key)
        if doc is None or doc.get("type") != "final_asset":
            return None
        return copy.deepcopy(doc), str(self.etags.get(key, 0))

    async def put_final_asset(self, ctx, doc, etag):
        key = (self._seen(ctx), doc["id"])
        assert doc.get("tenantId") in (None, ctx.tenant_id)
        if etag is None and key in self.assets:
            raise Conflict(doc["id"])
        if etag is not None and str(self.etags.get(key, 0)) != etag:
            raise PreconditionFailed(doc["id"])
        self.assets[key] = {**copy.deepcopy(doc), "tenantId": ctx.tenant_id, "type": "final_asset"}
        self.etags[key] = self.etags.get(key, 0) + 1
        return str(self.etags[key])

    async def list_final_assets(self, ctx, *, run_id=None):
        tenant = self._seen(ctx)
        return [
            copy.deepcopy(d)
            for (t, _), d in self.assets.items()
            if t == tenant
            and d.get("type") == "final_asset"
            and (run_id is None or d.get("runId") == run_id)
        ]

    async def list_approved(self, ctx, *, campaign_id=None, asset_ids=None, brand_id=None):
        tenant = self._seen(ctx)
        out = []
        for (t, _), d in self.assets.items():
            if t != tenant or d.get("kind") != "approved_campaign" or d.get("status") == "deleted":
                continue
            if campaign_id and d.get("campaignId") != campaign_id:
                continue
            if brand_id and d.get("brandId") != brand_id:
                continue
            if asset_ids is not None and d["id"] not in asset_ids:
                continue
            out.append(copy.deepcopy(d))
        return out

    async def put_approved(self, ctx, doc):
        self.assets[(self._seen(ctx), doc["id"])] = {
            **copy.deepcopy(doc),
            "tenantId": ctx.tenant_id,
            "type": "library_asset",
            "kind": "approved_campaign",
        }


@dataclass
class RecordingSearchIndex:
    """Search double: asserts the tenant filter on every query and returns fixture rows of the
    tenant only. `filters` keeps every filter string for isolation assertions."""

    entries: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    filters: list[str] = field(default_factory=list)
    upserts: list[dict[str, Any]] = field(default_factory=list)
    fail: bool = False

    async def query(self, ctx, query: CampaignSearchQuery):
        assert query.tenant_id == ctx.tenant_id
        assert query.filter.startswith(f"tenantId eq '{ctx.tenant_id}'")
        self.filters.append(query.filter)
        if self.fail:
            raise JrError("SEARCH_UNAVAILABLE")
        hits = []
        for (tenant, entry_id), entry in self.entries.items():
            if tenant != ctx.tenant_id or entry["kind"] not in query.kinds:
                continue
            if entry_id in query.exclude_ids:
                continue
            if any(entry.get(k) != v for k, v in query.equals.items()):
                continue
            hits.append(CampaignHit(entry_id, entry.get("score", 0.8), dict(entry)))
        return hits[: query.top]

    async def vectors(self, ctx, asset_id: str):
        query = CampaignSearchQuery(
            ctx, kinds=("approved_campaign", "final", "library"), ids=[asset_id], top=1
        )
        self.filters.append(query.filter)
        entry = self.entries.get((ctx.tenant_id, asset_id))
        if entry is None:
            return None
        return dict(entry), [0.1, 0.2], [0.3, 0.4]

    async def upsert(self, ctx, docs):
        for doc in docs:
            assert doc["tenantId"] == ctx.tenant_id
            self.upserts.append(doc)
            self.entries[(ctx.tenant_id, doc["id"])] = {**doc}

    async def delete(self, ctx, ids):
        for i in ids:
            self.entries.pop((ctx.tenant_id, i), None)


def seed(repo: MemCampaignLibraryRepository, search: RecordingSearchIndex) -> None:
    for tenant, ids in FIXTURES.items():
        run = ids["run"]
        repo.runs[(tenant, run)] = {
            "id": run,
            "type": "run",
            "tenantId": tenant,
            "kind": "campaign",
            "input": {
                "goal": "promo",
                "occasion": "payday",
                "productSkuClusterId": ids["sku"],
                "presetId": "auto",
                "channels": ["shopee_main"],
            },
            "campaign": {"brandSnapshotId": ids["snapshot"]},
        }
        repo.runs[(tenant, ids["snapshot"])] = {
            "id": ids["snapshot"],
            "type": "campaign_brand_snapshot",
            "tenantId": tenant,
            "runId": run,
            "brandId": ids["brand"],
            "product": {"name": "Keripik Pedas"},
        }
        repo.runs[(tenant, ids["campaign"])] = {
            "id": ids["campaign"],
            "type": "campaign_result",
            "tenantId": tenant,
            "runId": run,
        }
        repo.runs[(tenant, ids["composed"])] = {
            "id": ids["composed"],
            "type": "composed_asset",
            "tenantId": tenant,
            "runId": run,
            "candidateId": "cand-01JCANDXXXXXXXXXXXXXX01",
            "channelId": "shopee_main",
            "status": "composed",
            "file": {"ref": "x.jpg", "contentHash": "h1", "width": 1080, "height": 1080},
            "lineage": {"presetId": "warm_kitchen"},
            "finalVerdictRef": ids["verdict"],
        }
        repo.runs[(tenant, ids["verdict"])] = {
            "id": ids["verdict"],
            "type": "guardian_verdict",
            "tenantId": tenant,
            "runId": run,
            "verdict": {"verdict": "pass", "score": 88, "slopScore": 12, "findings": []},
        }
        common = {
            "tenantId": tenant,
            "type": "library_asset",
            "kind": "approved_campaign",
            "status": "ready",
            "campaignId": ids["campaign"],
            "runId": run,
            "candidateId": "cand-01JCANDXXXXXXXXXXXXXX01",
            "composedAssetId": ids["composed"],
            "channelId": "shopee_main",
            "occasion": "payday",
            "goal": "promo",
            "brandId": ids["brand"],
            "presetId": "warm_kitchen",
            "skuClusterId": ids["sku"],
            "productName": "Keripik Pedas",
            "approvedAt": "2026-09-20T03:00:00Z",
            "finalScore": 88.0,
            "description": {"captionId": "Keripik di meja", "captionEn": "Chips on a table"},
        }
        for role in ("composed", "base"):
            asset_id = ids[f"approved_{role}"]
            repo.assets[(tenant, asset_id)] = {
                **copy.deepcopy(common),
                "id": asset_id,
                "approvedRole": role,
                "files": {
                    "working": {
                        "container": "library",
                        "blob": f"{tenant}/library/{asset_id}/working.jpg",
                        "mime": "image/jpeg",
                        "width": 1080,
                        "height": 1350,
                    }
                },
            }
            search.entries[(tenant, asset_id)] = {
                "kind": "approved_campaign",
                "approvedRole": role,
                "campaignId": ids["campaign"],
                "composedAssetId": ids["composed"],
                "channelId": "shopee_main",
                "occasion": "payday",
                "skuClusterId": ids["sku"],
                "brandId": ids["brand"],
                "presetId": "warm_kitchen",
                "score": 0.9,
            }
        # A second approved campaign so "similar" has something besides the source.
        other_c = ids["approved_composed"][:-2] + "02"
        other_b = ids["approved_base"][:-2] + "02"
        for asset_id, role in ((other_c, "composed"), (other_b, "base")):
            repo.assets[(tenant, asset_id)] = {
                **copy.deepcopy(repo.assets[(tenant, ids[f"approved_{role}"])]),
                "id": asset_id,
                "campaignId": ids["campaign"][:-2] + "02",
                "composedAssetId": ids["composed"][:-2] + "02",
                "approvedAt": "2026-09-25T03:00:00Z",
            }
            search.entries[(tenant, asset_id)] = {
                **search.entries[(tenant, ids[f"approved_{role}"])],
                "campaignId": ids["campaign"][:-2] + "02",
                "composedAssetId": ids["composed"][:-2] + "02",
            }


@dataclass
class ToolEnv:
    env: Any
    repo: MemCampaignLibraryRepository
    search: RecordingSearchIndex
    signer: LocalSigner
    issuer: TenantTokenIssuer

    async def token(self, tenant_id: str, run_id: str | None = None) -> str:
        return await self.issuer.token(self.env.ctx(tenant_id), run_id)

    async def tool(
        self,
        name: str,
        body: dict[str, Any],
        *,
        tenant: str = TENANT_A,
        caller_class: str = "workflow",
        token_tenant: str | None = None,
        run_id: str | None = None,
        bearer: str = MCP_TOKEN,
        send_token: bool | None = None,
    ):
        headers = {
            "Authorization": f"Bearer {bearer}",
            "X-JR-Tool-Tenant": tenant,
            "X-JR-Tool-Caller-Class": caller_class,
        }
        if send_token if send_token is not None else caller_class == "workflow":
            headers["X-JR-Tenant-Context"] = await self.token(token_tenant or tenant, run_id)
        if run_id:
            headers["X-JR-Run-Id"] = run_id
        async with self.env.client_for(token=None) as client:
            return await client.post(f"/internal/v1/tools/{name}", json=body, headers=headers)


async def build_tool_env(**settings_overrides: Any) -> ToolEnv:
    repo = MemCampaignLibraryRepository()
    search = RecordingSearchIndex()
    seed(repo, search)
    signer = LocalSigner()
    settings = make_settings(api_tool_caller_oids=MCP_OID, **settings_overrides)
    env = await build_env(
        settings,
        caller_verifier=TwoIdentityVerifier(),
        campaign_library_repo=repo,
        campaign_search=search,
        mcp_public_keys=StaticKeys(signer),
    )
    return ToolEnv(
        env=env, repo=repo, search=search, signer=signer, issuer=TenantTokenIssuer(signer)
    )
