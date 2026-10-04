"""Per-run state of the kit workflow and the draft writer shared by its executors."""

from __future__ import annotations

import asyncio
import io
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from PIL import Image

from app.brand.ai import ModelResult, Usage
from app.brand.logo import LogoResult
from app.brand.models import BrandKitDraft, BrandKitRunData, SectionState
from app.brand.palette import PaletteResult
from app.brand.ports import BrandDeps
from app.brand.storage import draft_prefix
from app.brand.validator import Composed
from app.core.ids import iso
from app.db.errors import PreconditionFailed
from app.library.models import LibraryAsset
from app.tenancy.context import TenantContext


class KitFailure(Exception):
    """Ends the kit run with a stable code (mapped to `RunFailed`)."""

    def __init__(self, code: str, *, blocked: bool = False, category: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.blocked = blocked
        self.category = category


@dataclass
class RunEventOut:
    type: str
    data: dict[str, Any]


def progress(step: str, percent: int) -> RunEventOut:
    return RunEventOut(
        "run.progress",
        {
            "step": f"brandkit.{step}",
            "messageKey": f"brandkit.progress.{step}",
            "percent": max(0, min(100, int(percent))),
        },
    )


@dataclass
class ProductInput:
    asset: LibraryAsset
    image: Image.Image
    mask: Image.Image | None
    jpeg: bytes


@dataclass
class KitState:
    deps: BrandDeps
    ctx: TenantContext
    run_id: str
    data: BrandKitRunData
    brand_id: str
    business_name: str
    cancelled: Callable[[], bool]
    draft: BrandKitDraft | None = None
    draft_etag: str = ""
    logo_asset: LibraryAsset | None = None
    logo_image: Image.Image | None = None
    # The logo as uploaded with its alpha (None when it has none); `logo_image` is flattened RGB.
    logo_rgba: Image.Image | None = None
    products: list[ProductInput] = field(default_factory=list)
    logo: LogoResult | None = None
    palette: PaletteResult | None = None
    analysis: ModelResult | None = None
    synthesis: ModelResult | None = None
    composed: Composed | None = None
    failure: KitFailure | None = None
    usage: Usage = field(default_factory=Usage)
    segmentations: int = 0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    logo_done: asyncio.Event = field(default_factory=asyncio.Event)

    @property
    def prefix(self) -> str:
        assert self.draft is not None
        return draft_prefix(self.brand_id, self.draft.id)

    def stopped(self) -> bool:
        return self.failure is not None or self.cancelled()

    async def put_file(self, name: str, data: bytes, mime: str):
        return await self.deps.blobs.put(self.ctx, f"{self.prefix}/{name}", data, mime)

    async def save_draft(self, change: Callable[[BrandKitDraft], None]) -> None:
        """Apply `change` to the draft and persist it (serialized; retried on a stale ETag)."""
        async with self.lock:
            assert self.draft is not None
            for _ in range(3):
                change(self.draft)
                self.draft.updatedAt = iso()
                try:
                    self.draft_etag = await self.deps.repo.replace_draft(
                        self.ctx, self.draft, self.draft_etag
                    )
                    return
                except PreconditionFailed:
                    found = await self.deps.repo.get_draft(self.ctx, self.draft.id)
                    if found is None:
                        raise
                    self.draft, self.draft_etag = found
            raise PreconditionFailed(self.draft.id)

    def mark(self, draft: BrandKitDraft, section: str, status: str = "ready") -> None:
        draft.sectionState[section] = SectionState(provenance="generated", status=status)  # type: ignore[arg-type]

    def section_event(self, section: str, warning_codes: list[str] | None = None) -> RunEventOut:
        assert self.draft is not None
        data: dict[str, Any] = {
            "draftId": self.draft.id,
            "section": section,
            "status": "warning" if warning_codes else "ready",
        }
        if warning_codes:
            data["warningCodes"] = list(dict.fromkeys(warning_codes))[:10]
        return RunEventOut("brandkit.section_ready", data)


def jpeg_bytes(image: Image.Image, long_edge: int, quality: int = 85) -> bytes:
    img = image.convert("RGB")
    img.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()
