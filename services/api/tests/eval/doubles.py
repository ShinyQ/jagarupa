"""Recording in-process double of the eval `DocStore` (one Cosmos logical partition). Every access
is logged as (partition, operation, id) so cross-tenant tests can assert eval code touches only
`_platform` and the eval tenant. Test fixture only, never a runtime mode."""

from __future__ import annotations

import copy
from typing import Any

from app.db.errors import Conflict, PreconditionFailed


class AccessLog(list):
    def partitions(self) -> set[str]:
        return {entry[0] for entry in self}


class MemDocStore:
    def __init__(self, partition: str, log: AccessLog | None = None) -> None:
        self.partition = partition
        self.docs: dict[str, tuple[dict[str, Any], int]] = {}
        self.log = log if log is not None else AccessLog()

    def _record(self, op: str, doc_id: str) -> None:
        self.log.append((self.partition, op, doc_id))

    def _check(self, doc: dict[str, Any]) -> None:
        assert doc.get("tenantId") == self.partition, (doc.get("tenantId"), self.partition)

    async def read(self, doc_id: str) -> dict[str, Any] | None:
        self._record("read", doc_id)
        found = self.docs.get(doc_id)
        return {**copy.deepcopy(found[0]), "_etag": str(found[1])} if found else None

    async def create(self, doc: dict[str, Any]) -> str:
        self._record("create", doc["id"])
        self._check(doc)
        if doc["id"] in self.docs:
            raise Conflict(doc["id"])
        self.docs[doc["id"]] = (copy.deepcopy(doc), 1)
        return "1"

    async def replace(self, doc: dict[str, Any], etag: str | None) -> str:
        self._record("replace", doc["id"])
        self._check(doc)
        current = self.docs.get(doc["id"])
        if current is None or (etag is not None and str(current[1]) != etag):
            raise PreconditionFailed(doc["id"])
        self.docs[doc["id"]] = (copy.deepcopy(doc), current[1] + 1)
        return str(current[1] + 1)

    async def upsert(self, doc: dict[str, Any]) -> str:
        self._record("upsert", doc["id"])
        self._check(doc)
        version = self.docs.get(doc["id"], ({}, 0))[1] + 1
        self.docs[doc["id"]] = (copy.deepcopy(doc), version)
        return str(version)

    async def query(
        self,
        doc_type: str,
        filters: dict[str, Any] | None = None,
        *,
        limit: int = 100,
        created_before: str | None = None,
    ) -> list[dict[str, Any]]:
        self._record("query", doc_type)
        out = [
            copy.deepcopy(d)
            for d, _ in self.docs.values()
            if d.get("type") == doc_type
            and all(d.get(k) == v for k, v in (filters or {}).items())
            and (created_before is None or (d.get("createdAt") or "") < created_before)
        ]
        out.sort(key=lambda d: d.get("createdAt") or "", reverse=True)
        return out[:limit]

    async def delete(self, doc_id: str) -> None:
        self._record("delete", doc_id)
        self.docs.pop(doc_id, None)


class MemEvalBlobs:
    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}

    async def put(self, relative: str, data: bytes, content_type: str) -> None:
        from app.eval.blobs import check_platform_path

        self.blobs[check_platform_path(relative)] = data

    async def read(self, relative: str) -> bytes | None:
        return self.blobs.get(relative)


def eval_stores(eval_tenant: str = "t-jr-eval") -> tuple[MemDocStore, MemDocStore, AccessLog]:
    log = AccessLog()
    return MemDocStore("_platform", log), MemDocStore(eval_tenant, log), log
