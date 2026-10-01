"""Eval storage (feature 016 T017).

Platform documents (`eval_run`, `eval_lock`, `eval_gate`, `eval_schedule`, `eval_seed`,
`eval_summary`, and the study, invite, rating, calibration and red-team docs of C2) live in Cosmos
`tenants` partition `_platform`; per-brief `eval_result` docs live in `runs` under the eval tenant
(HPK `[t-jr-eval, id]`). The repository refuses any other partition, so eval code can never read
or write a seller tenant. Tests use an in-process double of `DocStore`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Protocol

from app.core.ids import iso
from app.db.cosmos import clean
from app.db.errors import Conflict, PreconditionFailed
from app.eval.models import PLATFORM, EvalGate, EvalResult, EvalRun

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

logger = logging.getLogger(__name__)

LOCK_ID = "eval-lock"
SCHEDULE_ID = "eval-schedule"


class DocStore(Protocol):
    """Documents of one logical partition of one container."""

    partition: str

    async def read(self, doc_id: str) -> dict[str, Any] | None:
        """Doc with `_etag`, or None."""

    async def create(self, doc: dict[str, Any]) -> str:
        """Create; raise Conflict when the id exists. Returns the etag."""

    async def replace(self, doc: dict[str, Any], etag: str | None) -> str:
        """Replace (If-Match when `etag`); raise PreconditionFailed on mismatch."""

    async def upsert(self, doc: dict[str, Any]) -> str: ...

    async def query(
        self,
        doc_type: str,
        filters: dict[str, Any] | None = None,
        *,
        limit: int = 100,
        created_before: str | None = None,
    ) -> list[dict[str, Any]]:
        """Docs of one type with equality filters (and `createdAt < created_before`), newest
        `createdAt` first."""

    async def delete(self, doc_id: str) -> None: ...


class CosmosDocStore:
    """`hierarchical=True` for `/tenantId,/id` containers (`runs`), else `/tenantId`."""

    def __init__(self, container: ContainerProxy, partition: str, hierarchical: bool) -> None:
        self._c = container
        self.partition = partition
        self._hpk = hierarchical

    def _pk(self, doc_id: str) -> Any:
        return [self.partition, doc_id] if self._hpk else self.partition

    async def read(self, doc_id: str) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            return clean(await self._c.read_item(doc_id, partition_key=self._pk(doc_id)))
        except CosmosResourceNotFoundError:
            return None

    async def create(self, doc: dict[str, Any]) -> str:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        try:
            saved = await self._c.create_item(_body(doc))
        except CosmosResourceExistsError as exc:
            raise Conflict(doc["id"]) from exc
        return str(saved.get("_etag", ""))

    async def replace(self, doc: dict[str, Any], etag: str | None) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceNotFoundError,
        )

        kwargs: dict[str, Any] = {}
        if etag:
            kwargs = {"etag": etag, "match_condition": MatchConditions.IfNotModified}
        try:
            saved = await self._c.replace_item(doc["id"], _body(doc), **kwargs)
        except (CosmosAccessConditionFailedError, CosmosResourceNotFoundError) as exc:
            raise PreconditionFailed(doc["id"]) from exc
        return str(saved.get("_etag", ""))

    async def upsert(self, doc: dict[str, Any]) -> str:
        saved = await self._c.upsert_item(_body(doc))
        return str(saved.get("_etag", ""))

    async def query(
        self,
        doc_type: str,
        filters: dict[str, Any] | None = None,
        *,
        limit: int = 100,
        created_before: str | None = None,
    ) -> list[dict[str, Any]]:
        where = ["c.tenantId = @p", "c.type = @k"]
        params: list[dict[str, Any]] = [
            {"name": "@p", "value": self.partition},
            {"name": "@k", "value": doc_type},
            {"name": "@n", "value": limit},
        ]
        for i, (key, value) in enumerate((filters or {}).items()):
            where.append(f"c.{key} = @f{i}")
            params.append({"name": f"@f{i}", "value": value})
        if created_before:
            where.append("c.createdAt < @before")
            params.append({"name": "@before", "value": created_before})
        items = self._c.query_items(
            f"SELECT TOP @n * FROM c WHERE {' AND '.join(where)} ORDER BY c.createdAt DESC",
            parameters=params,
            partition_key=[self.partition] if self._hpk else self.partition,
        )
        return [clean(doc) async for doc in items]

    async def delete(self, doc_id: str) -> None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            await self._c.delete_item(doc_id, partition_key=self._pk(doc_id))
        except CosmosResourceNotFoundError:
            return


def _body(doc: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in doc.items() if k != "_etag"}


class EvalRepository:
    def __init__(self, platform: DocStore, results: DocStore) -> None:
        if platform.partition != PLATFORM:
            raise ValueError("eval platform store must be the _platform partition")
        self.platform = platform
        self.results = results

    @property
    def eval_tenant_id(self) -> str:
        return self.results.partition

    def _own(self, store: DocStore, doc: dict[str, Any]) -> dict[str, Any]:
        tenant = doc.get("tenantId", store.partition)
        if tenant != store.partition:
            raise ValueError(f"eval document for partition {tenant} refused")
        now = iso()
        body = {**doc, "tenantId": store.partition, "updatedAt": now}
        body.setdefault("createdAt", now)
        return body

    # Generic platform docs (C2 studies, invites, ratings, calibration sets, red-team reports) --

    async def get_platform_doc(self, doc_id: str) -> dict[str, Any] | None:
        return await self.platform.read(doc_id)

    async def create_platform_doc(self, doc: dict[str, Any]) -> str:
        return await self.platform.create(self._own(self.platform, doc))

    async def replace_platform_doc(self, doc: dict[str, Any], etag: str | None) -> str:
        return await self.platform.replace(self._own(self.platform, doc), etag)

    async def upsert_platform_doc(self, doc: dict[str, Any]) -> str:
        return await self.platform.upsert(self._own(self.platform, doc))

    async def list_platform_docs(
        self, doc_type: str, filters: dict[str, Any] | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        return await self.platform.query(doc_type, filters, limit=limit)

    # Eval runs -----------------------------------------------------------------------------

    async def create_run(self, run: EvalRun) -> None:
        await self.platform.create(self._own(self.platform, run.doc()))

    async def get_run(self, eval_run_id: str) -> EvalRun | None:
        doc = await self.platform.read(f"er-{eval_run_id}")
        if doc is None or doc.get("type") != "eval_run":
            return None
        return EvalRun.model_validate({k: v for k, v in doc.items() if k != "_etag"})

    async def save_run(self, run: EvalRun) -> None:
        run.updatedAt = iso()
        await self.platform.upsert(self._own(self.platform, run.doc()))

    async def list_runs(
        self, suite: str | None = None, limit: int = 20, before: str | None = None
    ) -> list[EvalRun]:
        filters = {"suite": suite} if suite else None
        docs = await self.platform.query("eval_run", filters, limit=limit, created_before=before)
        return [EvalRun.model_validate({k: v for k, v in d.items() if k != "_etag"}) for d in docs]

    # Singleton lock (etag guarded) ----------------------------------------------------------

    async def read_lock(self) -> dict[str, Any] | None:
        return await self.platform.read(LOCK_ID)

    async def acquire_lock(self, eval_run_id: str, stale_before: str) -> str | None:
        """Take the lock for `eval_run_id`; returns the active holder when refused."""
        current = await self.platform.read(LOCK_ID)
        body = {"id": LOCK_ID, "type": "eval_lock", "activeEvalRunId": eval_run_id}
        body["acquiredAt"] = iso()
        if current is None:
            try:
                await self.platform.create(self._own(self.platform, body))
                return None
            except Conflict:
                current = await self.platform.read(LOCK_ID)
                return (current or {}).get("activeEvalRunId") or "unknown"
        holder = current.get("activeEvalRunId")
        if holder and (current.get("acquiredAt") or "") >= stale_before:
            return str(holder)
        try:
            await self.platform.replace(
                self._own(self.platform, {**current, **body}), current.get("_etag")
            )
        except PreconditionFailed:
            fresh = await self.platform.read(LOCK_ID)
            return (fresh or {}).get("activeEvalRunId") or "unknown"
        return None

    async def refresh_lock(self, eval_run_id: str) -> None:
        """Heartbeat: move `acquiredAt` forward while the holder is still running."""
        current = await self.platform.read(LOCK_ID)
        if current is None or current.get("activeEvalRunId") != eval_run_id:
            return
        body = {**current, "acquiredAt": iso()}
        try:
            await self.platform.replace(self._own(self.platform, body), current.get("_etag"))
        except PreconditionFailed:
            logger.warning("eval lock heartbeat lost the etag race for %s", eval_run_id)

    async def release_lock(self, eval_run_id: str) -> None:
        current = await self.platform.read(LOCK_ID)
        if current is None or current.get("activeEvalRunId") != eval_run_id:
            return
        body = {**current, "activeEvalRunId": None, "releasedAt": iso()}
        try:
            await self.platform.replace(self._own(self.platform, body), current.get("_etag"))
        except PreconditionFailed:
            return

    # Gates, schedule, seed report, summaries -------------------------------------------------

    async def get_gate(self, code_version: str) -> dict[str, Any] | None:
        return await self.platform.read(f"eg-{code_version}")

    async def put_gate(self, gate: EvalGate) -> None:
        await self.platform.upsert(self._own(self.platform, gate.model_dump(mode="json")))

    async def get_schedule(self) -> dict[str, Any] | None:
        return await self.platform.read(SCHEDULE_ID)

    async def put_schedule(self, doc: dict[str, Any]) -> None:
        body = {**doc, "id": SCHEDULE_ID, "type": "eval_schedule"}
        await self.platform.upsert(self._own(self.platform, body))

    async def get_seed(self, dataset_version: str) -> dict[str, Any] | None:
        return await self.platform.read(f"eval-seed-{dataset_version}")

    async def put_seed(self, doc: dict[str, Any]) -> None:
        body = {**doc, "id": f"eval-seed-{doc['datasetVersion']}", "type": "eval_seed"}
        await self.platform.upsert(self._own(self.platform, body))

    async def get_summary(self, eval_run_id: str) -> dict[str, Any] | None:
        doc = await self.platform.read(f"ev-{eval_run_id}")
        return {k: v for k, v in doc.items() if k != "_etag"} if doc else None

    async def publish_summary(self, summary: dict[str, Any]) -> None:
        """Create only: published summaries are immutable (FR-031)."""
        await self.platform.create(dict(summary))

    # Eval results (runs / t-jr-eval) --------------------------------------------------------

    async def put_result(self, result: EvalResult) -> None:
        if result.tenantId != self.results.partition:
            raise ValueError("eval results belong to the eval tenant partition only")
        await self.results.upsert(self._own(self.results, result.doc()))

    async def get_result(self, result_id: str) -> tuple[EvalResult, str | None] | None:
        doc = await self.results.read(result_id)
        if doc is None or doc.get("type") != "eval_result":
            return None
        etag = doc.get("_etag")
        body = {k: v for k, v in doc.items() if k not in ("_etag", "updatedAt")}
        return EvalResult.model_validate(body), etag

    async def replace_result(self, result: EvalResult, etag: str | None) -> None:
        await self.results.replace(self._own(self.results, result.doc()), etag)

    async def list_results(self, eval_run_id: str, limit: int = 200) -> list[EvalResult]:
        docs = await self.results.query("eval_result", {"evalRunId": eval_run_id}, limit=limit)
        out = [
            EvalResult.model_validate(
                {k: v for k, v in d.items() if k not in ("_etag", "updatedAt")}
            )
            for d in docs
        ]
        return sorted(out, key=lambda r: (r.briefId, r.engineRequested))

    async def purge_results(self, before: str, limit: int = 500) -> int:
        """Delete eval results created before `before` (FR-031 retention, at most 365 days)."""
        docs = await self.results.query("eval_result", None, limit=limit, created_before=before)
        for doc in docs:
            await self.results.delete(doc["id"])
        return len(docs)
