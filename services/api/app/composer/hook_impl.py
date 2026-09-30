"""Composer hook implementation (T016, T029, T057, FR-009, FR-036 to FR-039, FR-055 to FR-058).

`ComposerHookImpl.compose` implements the 006 `ComposerHook` protocol and is registered at api
startup. Per selected channel it produces one composed asset or a missing entry with a coded
reason; files go to the tenant `assets` path, documents to `jr/runs`, events to the run stream and
one audit entry per asset. A re-compose (`run.attempt == 2`, `run.only_channels`) re-renders only
the affected assets with the snapshotted catalog version and never calls an image model.
"""

from __future__ import annotations

import asyncio
import io
import logging
import time
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any

from PIL import Image

from app.campaign.hooks.base import ComposeResult, ComposeRun
from app.channels.catalog import Catalog
from app.composer import events, handoff, postfix, safety, storage, telemetry
from app.composer.config import composer_config, layouts, post_fix_ops, versions
from app.composer.layout import BrandStyle, TextItem
from app.composer.marks import halal_valid
from app.composer.planner import ChannelOutput, Sources, compose_channel
from app.composer.repository import ComposerRepository
from app.composer.typeset import format_idr, format_percent_off
from app.core.ids import iso, ulid

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext
    from app.campaign.models import Candidate, CopyPack, Finding
    from app.campaign.storage import CandidateStorage
    from app.composer.storage import ComposerStorage
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

DEFAULT_FONTS = {"headline": ("Poppins", 700), "body": ("Inter", 400), "legal": ("Inter", 400)}


@dataclass
class ComposerDeps:
    repo: ComposerRepository
    storage: ComposerStorage
    candidates: CandidateStorage | None
    brand: Any
    library: Any
    content_safety: Any
    audit: AuditWriter | None
    catalog: Catalog
    preflight: Any = None  # callable(catalog, pack, subject, only_code=True) -> results


def _image(data: bytes | None, mode: str = "RGB") -> Image.Image | None:
    if not data:
        return None
    with Image.open(io.BytesIO(data)) as im:
        return im.convert(mode)


class ComposerHookImpl:
    def __init__(self, deps: ComposerDeps) -> None:
        self.deps = deps
        self._slots = asyncio.Semaphore(int(composer_config()["threadPool"]))

    # Sources ----------------------------------------------------------------------------------

    async def _style(self, ctx: TenantContext, brand: BrandContext | None) -> BrandStyle:
        profile = (brand.profile if brand else {}) or {}
        typo = profile.get("typography") or {}
        fonts = dict(DEFAULT_FONTS)
        for role in ("headline", "body", "legal"):
            spec = typo.get(role) or {}
            if spec.get("family"):
                fonts[role] = (spec["family"], int(spec.get("weight") or 400))
        palette = profile.get("palette") or {}
        pairs = []
        by_key = {c.get("key"): c.get("hex") for c in palette.get("colors") or []}
        for pair in palette.get("approvedPairs") or []:
            text, bg = by_key.get(pair.get("text")), by_key.get(pair.get("background"))
            if text and bg:
                pairs.append((text, bg))
        logos: dict[str, Image.Image] = {}
        service = self.deps.brand
        if brand is not None and service is not None:
            try:
                kit = await service._version(ctx, brand.brand_id, brand.kit_version)
                files = (kit.files if kit is not None else {}) or {}
                from app.brand.models import BlobRef

                for variant, ref in (files.get("logo") or {}).items():
                    data = await service.deps.blobs.get(ctx, BlobRef.model_validate(ref))
                    logo = _image(data, "RGBA")
                    if logo is not None:
                        logos[variant] = logo
            except Exception as exc:  # noqa: BLE001 - no logo is a recorded skip, not a failure
                logger.warning("composer logo load failed: %s", type(exc).__name__)
        layout = profile.get("layout") or {}
        return BrandStyle(
            fonts=fonts,
            palette=list(palette.get("colors") or []),
            approved_pairs=pairs,
            logos=logos,
            margin_pct=float(
                layout.get("marginPct") or composer_config()["brandMarginPctOfShortSide"]
            ),
            logo_width_pct=tuple(layout["logoWidthPct"]) if layout.get("logoWidthPct") else None,
        )

    def _texts(
        self,
        copy: CopyPack | None,
        run: ComposeRun | None,
        brand: BrandContext | None,
        lang: str,
    ) -> tuple[list[TextItem], list[dict[str, Any]], bool]:
        """Exact text sources: approved copy, brief numbers, disclaimers and directives."""
        items: list[TextItem] = []
        cfg = composer_config()
        variant = (copy.languages.get(lang) if copy is not None else None) or (
            next(iter(copy.languages.values())) if copy is not None and copy.languages else None
        )
        if variant is not None:
            if variant.headline:
                items.append(TextItem("headline", variant.headline))
            if variant.cta:
                items.append(TextItem("cta", variant.cta))
        brief = run.brief if run else None
        promo = getattr(brief, "promo", None)
        price = None
        if promo is not None and getattr(promo, "promoPriceIdr", None):
            price = promo.promoPriceIdr
        elif brief is not None and getattr(brief, "priceIdr", None):
            price = brief.priceIdr
        if price:
            items.append(TextItem("price", format_idr(int(price), lang)))
        if promo is not None and getattr(promo, "percent", None):
            items.append(TextItem("subhead", format_percent_off(int(promo.percent), lang)))
        disclaimers = [d for d in (run.disclaimers if run else []) if d.get("lang") in (None, lang)]
        for d in disclaimers:
            placement = d.get("placement") or "image"
            if "caption" in placement and "image" not in placement:
                continue
            role = "ai_label" if d.get("ruleId") == cfg["aiLabel"]["ruleId"] else "disclaimer"
            items.append(TextItem(role, d["text"], d.get("ruleId")))
        directives = run.directives if run else []
        by_type = {d.get("type"): d for d in directives}
        reg = by_type.get("registration_text")
        if reg and reg.get("text"):
            items.append(TextItem("registration", reg["text"], reg.get("ruleId")))
        elif brief is not None and getattr(brief, "showRegistration", "none") != "none":
            wanted = brief.showRegistration
            for r in ((brand.product if brand else {}) or {}).get("registrations") or []:
                if r.get("type") == wanted and r.get("number"):
                    fmt = cfg["registrationFormats"].get(wanted)
                    if fmt:
                        items.append(TextItem("registration", fmt.format(number=r["number"])))
                    break
        ai = by_type.get("ai_label")
        if ai and ai.get("text") and not any(i.role == "ai_label" for i in items):
            items.append(TextItem("ai_label", ai["text"], ai.get("ruleId") or "AI-01"))
        want_halal = bool(by_type.get("halal_mark")) or bool(getattr(brief, "showHalalMark", False))
        return items, disclaimers, want_halal

    async def _sources(
        self,
        ctx: TenantContext,
        run_id: str,
        candidate: Candidate | None,
        copy: CopyPack | None,
        brand: BrandContext | None,
        channels: list[str],
        run: ComposeRun | None,
        lang: str,
    ) -> tuple[Sources, list[dict[str, Any]]]:
        style = await self._style(ctx, brand)
        items, disclaimers, want_halal = self._texts(copy, run, brand, lang)
        preset_id = None
        if candidate is not None and candidate.shotSpec is not None:
            preset_id = candidate.shotSpec.presetId
        preset_id = preset_id or (brand.default_preset if brand else None)
        recipe = None
        for preset in (brand.presets if brand else []) or []:
            if preset.get("presetId") == preset_id:
                recipe = preset.get("lut")
        product = dict(run.product) if run else {}
        src = Sources(
            run_id=run_id,
            candidate_id=candidate.id if candidate is not None else None,
            style=style,
            items=items,
            recipe=recipe,
            preset_id=preset_id,
            cutout=_image(run.cutout if run else None, "RGBA"),
            cutout_id=product.get("assetId") if run and run.cutout else None,
            negative_zone=(
                candidate.shotSpec.negativeSpace.zone
                if candidate is not None and candidate.shotSpec is not None
                else None
            ),
        )
        if product.get("assetId"):
            src.library_asset_ids.append(product["assetId"])
        packs = [self.deps.catalog.get(c) for c in channels if self.deps.catalog.has(c)]
        if candidate is not None and candidate.workingRef and self.deps.candidates is not None:
            try:
                data = await self.deps.candidates.read(ctx, candidate.workingRef)
            except Exception as exc:  # noqa: BLE001 - channels report no_compatible_master
                logger.warning("composer master read failed: %s", type(exc).__name__)
                data = None
            src.master = _image(data)
            src.master_id = candidate.id
            if candidate.generationId:
                src.raw_generation_ids.append(candidate.generationId)
                src.c2pa_present = True
            src.composited = candidate.composite is not None
            if candidate.composite is not None and src.master is not None:
                x, y, w, h = candidate.composite.box
                mw, mh = src.master.size
                src.product_box = (x / mw, y / mh, w / mw, h / mh)
        if any(p.generationMode == "real_photo_only" for p in packs):
            await self._real_photo(ctx, src, product.get("assetId"))
        story = [p.safeZone.as_dict() for p in packs if p.layoutClass == "story"]
        if len(story) > 1:
            src.shared_zones["story"] = story
        halal = ((brand.product if brand else {}) or {}).get("halal")
        if want_halal:
            if not halal_valid(halal, date.today()):
                src.halal_skip_reason = "certificate_expired"
            else:
                try:
                    mark = await self.deps.storage.read_platform(
                        composer_config()["halal"]["platformRef"]
                    )
                except Exception as exc:  # noqa: BLE001 - skip the mark, never a lookalike
                    logger.warning("composer halal mark read failed: %s", type(exc).__name__)
                    mark = None
                src.halal_mark = _image(mark, "RGBA")
                if src.halal_mark is None:
                    src.halal_skip_reason = "no_directive"
        return src, disclaimers

    async def _real_photo(self, ctx: TenantContext, src: Sources, asset_id: str | None) -> None:
        library = self.deps.library
        if library is None or not asset_id:
            return
        found = await library.repo.get_assets(ctx, [asset_id])
        if not found:
            return
        asset = found[0][0]
        if asset.tenantId != ctx.tenant_id or asset.files.working is None:
            return
        try:
            src.real_photo = await library.blobs.get(ctx, asset.files.working)
        except Exception as exc:  # noqa: BLE001 - food channels report source_asset_deleted
            logger.warning("composer real photo read failed: %s", type(exc).__name__)
            return
        src.real_photo_asset_id = asset.id
        if asset.cutout is not None and asset.cutout.bbox:
            src.subject_box = tuple(asset.cutout.bbox)  # type: ignore[assignment]

    # Compose ----------------------------------------------------------------------------------

    async def compose(
        self,
        ctx: TenantContext,
        candidate: Candidate | None,
        copy: CopyPack | None,
        brand: BrandContext | None,
        channels: list[str],
        post_fixes: list[Finding],
        *,
        run: ComposeRun | None = None,
    ) -> ComposeResult:
        catalog = self.deps.catalog
        run_id = (
            (run.run_id if run else None)
            or (candidate.runId if candidate else None)
            or (copy.runId if copy else None)
        )
        if not run_id:
            return ComposeResult(composition="not_applicable")
        attempt = run.attempt if run else 1
        lang = (list(getattr(run.brief, "languages", None) or ["id"])[0]) if run else "id"
        selected = list(dict.fromkeys(channels))
        todo = [
            c for c in selected if not run or run.only_channels is None or c in run.only_channels
        ]
        emit = run.emit if run else None
        await _emit(emit, "agent.step", events.step("started", "compose.plan", channels=len(todo)))
        started = time.monotonic()
        with telemetry.composer_span(
            "compose",
            jagarupa__tenant=ctx.tenant_id,
            jagarupa__run=run_id,
            jagarupa__catalog_version=catalog.version,
            jagarupa__attempt=attempt,
        ):
            src, disclaimers = await self._sources(
                ctx, run_id, candidate, copy, brand, todo, run, lang
            )
            fix_plan = postfix.plan(post_fixes, post_fix_ops())
            if src.master is not None and fix_plan.master_ops:
                src.master, ops, skipped = postfix.apply_master(
                    src.master,
                    fix_plan.master_ops,
                    cutout=src.cutout,
                    product_box=src.product_box,
                )
                src.master_ops = ops
                fix_plan.not_applied.extend(skipped)
                if ops:
                    buf = io.BytesIO()
                    src.master.save(buf, "PNG")
                    await self.deps.storage.put(
                        ctx,
                        storage.master_ref(run_id, src.master_id or "master", attempt),
                        buf.getvalue(),
                        ai=True,
                    )
            existing = {d["channelId"]: d for d in await self.deps.repo.run_assets(ctx, run_id)}
            await _emit(emit, "agent.step", events.step("started", "compose.render"))
            outputs = await asyncio.gather(*(self._render(c, src, fix_plan, lang) for c in todo))
            await _emit(emit, "agent.step", events.step("started", "compose.encode"))
            docs = []
            inputs = []
            for out in outputs:
                doc = await self._persist(
                    ctx,
                    run_id,
                    out,
                    src,
                    existing.get(out.channel_id),
                    attempt,
                    fix_plan,
                    candidate,
                )
                docs.append(doc)
                await _emit(emit, "composer.asset_ready", events.asset_ready(doc))
                if doc["status"] != "missing":
                    inputs.append(
                        handoff.composed_asset_input(
                            doc,
                            disclaimers=disclaimers,
                            sku_cluster_id=(run.product.get("skuClusterId") if run else None),
                            grade_recipe=src.recipe if out.mode == "generate" else None,
                        )
                    )
            kept = [d for c, d in existing.items() if c in selected and c not in todo]
            all_docs = [*docs, *kept]
            await _emit(
                emit, "composer.completed", events.completed(all_docs, catalog.version, attempt)
            )
            telemetry_ms = int((time.monotonic() - started) * 1000)
            logger.info("composed %d channels for run %s in %d ms", len(docs), run_id, telemetry_ms)
        snapshot = {**catalog.snapshot(), **versions()}
        return ComposeResult(
            composition="done",
            asset_ids=[d["id"] for d in all_docs if d["status"] != "missing"],
            assets=inputs,
            post_fixes_applied=sorted({r for d in docs for r in d.get("postFixesApplied") or []}),
            post_fixes_not_applied=sorted(set(fix_plan.not_applied)),
            missing=[
                {"channelId": d["channelId"], "reason": d["missingReason"]}
                for d in all_docs
                if d["status"] == "missing"
            ],
            channels=[
                {
                    "channelId": d["channelId"],
                    "composedAssetId": d["id"] if d["status"] != "missing" else None,
                    "status": d["status"],
                }
                for d in all_docs
            ],
            catalog=snapshot,
        )

    async def recompose(
        self,
        ctx: TenantContext,
        *,
        candidate: Candidate | None,
        copy: CopyPack | None,
        brand: BrandContext | None,
        post_fixes: list[Finding],
        composed_asset_ids: list[str],
        run: ComposeRun,
    ) -> ComposeResult:
        """007 `composer_recompose` route (FR-039): re-compose only the assets with open `post`
        findings (attempt 2) with the run's catalog; every other asset stays unchanged."""
        docs = [await self.deps.repo.get_asset(ctx, i) for i in dict.fromkeys(composed_asset_ids)]
        affected = [d["channelId"] for d in docs if d is not None and d.get("runId") == run.run_id]
        channels = [d["channelId"] for d in await self.deps.repo.run_assets(ctx, run.run_id)]
        if not affected:
            return ComposeResult(composition="done", post_fixes_not_applied=[])
        run.attempt = 2
        run.only_channels = affected
        await _emit(run.emit, "agent.step", events.step("started", "compose.recompose"))
        return await self.compose(
            ctx, candidate, copy, brand, channels or affected, post_fixes, run=run
        )

    async def _render(
        self, channel_id: str, src: Sources, fix_plan: postfix.PostFixPlan, lang: str
    ) -> ChannelOutput:
        catalog = self.deps.catalog
        if not catalog.has(channel_id):
            return ChannelOutput(channel_id, "generate", "missing", missing_reason="compose_failed")
        pack = catalog.get(channel_id)
        fixes = postfix.channel_fixes(
            fix_plan.channel_ops, mode=pack.generationMode, fill_range=pack.productFillPct
        )
        skipped = set(fix_plan.not_applied)
        fixes.applied.update(
            op["ruleId"]
            for op in fix_plan.master_ops
            if pack.generationMode == "generate" and op["ruleId"] not in skipped
        )
        async with self._slots:
            try:
                return await asyncio.to_thread(
                    compose_channel,
                    pack,
                    src,
                    catalog=catalog,
                    cfg=composer_config(),
                    layouts=layouts(),
                    fixes=fixes,
                    lang=lang,
                )
            except Exception:  # noqa: BLE001 - one channel failing never sinks the others
                logger.exception("compose failed for channel %s", channel_id)
                return ChannelOutput(
                    channel_id, pack.generationMode, "missing", missing_reason="compose_failed"
                )

    async def _persist(
        self,
        ctx: TenantContext,
        run_id: str,
        out: ChannelOutput,
        src: Sources,
        previous: dict[str, Any] | None,
        attempt: int,
        fix_plan: postfix.PostFixPlan,
        candidate: Candidate | None,
    ) -> dict[str, Any]:
        catalog = self.deps.catalog
        pack = catalog.get(out.channel_id) if catalog.has(out.channel_id) else None
        group = catalog.groups[pack.group] if pack else None
        asset_id = (previous or {}).get("id") or f"ca-{ulid()}"
        doc: dict[str, Any] = {
            "id": asset_id,
            "schemaVersion": 1,
            "composedAssetId": asset_id,
            "runId": run_id,
            "candidateId": candidate.id if candidate is not None else None,
            "channelId": out.channel_id,
            "generationMode": out.mode,
            "status": out.status,
            "versions": {
                "catalogVersion": catalog.version,
                "groupId": group.groupId if group else "channel/marketplace-id",
                "groupVersion": group.version if group else 1,
                **versions(),
            },
            "layout": out.layout,
            "skipped": out.skipped,
            "postFixesApplied": out.fixes_applied,
            "postFixesNotApplied": sorted(set(fix_plan.not_applied)),
            "lineage": {
                "rawGenerationIds": src.raw_generation_ids if out.mode == "generate" else [],
                "c2paPresent": src.c2pa_present and out.mode == "generate",
                "libraryAssetIds": (
                    [src.real_photo_asset_id]
                    if out.mode == "real_photo_only" and src.real_photo_asset_id
                    else list(src.library_asset_ids)
                ),
                "cutoutIds": [src.cutout_id]
                if src.cutout_id and out.mode != "real_photo_only"
                else [],
                "operations": list(dict.fromkeys(out.operations)),
                "fonts": sorted({b["fontFamily"] for b in out.layout if b.get("fontFamily")}),
            },
            "attempt": attempt,
            "createdAt": (previous or {}).get("createdAt") or iso(),
        }
        if out.mode == "generate":
            if src.master_id:
                doc["lineage"]["masterId"] = src.master_id
            if src.preset_id:
                doc["lineage"]["presetId"] = src.preset_id
            if src.recipe:
                from app.composer.grade import recipe_hash

                doc["lineage"]["gradeRecipeHash"] = recipe_hash(src.recipe)
        if out.logo:
            doc["logo"] = out.logo
        if out.marks:
            doc["marks"] = out.marks
        if out.missing_reason:
            doc["missingReason"] = out.missing_reason
        if out.retake_tip:
            doc["retakeTipKey"] = out.retake_tip
        findings = list(out.findings)
        if out.encoded is not None and pack is not None:
            enc = out.encoded
            ref = storage.composed_ref(run_id, out.channel_id, enc.format)
            await self.deps.storage.put(ctx, ref, enc.data, ai=out.source_type is not None)
            doc["file"] = {
                "ref": ref,
                "width": pack.width,
                "height": pack.height,
                "bytes": len(enc.data),
                "format": enc.format,
                "contentHash": enc.content_hash,
            }
            if enc.quality is not None:
                doc["file"]["qualityUsed"] = enc.quality
            doc["metadata"] = {
                "digitalSourceType": enc.metadata["digitalSourceType"],
                "xmpWritten": enc.metadata["xmpWritten"],
                "forbiddenFound": enc.metadata["forbiddenFound"],
            }
            result = await safety.analyze(self.deps.content_safety, enc.data, composer_config())
            if result is not None:
                doc["safety"] = result
            doc["preflight"] = self._preflight(pack, out, doc)
            if any(p["status"] == "fail" and p["severity"] == "BLOCKER" for p in doc["preflight"]):
                doc["status"] = "blocked"
        doc["findings"] = findings
        telemetry.count(doc["status"], out.channel_id, out.mode)
        await self.deps.repo.put_asset(ctx, doc)
        if self.deps.audit is not None:
            await self.deps.audit.record(
                ctx,
                "composer.asset_composed",
                f"run:{run_id}",
                after=_audit(doc),
                actor_provider="system",
            )
        return doc

    def _preflight(
        self, pack: Any, out: ChannelOutput, doc: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Code-decided channel checks (FR-038); recorded, never a replacement for the gate."""
        results = [
            {"ruleId": f["ruleId"], "status": "fail", "severity": f["severity"]}
            for f in out.findings
        ]
        evaluate = self.deps.preflight
        if evaluate is None or out.encoded is None:
            return results
        try:
            from app.channels.checks.subject import CheckSubject

            subject = CheckSubject(
                width=pack.width,
                height=pack.height,
                bytes=len(out.encoded.data),
                format=out.encoded.format,
                data=out.encoded.data,
                image=out.image,
                layout=out.layout,
                overlay_log=out.overlay_log,
                product_box=out.product_box,
                product_mask=out.mask,
                cutout_reference=out.cutout_reference,
                lineage=doc["lineage"],
                generation_mode=out.mode,
                metadata=doc.get("metadata"),
                source_upscale=out.source_upscale,
                quality_used=out.encoded.quality,
                ai_label_present=any(b["role"] == "ai_label" for b in out.layout),
                safe_zone=out.zone,
            )
            for r in evaluate(self.deps.catalog, pack, subject, only_code=True):
                item = r.dump() if hasattr(r, "dump") else dict(r)
                results.append({k: item[k] for k in ("ruleId", "status", "severity") if k in item})
        except Exception as exc:  # noqa: BLE001 - pre-flight never blocks composition
            logger.warning("composer pre-flight failed: %s", type(exc).__name__)
        return results


def _audit(doc: dict[str, Any]) -> dict[str, Any]:
    lineage = doc.get("lineage") or {}
    return {
        "composedAssetId": doc["id"],
        "channelId": doc["channelId"],
        "status": doc["status"],
        "generationMode": doc["generationMode"],
        "versions": doc["versions"],
        "lineage": {
            k: lineage.get(k)
            for k in (
                "rawGenerationIds",
                "masterId",
                "libraryAssetIds",
                "cutoutIds",
                "presetId",
                "gradeRecipeHash",
                "fonts",
            )
        },
        "logoVariant": (doc.get("logo") or {}).get("variant"),
        "directives": [m["type"] for m in doc.get("marks") or []],
        "skipped": doc.get("skipped"),
        "postFixesApplied": doc.get("postFixesApplied"),
        "legalContrast": [
            b.get("contrast")
            for b in doc.get("layout") or []
            if b["role"] in ("disclaimer", "registration", "ai_label")
        ],
        "safety": (doc.get("safety") or {}).get("worstSeverity"),
        "metadata": doc.get("metadata"),
        "contentHash": (doc.get("file") or {}).get("contentHash"),
        "attempt": doc.get("attempt"),
    }


async def _emit(emit: Any, event_type: str, data: dict[str, Any]) -> None:
    if emit is None:
        return
    try:
        await emit(event_type, data)
    except Exception as exc:  # noqa: BLE001 - events never break composition
        logger.warning("composer event %s failed: %s", event_type, type(exc).__name__)
