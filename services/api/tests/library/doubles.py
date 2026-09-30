"""In-process doubles of the library ports (test fixtures only, never a runtime mode).

- `MemLibraryRepository`: tenant-partitioned documents with integer etags.
- `MemBlobStore`: bytes keyed by (container, blob name) resolved with the 001 path helper.
- `MemSearchIndex`: records every query filter; the tenant is parsed from the
  `LibrarySearchQuery` filter string (never taken from the call arguments); knn and text scoring
  use cosine over stored vectors plus naive keyword overlap.
"""

from __future__ import annotations

import copy
import math
import re
from typing import Any

from app.core.errors import JrError
from app.db.errors import Conflict, PreconditionFailed
from app.library.models import FileRef, LibraryAsset, LibraryBatch, SkuClusterDoc
from app.library.ports import AssetFilter, SearchHit, SearchPage
from app.library.search.query_builder import LibrarySearchQuery
from app.tenancy.blob_paths import BlobLocation, assert_owned, resolve
from tests.library.ai_fakes import FakeTextEmbedder

_TENANT_CLAUSE = re.compile(r"^tenantId eq '((?:[^']|'')*)' and kind eq 'library'")


def _c(doc: Any) -> Any:
    return copy.deepcopy(doc)


def _listed(doc: dict[str, Any]) -> bool:
    return (
        doc.get("type") == "library_asset"
        and doc["status"] != "deleted"
        and not (doc["status"] == "uploaded" and not doc["lineage"].get("runIds"))
    )


def _matches(doc: dict[str, Any], flt: AssetFilter) -> bool:
    if not _listed(doc):
        return False
    if not flt.include_duplicates and flt.status != "duplicate":
        if not doc["duplicate"].get("isPrimary", True):
            return False
    if flt.categories and doc["category"] not in flt.categories:
        return False
    if flt.sku_cluster_id and doc.get("skuClusterId") != flt.sku_cluster_id:
        return False
    if flt.quality_band and (doc.get("quality") or {}).get("band") != flt.quality_band:
        return False
    if flt.cutout_status and doc["cutout"]["status"] != flt.cutout_status:
        return False
    if flt.people is True and doc["people"]["count"] <= 0:
        return False
    if flt.people is False and doc["people"]["count"] > 0:
        return False
    if flt.consent and doc["people"]["consent"] != flt.consent:
        return False
    return not (flt.status and doc["status"] != flt.status)


class MemLibraryRepository:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], tuple[dict[str, Any], int]] = {}

    # helpers
    def _put(self, ctx, doc: dict[str, Any], etag: str | None, create: bool = False) -> str:
        assert doc["tenantId"] == ctx.tenant_id, "document tenant must match context"
        key = (ctx.tenant_id, doc["id"])
        current = self.docs.get(key)
        if create and current is not None:
            raise Conflict(doc["id"])
        if etag is not None and (current is None or str(current[1]) != str(etag)):
            raise PreconditionFailed(doc["id"])
        version = (current[1] + 1) if current else 1
        self.docs[key] = (_c(doc), version)
        return str(version)

    def _get(self, ctx, item_id: str, type_: str) -> tuple[dict[str, Any], str] | None:
        found = self.docs.get((ctx.tenant_id, item_id))
        if found is None or found[0].get("type") != type_:
            return None
        return _c(found[0]), str(found[1])

    def _tenant_docs(self, ctx, type_: str) -> list[tuple[dict[str, Any], int]]:
        return [
            (_c(d), v)
            for (t, _), (d, v) in self.docs.items()
            if t == ctx.tenant_id and d.get("type") == type_
        ]

    def assets_of(self, tenant_id: str) -> dict[str, dict[str, Any]]:
        return {
            i: _c(d)
            for (t, i), (d, _) in self.docs.items()
            if t == tenant_id and d.get("type") == "library_asset"
        }

    def snapshot(self, tenant_id: str) -> dict[str, tuple[dict[str, Any], int]]:
        return {i: _c(v) for (t, i), v in self.docs.items() if t == tenant_id}

    # assets
    async def create_asset(self, ctx, asset: LibraryAsset) -> str:
        return self._put(ctx, asset.to_doc(), None, create=True)

    async def get_asset(self, ctx, asset_id: str):
        found = self._get(ctx, asset_id, "library_asset")
        return (LibraryAsset.model_validate(found[0]), found[1]) if found else None

    async def replace_asset(self, ctx, asset: LibraryAsset, etag: str | None = None) -> str:
        return self._put(ctx, asset.to_doc(), etag)

    async def remove_asset(self, ctx, asset_id: str) -> None:
        self.docs.pop((ctx.tenant_id, asset_id), None)

    async def list_assets(self, ctx, flt: AssetFilter, cursor: str | None, limit: int):
        docs = [(d, v) for d, v in self._tenant_docs(ctx, "library_asset") if _matches(d, flt)]
        docs.sort(key=lambda dv: dv[0]["createdAt"], reverse=True)
        start = int(cursor or 0)
        page = docs[start : start + limit]
        nxt = str(start + limit) if start + limit < len(docs) else None
        return [(LibraryAsset.model_validate(d), str(v)) for d, v in page], nxt

    async def group_counts(self, ctx, flt: AssetFilter, field: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for d, _ in self._tenant_docs(ctx, "library_asset"):
            if _matches(d, flt) and d.get(field):
                counts[d[field]] = counts.get(d[field], 0) + 1
        return counts

    async def get_assets(self, ctx, asset_ids: list[str]):
        out = []
        for asset_id in dict.fromkeys(asset_ids):
            found = await self.get_asset(ctx, asset_id)
            if found:
                out.append(found)
        return out

    async def find_by_sha256(self, ctx, sha256: str) -> LibraryAsset | None:
        found = [
            d
            for d, _ in self._tenant_docs(ctx, "library_asset")
            if d["status"] != "deleted"
            and d["fingerprint"]["sha256"] == sha256
            and d["files"].get("original")
        ]
        found.sort(key=lambda d: d["createdAt"])
        return LibraryAsset.model_validate(found[0]) if found else None

    async def count_active(self, ctx) -> int:
        return sum(1 for d, _ in self._tenant_docs(ctx, "library_asset") if _listed(d))

    async def count_created_since(self, ctx, since_iso: str) -> int:
        return sum(
            1
            for d, _ in self._tenant_docs(ctx, "library_asset")
            if d["createdAt"] >= since_iso
            and not (d["status"] == "uploaded" and not d["lineage"].get("runIds"))
        )

    async def list_cluster_members(self, ctx, sku_id: str) -> list[LibraryAsset]:
        return [
            LibraryAsset.model_validate(d)
            for d, _ in self._tenant_docs(ctx, "library_asset")
            if d["status"] != "deleted" and d.get("skuClusterId") == sku_id
        ]

    async def list_duplicate_group(self, ctx, group_id: str) -> list[LibraryAsset]:
        return [
            LibraryAsset.model_validate(d)
            for d, _ in self._tenant_docs(ctx, "library_asset")
            if d["status"] != "deleted" and d["duplicate"].get("groupId") == group_id
        ]

    async def list_for_reconcile(self, ctx) -> list[LibraryAsset]:
        return [
            LibraryAsset.model_validate(d)
            for d, _ in self._tenant_docs(ctx, "library_asset")
            if d["indexState"] == "stale"
            or d["purgeState"] == "pending"
            or d["embeddings"]["image"] == "pending"
            or d["status"] in ("quarantined", "processing")
            or (d["status"] == "uploaded" and d["lineage"].get("runIds"))
        ]

    # clusters
    async def create_cluster(self, ctx, cluster: SkuClusterDoc) -> str:
        return self._put(ctx, cluster.to_doc(), None, create=True)

    async def get_cluster(self, ctx, sku_id: str):
        found = self._get(ctx, sku_id, "sku_cluster")
        return (SkuClusterDoc.model_validate(found[0]), found[1]) if found else None

    async def replace_cluster(self, ctx, cluster: SkuClusterDoc, etag: str | None = None) -> str:
        return self._put(ctx, cluster.to_doc(), etag)

    async def delete_cluster(self, ctx, sku_id: str) -> None:
        self.docs.pop((ctx.tenant_id, sku_id), None)

    async def list_clusters(self, ctx):
        return [
            (SkuClusterDoc.model_validate(d), str(v))
            for d, v in self._tenant_docs(ctx, "sku_cluster")
        ]

    # batches
    async def create_batch(self, ctx, batch: LibraryBatch) -> str:
        return self._put(ctx, batch.to_doc(), None, create=True)

    async def get_batch(self, ctx, batch_id: str):
        found = self._get(ctx, batch_id, "library_batch")
        return (LibraryBatch.model_validate(found[0]), found[1]) if found else None

    async def replace_batch(self, ctx, batch: LibraryBatch, etag: str | None = None) -> str:
        return self._put(ctx, batch.to_doc(), etag)

    async def list_batches(self, ctx) -> list[LibraryBatch]:
        return [LibraryBatch.model_validate(d) for d, _ in self._tenant_docs(ctx, "library_batch")]

    async def delete_batch(self, ctx, batch_id: str) -> None:
        self.docs.pop((ctx.tenant_id, batch_id), None)

    async def system_tenants_with_library(self) -> list[str]:
        return sorted({t for (t, _) in self.docs})


class MemBlobStore:
    def __init__(self) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}

    async def put(self, ctx, container: str, relative: str, data: bytes, mime: str) -> FileRef:
        loc = resolve(ctx, container, relative)
        self.blobs[(loc.container, loc.blob_name)] = bytes(data)
        return FileRef(container=loc.container, blob=loc.blob_name, mime=mime, bytes=len(data))

    async def get(self, ctx, ref: FileRef) -> bytes:
        loc = BlobLocation(ref.container, ref.blob)
        assert_owned(ctx, loc)
        if (loc.container, loc.blob_name) not in self.blobs:
            raise JrError("NOT_FOUND")
        return self.blobs[(loc.container, loc.blob_name)]

    async def delete_asset_files(self, ctx, asset_id: str) -> int:
        count = 0
        for container in ("originals", "library", "cutouts"):
            prefix = resolve(ctx, container, f"library/{asset_id}").blob_name + "/"
            for key in [k for k in self.blobs if k[0] == container and k[1].startswith(prefix)]:
                del self.blobs[key]
                count += 1
        return count

    async def read_link(self, ctx, ref: FileRef, minutes: int = 15) -> str:
        loc = BlobLocation(ref.container, ref.blob)
        assert_owned(ctx, loc)
        return f"https://blob.test/{loc.container}/{loc.blob_name}?se={minutes}m&sig=test"


def _cos(a: list[float] | None, b: list[float] | None) -> float | None:
    if not a or not b:
        return None
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class MemSearchIndex:
    def __init__(self, text_embedder: FakeTextEmbedder | None = None) -> None:
        self.docs: dict[str, dict[str, Any]] = {}
        self.filters: list[str] = []
        self.text_embedder = text_embedder or FakeTextEmbedder()
        self.fail = False

    @staticmethod
    def tenant_of(query: LibrarySearchQuery) -> str:
        match = _TENANT_CLAUSE.match(query.filter)
        assert match, f"query without tenant clause: {query.filter}"
        return match.group(1).replace("''", "'")

    async def upsert(self, ctx, docs: list[dict[str, Any]]) -> None:
        if self.fail:
            raise RuntimeError("search unavailable")
        for doc in docs:
            assert doc["tenantId"] == ctx.tenant_id and doc["kind"] == "library"
            merged = {**self.docs.get(doc["id"], {}), **_c(doc)}
            self.docs[doc["id"]] = merged

    async def delete(self, ctx, asset_ids: list[str]) -> None:
        if self.fail:
            raise RuntimeError("search unavailable")
        page = await self.query(ctx, LibrarySearchQuery.by_ids(ctx, asset_ids))
        for hit in page.hits:
            self.docs.pop(hit.asset_id, None)

    async def get_image_vector(self, ctx, asset_id: str) -> list[float] | None:
        page = await self.query(ctx, LibrarySearchQuery.by_ids(ctx, [asset_id]))
        if not page.hits:
            return None
        vector = self.docs[asset_id].get("imageVector")
        return list(vector) if vector else None

    async def knn_image(self, ctx, vector, *, k, categories=(), exclude_ids=()) -> list[SearchHit]:
        query = LibrarySearchQuery.similar(
            ctx, image_vector=vector, categories=categories, exclude_ids=exclude_ids, top=k
        )
        return (await self.query(ctx, query)).hits

    def _candidates(self, q: LibrarySearchQuery) -> list[dict[str, Any]]:
        tenant = self.tenant_of(q)
        out = []
        for doc in self.docs.values():
            if doc.get("tenantId") != tenant or doc.get("kind") != "library":
                continue
            if q.variant != "ids" and not doc.get("isPrimary"):
                continue
            if q.statuses and doc.get("status") not in q.statuses:
                continue
            if q.eligible and not (
                doc.get("status") == "ready"
                and doc.get("safetyStatus") == "pass"
                and doc.get("consentStatus") in ("not_applicable", "granted")
            ):
                continue
            if q.categories and doc.get("category") not in q.categories:
                continue
            flt = q.flt
            if flt is not None:
                if (
                    flt.categories
                    and not q.categories
                    and doc.get("category") not in flt.categories
                ):
                    continue
                if flt.sku_cluster_id and doc.get("skuClusterId") != flt.sku_cluster_id:
                    continue
                if flt.quality_band and doc.get("qualityBand") != flt.quality_band:
                    continue
                if flt.cutout_status and doc.get("cutoutStatus") != flt.cutout_status:
                    continue
                if flt.people is True and not doc.get("peopleCount"):
                    continue
                if flt.people is False and doc.get("peopleCount"):
                    continue
                if flt.consent and doc.get("consentStatus") != flt.consent:
                    continue
                if flt.status and doc.get("status") != flt.status:
                    continue
            if q.ids and doc["id"] not in q.ids:
                continue
            if doc["id"] in q.exclude_ids:
                continue
            out.append(doc)
        return out

    async def query(self, ctx, query: LibrarySearchQuery) -> SearchPage:
        self.filters.append(query.filter)
        if self.fail:
            raise JrError("SEARCH_UNAVAILABLE")
        candidates = self._candidates(query)
        text_vec = None
        if query.vector_text:
            text_vec = await self.text_embedder.embed_text(query.vector_text)
        tokens = set((query.search_text or "").lower().split())
        scored: list[tuple[float, str]] = []
        for doc in candidates:
            score = 0.0
            matched = query.variant == "ids"
            if query.image_vector is not None:
                cos = _cos(query.image_vector, doc.get("imageVector"))
                if cos is None:
                    continue
                score += cos
                matched = True
            if text_vec is not None:
                cos = _cos(text_vec, doc.get("textVector"))
                if cos is not None and cos > 0:
                    score += cos
                    matched = True
            if tokens:
                text = " ".join(
                    str(doc.get(f) or "")
                    for f in ("productName", "variant", "captionId", "captionEn", "ocrText")
                )
                text += " " + " ".join(doc.get("tags") or [])
                overlap = len(tokens & set(text.lower().split()))
                if overlap:
                    score += overlap
                    matched = True
            if matched:
                scored.append((score, doc["id"]))
        scored.sort(key=lambda s: -s[0])
        page = scored[query.skip : query.skip + query.top]
        facets: dict[str, dict[str, int]] = {}
        for name in query.facets:
            counts: dict[str, int] = {}
            for doc in candidates:
                if doc.get(name):
                    counts[str(doc[name])] = counts.get(str(doc[name]), 0) + 1
            facets[name] = counts
        return SearchPage(hits=[SearchHit(asset_id=i, score=s) for s, i in page], facets=facets)
