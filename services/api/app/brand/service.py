"""Brand service (research R2, R10, R11, R14, R17): status, suggestions, drafts and edits, confirm,
versions and rollback, the Resolved Brand for later features, the regulated profile and the
auto-start hook. Tenant only from the `TenantContext`; other-tenant ids look missing (404)."""

from __future__ import annotations

import copy
import logging
from collections import OrderedDict
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from app.brand import brandbook, brands, regulated, validator
from app.brand.inputs import is_logo, is_product, list_eligible, pick_products, prefill_answers
from app.brand.limits import cap_state
from app.brand.models import (
    Blocker,
    Brand,
    BrandCatalogView,
    BrandKitDraft,
    BrandKitVersion,
    BrandRegulated,
    BrandStatus,
    CandidateLogo,
    CandidateProduct,
    Candidates,
    DraftSummary,
    HalalCertificate,
    HalalCertificateView,
    KitAnswers,
    KitDraftPatch,
    KitDraftView,
    KitMeta,
    KitSuggestions,
    KitVersionList,
    KitVersionSummary,
    KitVersionView,
    Origin,
    OriginView,
    ProductRegulated,
    ReadLink,
    Registration,
    RegistrationOut,
    RegulatedProfilePut,
    RegulatedProfileView,
    RegulatedWarning,
    Reminder,
    SectionState,
)
from app.brand.permissions import require_read, require_write
from app.brand.repository import regulated_id
from app.brand.rubric import instantiate_rubric, rules_packs
from app.brand.sections import SECTION_KEYS, changed_sections, copy_sections
from app.brand.storage import draft_prefix, links_expire_at, read_links, version_prefix
from app.brand.telemetry import brandkit_span
from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.db.errors import Conflict, PreconditionFailed
from app.library.storage import thumb_link

if TYPE_CHECKING:
    from app.brand.ports import BrandDeps
    from app.runs.service import RunService
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

LOGO_FILES = {
    "logo_primary.png": "primary",
    "logo_on_dark.png": "onDark",
    "logo_mono_white.png": "monoWhite",
    "logo_mono_black.png": "monoBlack",
    "wordmark.png": "wordmark",
}
VERSION_CACHE_SIZE = 256


def norm_etag(value: str | None) -> str:
    text = (value or "").strip()
    if text.startswith("W/"):
        text = text[2:]
    return text.strip('"')


def _check_etag(current: str, if_match: str | None) -> None:
    if not if_match or norm_etag(if_match) != norm_etag(current):
        raise JrError("BRANDKIT_CONFLICT")


class BrandService:
    def __init__(self, deps: BrandDeps, runs: RunService | None) -> None:
        self.deps = deps
        self.runs = runs
        self._versions: OrderedDict[tuple[str, str, int], BrandKitVersion] = OrderedDict()
        # 008 (FR-017): `(packId, tenantId) -> latest published version` from the rules pack
        # store; set by the api wiring. None keeps the 004 placeholders (`resolved: false`).
        self.pack_lookup: Callable[[str, str | None], int | None] | None = None

    @property
    def catalogs(self):
        return self.deps.catalogs

    # Helpers -----------------------------------------------------------------------------------

    async def _brand(self, ctx: TenantContext) -> tuple[Brand, str]:
        return await brands.get_or_create(self.deps, ctx)

    async def active_run(self, ctx: TenantContext, brand: Brand) -> str | None:
        """The brand's kit run id when it is still queued or running (stale pointers ignored)."""
        run_id = brand.activeKitRunId
        if not run_id or self.runs is None:
            return None
        if self.runs.registry.get(ctx.tenant_id, run_id) is not None:
            return run_id
        run = await self.runs.runs.get(ctx, run_id)
        if run is None or run.terminal:
            return None
        return run_id

    async def _version(
        self, ctx: TenantContext, brand_id: str, version: int
    ) -> BrandKitVersion | None:
        key = (ctx.tenant_id, brand_id, version)
        cached = self._versions.get(key)
        if cached is not None:
            self._versions.move_to_end(key)
            return cached
        found = await self.deps.repo.get_version(ctx, brand_id, version)
        if found is not None:
            self._versions[key] = found
            if len(self._versions) > VERSION_CACHE_SIZE:
                self._versions.popitem(last=False)
        return found

    async def _draft(self, ctx: TenantContext, brand: Brand) -> tuple[BrandKitDraft, str]:
        if not brand.draftId:
            raise JrError("NOT_FOUND")
        found = await self.deps.repo.get_draft(ctx, brand.draftId)
        if found is None:
            raise JrError("NOT_FOUND")
        return found

    async def _regulated(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[BrandRegulated | None, str]:
        found = await self.deps.repo.get_regulated(ctx, brand_id)
        return (found[0], found[1]) if found else (None, "0")

    def _file_links(self, files: Any) -> dict[str, Any]:
        refs: dict[str, Any] = {}
        logo = files.get("logo", {}) if isinstance(files, dict) else files.logo
        for name, ref in (logo or {}).items():
            refs[f"logo.{name}"] = ref
        swatches = files.get("swatches") if isinstance(files, dict) else files.swatches
        if swatches:
            refs["swatches"] = swatches
        previews = files.get("previews", {}) if isinstance(files, dict) else files.previews
        for preset_id, ref in (previews or {}).items():
            refs[f"preview.{preset_id}"] = ref
        return refs

    async def _links(self, ctx: TenantContext, files: Any) -> dict[str, ReadLink]:
        from app.brand.models import BlobRef

        refs = {
            k: (v if isinstance(v, BlobRef) else BlobRef.model_validate(v))
            for k, v in self._file_links(files).items()
        }
        return await read_links(self.deps.blobs, ctx, refs)

    def _rubric_for(self, profile: dict[str, Any], brand_id: str, version: int) -> dict[str, Any]:
        return instantiate_rubric(
            profile, self.catalogs, brand_id=brand_id, version=version, effective_date=iso()[:10]
        )

    # Status, catalog, suggestions --------------------------------------------------------------

    def catalog(self) -> BrandCatalogView:
        return BrandCatalogView.model_validate(self.catalogs.view())

    async def status(self, ctx: TenantContext) -> BrandStatus:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        cap = cap_state(brand, self.catalogs.limit("maxRunsPer24h"))
        draft = None
        if brand.draftId:
            found = await self.deps.repo.get_draft(ctx, brand.draftId)
            if found is not None:
                d = found[0]
                draft = DraftSummary(
                    draftId=d.id,
                    basedOnVersion=d.basedOnVersion,
                    warningCount=len(d.warnings),
                    runId=d.runId,
                )
        reg, _ = await self._regulated(ctx, brand.id)
        return BrandStatus(
            brandId=brand.id,
            name=brand.name,
            status="active" if brand.activeVersion else ("draft_only" if draft else "none"),
            activeVersion=brand.activeVersion,
            latestVersion=brand.latestVersion,
            draft=draft,
            activeKitRunId=await self.active_run(ctx, brand),
            kitRunsRemaining24h=cap.remaining,
            kitRunsResetAt=cap.reset_at,
            regulatedRevision=brand.regulatedRevision,
            regulatedReminders=[
                Reminder(**r) for r in regulated.reminders(reg, self.catalogs.regulated)
            ],
            autoKitEnabled=brand.autoStart == "pending",
        )

    async def suggest_inputs(self, ctx: TenantContext) -> KitSuggestions:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        library = self.deps.library
        logos, products = await list_eligible(library, ctx)
        max_products = self.catalogs.limit("maxProducts")
        min_products = self.catalogs.limit("minProducts")
        picked = pick_products(products, max_products)
        active = await self.active_run(ctx, brand)
        cap = cap_state(brand, self.catalogs.limit("maxRunsPer24h"))
        blocked = None
        if active:
            blocked = "run_active"
        elif cap.remaining <= 0:
            blocked = "cap_reached"
        elif len(products) < min_products:
            blocked = "not_enough_products"
        candidates = Candidates(
            logos=[
                CandidateLogo(assetId=a.id, thumbUrl=await thumb_link(library.blobs, ctx, a))
                for a in logos[:10]
            ],
            products=[
                CandidateProduct(
                    assetId=a.id,
                    skuClusterId=a.skuClusterId,
                    productName=a.productName,
                    thumbUrl=await thumb_link(library.blobs, ctx, a),
                    qualityScore=a.quality.score if a.quality else None,
                )
                for a in products[:30]
            ],
        )
        return KitSuggestions(
            logoAssetId=logos[0].id if logos else None,
            productAssetIds=[a.id for a in picked],
            answers=KitAnswers.model_validate(prefill_answers(picked, self.catalogs)),
            eligibleProductCount=len(products),
            minProducts=min_products,
            maxProducts=max_products,
            canStart=blocked is None,
            blockedReason=blocked,
            activeKitRunId=active,
            draftExists=bool(brand.draftId),
            businessName=brand.name,
            candidates=candidates,
        )

    # Admission (run kind hooks) ----------------------------------------------------------------

    async def check_admission(self, ctx: TenantContext, data: Any) -> None:
        require_write(ctx)
        cat = self.catalogs
        ids = list(data.productAssetIds)
        if len(ids) < cat.limit("minProducts") or len(ids) > cat.limit("maxProducts"):
            raise JrError(
                "BRANDKIT_NOT_ENOUGH_PRODUCTS",
                details={"min": cat.limit("minProducts"), "selected": len(ids)},
            )
        lookup = ids + ([data.logoAssetId] if data.logoAssetId and not data.noLogo else [])
        found = {a.id: a for a, _ in await self.deps.library.repo.get_assets(ctx, lookup)}
        bad = [i for i in ids if i not in found or not is_product(found[i])]
        if data.logoAssetId and not data.noLogo:
            logo = found.get(data.logoAssetId)
            if logo is None or not is_logo(logo):
                bad.append(data.logoAssetId)
        if bad:
            raise JrError(
                "BRANDKIT_INPUT_INELIGIBLE", details={"assetIds": bad, "reason": "not_eligible"}
            )
        brand, _ = await self._brand(ctx)
        active = await self.active_run(ctx, brand)
        if active:
            raise JrError("BRANDKIT_RUN_ACTIVE", details={"runId": active})
        cap = cap_state(brand, cat.limit("maxRunsPer24h"))
        if cap.remaining <= 0:
            raise JrError(
                "BRANDKIT_CAP_REACHED",
                details={"limit": cat.limit("maxRunsPer24h"), "resetAt": cap.reset_at},
            )
        if brand.draftId and not data.replaceDraft:
            raise JrError("BRANDKIT_DRAFT_EXISTS", details={"draftId": brand.draftId})

    async def claim_run(self, ctx: TenantContext, run_id: str, data: Any = None) -> None:
        """Set the active kit run pointer and count the admission (If-Match on the brand). Every
        admission rule is re-checked on the freshly read brand inside the conditional write, so
        concurrent admissions cannot both pass."""
        from app.brand import limits

        brand, _ = await self._brand(ctx)
        stale: set[str] = set()
        if brand.activeKitRunId and await self.active_run(ctx, brand) is None:
            stale.add(brand.activeKitRunId)
        cap_limit = self.catalogs.limit("maxRunsPer24h")
        replace = bool(getattr(data, "replaceDraft", True))
        registry = self.runs.registry if self.runs is not None else None

        def change(b: Brand) -> None:
            pointer = b.activeKitRunId
            if pointer and pointer != run_id:
                live = registry is not None and registry.get(ctx.tenant_id, pointer) is not None
                if live or pointer not in stale:
                    raise JrError("BRANDKIT_RUN_ACTIVE", details={"runId": pointer})
            cap = cap_state(b, cap_limit)
            if cap.remaining <= 0:
                raise JrError(
                    "BRANDKIT_CAP_REACHED", details={"limit": cap_limit, "resetAt": cap.reset_at}
                )
            if b.draftId and not replace:
                raise JrError("BRANDKIT_DRAFT_EXISTS", details={"draftId": b.draftId})
            b.activeKitRunId = run_id
            limits.record(b, run_id)
            if b.autoStart == "pending":
                b.autoStart = "done"

        await brands.update(self.deps, ctx, change)

    # Drafts ------------------------------------------------------------------------------------

    async def _draft_view(
        self, ctx: TenantContext, draft: BrandKitDraft, etag: str
    ) -> KitDraftView:
        blockers = validator.seller_blockers(draft.profile, draft.rubric) if draft.profile else []
        sections = {
            s: draft.sectionState.get(s, SectionState(status="pending")) for s in SECTION_KEYS
        }
        sections["rubric"] = draft.sectionState.get("rubric", SectionState(status="pending"))
        return KitDraftView(
            draftId=draft.id,
            brandId=draft.brandId,
            etag=etag,
            basedOnVersion=draft.basedOnVersion,
            runId=draft.runId,
            profile=draft.profile,
            rubric=draft.rubric,
            rulesPacks=draft.rulesPacks,
            fontPairings=draft.fontPairings,
            selectedPairing=draft.selectedPairing,
            sections=sections,
            warnings=draft.warnings,
            blockers=[Blocker(**b) for b in blockers],
            links=await self._links(ctx, draft.files),
        )

    async def get_draft(self, ctx: TenantContext) -> KitDraftView:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        draft, etag = await self._draft(ctx, brand)
        return await self._draft_view(ctx, draft, etag)

    async def _copy_files(self, ctx: TenantContext, src: str, dst: str) -> dict[str, Any]:
        """Copy kit files between draft and version folders (brand books are re-rendered)."""
        copied = await self.deps.blobs.copy_prefix(ctx, src, dst)
        files: dict[str, Any] = {"logo": {}, "previews": {}}
        for name, ref in copied.items():
            if name in LOGO_FILES:
                files["logo"][LOGO_FILES[name]] = ref
            elif name == "swatches.png":
                files["swatches"] = ref
            elif name.startswith("preview_") and name.endswith(".jpg"):
                files["previews"][name[len("preview_") : -len(".jpg")]] = ref
        return files

    async def create_draft_from_active(self, ctx: TenantContext) -> KitDraftView:
        require_write(ctx)
        brand, _ = await self._brand(ctx)
        if brand.draftId:
            raise JrError("BRANDKIT_DRAFT_EXISTS", details={"draftId": brand.draftId})
        if brand.activeVersion is None:
            raise JrError("BRAND_KIT_NONE")
        active = await self._version(ctx, brand.id, brand.activeVersion)
        if active is None:
            raise JrError("BRAND_KIT_NONE")
        draft_id = f"bkd-{ulid()}"
        files = await self._copy_files(
            ctx, version_prefix(brand.id, active.version), draft_prefix(brand.id, draft_id)
        )
        typo = active.profile["typography"]
        pairings = [
            {k: typo[k] for k in ("headline", "body", "legal")},
            *typo.get("alternates", []),
        ][:3]
        now = iso()
        draft = BrandKitDraft(
            id=draft_id,
            tenantId=ctx.tenant_id,
            brandId=brand.id,
            profile=copy.deepcopy(active.profile),
            rubric=copy.deepcopy(active.rubric),
            rulesPacks=copy.deepcopy(active.rulesPacks),
            fontPairings=pairings,
            selectedPairing=0,
            sectionState={
                s: SectionState(provenance="kept_from_active") for s in (*SECTION_KEYS, "rubric")
            },
            basedOnVersion=active.version,
            files=files,
            meta=active.meta,
            createdBy=ctx.user_id,
            createdAt=now,
            updatedAt=now,
        )
        etag = await self.deps.repo.create_draft(ctx, draft)

        def point(b: Brand) -> None:
            if b.draftId and b.draftId != draft_id:
                raise JrError("BRANDKIT_DRAFT_EXISTS", details={"draftId": b.draftId})
            b.draftId = draft_id

        try:
            await brands.update(self.deps, ctx, point)
        except JrError:
            await self.deps.repo.delete_draft(ctx, draft_id)
            await self.deps.blobs.delete_prefix(ctx, draft_prefix(brand.id, draft_id))
            raise
        return await self._draft_view(ctx, draft, etag)

    def _apply_patch(
        self, draft: BrandKitDraft, patch: KitDraftPatch, active: BrandKitVersion | None
    ) -> set[str]:
        cat = self.catalogs
        p = draft.profile
        touched: set[str] = set()
        if patch.name is not None:
            p["name"] = patch.name.strip()
        if patch.tagline is not None:
            text = patch.tagline.id.strip()
            p["tagline"] = {
                "id": text,
                "en": text if text != p.get("tagline", {}).get("id") else p["tagline"]["en"],
            }
            touched.add("tone")
        if patch.palette is not None and patch.palette.assign:
            colors = p["palette"]["colors"]
            candidates = {c["index"]: c for c in p["palette"]["candidates"]}
            for item in patch.palette.assign:
                target = next((c for c in colors if c["key"] == item.key), None)
                if item.candidateIndex is not None and item.customHex is not None:
                    raise JrError(
                        "BRANDKIT_EDIT_INVALID",
                        details={"field": "palette", "reason": "one_source"},
                    )
                if item.candidateIndex is not None:
                    cand = candidates.get(item.candidateIndex)
                    if cand is None:
                        raise JrError(
                            "BRANDKIT_EDIT_INVALID",
                            details={"field": "palette", "reason": "unknown_candidate"},
                        )
                    hex_value, provenance, area = cand["hex"], "extracted", cand["areaShare"]
                elif item.customHex is not None:
                    hex_value, provenance, area = item.customHex.upper(), "seller", 0.0
                elif target is None:
                    raise JrError(
                        "BRANDKIT_EDIT_INVALID",
                        details={"field": "palette", "reason": "missing_color"},
                    )
                else:
                    hex_value, provenance, area = (
                        target["hex"],
                        target["provenance"],
                        target["areaShare"],
                    )
                if target is None:
                    name = (item.nameId or item.key.replace("_", " ").title())[:40]
                    colors.append(
                        {
                            "key": item.key,
                            "role": item.role,
                            "hex": hex_value,
                            "nameId": name,
                            "nameEn": name,
                            "provenance": provenance,
                            "areaShare": area,
                        }
                    )
                else:
                    changed_hex = target["hex"] != hex_value
                    target.update(role=item.role, hex=hex_value)
                    if changed_hex:
                        target.update(provenance=provenance, areaShare=area)
                    if item.nameId:
                        target["nameId"] = item.nameId[:40]
                        target["nameEn"] = item.nameId[:40]
            if not 5 <= len(colors) <= 8:
                raise JrError(
                    "BRANDKIT_EDIT_INVALID", details={"field": "palette", "reason": "color_count"}
                )
            if sum(1 for c in colors if c["role"] == "primary") not in (1, 2):
                raise JrError(
                    "BRANDKIT_EDIT_INVALID", details={"field": "palette", "reason": "primary_count"}
                )
            colors.sort(key=lambda c: validator.ROLE_ORDER[c["role"]])
            touched.add("palette")
        if patch.fontPairingIndex is not None:
            if patch.fontPairingIndex >= len(draft.fontPairings):
                raise JrError(
                    "BRANDKIT_EDIT_INVALID",
                    details={"field": "fontPairingIndex", "reason": "unknown_pairing"},
                )
            draft.selectedPairing = patch.fontPairingIndex
            p["typography"] = validator.typography_from(draft.fontPairings, patch.fontPairingIndex)
            touched.add("typography")
        if patch.tone is not None:
            tone = p["tone"]
            t = patch.tone
            if t.register_ is not None:
                tone["register"] = t.register_
                reg = cat.register(t.register_)
                tone["reviewFlag"] = bool(reg.get("reviewFlag"))
                if tone["sapaan"] not in reg["sapaan"]:
                    tone["sapaan"] = reg["sapaan"][0]
                tone["emojiMax"] = min(tone["emojiMax"], reg["emojiMax"])
            reg = cat.register(tone["register"])
            if t.sapaan is not None:
                if t.sapaan not in reg["sapaan"]:
                    raise JrError(
                        "BRANDKIT_EDIT_INVALID",
                        details={"field": "tone.sapaan", "reason": "register_mismatch"},
                    )
                tone["sapaan"] = t.sapaan
            if t.emojiMax is not None:
                if t.emojiMax > reg["emojiMax"]:
                    raise JrError(
                        "BRANDKIT_EDIT_INVALID",
                        details={"field": "tone.emojiMax", "reason": "register_limit"},
                    )
                tone["emojiMax"] = t.emojiMax
            if t.principles is not None:
                old = {x["id"]: x["en"] for x in tone["principles"]}
                tone["principles"] = [
                    {"id": s.strip(), "en": old.get(s.strip(), s.strip())} for s in t.principles
                ]
            if t.voiceSamples is not None:
                tone["voiceSamples"] = [v for v in t.voiceSamples if v.strip()]
            touched.add("tone")
        if patch.presets is not None:
            presets = p["stylePresets"]
            if patch.presets.selected is not None:
                known = set(cat.preset_ids)
                selected = list(dict.fromkeys(patch.presets.selected))
                if any(s not in known for s in selected) or not 4 <= len(selected) <= 6:
                    raise JrError(
                        "BRANDKIT_EDIT_INVALID",
                        details={"field": "presets.selected", "reason": "preset_count"},
                    )
                if cat.presets["alwaysInclude"] not in selected:
                    raise JrError(
                        "BRANDKIT_EDIT_INVALID",
                        details={"field": "presets.selected", "reason": "hp_jujur_required"},
                    )
                current = {x["presetId"]: x for x in presets}
                presets = [
                    current.get(s)
                    or {
                        "presetId": s,
                        "default": False,
                        "lut": validator.clamp_lut(dict(cat.preset(s)["lut"]), cat),
                    }
                    for s in selected
                ]
            default_id = patch.presets.defaultPresetId
            if default_id is not None and default_id not in [x["presetId"] for x in presets]:
                raise JrError(
                    "BRANDKIT_EDIT_INVALID",
                    details={"field": "presets.defaultPresetId", "reason": "not_selected"},
                )
            if default_id is None and not any(x["default"] for x in presets):
                default_id = None
            p["stylePresets"] = validator.set_default(presets, default_id, p["category"], cat)
            touched.add("presets")
        for key in ("do", "dont"):
            items = getattr(patch, key)
            if items is not None:
                old = {x["id"]: x["en"] for x in p[key]}
                p[key] = [{"id": s.strip(), "en": old.get(s.strip(), s.strip())} for s in items]
                touched.add("do_dont")
        if patch.customBannedTerms is not None:
            p["bannedTerms"] = {"custom": [t.strip() for t in patch.customBannedTerms if t.strip()]}
        if patch.keepFromActive:
            if active is None:
                raise JrError(
                    "BRANDKIT_EDIT_INVALID",
                    details={"field": "keepFromActive", "reason": "no_active_version"},
                )
            copy_sections(p, active.profile, list(patch.keepFromActive))
            if "typography" in patch.keepFromActive:
                typo = p["typography"]
                main = {k: typo[k] for k in ("headline", "body", "legal")}
                if main not in draft.fontPairings:
                    draft.fontPairings = [main, *[x for x in draft.fontPairings if x != main]][:3]
                draft.selectedPairing = draft.fontPairings.index(main)
            for section in patch.keepFromActive:
                draft.sectionState[section] = SectionState(
                    provenance="kept_from_active", changedFromActive=False
                )
        for section in touched - set(patch.keepFromActive or []):
            state = draft.sectionState.get(section) or SectionState()
            draft.sectionState[section] = SectionState(
                provenance="seller", changedFromActive=state.changedFromActive, status="ready"
            )
        return touched

    async def update_draft(
        self, ctx: TenantContext, patch: KitDraftPatch, if_match: str | None
    ) -> KitDraftView:
        require_write(ctx)
        brand, _ = await self._brand(ctx)
        draft, etag = await self._draft(ctx, brand)
        _check_etag(etag, if_match)
        if draft.runId and await self.active_run(ctx, brand) == draft.runId:
            raise JrError("BRANDKIT_RUN_ACTIVE", details={"runId": draft.runId})
        if not draft.profile.get("palette"):
            raise JrError(
                "BRANDKIT_EDIT_INVALID", details={"field": "draft", "reason": "incomplete"}
            )
        active = (
            await self._version(ctx, brand.id, draft.basedOnVersion)
            if draft.basedOnVersion
            else None
        )
        self._apply_patch(draft, patch, active)
        kept_files = set(patch.keepFromActive or []) & {"logo", "presets"}
        if kept_files and active is not None:
            await self._adopt_files(ctx, draft, active, kept_files)
        validator.refresh_derived(draft.profile)
        self._custom_contrast_warning(draft)
        try:
            validator.check_profile(draft.profile)
        except validator.ValidationFailed as exc:
            raise JrError(
                "BRANDKIT_EDIT_INVALID", details={"field": "profile", "reason": exc.codes[0][:120]}
            ) from exc
        draft.rubric = self._rubric_for(draft.profile, brand.id, brand.latestVersion + 1)
        draft.rulesPacks = rules_packs(draft.profile, self.catalogs)
        if active is not None:
            changed = set(changed_sections(draft.profile, active.profile))
            for section in SECTION_KEYS:
                if section in draft.sectionState:
                    draft.sectionState[section].changedFromActive = section in changed
        draft.updatedAt = iso()
        try:
            new_etag = await self.deps.repo.replace_draft(ctx, draft, etag)
        except PreconditionFailed as exc:
            raise JrError("BRANDKIT_CONFLICT") from exc
        return await self._draft_view(ctx, draft, new_etag)

    async def _adopt_files(
        self, ctx: TenantContext, draft: BrandKitDraft, active: BrandKitVersion, kept: set[str]
    ) -> None:
        """ "Pakai yang lama" for logo or presets also brings the active version's images."""
        from app.brand.models import BlobRef

        dst = draft_prefix(draft.brandId, draft.id)

        async def adopt(raw: Any) -> BlobRef:
            ref = BlobRef.model_validate(raw)
            name = ref.blob.rsplit("/", 1)[-1]
            data = await self.deps.blobs.get(ctx, ref)
            mime = "image/png" if name.endswith(".png") else "image/jpeg"
            return await self.deps.blobs.put(ctx, f"{dst}/{name}", data, mime)

        if "logo" in kept:
            draft.files.logo = {
                k: await adopt(v) for k, v in (active.files.get("logo") or {}).items()
            }
        if "presets" in kept:
            draft.files.previews = {
                k: await adopt(v) for k, v in (active.files.get("previews") or {}).items()
            }

    async def replace_draft_logo(
        self, ctx: TenantContext, asset_id: str, if_match: str | None
    ) -> KitDraftView:
        """Swap the draft's logo for another library logo without a kit run: the same code-only
        cleanup and variants as the `logo_clean` and `render` steps (constitution VI, the logo is
        never sent to an image model), with the draft's dark neutral for `onDark`."""
        import io

        from PIL import Image

        from app.brand import logo as logo_mod
        from app.brand.pipeline.logo_clean import _file

        require_write(ctx)
        brand, _ = await self._brand(ctx)
        draft, etag = await self._draft(ctx, brand)
        _check_etag(etag, if_match)
        if draft.runId and await self.active_run(ctx, brand) == draft.runId:
            raise JrError("BRANDKIT_RUN_ACTIVE", details={"runId": draft.runId})
        library = self.deps.library
        found = await library.repo.get_asset(ctx, asset_id)
        asset = found[0] if found else None
        if asset is None or not is_logo(asset) or asset.files.working is None:
            raise JrError("BRANDKIT_INPUT_INELIGIBLE", details={"assetIds": [asset_id]})
        data = await library.blobs.get(ctx, asset.files.working)
        with Image.open(io.BytesIO(data)) as raw:
            raw.load()
            image = raw.convert("RGBA") if raw.mode in ("RGBA", "LA", "P") else raw.convert("RGB")
        long_edge = self.catalogs.limit("workingLongEdge")
        image.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
        result = await logo_mod.clean(
            image, library.ai.segmenter, self.catalogs.tips["logoQuality"]
        )
        if result.rgba is None:
            raise JrError(
                "BRANDKIT_EDIT_INVALID", details={"field": "logo", "reason": "no_foreground"}
            )
        colors = draft.profile["palette"]["colors"]
        dark = next((c["hex"] for c in colors if c["role"] == "neutral"), "#1F1F1F")
        prefix = draft_prefix(brand.id, draft.id)
        refs = {
            name: await self.deps.blobs.put(
                ctx, f"{prefix}/logo_{_file(name)}.png", payload, "image/png"
            )
            for name, payload in logo_mod.variants(result.rgba, dark).items()
        }
        previous = draft.profile.get("logo") or {}
        # A leftover wordmark.png is not published: confirm copies only `files.logo` keys.
        draft.files.logo = refs
        draft.profile["logo"] = {
            "source": "upload",
            "assetId": asset.id,
            "quality": result.quality,
            "lettering": previous.get("lettering", "none")
            if previous.get("source") == "upload"
            else "none",
        }
        changed = (draft.sectionState.get("logo") or SectionState()).changedFromActive
        draft.sectionState["logo"] = SectionState(
            provenance="seller",
            changedFromActive=changed or previous.get("assetId") != asset.id,
            status="warning" if result.tips else "ready",
        )
        try:
            validator.check_profile(draft.profile)
        except validator.ValidationFailed as exc:
            raise JrError(
                "BRANDKIT_EDIT_INVALID", details={"field": "logo", "reason": exc.codes[0][:120]}
            ) from exc
        draft.updatedAt = iso()
        try:
            new_etag = await self.deps.repo.replace_draft(ctx, draft, etag)
        except PreconditionFailed as exc:
            raise JrError("BRANDKIT_CONFLICT") from exc
        return await self._draft_view(ctx, draft, new_etag)

    def _custom_contrast_warning(self, draft: BrandKitDraft) -> None:
        colors = draft.profile["palette"]["colors"]
        pairs = draft.profile["palette"]["approvedPairs"]
        paired = {x["text"] for x in pairs} | {x["background"] for x in pairs}
        draft.warnings = [w for w in draft.warnings if w.code != "palette.custom_low_contrast"]
        for color in colors:
            if color["provenance"] == "seller" and color["key"] not in paired:
                from app.brand.models import Warning_

                draft.warnings.append(
                    Warning_(
                        code="palette.custom_low_contrast",
                        section="palette",
                        params={"key": color["key"]},
                    )
                )

    async def discard_draft(self, ctx: TenantContext, if_match: str | None) -> None:
        require_write(ctx)
        brand, _ = await self._brand(ctx)
        draft, etag = await self._draft(ctx, brand)
        _check_etag(etag, if_match)
        if draft.runId and await self.active_run(ctx, brand) == draft.runId:
            raise JrError("BRANDKIT_RUN_ACTIVE", details={"runId": draft.runId})

        def clear(b: Brand) -> None:
            if b.draftId == draft.id:
                b.draftId = None

        await brands.update(self.deps, ctx, clear)
        await self.deps.repo.delete_draft(ctx, draft.id)
        await self.deps.blobs.delete_prefix(ctx, draft_prefix(brand.id, draft.id))
        await self.deps.audit.record(
            ctx, "brand.draft_discarded", target=f"brand:{brand.id}", before={"draftId": draft.id}
        )

    # Confirm, versions, rollback ---------------------------------------------------------------

    async def _publish(
        self,
        ctx: TenantContext,
        brand: Brand,
        *,
        profile: dict[str, Any],
        rules: list[dict[str, Any]],
        meta: KitMeta,
        src_prefix: str,
        logo_keys: set[str],
        origin: Origin,
    ) -> BrandKitVersion:
        """Create version n = latest + 1 (create-only), copy files, render the brand book and move
        the brand pointer. A lost race returns `BRANDKIT_CONFLICT`; the reconciler repairs a
        pointer that lags behind an existing version."""
        n = brand.latestVersion + 1
        dst = version_prefix(brand.id, n)
        rubric = self._rubric_for(profile, brand.id, n)
        files = await self._copy_files(ctx, src_prefix, dst)
        date = iso()[:10]
        for lang in ("id", "en"):
            text = brandbook.render(profile, rubric, version=n, effective_date=date, lang=lang)
            ref = await self.deps.blobs.put(
                ctx,
                f"{dst}/brandbook.{lang}.md",
                text.encode("utf-8"),
                "text/markdown; charset=utf-8",
            )
            files["brandbookId" if lang == "id" else "brandbookEn"] = ref
        stored_files = {
            "brandbookId": files["brandbookId"].model_dump(),
            "brandbookEn": files["brandbookEn"].model_dump(),
            "logo": {k: v.model_dump() for k, v in files["logo"].items() if k in logo_keys},
            "previews": {
                k: v.model_dump()
                for k, v in files["previews"].items()
                if k in {x["presetId"] for x in profile["stylePresets"]}
            },
        }
        if "swatches" in files:
            stored_files["swatches"] = files["swatches"].model_dump()
        version = BrandKitVersion(
            id=BrandKitVersion.doc_id(brand.id, n),
            tenantId=ctx.tenant_id,
            brandId=brand.id,
            version=n,
            profile=profile,
            rubric=rubric,
            rulesPacks=rules,
            origin=origin,
            confirmedBy=ctx.user_id,
            confirmedAt=iso(),
            files=stored_files,
            meta=meta,
        )
        try:
            await self.deps.repo.create_version(ctx, version)
        except Conflict as exc:
            raise JrError("BRANDKIT_CONFLICT") from exc

        def activate(b: Brand) -> None:
            b.latestVersion = max(b.latestVersion, n)
            b.activeVersion = n

        await brands.update(self.deps, ctx, activate)
        return version

    def _summary(self, version: BrandKitVersion, active: int | None) -> KitVersionSummary:
        return KitVersionSummary(
            version=version.version,
            active=version.version == active,
            origin=OriginView(
                kind=version.origin.kind,
                rollbackOf=version.origin.rollbackOf,
                basedOnVersion=version.origin.basedOnVersion,
            ),
            confirmedBy=version.confirmedBy,
            confirmedAt=version.confirmedAt,
            paletteHex=[c["hex"] for c in version.profile.get("palette", {}).get("colors", [])],
        )

    async def confirm_draft(
        self, ctx: TenantContext, if_match: str | None, *, origin_kind: str | None = None
    ) -> KitVersionSummary:
        require_write(ctx)
        brand, _ = await self._brand(ctx)
        draft, etag = await self._draft(ctx, brand)
        _check_etag(etag, if_match)
        if draft.runId and await self.active_run(ctx, brand) == draft.runId:
            raise JrError("BRANDKIT_RUN_ACTIVE", details={"runId": draft.runId})
        blockers = validator.seller_blockers(draft.profile, draft.rubric)
        if blockers:
            raise JrError(
                "BRANDKIT_BLOCKED_TERMS",
                details={"terms": [{"section": b["section"], "term": b["term"]} for b in blockers]},
            )
        try:
            validator.check_profile(draft.profile)
        except validator.ValidationFailed as exc:
            raise JrError(
                "BRANDKIT_EDIT_INVALID", details={"field": "profile", "reason": exc.codes[0][:120]}
            ) from exc
        edited = (
            any(s.provenance == "seller" for s in draft.sectionState.values())
            or draft.runId is None
        )
        kind = origin_kind or ("edited" if edited else "generated")
        with brandkit_span("confirm", ctx, kit_version=brand.latestVersion + 1):
            version = await self._publish(
                ctx,
                brand,
                profile=draft.profile,
                rules=draft.rulesPacks,
                meta=draft.meta,
                src_prefix=draft_prefix(brand.id, draft.id),
                logo_keys=set(draft.files.logo),
                origin=Origin(
                    kind=kind,
                    sourceRunId=draft.runId,
                    sourceDraftId=draft.id,
                    basedOnVersion=brand.activeVersion,
                ),  # type: ignore[arg-type]
            )

        def clear(b: Brand) -> None:
            if b.draftId == draft.id:
                b.draftId = None

        await brands.update(self.deps, ctx, clear)
        await self.deps.repo.delete_draft(ctx, draft.id)
        await self.deps.blobs.delete_prefix(ctx, draft_prefix(brand.id, draft.id))
        await self.deps.audit.record(
            ctx,
            "brand.kit_confirmed",
            target=f"brand:{brand.id}:v{version.version}",
            before={"activeVersion": brand.activeVersion},
            after={"activeVersion": version.version, "origin": kind},
        )
        return self._summary(version, version.version)

    async def list_versions(self, ctx: TenantContext) -> KitVersionList:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        versions = await self.deps.repo.list_versions(ctx, brand.id)
        return KitVersionList(items=[self._summary(v, brand.activeVersion) for v in versions])

    async def get_version(self, ctx: TenantContext, number: int) -> KitVersionView:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        version = await self._version(ctx, brand.id, number)
        if version is None:
            raise JrError("NOT_FOUND")
        return KitVersionView(
            version=version.version,
            active=version.version == brand.activeVersion,
            kit=version.to_view(),
            links=await self._links(ctx, version.files),
        )

    async def rollback(self, ctx: TenantContext, number: int) -> KitVersionSummary:
        require_write(ctx)
        brand, _ = await self._brand(ctx)
        source = await self._version(ctx, brand.id, number)
        if source is None:
            raise JrError("NOT_FOUND")
        if brand.activeVersion == number:
            raise JrError("BRANDKIT_ALREADY_ACTIVE", details={"version": number})
        version = await self._publish(
            ctx,
            brand,
            profile=copy.deepcopy(source.profile),
            rules=copy.deepcopy(source.rulesPacks),
            meta=source.meta,
            src_prefix=version_prefix(brand.id, number),
            logo_keys=set(source.files.get("logo") or {}),
            origin=Origin(kind="rollback", basedOnVersion=brand.activeVersion, rollbackOf=number),
        )
        await self.deps.audit.record(
            ctx,
            "brand.kit_rolled_back",
            target=f"brand:{brand.id}:v{version.version}",
            before={"activeVersion": brand.activeVersion},
            after={"activeVersion": version.version, "rollbackOf": number},
        )
        return self._summary(version, version.version)

    async def brandbook_link(self, ctx: TenantContext, number: int, lang: str) -> ReadLink:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        version = await self._version(ctx, brand.id, number)
        if version is None:
            raise JrError("NOT_FOUND")
        from app.brand.models import BlobRef

        ref = version.files.get("brandbookId" if lang == "id" else "brandbookEn")
        if not ref:
            raise JrError("NOT_FOUND")
        url = await self.deps.blobs.read_link(ctx, BlobRef.model_validate(ref))
        return ReadLink(url=url, expiresAt=links_expire_at())

    # Resolve -----------------------------------------------------------------------------------

    async def resolve(
        self, ctx: TenantContext, *, version: int | None = None
    ) -> dict[str, Any] | None:
        """Resolved Brand v1 `{profile, rubric, rules_packs}` for the active or an exact version;
        None when the tenant has no active version (`BRAND_KIT_NONE`). Stable signature for 006,
        007, 008 and 011."""
        if ctx.tenant_id is None:  # pragma: no cover - defensive, contexts always carry a tenant
            raise JrError("TENANT_FORBIDDEN")
        found = await self.deps.repo.get_brand(ctx)
        if found is None:
            return None
        brand = found[0]
        if brand.tenantId != ctx.tenant_id:
            raise JrError("TENANT_FORBIDDEN")
        number = version if version is not None else brand.activeVersion
        if number is None:
            return None
        kit = await self._version(ctx, brand.id, number)
        if kit is None or kit.tenantId != ctx.tenant_id:
            return None
        profile = copy.deepcopy(kit.profile)
        warnings: list[dict[str, str]] = []
        kept = []
        for product in profile.get("products", []):
            got = await self.deps.library.repo.get_cluster(ctx, product["skuClusterId"])
            if got is None or getattr(got[0], "mergedInto", None):
                warnings.append({"code": "product.missing", "ref": product["skuClusterId"]})
                continue
            kept.append(product)
        profile["products"] = kept
        reg, _ = await self._regulated(ctx, brand.id)
        names = {p["skuClusterId"]: p.get("name") for p in kept}
        products = regulated.products_status(reg, names, self.catalogs.regulated)
        return {
            "schemaVersion": 1,
            "brandId": brand.id,
            "kitVersion": kit.version,
            "source": "auto_brand_kit",
            "profile": profile,
            "rubric": kit.rubric,
            "rules_packs": self._resolve_pack_refs(kit.rulesPacks, ctx.tenant_id),
            "regulated": {
                "revision": reg.revision if reg else 0,
                "verified": False,
                "products": [
                    {
                        "skuClusterId": p.skuClusterId,
                        "halal": p.halal.model_dump(exclude_none=True),
                        "registrations": [r.model_dump() for r in p.registrations],
                    }
                    for p in products
                ],
            },
            "warnings": warnings,
        }

    def _resolve_pack_refs(
        self, refs: list[dict[str, Any]], tenant_id: str | None
    ) -> list[dict[str, Any]]:
        """Non-channel pack references report `resolved: true` with the version the rules engine
        uses (FR-017); channel packs stay unresolved until 009 publishes them."""
        out = copy.deepcopy(refs)
        if self.pack_lookup is None:
            return out
        for ref in out:
            pack_id = str(ref.get("packId") or "")
            if pack_id.startswith("channel/") or ref.get("scope") == "channel":
                continue
            version = self.pack_lookup(pack_id, tenant_id)
            if version is not None:
                ref["resolved"] = True
                ref["version"] = version
        return out

    async def product_regulated(self, ctx: TenantContext, sku_cluster_id: str) -> ProductRegulated:
        brand, _ = await self._brand(ctx)
        reg, _ = await self._regulated(ctx, brand.id)
        for product in regulated.products_status(
            reg, {sku_cluster_id: None}, self.catalogs.regulated
        ):
            if product.skuClusterId == sku_cluster_id:
                return product
        from app.brand.models import HalalStatus

        return ProductRegulated(skuClusterId=sku_cluster_id, halal=HalalStatus(status="none"))

    # Regulated profile -------------------------------------------------------------------------

    async def _sku_names(self, ctx: TenantContext) -> dict[str, str | None]:
        clusters = await self.deps.library.repo.list_clusters(ctx)
        return {c.id: c.name for c, _ in clusters if not c.mergedInto}

    def _regulated_view(
        self,
        doc: BrandRegulated | None,
        etag: str,
        names: dict[str, str | None],
        warnings: list[dict[str, str]] | None = None,
    ) -> RegulatedProfileView:
        rules = self.catalogs.regulated
        reminder = int(rules.get("reminderDays", 30))
        certs = []
        if doc is not None:
            for cert in doc.halalCertificates:
                certs.append(
                    HalalCertificateView(
                        **cert.model_dump(exclude={"verified"}),
                        status=regulated.cert_status(cert.expiresAt, reminder),  # type: ignore[arg-type]
                    )
                )
        return RegulatedProfileView(
            etag=etag,
            revision=doc.revision if doc else 0,
            halalCertificates=certs,
            registrations=[
                RegistrationOut(**r.model_dump(exclude={"verified"}))
                for r in (doc.registrations if doc else [])
            ],
            products=regulated.products_status(doc, names, rules),
            attestedBy=doc.attestedBy if doc else None,
            attestedAt=doc.attestedAt if doc else None,
            warnings=[RegulatedWarning(**w) for w in (warnings or [])],
        )

    async def get_regulated(self, ctx: TenantContext) -> RegulatedProfileView:
        require_read(ctx)
        brand, _ = await self._brand(ctx)
        doc, etag = await self._regulated(ctx, brand.id)
        return self._regulated_view(doc, etag, await self._sku_names(ctx))

    async def put_regulated(
        self, ctx: TenantContext, body: RegulatedProfilePut, if_match: str | None
    ) -> RegulatedProfileView:
        require_write(ctx)
        if ctx.demo:
            raise JrError("DEMO_READ_ONLY")
        if not body.attestation:
            raise JrError("REGULATED_ATTESTATION_REQUIRED")
        brand, _ = await self._brand(ctx)
        current, etag = await self._regulated(ctx, brand.id)
        _check_etag(etag, if_match)
        names = await self._sku_names(ctx)
        photo_ids = [c.photoAssetId for c in body.halalCertificates if c.photoAssetId]
        assets = (
            {a.id for a, _ in await self.deps.library.repo.get_assets(ctx, photo_ids)}
            if photo_ids
            else set()
        )
        try:
            certs, regs, warnings = regulated.validate_put(
                body.halalCertificates,
                body.registrations,
                known_skus=set(names),
                known_assets=assets,
                rules=self.catalogs.regulated,
            )
        except regulated.FormatInvalid as exc:
            raise JrError("REGULATED_FORMAT_INVALID", details={"items": exc.items}) from exc
        known_ids = {c.certId for c in current.halalCertificates} if current else set()
        for cert in certs:
            if not cert["certId"] or cert["certId"] not in known_ids:
                cert["certId"] = f"hc-{ulid()}"
        now = iso()
        doc = BrandRegulated(
            id=regulated_id(brand.id),
            tenantId=ctx.tenant_id,
            brandId=brand.id,
            revision=(current.revision if current else 0) + 1,
            halalCertificates=[HalalCertificate(**c) for c in certs],
            registrations=[Registration(**r) for r in regs],
            attestedBy=ctx.user_id,
            attestedAt=now,
            updatedAt=now,
        )
        try:
            new_etag = await self.deps.repo.put_regulated(ctx, doc, etag if current else None)
        except (PreconditionFailed, Conflict) as exc:
            raise JrError("BRANDKIT_CONFLICT") from exc

        def mirror(b: Brand) -> None:
            b.regulatedRevision = doc.revision

        await brands.update(self.deps, ctx, mirror)
        await self.deps.audit.record(
            ctx,
            "brand.regulated_updated",
            target=f"brand:{brand.id}:regulated:{doc.revision}",
            before=_regulated_audit(current),
            after=_regulated_audit(doc),
        )
        return self._regulated_view(doc, new_etag, names, warnings)

    # Auto-start (R17) --------------------------------------------------------------------------

    async def on_library_ingest_succeeded(
        self, ctx: TenantContext, ingest_run_id: str
    ) -> str | None:
        """Start the first kit run after the first successful ingest; returns the follow-up
        run id."""
        if self.runs is None:
            return None
        try:
            brand, _ = await self._brand(ctx)
            if brand.autoStart != "pending" or brand.activeVersion is not None or brand.draftId:
                return None
            if await self.active_run(ctx, brand):
                return None
            suggestions = await self.suggest_inputs(ctx)
            if (
                len(suggestions.productAssetIds) < suggestions.minProducts
                or suggestions.blockedReason
            ):
                return None
            raw = {
                "logoAssetId": suggestions.logoAssetId,
                "noLogo": suggestions.logoAssetId is None,
                "productAssetIds": suggestions.productAssetIds,
                "businessName": brand.name,
                "answers": suggestions.answers.model_dump(exclude_none=True),
                "replaceDraft": False,
                "reason": "autostart",
            }
            accepted = await self.runs.start(ctx, "brand_kit", raw, permission="brand.write")
            await self.deps.audit.record(
                ctx,
                "brand.autostart_triggered",
                target=f"brand:{brand.id}",
                after={"runId": accepted.runId, "ingestRunId": ingest_run_id},
            )
            return accepted.runId
        except JrError as exc:
            logger.info("brand kit auto-start skipped: %s", exc.code)
        except Exception:  # noqa: BLE001 - auto-start never fails the ingest run
            logger.exception("brand kit auto-start failed")
        return None


def _regulated_audit(doc: BrandRegulated | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    return {
        "revision": doc.revision,
        "halalCertificates": [
            c.model_dump(include={"number", "issuer", "expiresAt", "skuClusterIds"})
            for c in doc.halalCertificates
        ],
        "registrations": [
            r.model_dump(include={"skuClusterId", "type", "number"}) for r in doc.registrations
        ],
    }
