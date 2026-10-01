"""Azure AI Search adapter for `kind: library` documents in `assets-idx` (keyless).

Every query goes through `LibrarySearchQuery` (tenant filter always injected). `tenantId` is not
retrievable in the index, so key lookups also run as filtered queries instead of `get_document`.
Transient failures are retried 3 times with backoff, then raise `SEARCH_UNAVAILABLE`.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, TypeVar

from app.core.config import Settings
from app.core.errors import JrError
from app.library.ports import SearchHit, SearchPage
from app.library.search.query_builder import LibrarySearchQuery

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

T = TypeVar("T")
ATTEMPTS = 3
BACKOFF_SECONDS = (0.2, 0.8)
SEMANTIC_CONFIG = "sem"


def cosine_from_score(score: float) -> float:
    """AI Search cosine scores are `1 / (1 + (1 - cos))`; invert to similarity."""
    if score <= 0:
        return -1.0
    return 2.0 - 1.0 / score


class AzureLibrarySearchIndex:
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
        for attempt in range(ATTEMPTS):
            try:
                return await fn()
            except JrError:
                raise
            except Exception as exc:  # noqa: BLE001 - SDK raises several transport errors
                last = exc
                logger.warning("search %s failed (attempt %d): %s", op, attempt + 1, exc)
                if attempt < ATTEMPTS - 1:
                    await asyncio.sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)])
        raise JrError("SEARCH_UNAVAILABLE") from last

    async def upsert(self, ctx: TenantContext, docs: list[dict[str, Any]]) -> None:
        if not docs:
            return
        for doc in docs:
            if doc.get("tenantId") != ctx.tenant_id or doc.get("kind") != "library":
                raise ValueError("search document tenant or kind does not match context")

        async def run() -> None:
            results = await self._client().merge_or_upload_documents(documents=docs)
            failed = [r.key for r in results if not r.succeeded]
            if failed:
                raise RuntimeError(f"index rejected {len(failed)} documents")

        await self._retry("upsert", run)

    async def _owned_ids(self, ctx: TenantContext, asset_ids: list[str]) -> list[str]:
        page = await self.query(ctx, LibrarySearchQuery.by_ids(ctx, asset_ids))
        return [hit.asset_id for hit in page.hits]

    async def delete(self, ctx: TenantContext, asset_ids: list[str]) -> None:
        if not asset_ids:
            return
        owned = await self._owned_ids(ctx, list(dict.fromkeys(asset_ids)))
        if not owned:
            return

        async def run() -> None:
            await self._client().delete_documents(documents=[{"id": i} for i in owned])

        await self._retry("delete", run)

    async def get_image_vector(self, ctx: TenantContext, asset_id: str) -> list[float] | None:
        query = LibrarySearchQuery.by_ids(ctx, [asset_id], select=("id", "imageVector"))

        async def run() -> list[float] | None:
            results = await self._client().search(
                search_text=None, filter=query.filter, top=1, select=list(query.select)
            )
            async for row in results:
                if row.get("id") == asset_id:
                    vector = row.get("imageVector")
                    return list(vector) if vector else None
            return None

        return await self._retry("lookup", run)

    async def knn_image(
        self,
        ctx: TenantContext,
        vector: list[float],
        *,
        k: int,
        categories: tuple[str, ...] = (),
        exclude_ids: tuple[str, ...] = (),
    ) -> list[SearchHit]:
        query = LibrarySearchQuery.similar(
            ctx, image_vector=vector, categories=categories, exclude_ids=exclude_ids, top=k
        )
        return (await self.query(ctx, query)).hits

    async def query(self, ctx: TenantContext, query: LibrarySearchQuery) -> SearchPage:
        if query.tenant_id != ctx.tenant_id:
            raise ValueError("search query tenant does not match context")
        from azure.search.documents.models import VectorizableTextQuery, VectorizedQuery

        vector_queries: list[Any] = []
        if query.image_vector is not None:
            vector_queries.append(
                VectorizedQuery(
                    vector=query.image_vector, k_nearest_neighbors=query.k, fields="imageVector"
                )
            )
        if query.vector_text:
            vector_queries.append(
                VectorizableTextQuery(
                    text=query.vector_text, k_nearest_neighbors=query.k, fields="textVector"
                )
            )
        image_only = (
            query.image_vector is not None and not query.search_text and not query.vector_text
        )
        kwargs: dict[str, Any] = {
            "filter": query.filter,
            "top": query.top,
            "select": list(query.select),
        }
        if query.skip:
            kwargs["skip"] = query.skip
        if vector_queries:
            kwargs["vector_queries"] = vector_queries
        if query.facets:
            kwargs["facets"] = [f"{f},count:100" for f in query.facets]
        if query.semantic:
            kwargs["query_type"] = "semantic"
            kwargs["semantic_configuration_name"] = SEMANTIC_CONFIG

        async def run() -> SearchPage:
            results = await self._client().search(search_text=query.search_text, **kwargs)
            hits: list[SearchHit] = []
            async for row in results:
                score = row.get("@search.reranker_score") or row.get("@search.score") or 0.0
                if image_only:
                    score = cosine_from_score(float(row.get("@search.score") or 0.0))
                hits.append(SearchHit(asset_id=str(row["id"]), score=float(score)))
            facets: dict[str, dict[str, int]] = {}
            if query.facets:
                raw = await results.get_facets() or {}
                for name, buckets in raw.items():
                    facets[name] = {
                        str(b.get("value")): int(b.get("count", 0))
                        for b in buckets
                        if b.get("value") is not None
                    }
            return SearchPage(hits=hits, facets=facets)

        return await self._retry("query", run)

    async def close(self) -> None:
        if self._client_obj is not None:
            await self._client_obj.close()
        if self._credential is not None:
            await self._credential.close()
