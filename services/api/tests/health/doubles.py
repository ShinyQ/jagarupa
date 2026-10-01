"""Recording Cosmos container double for the health slice (T022, research R17).

`RecordingContainer.query_items` mirrors `azure.cosmos.aio.ContainerProxy.query_items`: it returns
an async iterator, applies the partition key (a list prefix for hierarchical containers, a string
for `tenants`, none for a cross-partition query) and the parameter conventions of
`app.health.sources` (`@t`, `@p`, `@k`, `@types`, `@actions`, `@from`, `@to`), projects the
`SELECT c.a, c.b` fields and records every call so tenancy tests can assert that each query carried
the caller tenant prefix. The real `CosmosHealthSources` code runs on top of it; fixtures are
parser inputs, not a runtime mock mode.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from app.health.sources import CosmosHealthSources

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "health" / "records.json"
_SELECT = re.compile(r"^SELECT\s+(.*?)\s+FROM\s+c\b", re.IGNORECASE | re.DOTALL)


class RecordingContainer:
    def __init__(self, name: str, docs: list[dict[str, Any]] | None = None) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = list(docs or [])
        self.calls: list[dict[str, Any]] = []

    def add(self, doc: dict[str, Any]) -> None:
        self.docs.append(doc)

    def query_items(
        self,
        query: str,
        parameters: list[dict[str, Any]] | None = None,
        partition_key: Any = None,
        **_: Any,
    ) -> AsyncIterator[dict[str, Any]]:
        params = {p["name"]: p["value"] for p in parameters or []}
        self.calls.append({"query": query, "parameters": params, "partition_key": partition_key})
        return self._iterate(query, params, partition_key)

    async def _iterate(
        self, query: str, params: dict[str, Any], partition_key: Any
    ) -> AsyncIterator[dict[str, Any]]:
        match = _SELECT.match(query.strip())
        assert match, query
        projection = match.group(1).strip()
        fields = (
            None
            if projection == "*"
            else [f.strip().removeprefix("c.") for f in projection.split(",")]
        )
        for doc in self.docs:
            if not self._matches(doc, query, params, partition_key):
                continue
            body = copy.deepcopy(doc)
            if fields is not None:
                body = {k: body[k] for k in fields if k in body}
            yield {**body, "_etag": "e", "_ts": 1}

    @staticmethod
    def _matches(doc: dict[str, Any], query: str, params: dict[str, Any], pk: Any) -> bool:
        tenant = doc.get("tenantId")
        if isinstance(pk, list):
            if tenant != pk[0]:
                return False
        elif isinstance(pk, str) and tenant != pk:
            return False
        for name in ("@t", "@p"):
            if name in params:
                assert f"c.tenantId = {name}" in query, query
                if tenant != params[name]:
                    return False
        if "@k" in params and doc.get("type") != params["@k"]:
            return False
        if "@types" in params and doc.get("type") not in params["@types"]:
            return False
        if "@actions" in params and doc.get("action") not in params["@actions"]:
            return False
        created = str(doc.get("createdAt") or "")
        if "@from" in params and created < params["@from"]:
            return False
        return not ("@to" in params and created >= params["@to"])


def load_fixture() -> dict[str, list[dict[str, Any]]]:
    return json.loads(FIXTURES.read_text(encoding="utf-8"))


class RecordingHealthSources(CosmosHealthSources):
    """The production sources over recording containers seeded from the fixtures."""

    def __init__(self, data: dict[str, list[dict[str, Any]]] | None = None) -> None:
        data = load_fixture() if data is None else data
        self.containers = {
            name: RecordingContainer(name, data.get(name, []))
            for name in ("runs", "usage_ledger", "audit", "brands", "tenants")
        }
        c = self.containers
        super().__init__(c["runs"], c["usage_ledger"], c["audit"], c["brands"], c["tenants"])

    def calls(self) -> list[tuple[str, dict[str, Any]]]:
        return [(name, call) for name, c in self.containers.items() for call in c.calls]

    def reset_calls(self) -> None:
        for container in self.containers.values():
            container.calls.clear()


def assert_tenant_scoped(sources: RecordingHealthSources, tenant_id: str) -> None:
    """Every tenant query carried the caller tenant as partition prefix and `@t` value; only the
    platform eval read (`_platform`) and the operator tenant list are exempt."""
    calls = sources.calls()
    assert calls, "no query was issued"
    for name, call in calls:
        pk = call["partition_key"]
        if name == "tenants" and pk == "_platform":
            assert call["parameters"].get("@p") == "_platform"
            continue
        assert isinstance(pk, list) and pk == [tenant_id], (name, call)
        assert call["parameters"].get("@t") == tenant_id, (name, call)
        assert "c.tenantId = @t" in call["query"], (name, call)
        assert "SELECT *" not in call["query"], (name, call)
