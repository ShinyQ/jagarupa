"""Run and event storage.

`runs` is tenant partitioned (HPK `/tenantId,/id`). `events` is partitioned by `/runId`; callers
MUST confirm run ownership through `RunRepository.get(ctx, ...)` before reading events (FR-019).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict
from app.runs.models import Run

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext


class RunRepository(Protocol):
    async def create(self, ctx: TenantContext, run: Run) -> None: ...

    async def get(self, ctx: TenantContext, run_id: str) -> Run | None: ...

    async def list(self, ctx: TenantContext, limit: int = 20) -> list[Run]: ...

    async def update(self, ctx: TenantContext, run: Run) -> None: ...

    async def system_list_unfinished(self) -> list[Run]:
        """Cross-partition query used only by restart recovery (research R9)."""


class EventRepository(Protocol):
    async def create(self, doc: dict[str, Any]) -> None:
        """Raise Conflict when `<runId>:<seq>` already exists."""

    async def list_after(self, run_id: str, after_seq: int) -> list[dict[str, Any]]: ...

    async def last_seq(self, run_id: str) -> int: ...


class CosmosRunRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def create(self, ctx: TenantContext, run: Run) -> None:
        if run.tenantId != ctx.tenant_id:
            raise ValueError("run tenant does not match context")
        await self._c.create_item(run.model_dump())

    async def get(self, ctx: TenantContext, run_id: str) -> Run | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(run_id, partition_key=hpk(ctx.tenant_id, run_id))
        except CosmosResourceNotFoundError:
            return None
        return Run.model_validate(clean(doc))

    async def list(self, ctx: TenantContext, limit: int = 20) -> list[Run]:
        items = self._c.query_items(
            "SELECT TOP @n * FROM c WHERE c.tenantId = @t AND c.type = 'run' "
            "ORDER BY c.createdAt DESC",
            parameters=[{"name": "@n", "value": limit}, {"name": "@t", "value": ctx.tenant_id}],
            partition_key=[ctx.tenant_id],
        )
        return [Run.model_validate(clean(doc)) async for doc in items]

    async def update(self, ctx: TenantContext, run: Run) -> None:
        if run.tenantId != ctx.tenant_id:
            raise ValueError("run tenant does not match context")
        await self._c.upsert_item(run.model_dump())

    async def system_list_unfinished(self) -> list[Run]:
        items = self._c.query_items(
            "SELECT * FROM c WHERE c.type = 'run' AND c.state IN ('queued', 'running')"
        )
        return [Run.model_validate(clean(doc)) async for doc in items]


class CosmosEventRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def create(self, doc: dict[str, Any]) -> None:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        try:
            await self._c.create_item(doc)
        except CosmosResourceExistsError as exc:
            raise Conflict(doc["id"]) from exc

    async def list_after(self, run_id: str, after_seq: int) -> list[dict[str, Any]]:
        items = self._c.query_items(
            "SELECT * FROM c WHERE c.runId = @r AND c.seq > @s ORDER BY c.seq ASC",
            parameters=[{"name": "@r", "value": run_id}, {"name": "@s", "value": after_seq}],
            partition_key=run_id,
        )
        return [clean(doc) async for doc in items]

    async def last_seq(self, run_id: str) -> int:
        items = self._c.query_items(
            "SELECT VALUE MAX(c.seq) FROM c WHERE c.runId = @r",
            parameters=[{"name": "@r", "value": run_id}],
            partition_key=run_id,
        )
        values = [value async for value in items]
        return int(values[0]) if values and values[0] is not None else 0
