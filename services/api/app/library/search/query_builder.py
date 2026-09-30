"""The only way to build a library search query (FR-027, research R10).

`LibrarySearchQuery` cannot be built without a `TenantContext`; the tenant id is validated against
the tenant id pattern before interpolation and the filter always starts with
`tenantId eq '<id>' and kind eq 'library'`. Every other filter value is either restricted to a
known enum or escaped as an OData string literal (single quotes doubled).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import TYPE_CHECKING, Literal

from app.library.models import CATEGORIES

if TYPE_CHECKING:
    from app.library.ports import AssetFilter
    from app.tenancy.context import TenantContext

TENANT_ID = re.compile(r"^t-[a-z0-9-]{3,60}$")
USER_TOP = 24

QUALITY_BANDS = frozenset({"good", "fair", "poor"})
CUTOUT_STATUSES = frozenset({"none", "ready", "needs_review", "failed"})
CONSENTS = frozenset({"not_applicable", "unknown", "granted", "declined"})
INDEXED_STATUSES = frozenset({"ready", "needs_review"})
FACETS = frozenset({"category", "skuClusterId", "qualityBand", "consentStatus", "cutoutStatus"})

Variant = Literal["user", "similar", "ids"]


def odata_string(value: str) -> str:
    """OData string literal with single quotes doubled."""
    return "'" + str(value).replace("'", "''") + "'"


def _enum(value: str, allowed: Iterable[str], name: str) -> str:
    if value not in allowed:
        raise ValueError(f"invalid {name}: {value!r}")
    return value


def _any_of(field: str, values: Iterable[str]) -> str:
    return "(" + " or ".join(f"{field} eq {odata_string(v)}" for v in values) + ")"


class LibrarySearchQuery:
    """Immutable search request for `LibrarySearchIndex.query`."""

    __slots__ = (
        "tenant_id",
        "variant",
        "search_text",
        "vector_text",
        "image_vector",
        "categories",
        "flt",
        "statuses",
        "eligible",
        "exclude_ids",
        "ids",
        "top",
        "skip",
        "select",
        "facets",
        "semantic",
        "filter",
    )

    def __init__(
        self,
        ctx: TenantContext,
        *,
        variant: Variant = "user",
        search_text: str | None = None,
        vector_text: str | None = None,
        image_vector: list[float] | None = None,
        categories: Iterable[str] = (),
        flt: AssetFilter | None = None,
        statuses: Iterable[str] = (),
        eligible: bool = False,
        exclude_ids: Iterable[str] = (),
        ids: Iterable[str] = (),
        top: int = USER_TOP,
        skip: int = 0,
        select: Iterable[str] = ("id",),
        facets: Iterable[str] = (),
        semantic: bool = False,
    ) -> None:
        from app.tenancy.context import TenantContext

        if not isinstance(ctx, TenantContext):
            raise TypeError("LibrarySearchQuery requires a TenantContext")
        tenant_id = ctx.tenant_id
        if not isinstance(tenant_id, str) or not TENANT_ID.match(tenant_id):
            raise ValueError("invalid tenant id for search filter")
        self.tenant_id = tenant_id
        self.variant = variant
        self.search_text = (search_text or "").strip()[:200] or None
        self.vector_text = (vector_text or "").strip()[:2000] or None
        self.image_vector = list(image_vector) if image_vector else None
        self.categories = tuple(_enum(c, CATEGORIES, "category") for c in categories)
        self.flt = flt
        self.statuses = tuple(statuses)
        self.eligible = eligible
        self.exclude_ids = tuple(exclude_ids)
        self.ids = tuple(ids)
        self.top = max(1, min(int(top), 100))
        self.skip = max(0, int(skip))
        self.select = tuple(select)
        self.facets = tuple(_enum(f, FACETS, "facet") for f in facets)
        self.semantic = semantic and self.search_text is not None
        self.filter = self._build_filter()

    # Variants ------------------------------------------------------------------------------

    @classmethod
    def user_search(
        cls,
        ctx: TenantContext,
        text: str,
        *,
        flt: AssetFilter | None = None,
        top: int = USER_TOP,
        skip: int = 0,
        facets: Iterable[str] = (),
    ) -> LibrarySearchQuery:
        """Hybrid keyword + text vector with the semantic ranker over primary documents."""
        return cls(
            ctx,
            variant="user",
            search_text=text,
            vector_text=text,
            flt=flt,
            top=top,
            skip=skip,
            facets=facets,
            semantic=True,
        )

    @classmethod
    def similar(
        cls,
        ctx: TenantContext,
        *,
        image_vector: list[float] | None = None,
        text: str | None = None,
        categories: Iterable[str] = (),
        exclude_ids: Iterable[str] = (),
        eligible: bool = False,
        top: int = 24,
    ) -> LibrarySearchQuery:
        """Vector query (image or text vector) over usable primaries; optionally
        composition-eligible only."""
        if image_vector is None and not text:
            raise ValueError("similar needs an image vector or text")
        return cls(
            ctx,
            variant="similar",
            image_vector=image_vector,
            vector_text=None if image_vector is not None else text,
            categories=categories,
            statuses=INDEXED_STATUSES,
            exclude_ids=exclude_ids,
            eligible=eligible,
            top=top,
        )

    @classmethod
    def composition_eligible(
        cls,
        ctx: TenantContext,
        *,
        image_vector: list[float] | None = None,
        text: str | None = None,
        categories: Iterable[str] = (),
        exclude_ids: Iterable[str] = (),
        top: int = 24,
    ) -> LibrarySearchQuery:
        return cls.similar(
            ctx,
            image_vector=image_vector,
            text=text,
            categories=categories,
            exclude_ids=exclude_ids,
            eligible=True,
            top=top,
        )

    @classmethod
    def by_ids(
        cls, ctx: TenantContext, ids: Iterable[str], *, select: Iterable[str] = ("id",)
    ) -> LibrarySearchQuery:
        """Key lookup under the tenant filter (tenantId is not retrievable from the index)."""
        id_list = tuple(ids)
        return cls(ctx, variant="ids", ids=id_list, top=max(1, len(id_list)), select=select)

    # Filter --------------------------------------------------------------------------------

    def _build_filter(self) -> str:
        parts = [f"tenantId eq {odata_string(self.tenant_id)}", "kind eq 'library'"]
        if self.variant != "ids":
            parts.append("isPrimary eq true")
        if self.statuses:
            parts.append(
                _any_of("status", (_enum(s, INDEXED_STATUSES, "status") for s in self.statuses))
            )
        if self.eligible:
            parts.append(
                "status eq 'ready' and safetyStatus eq 'pass' and "
                "(consentStatus eq 'not_applicable' or consentStatus eq 'granted')"
            )
        if self.categories:
            parts.append(_any_of("category", self.categories))
        flt = self.flt
        if flt is not None:
            if flt.categories and not self.categories:
                parts.append(
                    _any_of("category", (_enum(c, CATEGORIES, "category") for c in flt.categories))
                )
            if flt.sku_cluster_id:
                parts.append(f"skuClusterId eq {odata_string(flt.sku_cluster_id)}")
            if flt.quality_band:
                band = _enum(flt.quality_band, QUALITY_BANDS, "qualityBand")
                parts.append(f"qualityBand eq {odata_string(band)}")
            if flt.cutout_status:
                cutout = _enum(flt.cutout_status, CUTOUT_STATUSES, "cutoutStatus")
                parts.append(f"cutoutStatus eq {odata_string(cutout)}")
            if flt.people is True:
                parts.append("peopleCount gt 0")
            elif flt.people is False:
                parts.append("peopleCount eq 0")
            if flt.consent:
                consent = _enum(flt.consent, CONSENTS, "consent")
                parts.append(f"consentStatus eq {odata_string(consent)}")
            if flt.status:
                status = _enum(
                    flt.status,
                    INDEXED_STATUSES | {"processing", "duplicate", "quarantined", "failed"},
                    "status",
                )
                parts.append(f"status eq {odata_string(status)}")
        if self.ids:
            parts.append(_any_of("id", self.ids))
        for asset_id in self.exclude_ids:
            parts.append(f"id ne {odata_string(asset_id)}")
        return " and ".join(parts)

    @property
    def k(self) -> int:
        return self.top + self.skip

    def __repr__(self) -> str:  # never print vectors
        return f"LibrarySearchQuery(variant={self.variant!r}, filter={self.filter!r})"
