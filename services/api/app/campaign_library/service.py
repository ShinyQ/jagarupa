"""Campaign library service (feature 011): the one implementation behind the MCP tools
`find_similar_assets` and `list_campaigns`, the seller "Kampanye" screens, "Mirip ini", style
memory and pin validation (FR-015 to FR-018, FR-035 to FR-043).

Tenant scope comes only from the `TenantContext` (session or MCP `ToolContext`); records are read
through tenant-keyed repositories and the tenant-filtered query builder, so another tenant's id
behaves exactly like a missing id.
"""

from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.campaign_library.config import CampaignLibraryConfig
from app.campaign_library.labels import aspect_ratio, campaign_label, sanitize_text
from app.campaign_library.search import CampaignHit, CampaignSearchQuery
from app.core.errors import JrError
from app.guardian.repository import latest_final_verdict

if TYPE_CHECKING:
    from app.campaign_library.final_assets import FinalAssetService
    from app.campaign_library.ports import CampaignLibraryRepository
    from app.campaign_library.search import CampaignSearchIndex
    from app.library.ports import LibraryBlobStore
    from app.library.service import LibraryService
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

EMPTY_SIMILAR = {"results": [], "droppedForSafety": 0, "errorCode": ""}


class ToolError(Exception):
    """Tool-level outcome with a frozen `errorCode` (returned as 200 with the output schema)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _encode_cursor(approved_at: str, campaign_id: str) -> str:
    raw = json.dumps([approved_at, campaign_id], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode_cursor(cursor: str) -> tuple[str, str] | None:
    if not cursor:
        return None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.urlsafe_b64decode(padded.encode()))
        if isinstance(value, list) and len(value) == 2 and all(isinstance(v, str) for v in value):
            return value[0], value[1]
    except (ValueError, TypeError):
        pass
    raise ToolError("BAD_ARGS")


def _file(record: dict[str, Any], name: str) -> dict[str, Any] | None:
    ref = (record.get("files") or {}).get(name)
    return ref if isinstance(ref, dict) and ref.get("blob") else None


def _dims(record: dict[str, Any]) -> tuple[int, int]:
    ref = _file(record, "working") or _file(record, "thumb") or {}
    return int(ref.get("width") or record.get("width") or 0), int(
        ref.get("height") or record.get("height") or 0
    )


def _captions(record: dict[str, Any]) -> tuple[str, str]:
    desc = record.get("description") or {}
    return sanitize_text(desc.get("captionId"), 300), sanitize_text(desc.get("captionEn"), 300)


@dataclass
class Campaign:
    campaign_id: str
    run_id: str
    brand_id: str
    goal: str
    occasion: str
    sku_id: str
    product_name: str
    label: str
    channel_ids: list[str]
    approved_at: str
    best_score: float
    cover: dict[str, Any]
    assets: list[dict[str, Any]]
    bases: dict[str, dict[str, Any]]

    def card(self) -> dict[str, Any]:
        return {
            "campaignId": self.campaign_id,
            "runId": self.run_id,
            "label": self.label,
            "goal": self.goal,
            "occasion": self.occasion,
            "skuId": self.sku_id,
            "productName": self.product_name,
            "channelIds": self.channel_ids[:20],
            "approvedAssetCount": max(1, min(50, len(self.assets))),
            "approvedAt": self.approved_at,
            "bestFinalScore": round(max(0.0, min(100.0, self.best_score)), 2),
            "coverAssetId": self.cover.get("id", ""),
        }


def group_campaigns(records: list[dict[str, Any]], goals: tuple[str, ...]) -> list[Campaign]:
    """Read model (data-model section 4): approved campaigns with at least one composed asset."""
    by_campaign: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        cid = record.get("campaignId")
        if cid and record.get("status") != "deleted":
            by_campaign.setdefault(cid, []).append(record)
    campaigns: list[Campaign] = []
    for cid, group in by_campaign.items():
        composed = [r for r in group if r.get("approvedRole") == "composed"]
        if not composed:
            continue
        composed.sort(key=lambda r: (-(float(r.get("finalScore") or 0)), r.get("id", "")))
        bases = {
            str(r.get("composedAssetId") or r.get("candidateId") or r["id"]): r
            for r in group
            if r.get("approvedRole") == "base"
        }
        first = composed[0]
        goal = first.get("goal") if first.get("goal") in goals else goals[0]
        product = sanitize_text(first.get("productName"), 80)
        label = sanitize_text(first.get("campaignLabel"), 120) or campaign_label(
            product, first.get("occasion"), goal
        )
        campaigns.append(
            Campaign(
                campaign_id=cid,
                run_id=str(first.get("runId") or ""),
                brand_id=str(first.get("brandId") or ""),
                goal=goal,
                occasion=str(first.get("occasion") or ""),
                sku_id=str(first.get("skuClusterId") or ""),
                product_name=product,
                label=label,
                channel_ids=sorted(
                    {str(r.get("channelId")) for r in composed if r.get("channelId")}
                ),
                approved_at=max(str(r.get("approvedAt") or "") for r in composed),
                best_score=float(first.get("finalScore") or 0),
                cover=first,
                assets=composed,
                bases=bases,
            )
        )
    campaigns.sort(key=lambda c: (c.approved_at, c.campaign_id), reverse=True)
    return campaigns


class CampaignLibraryService:
    def __init__(
        self,
        repo: CampaignLibraryRepository,
        search: CampaignSearchIndex | None,
        config: CampaignLibraryConfig,
        *,
        library: LibraryService | None = None,
        blobs: LibraryBlobStore | None = None,
        final_assets: FinalAssetService | None = None,
    ) -> None:
        self.repo = repo
        self.search = search
        self.config = config
        self.library = library
        self.blobs = blobs
        self.final_assets = final_assets

    # list_campaigns ------------------------------------------------------------------------

    async def campaigns(
        self,
        ctx: TenantContext,
        *,
        channel_id: str = "",
        occasion: str = "",
        sku_id: str = "",
        approved_from: str = "",
        approved_to: str = "",
        search: str = "",
    ) -> list[Campaign]:
        records = await self.repo.list_approved(ctx)
        needle = sanitize_text(search, 100).lower()
        out = []
        for campaign in group_campaigns(records, self.config.goals):
            if channel_id and channel_id not in campaign.channel_ids:
                continue
            if occasion and campaign.occasion != occasion:
                continue
            if sku_id and campaign.sku_id != sku_id:
                continue
            day = campaign.approved_at[:10]
            if approved_from and day < approved_from:
                continue
            if approved_to and day > approved_to:
                continue
            if needle and needle not in f"{campaign.product_name} {campaign.label}".lower():
                continue
            out.append(campaign)
        return out

    async def list_campaigns(
        self, ctx: TenantContext, args: dict[str, Any]
    ) -> tuple[list[Campaign], str, int]:
        limit = max(1, min(int(args.get("limit") or self.config.list_limit_default), 50))
        after = _decode_cursor(str(args.get("cursor") or ""))
        matched = await self.campaigns(
            ctx,
            channel_id=str(args.get("channelId") or ""),
            occasion=str(args.get("occasion") or ""),
            sku_id=str(args.get("skuId") or ""),
            approved_from=str(args.get("approvedFrom") or ""),
            approved_to=str(args.get("approvedTo") or ""),
            search=str(args.get("search") or ""),
        )
        page = [c for c in matched if after is None or (c.approved_at, c.campaign_id) < after]
        items = page[:limit]
        next_cursor = (
            _encode_cursor(items[-1].approved_at, items[-1].campaign_id)
            if len(page) > limit
            else ""
        )
        return items, next_cursor, min(len(matched), self.config.count_cap)

    async def list_campaigns_tool(self, ctx: TenantContext, args: dict[str, Any]) -> dict[str, Any]:
        items, cursor, _ = await self.list_campaigns(ctx, args)
        return {
            "campaigns": [c.card() for c in items],
            "nextCursor": cursor,
            "droppedForSafety": 0,
            "errorCode": "",
        }

    async def get_campaign(self, ctx: TenantContext, campaign_id: str) -> Campaign:
        records = await self.repo.list_approved(ctx, campaign_id=campaign_id)
        campaigns = group_campaigns(records, self.config.goals)
        if not campaigns:
            raise JrError("CAMPAIGN_LIBRARY_NOT_FOUND")
        return campaigns[0]

    # find_similar_assets --------------------------------------------------------------------

    async def find_similar(
        self, ctx: TenantContext, args: dict[str, Any], *, brand_id: str | None = None
    ) -> dict[str, Any]:
        """Tool output of `find_similar_assets`; raises `ToolError` for tool error codes."""
        query_text = str(args.get("queryText") or "").strip()
        asset_id = str(args.get("assetId") or "").strip()
        if bool(query_text) == bool(asset_id):
            raise ToolError("BAD_ARGS")
        scope = args.get("scope") or "approved"
        top_k = max(1, min(int(args.get("topK") or 5), self.config.similar_top_k_max))
        filters = {
            "channelId": str(args.get("channelId") or ""),
            "occasion": str(args.get("occasion") or ""),
            "skuClusterId": str(args.get("skuId") or ""),
        }
        exclude_campaign = str(args.get("excludeCampaignId") or "") or None
        if scope == "library":
            return await self._similar_library(ctx, query_text, asset_id, top_k, filters)
        if scope not in ("approved", "saved"):
            raise ToolError("BAD_ARGS")
        if self.search is None:
            raise ToolError("SEARCH_UNAVAILABLE")
        kind = "approved_campaign" if scope == "approved" else "final"
        equals = dict(filters)
        if kind == "approved_campaign":
            equals["approvedRole"] = "composed"
        if brand_id:
            equals["brandId"] = brand_id
        source: dict[str, Any] = {}
        image_vector = text_vector = None
        exclude: list[str] = []
        if asset_id:
            try:
                found = await self.search.vectors(ctx, asset_id)
            except JrError as exc:
                raise ToolError("SEARCH_UNAVAILABLE") from exc
            if found is None:
                raise ToolError("ASSET_NOT_FOUND")
            source, image_vector, text_vector = found
            exclude.append(asset_id)
            if not image_vector and not text_vector:
                query_text = sanitize_text(
                    " ".join(
                        str(source.get(k) or "") for k in ("captionId", "captionEn", "occasion")
                    ),
                    1000,
                )
                if not query_text:
                    return dict(EMPTY_SIMILAR)
        try:
            query = CampaignSearchQuery(
                ctx,
                kinds=(kind,),
                search_text=query_text or None,
                vector_text=query_text or None,
                image_vector=image_vector,
                text_vector=text_vector,
                equals=equals,
                exclude_ids=exclude,
                exclude_campaign=exclude_campaign,
                top=top_k * 2,
                semantic=bool(query_text),
            )
        except ValueError as exc:
            raise ToolError("BAD_ARGS") from exc
        try:
            hits = await self.search.query(ctx, query)
        except JrError as exc:
            raise ToolError("SEARCH_UNAVAILABLE") from exc
        if kind == "approved_campaign":
            results = await self._approved_results(ctx, hits, source, filters, image_vector, top_k)
        else:
            results = await self._saved_results(ctx, hits, source, filters, image_vector, top_k)
        return {"results": results, "droppedForSafety": 0, "errorCode": ""}

    def _reasons(
        self,
        hit_fields: dict[str, Any],
        source: dict[str, Any],
        filters: dict[str, str],
        score: float,
        *,
        visual: bool,
    ) -> list[str]:
        reasons: list[str] = []
        sku = filters.get("skuClusterId") or source.get("skuClusterId")
        if sku and hit_fields.get("skuClusterId") == sku:
            reasons.append("same_product")
        channel = filters.get("channelId") or source.get("channelId")
        if channel and hit_fields.get("channelId") == channel:
            reasons.append("same_channel")
        occasion = filters.get("occasion") or source.get("occasion")
        if occasion and occasion != "none" and hit_fields.get("occasion") == occasion:
            reasons.append("same_occasion")
        if score >= self.config.reason_score_min:
            reasons.append("visual_match" if visual else "text_match")
        preset = source.get("presetId")
        if preset and hit_fields.get("presetId") == preset:
            reasons.append("same_preset")
        allowed = set(self.config.reason_codes) or set(reasons)
        return [r for r in reasons if r in allowed][:6]

    async def _approved_results(
        self,
        ctx: TenantContext,
        hits: list[CampaignHit],
        source: dict[str, Any],
        filters: dict[str, str],
        image_vector: list[float] | None,
        top_k: int,
    ) -> list[dict[str, Any]]:
        ids = [h.asset_id for h in hits]
        records = {r["id"]: r for r in await self.repo.list_approved(ctx, asset_ids=ids)}
        source_composed = source.get("composedAssetId")
        out = []
        for hit in hits:
            record = records.get(hit.asset_id)
            if record is None or record.get("approvedRole") != "composed":
                continue
            if source_composed and record.get("composedAssetId") == source_composed:
                continue
            cap_id, cap_en = _captions(record)
            w, h = _dims(record)
            out.append(
                {
                    "assetId": record["id"],
                    "kind": "approved_campaign",
                    "role": "composed",
                    "campaignId": str(record.get("campaignId") or ""),
                    "channelId": str(record.get("channelId") or ""),
                    "occasion": str(record.get("occasion") or ""),
                    "skuId": str(record.get("skuClusterId") or ""),
                    "aspectRatio": aspect_ratio(w, h),
                    "approvedAt": str(record.get("approvedAt") or "")[:30],
                    "score": hit.score,
                    "reasons": self._reasons(
                        record, source, filters, hit.score, visual=image_vector is not None
                    ),
                    "captionId": cap_id,
                    "captionEn": cap_en,
                }
            )
            if len(out) >= top_k:
                break
        return out

    async def _saved_results(
        self,
        ctx: TenantContext,
        hits: list[CampaignHit],
        source: dict[str, Any],
        filters: dict[str, str],
        image_vector: list[float] | None,
        top_k: int,
    ) -> list[dict[str, Any]]:
        out = []
        for hit in hits:
            found = await self.repo.get_final_asset(ctx, hit.asset_id)
            if found is None:
                continue
            doc = found[0]
            out.append(
                {
                    "assetId": doc["id"],
                    "kind": "final",
                    "role": "none",
                    "campaignId": str(doc.get("campaignId") or ""),
                    "channelId": str(doc.get("channelId") or ""),
                    "occasion": str(doc.get("occasion") or ""),
                    "skuId": str(doc.get("skuClusterId") or ""),
                    "aspectRatio": "",
                    "approvedAt": "",
                    "score": hit.score,
                    "reasons": self._reasons(
                        doc, source, filters, hit.score, visual=image_vector is not None
                    ),
                    "captionId": "",
                    "captionEn": "",
                }
            )
            if len(out) >= top_k:
                break
        return out

    async def _similar_library(
        self,
        ctx: TenantContext,
        query_text: str,
        asset_id: str,
        top_k: int,
        filters: dict[str, str],
    ) -> dict[str, Any]:
        if self.library is None:
            raise ToolError("SEARCH_UNAVAILABLE")
        if asset_id and not asset_id.startswith("la-"):
            raise ToolError("ASSET_NOT_FOUND")
        try:
            found = await self.library.find_similar(
                ctx,
                asset_id=asset_id or None,
                text=query_text or None,
                categories=None,
                composition_eligible=True,
                limit=top_k * 2,
            )
        except JrError as exc:
            if exc.code in ("NOT_FOUND", "LIBRARY_ASSET_UNAVAILABLE"):
                raise ToolError("ASSET_NOT_FOUND") from exc
            if exc.code == "VALIDATION_ERROR":
                raise ToolError("BAD_ARGS") from exc
            raise ToolError("SEARCH_UNAVAILABLE") from exc
        ids = [s.id for s in found.items if s.category != "logo"]
        records = {a.id: a for a, _ in await self.library.repo.get_assets(ctx, ids)}
        out = []
        for item in found.items:
            asset = records.get(item.id)
            if asset is None or asset.tenantId != ctx.tenant_id or not asset.composition_eligible:
                continue
            if filters["skuClusterId"] and asset.skuClusterId != filters["skuClusterId"]:
                continue
            desc = asset.description
            score = max(0.0, min(1.0, float(item.score or 0.0)))
            working = asset.files.working
            reasons = []
            if filters["skuClusterId"] and asset.skuClusterId == filters["skuClusterId"]:
                reasons.append("same_product")
            if score >= self.config.reason_score_min:
                reasons.append("visual_match" if found.mode == "hybrid" else "text_match")
            out.append(
                {
                    "assetId": asset.id,
                    "kind": "library",
                    "role": "none",
                    "campaignId": "",
                    "channelId": "",
                    "occasion": "",
                    "skuId": asset.skuClusterId or "",
                    "aspectRatio": aspect_ratio(
                        working.width if working else 0, working.height if working else 0
                    ),
                    "approvedAt": "",
                    "score": round(score, 4),
                    "reasons": reasons,
                    "captionId": sanitize_text(desc.captionId if desc else "", 300),
                    "captionEn": sanitize_text(desc.captionEn if desc else "", 300),
                }
            )
            if len(out) >= top_k:
                break
        return {"results": out, "droppedForSafety": 0, "errorCode": ""}

    # Style references (FR-041 to FR-043) ------------------------------------------------------

    async def base_for(self, ctx: TenantContext, record: dict[str, Any]) -> dict[str, Any] | None:
        """Map an approved campaign asset to its `base` sibling (never a composed image)."""
        if record.get("approvedRole") == "base":
            return record
        siblings = await self.repo.list_approved(ctx, campaign_id=record.get("campaignId"))
        key_composed = record.get("composedAssetId")
        key_candidate = record.get("candidateId")
        for sibling in siblings:
            if sibling.get("approvedRole") != "base":
                continue
            if (key_composed and sibling.get("composedAssetId") == key_composed) or (
                key_candidate and sibling.get("candidateId") == key_candidate
            ):
                return sibling
        return None

    async def validate_pins(
        self, ctx: TenantContext, pinned: list[str], brand_id: str | None
    ) -> list[dict[str, Any]]:
        """Admission check: each pin is an approved campaign asset of the tenant and brand,
        mapped to its base image. Raises `STYLE_REF_LIMIT` or `STYLE_REF_NOT_ELIGIBLE`."""
        max_refs = self.config.style_memory.max_refs
        if len(pinned) > max_refs:
            raise JrError("STYLE_REF_LIMIT", details={"max": max_refs})
        records = {r["id"]: r for r in await self.repo.list_approved(ctx, asset_ids=list(pinned))}
        out: list[dict[str, Any]] = []
        for asset_id in pinned:
            record = records.get(asset_id)
            if record is None:
                raise JrError(
                    "STYLE_REF_NOT_ELIGIBLE", details={"assetId": asset_id, "reason": "not_found"}
                )
            if brand_id and record.get("brandId") and record.get("brandId") != brand_id:
                raise JrError(
                    "STYLE_REF_NOT_ELIGIBLE",
                    details={"assetId": asset_id, "reason": "other_brand"},
                )
            if not record.get("approvedAt"):
                raise JrError(
                    "STYLE_REF_NOT_ELIGIBLE",
                    details={"assetId": asset_id, "reason": "not_approved"},
                )
            base = await self.base_for(ctx, record)
            if base is None or base.get("status") == "deleted" or not _file(base, "working"):
                raise JrError(
                    "STYLE_REF_NOT_ELIGIBLE", details={"assetId": asset_id, "reason": "deleted"}
                )
            if base["id"] not in {o["assetId"] for o in out}:
                out.append(
                    {
                        "assetId": base["id"],
                        "campaignId": str(base.get("campaignId") or ""),
                        "source": "pinned",
                        "pinnedId": asset_id,
                    }
                )
        return out

    async def records(self, ctx: TenantContext, asset_ids: list[str]) -> dict[str, dict]:
        return {r["id"]: r for r in await self.repo.list_approved(ctx, asset_ids=asset_ids)}

    async def read_link(self, ctx: TenantContext, record: dict[str, Any], name: str) -> str:
        """001 per-blob read link (at most 15 minutes) for a record's file, or ''."""
        if self.blobs is None:
            return ""
        ref = _file(record, name) or _file(record, "working")
        if ref is None:
            return ""
        from app.library.models import FileRef

        try:
            return await self.blobs.read_link(ctx, FileRef.model_validate(ref))
        except (JrError, ValueError):
            return ""

    # 010 integration (T039, T052) -------------------------------------------------------------

    async def campaign_fields(
        self, ctx: TenantContext, composed_asset_id: str, role: str, approved_at: str
    ) -> dict[str, Any]:
        """Additive fields 010 `library.add_approved` writes on both `approved_campaign`
        entries (record and search document), derived from the tenant's records."""
        if role not in ("composed", "base"):
            raise ValueError("role must be composed or base")
        composed = await self.repo.get_run_doc(ctx, composed_asset_id, "composed_asset")
        if composed is None:
            raise JrError("CAMPAIGN_LIBRARY_NOT_FOUND")
        run_id = str(composed.get("runId") or "")
        run = await self.repo.get_run_doc(ctx, run_id, "run") or {}
        brief = run.get("input") or {}
        results = await self.repo.list_run_docs(ctx, run_id, "campaign_result")
        snapshot_id = (run.get("campaign") or {}).get("brandSnapshotId")
        snapshot = (
            await self.repo.get_run_doc(ctx, snapshot_id, "campaign_brand_snapshot")
            if snapshot_id
            else None
        ) or {}
        verdict = latest_final_verdict(
            await self.repo.list_run_docs(ctx, run_id, "guardian_verdict"), composed
        )
        score = ((verdict or {}).get("verdict") or {}).get("score")
        final_score = float(score or 0) if not isinstance(score, dict) else 0.0
        product = snapshot.get("product") or {}
        product_name = product.get("name") or product.get("productName")
        fields = {
            "kind": "approved_campaign",
            "approvedRole": role,
            "campaignId": results[0]["id"] if results else "",
            "runId": run_id,
            "candidateId": composed.get("candidateId") or "",
            "channelId": composed.get("channelId") or "",
            "occasion": brief.get("occasion") or "",
            "goal": brief.get("goal") or "",
            "brandId": str(snapshot.get("brandId") or ""),
            "presetId": (composed.get("lineage") or {}).get("presetId")
            or brief.get("presetId")
            or "",
            "approvedAt": approved_at,
            "finalScore": final_score,
            "approvalState": "approved",
            "productName": sanitize_text(product_name, 80) or None,
            "campaignLabel": campaign_label(
                product_name,
                brief.get("occasion"),
                brief.get("goal"),
            ),
        }
        if role == "composed":
            fields["composedAssetId"] = composed_asset_id
        else:
            fields["composedAssetId"] = composed_asset_id
        return fields

    async def reconcile(self, ctx: TenantContext) -> int:
        """T040, FR-047: repair the tenant's `final` and `approved_campaign` index entries from
        the primary records (re-push `indexed: false` finals, drop deleted approved entries)."""
        if self.search is None:
            return 0
        from app.campaign_library.final_assets import index_document
        from app.core.ids import iso

        repaired = 0
        for doc in await self.repo.list_final_assets(ctx):
            if doc.get("indexed"):
                continue
            await self.search.upsert(ctx, [index_document(doc)])
            found = await self.repo.get_final_asset(ctx, doc["id"])
            if found is not None:
                await self.repo.put_final_asset(
                    ctx, {**found[0], "indexed": True, "indexedAt": iso()}, found[1]
                )
            repaired += 1
        records = await self.repo.list_approved(ctx)
        docs = [approved_index_document(r) for r in records if r.get("campaignId")]
        if docs:
            await self.search.upsert(ctx, docs)
            repaired += len(docs)
        return repaired

    async def on_decision(
        self, ctx: TenantContext, composed_asset_id: str, run_id: str, state: str
    ) -> None:
        """010 decision listener (T039): mirror a human decision onto the final asset."""
        if self.final_assets is not None:
            await self.final_assets.apply_decision(ctx, composed_asset_id, run_id, state)


APPROVED_INDEX_FIELDS = (
    "approvedRole",
    "campaignId",
    "runId",
    "candidateId",
    "composedAssetId",
    "channelId",
    "occasion",
    "goal",
    "brandId",
    "presetId",
    "approvedAt",
    "finalScore",
    "skuClusterId",
    "productName",
)


def approved_index_document(record: dict[str, Any]) -> dict[str, Any]:
    """Merge document restoring the 011 fields of an `approved_campaign` entry (vectors and
    003 fields are kept by merge-or-upload)."""
    doc: dict[str, Any] = {
        "id": record["id"],
        "tenantId": record["tenantId"],
        "kind": "approved_campaign",
        "approvalState": "approved",
        "campaignLabel": sanitize_text(record.get("campaignLabel"), 120) or None,
    }
    for name in APPROVED_INDEX_FIELDS:
        value = record.get(name)
        doc[name] = value if value not in ("", None) else None
    return doc
