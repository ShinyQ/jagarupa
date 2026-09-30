"""Dependencies of the brand slice (composition in `app.services`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.brand.ai import BrandModel
    from app.brand.catalogs import BrandCatalogs
    from app.brand.repository import BrandRepository
    from app.brand.storage import BrandBlobStore
    from app.core.config import Settings
    from app.library.ports import LibraryDeps
    from app.tenancy.audit import AuditWriter
    from app.tenancy.repository import UserRepository


@dataclass
class BrandDeps:
    settings: Settings
    catalogs: BrandCatalogs
    repo: BrandRepository
    blobs: BrandBlobStore
    library: LibraryDeps
    model: BrandModel
    audit: AuditWriter
    users: UserRepository | None = None
