"""Search over `assets-idx` for kinds `approved_campaign` and `final` (FR-016, FR-046).

`CampaignSearchQuery` extends the 003 rule that a query cannot exist without a `TenantContext`:
the filter always starts with `tenantId eq '<id>'` and a `kind` clause; every other value is an
id checked against its pattern or an OData-escaped literal. Library scope reuses the 003
`LibraryService.find_similar` (composition eligibility checked there).
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol, TypeVar

from app.core.errors import JrError
from app.library.search.query_builder import TENANT_ID, odata_string

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

Kind = Literal["approved_campaign", "final", "library"]
KINDS: frozenset[str] = frozenset({"approved_campaign", "final", "library"})
ROLES: frozenset[str] = frozenset({"composed", "base"})
SELECT = (
    "id",
    "kind",
    "approvedRole",
    "campaignId",
    "runId",
    "composedAssetId",
    "channelId",
    "occasion",
    "goal",
    "brandId",
    "presetId",
    "skuClusterId",
    "approvedAt",
    "finalScore",
    "captionId",
    "captionEn",
)
# Filterable fields and the pattern each value must match before interpolation.
FILTER_PATTERNS: dict[str, re.Pattern[str]] = {
    "campaignId": re.compile(r"^cr-[0-9A-Za-z]{10,40}$"),
    "runId": re.compile(r"^r-[0-9A-Za-z]{10,40}$"),
    "composedAssetId": re.compile(r"^ca-[0-9A-Za-z]{10,40}$"),
    "channelId": re.compile(r"^[a-z][a-z0-9_]{2,40}$"),
    "occasion": re.compile(r"^[a-z0-9_]{2,40}$"),
    "skuClusterId": re.compile(r"^sku-[0-9A-Za-z]{10,40}$"),
    "brandId": re.compile(r"^[A-Za-z0-9_-]{1,60}$"),
    "presetId": re.compile(r"^[a-z][a-z0-9_]{1,60}$"),
    "approvedRole": re.compile(r"^(composed|base)$"),
    "id": re.compile(r"^(la|fa)-[0-9A-Za-z]{10,40}$"),
}

T = TypeVar("T")


def _check(field_name: str, value: str) -> str:
    pattern = FILTER_PATTERNS[field_name]
    if not isinstance(value, str) or not pattern.match(value):
        raise ValueError(f"invalid {field_name}")
    return value


class CampaignSearchQuery:
    """Immutable query; build only through the class methods or the constructor with a ctx."""

    __slots__ = (
        "tenant_id",
        "kinds",
        "search_text",
        "vector_text",
        "image_vector",
        "text_vector",
        "equals",
        "exclude_ids",
        "exclude_campaign",
        "ids",
        "top",
        "semantic",
        "select",
        "filter",
    )

    def __init__(
        self,
        ctx: TenantContext,
        *,
        kinds: Iterable[str],
        search_text: str | None = None,
        vector_text: str | None = None,
        image_vector: list[float] | None = None,
        text_vector: list[float] | None = None,
        equals: dict[str, str] | None = None,
        exclude_ids: Iterable[str] = (),
        exclude_campaign: str | None = None,
        ids: Iterable[str] = (),
        top: int = 12,
        semantic: bool = False,
        select: Iterable[str] = SELECT,
    ) -> None:
        from app.tenancy.context import TenantContext

        if not isinstance(ctx, TenantContext):
            raise TypeError("CampaignSearchQuery requires a TenantContext")
        if not TENANT_ID.match(ctx.tenant_id or ""):
            raise ValueError("invalid tenant id for search filter")
        kind_list = tuple(dict.fromkeys(kinds))
        if not kind_list or any(k not in KINDS for k in kind_list):
            raise ValueError("invalid kind")
        self.tenant_id = ctx.tenant_id
        self.kinds = kind_list
        self.search_text = (search_text or "").strip()[:1000] or None
        self.vector_text = (vector_text or "").strip()[:2000] or None
        self.image_vector = list(image_vector) if image_vector else None
        self.text_vector = list(text_vector) if text_vector else None
        self.equals = {k: _check(k, v) for k, v in (equals or {}).items() if v}
        self.exclude_ids = tuple(_check("id", i) for i in exclude_ids)
        self.exclude_campaign = _check("campaignId", exclude_campaign) if exclude_campaign else None
        self.ids = tuple(_check("id", i) for i in ids)
        self.top = max(1, min(int(top), 50))
        self.semantic = semantic and self.search_text is not None
        self.select = tuple(select)
        self.filter = self._build()

    def _build(self) -> str:
        parts = [f"tenantId eq {odata_string(self.tenant_id)}"]
        parts.append("(" + " or ".join(f"kind eq {odata_string(k)}" for k in self.kinds) + ")")
        for name, value in sorted(self.equals.items()):
            parts.append(f"{name} eq {odata_string(value)}")
        if self.exclude_campaign:
            parts.append(f"campaignId ne {odata_string(self.exclude_campaign)}")
        if self.ids:
            parts.append("(" + " or ".join(f"id eq {odata_string(i)}" for i in self.ids) + ")")
        for asset_id in self.exclude_ids:
            parts.append(f"id ne {odata_string(asset_id)}")
        return " and ".join(parts)

    def __repr__(self) -> str:  # never print vectors or text
        return f"CampaignSearchQuery(filter={self.filter!r})"


@dataclass
class CampaignHit:
    asset_id: str
    score: float
    fields: dict[str, Any] = field(default_factory=dict)


class CampaignSearchIndex(Protocol):
    async def query(self, ctx: TenantContext, query: CampaignSearchQuery) -> list[CampaignHit]: ...

    async def vectors(
        self, ctx: TenantContext, asset_id: str
    ) -> tuple[dict[str, Any], list[float] | None, list[float] | None] | None:
        """Fields, image vector and text vector of one entry of the tenant (any kind)."""

    async def upsert(self, ctx: TenantContext, docs: list[dict[str, Any]]) -> None:
        """Merge-or-upload entries of kind `final` or `approved_campaign` of the context."""

    async def delete(self, ctx: TenantContext, ids: list[str]) -> None: ...


def normalize_score(raw: float, *, reranked: bool) -> float:
    """Semantic reranker scores are 0..4; vector and hybrid scores are clamped to 0..1."""
    value = raw / 4.0 if reranked else raw
    return round(max(0.0, min(1.0, float(value))), 4)


class AzureCampaignSearchIndex:
    """Keyless adapter; same retry policy as the 003 adapter (3 attempts, SEARCH_UNAVAILABLE)."""

    ATTEMPTS = 3
    BACKOFF = (0.2, 0.8)

    def __init__(self, settings: Settings, client: Any = None) -> None:
        self._settings = settings
        self._client_obj = client
        self._credential: Any = None

    def _client(self) -> Any:
        if self._client_obj is None:
            if not self._settings.azure_search_endpoint:
                raise JrError("SEARCH_UNAVAILABLE", "AZURE_SEARCH_ENDPOINT is not set.")
            from azure.search.documents.aio import SearchClient

            from app.core.azure_auth import search_credential

            self._credential = search_credential(self._settings)
            self._client_obj = SearchClient(
                self._settings.azure_search_endpoint,
                self._settings.azure_search_index,
                credential=self._credential,
            )
        return self._client_obj

    async def _retry(self, op: str, fn: Callable[[], Awaitable[T]]) -> T:
        last: Exception | None = None
        for attempt in range(self.ATTEMPTS):
            try:
                return await fn()
            except JrError:
                raise
            except Exception as exc:  # noqa: BLE001 - SDK raises several transport errors
                last = exc
                logger.warning("campaign search %s failed (attempt %d)", op, attempt + 1)
                if attempt < self.ATTEMPTS - 1:
                    await asyncio.sleep(self.BACKOFF[min(attempt, len(self.BACKOFF) - 1)])
        raise JrError("SEARCH_UNAVAILABLE") from last

    async def query(self, ctx: TenantContext, query: CampaignSearchQuery) -> list[CampaignHit]:
        if query.tenant_id != ctx.tenant_id:
            raise ValueError("search query tenant does not match context")
        from azure.search.documents.models import VectorizableTextQuery, VectorizedQuery

        vector_queries: list[Any] = []
        k = query.top * 2
        if query.image_vector is not None:
            vector_queries.append(
                VectorizedQuery(
                    vector=query.image_vector, k_nearest_neighbors=k, fields="imageVector"
                )
            )
        if query.text_vector is not None:
            vector_queries.append(
                VectorizedQuery(
                    vector=query.text_vector, k_nearest_neighbors=k, fields="textVector"
                )
            )
        if query.vector_text:
            vector_queries.append(
                VectorizableTextQuery(
                    text=query.vector_text, k_nearest_neighbors=k, fields="textVector"
                )
            )
        kwargs: dict[str, Any] = {
            "filter": query.filter,
            "top": query.top,
            "select": list(query.select),
        }
        if vector_queries:
            kwargs["vector_queries"] = vector_queries
        if query.semantic:
            kwargs["query_type"] = "semantic"
            kwargs["semantic_configuration_name"] = "sem"

        async def run() -> list[CampaignHit]:
            results = await self._client().search(search_text=query.search_text, **kwargs)
            hits: list[CampaignHit] = []
            async for row in results:
                reranked = row.get("@search.reranker_score")
                raw = reranked if reranked is not None else row.get("@search.score") or 0.0
                hits.append(
                    CampaignHit(
                        asset_id=str(row["id"]),
                        score=normalize_score(float(raw), reranked=reranked is not None),
                        fields={k: row.get(k) for k in query.select if k != "id"},
                    )
                )
            return hits

        return await self._retry("query", run)

    async def vectors(
        self, ctx: TenantContext, asset_id: str
    ) -> tuple[dict[str, Any], list[float] | None, list[float] | None] | None:
        query = CampaignSearchQuery(
            ctx,
            kinds=KINDS,
            ids=[asset_id],
            top=1,
            select=(*SELECT, "imageVector", "textVector"),
        )

        async def run() -> tuple[dict[str, Any], list[float] | None, list[float] | None] | None:
            results = await self._client().search(
                search_text=None, filter=query.filter, top=1, select=list(query.select)
            )
            async for row in results:
                if row.get("id") == asset_id:
                    fields = {k: row.get(k) for k in SELECT}
                    image = row.get("imageVector")
                    text = row.get("textVector")
                    return fields, (list(image) if image else None), (list(text) if text else None)
            return None

        return await self._retry("lookup", run)

    async def upsert(self, ctx: TenantContext, docs: list[dict[str, Any]]) -> None:
        if not docs:
            return
        for doc in docs:
            if doc.get("tenantId") != ctx.tenant_id or doc.get("kind") not in (
                "final",
                "approved_campaign",
            ):
                raise ValueError("search document tenant or kind does not match context")

        async def run() -> None:
            results = await self._client().merge_or_upload_documents(documents=docs)
            failed = [r.key for r in results if not r.succeeded]
            if failed:
                raise RuntimeError(f"index rejected {len(failed)} documents")

        await self._retry("upsert", run)

    async def delete(self, ctx: TenantContext, ids: list[str]) -> None:
        if not ids:
            return
        query = CampaignSearchQuery(
            ctx, kinds=("final", "approved_campaign"), ids=ids, top=len(ids), select=("id",)
        )
        owned = [h.asset_id for h in await self.query(ctx, query)]
        if not owned:
            return

        async def run() -> None:
            await self._client().delete_documents(documents=[{"id": i} for i in owned])

        await self._retry("delete", run)

    async def close(self) -> None:
        if self._client_obj is not None:
            await self._client_obj.close()
        if self._credential is not None:
            await self._credential.close()
