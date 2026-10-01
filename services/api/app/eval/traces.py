"""Operator trace view (feature 016 T055, FR-046, research R4).

`TraceService.get(run_id)` resolves the run across tenants server-side (a cross-partition point
query on `runs` by id, reachable only behind `require_platform_ops`), refuses runs older than the
30 day telemetry retention (`TRACE_EXPIRED`), queries Log Analytics (`AppRequests` and
`AppDependencies` where `OperationId == run.traceId`) with the api identity and returns a flat
span list in time order: allowlisted columns plus registry attributes whose sensitivity is `id`,
`enum` or `metric` only, at most 500 spans. Every view is audited (`trace.viewed`, `_platform`).
The Log Analytics client and the run locator are injectable (tests use in-test doubles).
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import quote

from app.core.errors import JrError
from app.core.ids import utcnow
from app.eval.context import platform_context
from app.telemetry import attributes_gen as reg

if TYPE_CHECKING:
    from app.core.config import Settings

SCOPE = "https://api.loganalytics.io/.default"
ENDPOINT = "https://api.loganalytics.io/v1/workspaces/{workspace}/query"
RETENTION_DAYS = 30
MAX_SPANS = 500
TIMEOUT_S = 15.0
ALLOWED_SENSITIVITY = frozenset({"id", "enum", "metric"})
ROLES = ("jr-web", "jr-api", "jr-mcp")
TRACE_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_STRING = 128


class LogsClient(Protocol):
    async def query(self, workspace_id: str, kql: str, timespan: str) -> list[dict[str, Any]]:
        """Rows of the first result table as column-name dicts."""


class RunLocator(Protocol):
    async def find(self, run_id: str) -> dict[str, Any] | None:
        """`{id, tenantId, traceId, createdAt}` of the run with this id in any tenant."""


class CosmosRunLocator:
    def __init__(self, container: Any) -> None:
        self._c = container

    async def find(self, run_id: str) -> dict[str, Any] | None:
        items = self._c.query_items(
            "SELECT c.id, c.tenantId, c.traceId, c.createdAt FROM c "
            "WHERE c.id = @id AND c.type = 'run'",
            parameters=[{"name": "@id", "value": run_id}],
        )
        async for doc in items:
            return dict(doc)
        return None


class LogAnalyticsClient:
    """Log Analytics query REST api with the api managed identity (Log Analytics Reader)."""

    def __init__(self, credential: Any = None, http: Any = None) -> None:
        self._credential = credential
        self._http = http

    async def query(self, workspace_id: str, kql: str, timespan: str) -> list[dict[str, Any]]:
        import httpx

        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=TIMEOUT_S)
        token = await self._credential.get_token(SCOPE)
        res = await self._http.post(
            ENDPOINT.format(workspace=quote(workspace_id, safe="")),
            json={"query": kql, "timespan": timespan},
            headers={"Authorization": f"Bearer {token.token}"},
        )
        if res.status_code >= 400:
            raise JrError("INTERNAL_ERROR", "Log Analytics query failed.")
        tables = res.json().get("tables") or []
        if not tables:
            return []
        names = [c["name"] for c in tables[0].get("columns") or []]
        return [dict(zip(names, row, strict=False)) for row in tables[0].get("rows") or []]

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()
        if self._credential is not None:
            await self._credential.close()


def trace_query(trace_id: str, limit: int = MAX_SPANS + 1) -> str:
    if not TRACE_ID.match(trace_id):
        raise JrError("RUN_NOT_FOUND")
    return (
        f"union (AppRequests | where OperationId == '{trace_id}'), "
        f"(AppDependencies | where OperationId == '{trace_id}') "
        "| project TimeGenerated, Id, ParentId, Name, DurationMs, Success, AppRoleName, Properties "
        f"| order by TimeGenerated asc | take {int(limit)}"
    )


def _role(name: str | None) -> str:
    value = (name or "").strip().lower()
    if value in ROLES:
        return value
    if "foundry" in value or value.startswith(("ai-", "aif-", "proj-")):
        return "foundry"
    return "other"


def _coerce(kind: str, value: Any) -> Any:
    if value is None:
        return None
    if kind == "int":
        return int(float(value))
    if kind == "double":
        return float(value)
    if kind == "bool":
        return value if isinstance(value, bool) else str(value).lower() == "true"
    if kind == "string[]":
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
            except ValueError:
                parsed = [p for p in value.split(",") if p]
            value = parsed if isinstance(parsed, list) else [parsed]
        return [str(v)[:MAX_STRING] for v in list(value)[:20]]
    return str(value)[:MAX_STRING]


def safe_attributes(properties: Any) -> dict[str, Any]:
    """Registry attributes with sensitivity id, enum or metric only; everything else is dropped
    (free text, URLs, prompts, unknown and deprecated names)."""
    if isinstance(properties, str):
        try:
            properties = json.loads(properties)
        except ValueError:
            return {}
    if not isinstance(properties, dict):
        return {}
    out: dict[str, Any] = {}
    for name, value in properties.items():
        spec = reg.ATTRIBUTES.get(name)
        if spec is None or spec[1] not in ALLOWED_SENSITIVITY:
            continue
        try:
            coerced = _coerce(spec[0], value)
        except (TypeError, ValueError):
            continue
        if coerced is not None:
            out[name] = coerced
    return out


def to_span(row: dict[str, Any], trace_id: str) -> dict[str, Any]:
    parent = row.get("ParentId") or None
    if parent in (trace_id, row.get("Id")):
        parent = None
    success = row.get("Success")
    return {
        "spanId": str(row.get("Id") or "")[:64],
        "parentId": str(parent)[:64] if parent else None,
        "name": str(row.get("Name") or "")[:200],
        "role": _role(row.get("AppRoleName")),
        "start": str(row.get("TimeGenerated") or ""),
        "durationMs": int(float(row.get("DurationMs") or 0)),
        "success": success if isinstance(success, bool) else str(success).lower() == "true",
        "attributes": safe_attributes(row.get("Properties")),
    }


def portal_url(trace_id: str, created_at: str) -> str | None:
    """App Insights end-to-end transaction view (operators with portal RBAC); null when the
    component resource id is not configured."""
    resource_id = os.environ.get("APPLICATIONINSIGHTS_RESOURCE_ID", "").strip()
    if not resource_id.startswith("/subscriptions/"):
        return None
    component = quote(json.dumps({"ResourceId": resource_id}, separators=(",", ":")), safe="")
    model = quote(
        json.dumps({"eventId": trace_id, "timestamp": created_at}, separators=(",", ":")), safe=""
    )
    return (
        "https://portal.azure.com/#view/AppInsightsExtension/DetailsV2Blade/"
        f"ComponentId~/{component}/DataModel~/{model}"
    )


def _parse(ts: str) -> datetime | None:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


class TraceService:
    def __init__(self, services: Any, locator: RunLocator | None, logs: LogsClient | None) -> None:
        self.services = services
        self.settings: Settings = services.settings
        self.locator = locator
        self.logs = logs

    async def get(self, run_id: str, user_id: str, request_id: str = "") -> dict[str, Any]:
        if self.locator is None:
            raise JrError("RUN_NOT_FOUND")
        run = await self.locator.find(run_id)
        trace_id = (run or {}).get("traceId") or ""
        if run is None or not TRACE_ID.match(trace_id):
            raise JrError("RUN_NOT_FOUND")
        created = _parse(str(run.get("createdAt") or ""))
        if created is None or utcnow() - created > timedelta(days=RETENTION_DAYS):
            raise JrError("TRACE_EXPIRED")
        workspace = self.settings.log_analytics_workspace_id
        if self.logs is None or not workspace:
            raise JrError("INTERNAL_ERROR", "LOG_ANALYTICS_WORKSPACE_ID is not set.")
        rows = await self.logs.query(workspace, trace_query(trace_id), f"P{RETENTION_DAYS}D")
        spans = [to_span(r, trace_id) for r in rows[: MAX_SPANS + 1]]
        spans.sort(key=lambda s: s["start"])
        truncated = len(spans) > MAX_SPANS
        spans = spans[:MAX_SPANS]
        await self.services.audit.record(
            platform_context(user_id, request_id),
            "trace.viewed",
            target=f"run:{run_id}",
            after={"runId": run_id, "spans": len(spans), "truncated": truncated},
        )
        return {
            "runId": run_id,
            "traceId": trace_id,
            "truncated": truncated,
            "portalUrl": portal_url(trace_id, str(run.get("createdAt"))),
            "spans": spans,
        }


def get_traces(services: Any) -> TraceService:
    cached = getattr(services, "_jr_traces", None)
    if cached is not None:
        return cached
    container = getattr(getattr(services, "run_repo", None), "_c", None)
    locator = CosmosRunLocator(container) if container is not None else None
    logs = LogAnalyticsClient() if services.settings.log_analytics_workspace_id else None
    traces = TraceService(services, locator, logs)
    services._jr_traces = traces
    return traces
