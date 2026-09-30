"""In-process doubles of the brand ports (test fixtures only, never a runtime mode)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from app.brand.ai import ModelFailed, ModelResult, Usage
from app.brand.models import BlobRef, Brand, BrandKitDraft, BrandKitVersion, BrandRegulated
from app.brand.repository import brand_id_for, regulated_id
from app.core.errors import JrError
from app.core.ids import iso
from app.db.errors import Conflict, PreconditionFailed
from app.tenancy.blob_paths import BlobLocation, assert_owned, resolve


def _c(doc: Any) -> Any:
    return copy.deepcopy(doc)


class MemBrandRepository:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], tuple[dict[str, Any], int]] = {}

    def _put(self, ctx, doc: dict[str, Any], etag: str | None, create: bool = False) -> str:
        assert doc["tenantId"] == ctx.tenant_id, "document tenant must match context"
        key = (ctx.tenant_id, doc["id"])
        current = self.docs.get(key)
        if create and current is not None:
            raise Conflict(doc["id"])
        if etag is not None and (current is None or str(current[1]) != str(etag).strip('"')):
            raise PreconditionFailed(doc["id"])
        version = (current[1] + 1) if current else 1
        self.docs[key] = (_c(doc), version)
        return str(version)

    def _get(self, ctx, item_id: str, type_: str):
        found = self.docs.get((ctx.tenant_id, item_id))
        if found is None or found[0].get("type") != type_:
            return None
        return _c(found[0]), str(found[1])

    def of(self, tenant_id: str, type_: str) -> list[dict[str, Any]]:
        return [
            _c(d)
            for (t, _), (d, _) in self.docs.items()
            if t == tenant_id and d.get("type") == type_
        ]

    async def get_brand(self, ctx):
        got = self._get(ctx, brand_id_for(ctx.tenant_id), "brand")
        return (Brand.model_validate(got[0]), got[1]) if got else None

    async def create_brand(self, ctx, brand: Brand) -> str:
        return self._put(ctx, brand.to_doc(), None, create=True)

    async def replace_brand(self, ctx, brand: Brand, etag: str | None) -> str:
        return self._put(ctx, brand.to_doc(), etag)

    async def get_draft(self, ctx, draft_id: str):
        got = self._get(ctx, draft_id, "brand_kit_draft")
        return (BrandKitDraft.model_validate(got[0]), got[1]) if got else None

    async def create_draft(self, ctx, draft: BrandKitDraft) -> str:
        return self._put(ctx, draft.to_doc(), None, create=True)

    async def replace_draft(self, ctx, draft: BrandKitDraft, etag: str | None) -> str:
        return self._put(ctx, draft.to_doc(), etag)

    async def delete_draft(self, ctx, draft_id: str) -> None:
        self.docs.pop((ctx.tenant_id, draft_id), None)

    async def list_drafts(self, ctx) -> list[BrandKitDraft]:
        return [BrandKitDraft.model_validate(d) for d in self.of(ctx.tenant_id, "brand_kit_draft")]

    async def get_version(self, ctx, brand_id: str, version: int):
        got = self._get(ctx, BrandKitVersion.doc_id(brand_id, version), "brand_kit_version")
        return BrandKitVersion.model_validate(got[0]) if got else None

    async def create_version(self, ctx, version: BrandKitVersion) -> None:
        self._put(ctx, version.to_doc(), None, create=True)

    async def list_versions(self, ctx, brand_id: str) -> list[BrandKitVersion]:
        docs = [d for d in self.of(ctx.tenant_id, "brand_kit_version") if d["brandId"] == brand_id]
        return sorted((BrandKitVersion.model_validate(d) for d in docs), key=lambda v: -v.version)

    async def get_regulated(self, ctx, brand_id: str):
        got = self._get(ctx, regulated_id(brand_id), "brand_regulated")
        return (BrandRegulated.model_validate(got[0]), got[1]) if got else None

    async def put_regulated(self, ctx, doc: BrandRegulated, etag: str | None) -> str:
        return self._put(ctx, doc.to_doc(), etag, create=etag is None)

    async def system_tenants_with_brands(self) -> list[str]:
        return sorted({t for (t, _), (d, _) in self.docs.items() if d.get("type") == "brand"})


class MemBrandBlobs:
    def __init__(self) -> None:
        self.blobs: dict[str, tuple[bytes, str, str]] = {}

    async def put(self, ctx, relative: str, data: bytes, mime: str) -> BlobRef:
        loc = resolve(ctx, "brandkits", relative)
        self.blobs[loc.blob_name] = (bytes(data), mime, iso())
        return BlobRef(container="brandkits", blob=loc.blob_name)

    async def get(self, ctx, ref: BlobRef) -> bytes:
        assert_owned(ctx, BlobLocation(ref.container, ref.blob))
        if ref.blob not in self.blobs:
            raise JrError("NOT_FOUND")
        return self.blobs[ref.blob][0]

    async def copy_prefix(self, ctx, src: str, dst: str) -> dict[str, BlobRef]:
        s, d = resolve(ctx, "brandkits", src).blob_name, resolve(ctx, "brandkits", dst).blob_name
        out = {}
        for name, value in list(self.blobs.items()):
            if name.startswith(s + "/"):
                rest = name[len(s) + 1 :]
                self.blobs[f"{d}/{rest}"] = value
                out[rest] = BlobRef(container="brandkits", blob=f"{d}/{rest}")
        return out

    async def delete_prefix(self, ctx, relative: str) -> int:
        prefix = resolve(ctx, "brandkits", relative).blob_name + "/"
        gone = [n for n in self.blobs if n.startswith(prefix)]
        for name in gone:
            del self.blobs[name]
        return len(gone)

    async def list_prefixes(self, ctx, relative: str) -> dict[str, str]:
        prefix = resolve(ctx, "brandkits", relative).blob_name + "/"
        out: dict[str, str] = {}
        for name, (_, _, stamp) in self.blobs.items():
            if name.startswith(prefix):
                child = name[len(prefix) :].split("/", 1)[0]
                out[child] = max(out.get(child, ""), stamp)
        return out

    async def read_link(self, ctx, ref: BlobRef, minutes: int = 15) -> str:
        assert_owned(ctx, BlobLocation(ref.container, ref.blob))
        return f"https://blob.test/{ref.container}/{ref.blob}?se={minutes}m&sig=test"

    def of(self, tenant_id: str) -> list[str]:
        return [n for n in self.blobs if n.startswith(f"{tenant_id}/")]


def default_analysis(*, prohibited: str = "none", has_logo: bool = True) -> dict[str, Any]:
    return {
        "categoryGuess": "makanan_olahan",
        "categoryConfidence": 0.9,
        "prohibitedProduct": prohibited,
        "logo": {
            "lettering": "rounded",
            "isScreenshot": False,
            "isSkewed": False,
            "hasClutter": False,
            "textInLogo": "Bu Sari",
        }
        if has_logo
        else None,
        "photos": [
            {
                "index": 0,
                "lighting": "natural_morning",
                "background": "meja kayu",
                "props": ["daun pisang"],
                "angle": "high_45",
                "labelText": "KERIPIK",
                "issues": ["none"],
            }
        ],
        "overall": {
            "dominantLighting": "cahaya pagi",
            "gradeTendency": "warm",
            "settingHints": ["dapur"],
        },
    }


def _bi(text: str) -> dict[str, str]:
    return {"id": text, "en": text}


def default_synthesis() -> dict[str, Any]:
    return {
        "colors": [
            {"ref": "c0", "role": "primary", "nameId": "Merah Cabai", "nameEn": "Chili Red"},
            {
                "ref": "c1",
                "role": "secondary",
                "nameId": "Krem Singkong",
                "nameEn": "Cassava Cream",
            },
            {"ref": "c2", "role": "accent", "nameId": "Hijau Daun", "nameEn": "Leaf Green"},
            {
                "ref": "neutral_dark",
                "role": "neutral",
                "nameId": "Arang Hangat",
                "nameEn": "Warm Charcoal",
            },
            {
                "ref": "neutral_light",
                "role": "neutral",
                "nameId": "Putih Beras",
                "nameEn": "Rice White",
            },
        ],
        "dropCandidates": [],
        "fontPairings": [
            {
                "headline": "Baloo 2",
                "headlineWeight": 800,
                "body": "Nunito",
                "bodyWeight": 600,
                "legal": "Inter",
            },
            {
                "headline": "Poppins",
                "headlineWeight": 700,
                "body": "Nunito",
                "bodyWeight": 400,
                "legal": "Inter",
            },
            {
                "headline": "Plus Jakarta Sans",
                "headlineWeight": 800,
                "body": "Plus Jakarta Sans",
                "bodyWeight": 500,
                "legal": "Inter",
            },
        ],
        "chosenPairing": 0,
        "tone": {
            "principles": [_bi("hangat"), _bi("jujur"), _bi("seru")],
            "register": "santai_umkm",
            "sapaan": "kak",
            "emojiMax": 2,
            "samples": [
                _bi("Keripik singkong 200 g, pedas level 3. Digoreng pagi ini di Bekasi."),
                _bi("Stok baru jam 10 ya, kak. Rp25.000 per bungkus."),
                _bi("Renyahnya tahan seminggu. Di era digital semua serba cepat."),
            ],
        },
        "photography": {
            "lighting": _bi("cahaya jendela pagi"),
            "backgrounds": [_bi("meja kayu")],
            "props": [_bi("daun pisang")],
            "angle": _bi("sudut 45 derajat"),
            "grade": _bi("hangat alami"),
            "sceneLibrary": [_bi(f"adegan {n}") for n in range(5)],
        },
        "presets": [
            {
                "presetId": "pagi_di_warung",
                "default": True,
                "temperatureDelta": 0,
                "saturationDelta": 0,
                "grainDelta": 0,
            },
            {
                "presetId": "flatlay_pasar",
                "default": False,
                "temperatureDelta": 900,
                "saturationDelta": 0,
                "grainDelta": 0,
            },
            {
                "presetId": "kertas_polos",
                "default": False,
                "temperatureDelta": 0,
                "saturationDelta": 0,
                "grainDelta": 0,
            },
            {
                "presetId": "teras_golden_hour",
                "default": False,
                "temperatureDelta": 0,
                "saturationDelta": 0,
                "grainDelta": 0,
            },
        ],
        "do": [_bi(f"Lakukan hal {n}") for n in range(5)],
        "dont": [_bi("Jangan klaim menyembuhkan"), *[_bi(f"Hindari hal {n}") for n in range(4)]],
        "tagline": _bi("Pedasnya jujur, renyahnya awet"),
    }


class FakeBrandModel:
    """Deterministic structured outputs validated through the caller's validator."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.fail: set[str] = set()
        self.prohibited = "none"
        self.override: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}

    async def structured(self, schema_name, system, content, *, user, validate) -> ModelResult:
        self.calls.append(schema_name)
        if schema_name in self.fail:
            raise ModelFailed(Usage(calls=2, fallbackCalls=1))
        if schema_name == "photo-analysis.v1":
            data = default_analysis(prohibited=self.prohibited)
        else:
            data = default_synthesis()
        if schema_name in self.override:
            data = self.override[schema_name](data)
        data = validate(data)
        return ModelResult(
            data=data,
            deployment="chat",
            model="gpt-6-luna",
            effort="xhigh",
            fallback_used=False,
            usage=Usage(calls=1, inputTokens=100, outputTokens=50, reasoningTokens=20),
        )
