"""Library caps (FR-003, FR-005): one set from `config/library.yaml`, no tier."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from typing import TYPE_CHECKING

from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.library.models import CreateBatchFile, LibraryLimits

if TYPE_CHECKING:
    from app.library.config import LibraryConfig
    from app.library.ports import LibraryRepository
    from app.tenancy.context import TenantContext

INGEST_WINDOW = timedelta(days=30)


def normalize_mime(value: str | None) -> str:
    return (value or "").split(";", 1)[0].strip().lower()


def check_file(config: LibraryConfig, file_name: str, mime: str, size: int) -> None:
    if normalize_mime(mime) not in config.acceptedMimes:
        raise JrError("LIBRARY_UNSUPPORTED_TYPE", details={"fileName": file_name})
    if size > config.caps.maxFileBytes:
        raise JrError(
            "LIBRARY_FILE_TOO_LARGE",
            details={"fileName": file_name, "max": config.caps.maxFileBytes},
        )


def check_batch(config: LibraryConfig, files: Sequence[CreateBatchFile]) -> None:
    """Batch size, per-file type and size; raised before any bytes move."""
    if len(files) > config.caps.maxBatchFiles:
        raise JrError("LIBRARY_BATCH_TOO_LARGE", details={"max": config.caps.maxBatchFiles})
    for item in files:
        check_file(config, item.fileName, item.mime, item.bytes)


def check_caps(config: LibraryConfig, *, new: int, active: int, ingested30: int) -> None:
    caps = config.caps
    if new <= 0:
        return
    if active + new > caps.maxActiveAssets:
        raise JrError(
            "LIBRARY_CAP_REACHED",
            details={"cap": "active", "limit": caps.maxActiveAssets, "current": active},
        )
    if ingested30 + new > caps.maxIngestPer30Days:
        raise JrError(
            "LIBRARY_CAP_REACHED",
            details={"cap": "ingest30d", "limit": caps.maxIngestPer30Days, "current": ingested30},
        )


def window_start() -> str:
    return iso(utcnow() - INGEST_WINDOW)


async def usage(
    config: LibraryConfig, repo: LibraryRepository, ctx: TenantContext
) -> LibraryLimits:
    caps = config.caps
    return LibraryLimits(
        maxBatchFiles=caps.maxBatchFiles,
        maxFileBytes=caps.maxFileBytes,
        maxActiveAssets=caps.maxActiveAssets,
        activeAssets=await repo.count_active(ctx),
        maxIngestPer30Days=caps.maxIngestPer30Days,
        ingested30Days=await repo.count_created_since(ctx, window_start()),
    )
