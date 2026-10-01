"""Listing pack view, read links and ZIP export (T038, FR-047 to FR-054, research R18, R19).

Previews are readable by the tenant as soon as composition ends. There is no separate approve
step (user, 2026-09-30): cards of assets eligible for approval (010) are `exportable` while the
run's approval status (stored on the 006 result) is `pending_approval`, `changes_requested` or
`approved`; the web export flow records the seller's approval through 010 `approve_by_export`
before it asks for links, so the link and ZIP operations still deliver only approved assets.
Files reach the browser only through 15-minute per-blob read links. The ZIP is built with stored
entries, cached by content hash and audited per download or share.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from typing import TYPE_CHECKING, Any, Protocol

from app.channels.catalog import Catalog
from app.composer import storage as paths
from app.composer.config import composer_config
from app.composer.repository import ComposerRepository
from app.core.errors import JrError
from app.core.ids import iso

if TYPE_CHECKING:
    from app.composer.storage import ComposerStorage
    from app.runs.repository import RunRepository
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

APPROVAL_VIEW = {
    "approved": "approved",
    "pending_approval": "pending_approval",
    "changes_requested": "changes_requested",
    "withdrawn": "withdrawn",
}
PURPOSE_ACTION = {"download": "listing_pack.download", "share": "listing_pack.share_started"}
OPEN_APPROVAL = ("pending_approval", "changes_requested")


class ExportReadiness(Protocol):
    """010 port: per composed asset id, `{eligible, needsConfirmation}` for a run whose approval
    is not yet `approved`."""

    async def export_readiness(
        self, ctx: TenantContext, run_id: str
    ) -> dict[str, dict[str, bool]]: ...


def _has_blocker(doc: dict[str, Any]) -> bool:
    return doc.get("status") == "blocked" or any(
        p.get("status") == "fail" and p.get("severity") == "BLOCKER"
        for p in doc.get("preflight") or []
    )


class ListingPackService:
    def __init__(
        self,
        *,
        repo: ComposerRepository,
        storage: ComposerStorage,
        runs: RunRepository,
        audit: AuditWriter | None,
        catalog: Catalog,
    ) -> None:
        self.repo = repo
        self.storage = storage
        self.runs = runs
        self.audit = audit
        self.catalog = catalog
        self.readiness: ExportReadiness | None = None  # set by the 010 approval wiring

    async def _run(self, ctx: TenantContext, run_id: str) -> Any:
        run = await self.runs.get(ctx, run_id)
        if (
            run is None
            or run.tenantId != ctx.tenant_id
            or run.kind
            not in (
                "campaign",
                "campaign_replay",
            )
        ):
            raise JrError("NOT_FOUND")
        return run

    async def _state(self, ctx: TenantContext, run_id: str) -> tuple[Any, list, dict, str]:
        run = await self._run(ctx, run_id)
        assets = [
            a
            for a in await self.repo.run_assets(ctx, run_id)
            if a.get("tenantId") in (None, ctx.tenant_id)
        ]
        result = await self.repo.run_result(ctx, run_id) or {}
        approval = APPROVAL_VIEW.get(str(result.get("approval")), "not_available")
        if not result:
            approval = "not_available"
        elif result.get("approval") == "pending_approval":
            approval = "pending_approval"
        return run, assets, result, approval

    def _lock(
        self,
        approval: str,
        doc: dict[str, Any] | None,
        ready: dict[str, dict[str, bool]] | None = None,
    ) -> str | None:
        """Lock reason of a card in the view (FR-049), None when the export actions are offered."""
        if doc is None or doc.get("status") == "missing" or not doc.get("file"):
            return "missing"
        if approval == "withdrawn":
            return "approval_withdrawn"
        if approval not in (*OPEN_APPROVAL, "approved"):
            return "approval_not_available"
        if _has_blocker(doc):
            return "open_blocker"
        if approval == "approved":
            # 010 FR-030: excluded assets of an approved request stay locked.
            return None if doc.get("approved") is True else "not_eligible"
        if doc.get("status") != "composed":
            return "not_eligible"
        if ready is not None and not (ready.get(doc["id"]) or {}).get("eligible"):
            return "not_eligible"
        return None

    def _deliver_lock(self, approval: str, doc: dict[str, Any]) -> str | None:
        """Files are delivered only for assets the 010 decision service marked approved."""
        if approval == "withdrawn":
            return "approval_withdrawn"
        if approval != "approved":
            return "awaiting_approval"
        if _has_blocker(doc):
            return "open_blocker"
        if doc.get("approved") is not True:
            return "not_eligible"
        return None

    async def _readiness(
        self, ctx: TenantContext, run_id: str, approval: str
    ) -> dict[str, dict[str, bool]] | None:
        if approval not in OPEN_APPROVAL or self.readiness is None:
            return None
        return await self.readiness.export_readiness(ctx, run_id)

    async def captions(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        copies = await self.repo.run_docs(ctx, run_id, "campaign_copy")
        if not copies:
            return []
        copy = max(copies, key=lambda d: d.get("createdAt") or "")
        out = []
        for lang, variant in (copy.get("languages") or {}).items():
            text = variant.get("caption") or ""
            for d in copy.get("disclaimers") or []:
                if d.get("lang") in (None, lang) and d.get("text") and d["text"] not in text:
                    text = f"{text}\n{d['text']}".strip()
            item: dict[str, Any] = {"lang": lang, "text": text}
            if variant.get("hashtags"):
                item["hashtags"] = [h.lstrip("#") for h in variant["hashtags"]][:30]
            out.append(item)
        return out

    async def view(self, ctx: TenantContext, run_id: str) -> dict[str, Any]:
        run, assets, result, approval = await self._state(ctx, run_id)
        by_channel = {a["channelId"]: a for a in assets}
        ready = await self._readiness(ctx, run_id, approval)
        selected = list((run.input or {}).get("channels") or []) or list(by_channel)
        cards = []
        for channel_id in dict.fromkeys(selected):
            if not self.catalog.has(channel_id):
                continue
            pack = self.catalog.get(channel_id)
            doc = by_channel.get(channel_id)
            status = doc["status"] if doc else "pending"
            lock = self._lock(approval, doc, ready)
            card: dict[str, Any] = {
                "channelId": channel_id,
                "labelKey": f"channels.label.{channel_id}",
                "status": status,
                "generationMode": pack.generationMode,
                "safeZone": pack.safeZone.as_dict(),
                "platformCrops": list(pack.platformCrops),
                "packVerified": pack.verified,
                "apiPublishable": pack.apiPublishable,
                "exportable": lock is None,
                "needsConfirmation": bool(
                    lock is None and ready and (ready.get(doc["id"]) or {}).get("needsConfirmation")
                ),
                "checks": [
                    {
                        "ruleId": p["ruleId"],
                        "status": p["status"],
                        "severity": p["severity"],
                        "messageKey": _check_key(p),
                        "verified": pack.verified,
                    }
                    for p in (doc or {}).get("preflight") or []
                ],
            }
            if lock:
                card["lockReason"] = lock
            if doc and doc.get("file"):
                f = doc["file"]
                card.update(
                    composedAssetId=doc["id"],
                    width=f["width"],
                    height=f["height"],
                    bytes=f["bytes"],
                    format=f["format"],
                    fileName=f"{channel_id}.{f['format']}",
                )
            elif doc:
                card["composedAssetId"] = doc["id"]
            if doc and doc.get("missingReason"):
                card["missingReason"] = doc["missingReason"]
            if doc and doc.get("retakeTipKey"):
                card["retakeTipKey"] = doc["retakeTipKey"]
            if pack.uploadGuideKey:
                card["uploadGuideKey"] = pack.uploadGuideKey
            if pack.maxCount:
                card["maxCount"] = pack.maxCount
            cards.append(card)
        export = await self.repo.get_export(ctx, run_id)
        return {
            "schemaVersion": 1,
            "runId": run_id,
            "approval": approval,
            "composition": result.get("composition") or ("done" if assets else "pending"),
            "catalogVersion": (
                (assets[0].get("versions") or {}).get("catalogVersion")
                if assets
                else self.catalog.version
            ),
            "cards": cards,
            "captions": await self.captions(ctx, run_id),
            "zipAvailable": bool(export and export.get("zipRef")),
        }

    async def asset_link(
        self, ctx: TenantContext, run_id: str, asset_id: str, purpose: str
    ) -> dict[str, Any]:
        _, assets, _, approval = await self._state(ctx, run_id)
        doc = next((a for a in assets if a["id"] == asset_id), None)
        if doc is None or not doc.get("file"):
            raise JrError("NOT_FOUND")
        if purpose != "preview":
            lock = self._deliver_lock(approval, doc)
            if lock is not None:
                raise JrError("EXPORT_LOCKED", details={"reason": lock})
        file = doc["file"]
        name = f"{doc['channelId']}.{file['format']}"
        url, expires = await self.storage.read_link(ctx, file["ref"], name)
        if purpose != "preview":
            await self._audit(ctx, PURPOSE_ACTION[purpose], run_id, [doc])
        return {"url": url, "expiresAt": expires, "fileName": name, "bytes": int(file["bytes"])}

    async def zip_link(self, ctx: TenantContext, run_id: str, purpose: str) -> dict[str, Any]:
        _, assets, _, approval = await self._state(ctx, run_id)
        if approval != "approved":
            reason = "approval_withdrawn" if approval == "withdrawn" else "awaiting_approval"
            raise JrError("EXPORT_LOCKED", details={"reason": reason})
        exportable = [
            a for a in assets if a.get("file") and self._deliver_lock(approval, a) is None
        ]
        if not exportable:
            raise JrError("EXPORT_NOTHING_EXPORTABLE")
        captions = await self.captions(ctx, run_id)
        content_hash = hashlib.sha256(
            json.dumps(
                [sorted(a["file"]["contentHash"] for a in exportable), captions],
                sort_keys=True,
                ensure_ascii=False,
            ).encode()
        ).hexdigest()
        export = await self.repo.get_export(ctx, run_id)
        if not export or export.get("contentHash") != content_hash:
            data, names = await self._build_zip(ctx, exportable, captions)
            ref = paths.zip_ref(run_id, content_hash)
            await self.storage.put(ctx, ref, data, ai=True)
            export = {
                "runId": run_id,
                "contentHash": content_hash,
                "zipRef": ref,
                "zipBytes": len(data),
                "fileNames": names,
                "composedAssetIds": [a["id"] for a in exportable],
                "createdAt": iso(),
            }
        export["lastLinkAt"] = iso()
        await self.repo.put_export(ctx, export)
        name = f"listing-pack-{run_id}.zip"
        url, expires = await self.storage.read_link(ctx, export["zipRef"], name)
        action = "listing_pack.download_zip" if purpose == "download" else PURPOSE_ACTION["share"]
        await self._audit(ctx, action, run_id, exportable)
        return {"url": url, "expiresAt": expires, "fileName": name, "bytes": export["zipBytes"]}

    async def _build_zip(
        self, ctx: TenantContext, docs: list[dict[str, Any]], captions: list[dict[str, Any]]
    ) -> tuple[bytes, list[str]]:
        buf = io.BytesIO()
        names: list[str] = []
        readme = composer_config()["exportReadme"]
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as archive:
            for doc in sorted(docs, key=lambda d: d["channelId"]):
                name = f"{doc['channelId']}.{doc['file']['format']}"
                archive.writestr(name, await self.storage.read(ctx, doc["file"]["ref"]))
                names.append(name)
            for caption in captions:
                name = f"caption_{caption['lang']}.txt"
                tags = " ".join(f"#{h}" for h in caption.get("hashtags") or [])
                archive.writestr(name, f"{caption['text']}\n\n{tags}".strip() + "\n")
                names.append(name)
            lines = []
            for lang in ("id", "en"):
                spec = readme[lang]
                lines += [spec["title"], "", spec["intro"], ""]
                for doc in sorted(docs, key=lambda d: d["channelId"]):
                    pack = self.catalog.get(doc["channelId"])
                    lines.append(
                        spec["line"].format(
                            fileName=f"{doc['channelId']}.{doc['file']['format']}",
                            platform=pack.platform,
                            placement=pack.placement,
                            width=pack.width,
                            height=pack.height,
                        )
                    )
                lines += ["", spec["caption"], "", ""]
            archive.writestr("README_upload.txt", "\n".join(lines).strip() + "\n")
            names.append("README_upload.txt")
        return buf.getvalue(), names

    async def _audit(
        self, ctx: TenantContext, action: str, run_id: str, docs: list[dict[str, Any]]
    ) -> None:
        if self.audit is None:
            return
        await self.audit.record(
            ctx,
            action,
            f"run:{run_id}",
            after={
                "runId": run_id,
                "channelIds": [d["channelId"] for d in docs],
                "contentHashes": [(d.get("file") or {}).get("contentHash") for d in docs],
                "at": iso(),
            },
        )


def _check_key(result: dict[str, Any]) -> str:
    if result.get("status") == "fail":
        rule = result["ruleId"]
        if rule.startswith("CH-"):
            return f"channels.check.ch{rule[3:]}.seller"
        return f"composer.finding.{rule}"
    return f"channels.check.status.{result.get('status', 'not_evaluated')}"
