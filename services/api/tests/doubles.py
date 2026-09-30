"""In-process test doubles of the repository protocols. Test fixtures only, never a runtime mode
(constitution XIII); the same suites run live against dev Cosmos with `-m live` (T044)."""

from __future__ import annotations

import asyncio
import copy
from typing import Any

from app.core.errors import JrError
from app.db.errors import Conflict, PreconditionFailed
from app.runs.models import Run
from app.tenancy.models import Membership, Tenant, TenantSettings, User


def _c(doc: Any) -> Any:
    return copy.deepcopy(doc)


class MemTenantRepository:
    def __init__(self) -> None:
        self.tenants: dict[str, dict] = {}
        self.memberships: dict[tuple[str, str], dict] = {}

    async def system_get_tenant(self, tenant_id: str) -> Tenant | None:
        doc = self.tenants.get(tenant_id)
        return Tenant.model_validate(_c(doc)) if doc else None

    async def system_get_membership(self, tenant_id: str, user_id: str) -> Membership | None:
        doc = self.memberships.get((tenant_id, user_id))
        return Membership.model_validate(_c(doc)) if doc else None

    async def system_create_tenant(self, tenant: Tenant, membership: Membership) -> bool:
        await asyncio.sleep(0)
        if tenant.tenant_id in self.tenants:
            return False
        self.memberships[(membership.tenant_id, membership.user_id)] = membership.to_doc()
        await asyncio.sleep(0)
        if tenant.tenant_id in self.tenants:
            return False
        self.tenants[tenant.tenant_id] = tenant.to_doc()
        return True

    async def system_upsert_membership(self, membership: Membership) -> None:
        self.memberships[(membership.tenant_id, membership.user_id)] = membership.to_doc()

    async def get(self, ctx) -> Tenant:
        tenant = await self.system_get_tenant(ctx.tenant_id)
        if tenant is None:
            raise JrError("TENANT_FORBIDDEN")
        return tenant

    async def update_settings(self, ctx, settings: TenantSettings) -> Tenant:
        tenant = await self.get(ctx)
        tenant.settings = settings
        self.tenants[ctx.tenant_id] = tenant.to_doc()
        return tenant


class MemUserRepository:
    def __init__(self) -> None:
        self.users: dict[str, tuple[dict, int]] = {}

    async def system_get(self, user_id: str) -> tuple[User, str] | None:
        await asyncio.sleep(0)
        found = self.users.get(user_id)
        if not found:
            return None
        return User.model_validate(_c(found[0])), str(found[1])

    async def system_create(self, user: User) -> str:
        await asyncio.sleep(0)
        if user.user_id in self.users:
            raise Conflict(user.user_id)
        self.users[user.user_id] = (user.to_doc(), 1)
        return "1"

    async def system_replace(self, user: User, etag: str) -> str:
        await asyncio.sleep(0)
        current = self.users.get(user.user_id)
        if current is None or str(current[1]) != etag:
            raise PreconditionFailed(user.user_id)
        self.users[user.user_id] = (user.to_doc(), current[1] + 1)
        return str(current[1] + 1)


class MemRunRepository:
    def __init__(self) -> None:
        self.runs: dict[tuple[str, str], dict] = {}

    async def create(self, ctx, run: Run) -> None:
        assert run.tenantId == ctx.tenant_id
        key = (ctx.tenant_id, run.id)
        if key in self.runs:
            raise Conflict(run.id)
        self.runs[key] = run.model_dump()

    async def get(self, ctx, run_id: str) -> Run | None:
        doc = self.runs.get((ctx.tenant_id, run_id))
        return Run.model_validate(_c(doc)) if doc else None

    async def list(self, ctx, limit: int = 20) -> list[Run]:
        docs = [d for (t, _), d in self.runs.items() if t == ctx.tenant_id]
        docs.sort(key=lambda d: d["createdAt"], reverse=True)
        return [Run.model_validate(_c(d)) for d in docs[:limit]]

    async def update(self, ctx, run: Run) -> None:
        assert run.tenantId == ctx.tenant_id
        self.runs[(ctx.tenant_id, run.id)] = run.model_dump()

    async def system_list_unfinished(self) -> list[Run]:
        return [
            Run.model_validate(_c(d))
            for d in self.runs.values()
            if d["state"] in ("queued", "running")
        ]


class MemEventRepository:
    def __init__(self) -> None:
        self.events: dict[str, dict[int, dict]] = {}

    async def create(self, doc: dict[str, Any]) -> None:
        await asyncio.sleep(0)
        bucket = self.events.setdefault(doc["runId"], {})
        if doc["seq"] in bucket:
            raise Conflict(doc["id"])
        bucket[doc["seq"]] = _c(doc)

    async def list_after(self, run_id: str, after_seq: int) -> list[dict[str, Any]]:
        bucket = self.events.get(run_id, {})
        return [_c(bucket[s]) for s in sorted(bucket) if s > after_seq]

    async def last_seq(self, run_id: str) -> int:
        return max(self.events.get(run_id, {0: None}))

    def expire(self, run_id: str) -> None:
        self.events.pop(run_id, None)


class MemLedgerRepository:
    def __init__(self) -> None:
        self.balances: dict[str, tuple[dict, int]] = {}
        self.entries: dict[str, list[dict]] = {}

    async def get_balance(self, ctx) -> dict[str, Any] | None:
        await asyncio.sleep(0)
        found = self.balances.get(ctx.tenant_id)
        if not found:
            return None
        return {**_c(found[0]), "_etag": str(found[1])}

    async def create_balance(self, ctx, doc: dict[str, Any]) -> None:
        if ctx.tenant_id in self.balances:
            raise Conflict("balance")
        self.balances[ctx.tenant_id] = ({**doc, "tenantId": ctx.tenant_id, "id": "balance"}, 1)

    async def replace_balance(self, ctx, doc: dict[str, Any], etag: str) -> None:
        await asyncio.sleep(0)
        current = self.balances.get(ctx.tenant_id)
        if current is None or str(current[1]) != etag:
            raise PreconditionFailed("balance")
        body = {k: v for k, v in doc.items() if k != "_etag"}
        self.balances[ctx.tenant_id] = (body, current[1] + 1)

    async def add_entry(self, ctx, entry: dict[str, Any]) -> None:
        self.entries.setdefault(ctx.tenant_id, []).append({**_c(entry), "tenantId": ctx.tenant_id})

    async def list_entries(self, ctx, limit: int = 20, run_id: str | None = None) -> list[dict]:
        items = [
            e for e in self.entries.get(ctx.tenant_id, []) if not run_id or e["runId"] == run_id
        ]
        return _c(list(reversed(items))[:limit])


class MemAuditRepository:
    """Chained audit container double (010): create-only entries plus a per-tenant head."""

    def __init__(self) -> None:
        self.entries: list[dict] = []
        self.heads: dict[str, tuple[dict, str]] = {}
        self._etag = 0

    def _mine(self, ctx) -> list[dict]:
        return [e for e in self.entries if e["tenantId"] == ctx.tenant_id]

    async def add(self, ctx, entry: dict[str, Any]) -> None:
        if any(e["id"] == entry["id"] for e in self._mine(ctx)):
            raise Conflict(entry["id"])
        self.entries.append({**_c(entry), "tenantId": ctx.tenant_id})

    async def list(self, ctx, limit: int = 50) -> list[dict]:
        return _c([e for e in self._mine(ctx) if e.get("type") == "audit_entry"][-limit:])

    async def get(self, ctx, entry_id: str) -> dict | None:
        found = next((e for e in self._mine(ctx) if e["id"] == entry_id), None)
        return _c(found) if found else None

    async def get_head(self, ctx):
        found = self.heads.get(ctx.tenant_id)
        return (_c(found[0]), found[1]) if found else None

    async def put_head(self, ctx, head: dict, etag: str | None) -> str:
        current = self.heads.get(ctx.tenant_id)
        if etag is None and current is not None:
            raise Conflict("chain-head")
        if etag is not None and (current is None or current[1] != etag):
            raise PreconditionFailed("chain-head")
        self._etag += 1
        tag = f"h{self._etag}"
        self.heads[ctx.tenant_id] = ({**_c(head), "tenantId": ctx.tenant_id}, tag)
        return tag

    async def max_seq(self, ctx) -> int:
        return max((int(e["seq"]) for e in self._mine(ctx) if "seq" in e), default=0)

    async def by_seq(self, ctx, from_seq: int, to_seq: int | None = None) -> list[dict]:
        upper = to_seq if to_seq is not None else from_seq + 499
        rows = [e for e in self._mine(ctx) if "seq" in e and from_seq <= e["seq"] <= upper]
        return _c(sorted(rows, key=lambda e: e["seq"]))

    async def unchained(self, ctx) -> list[dict]:
        rows = [e for e in self._mine(ctx) if "seq" not in e and e.get("type") == "audit_entry"]
        return _c(sorted(rows, key=lambda e: (e.get("createdAt") or "", e["id"])))

    async def latest_checkpoint(self, ctx) -> dict | None:
        rows = [e for e in self._mine(ctx) if e.get("action") == "chain.checkpoint"]
        return _c(max(rows, key=lambda e: e["seq"])) if rows else None

    async def record_summaries(self, ctx) -> list[dict]:
        return _c([e for e in self._mine(ctx) if e.get("type") == "asset_audit_record"])

    async def records_for(self, ctx, approval_id: str) -> list[dict]:
        rows = [
            e
            for e in self._mine(ctx)
            if e.get("type") == "asset_audit_record"
            and (e.get("request") or {}).get("approvalId") == approval_id
        ]
        return _c(sorted(rows, key=lambda e: e["seq"]))


class MemApprovalRepository:
    """`jr/approvals` double (010): requests with etags, notifications."""

    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], tuple[dict, str]] = {}
        self._n = 0

    def _tag(self) -> str:
        self._n += 1
        return f"e{self._n}"

    async def get(self, ctx, approval_id: str):
        found = self.docs.get((ctx.tenant_id, approval_id))
        if found is None or found[0].get("type") != "approval_request":
            return None
        return _c(found[0]), found[1]

    async def by_run(self, ctx, run_id: str):
        rows = [
            (d, e)
            for (t, _), (d, e) in self.docs.items()
            if t == ctx.tenant_id and d.get("type") == "approval_request" and d["runId"] == run_id
        ]
        if not rows:
            return None
        doc, etag = max(rows, key=lambda r: r[0]["createdAt"])
        return _c(doc), etag

    async def create(self, ctx, doc: dict) -> str:
        key = (ctx.tenant_id, doc["id"])
        if key in self.docs:
            raise Conflict(doc["id"])
        tag = self._tag()
        body = {**_c(doc), "type": "approval_request", "tenantId": ctx.tenant_id}
        self.docs[key] = (body, tag)
        return tag

    async def replace(self, ctx, doc: dict, etag: str) -> str:
        key = (ctx.tenant_id, doc["id"])
        current = self.docs.get(key)
        if current is None or current[1] != etag:
            raise PreconditionFailed(doc["id"])
        tag = self._tag()
        body = {**_c(doc), "type": "approval_request", "tenantId": ctx.tenant_id}
        self.docs[key] = (body, tag)
        return tag

    async def list_indexing(self, ctx) -> list[dict]:
        return [
            _c(d)
            for (t, _), (d, _e) in self.docs.items()
            if t == ctx.tenant_id
            and d.get("type") == "approval_request"
            and d.get("state") == "approved"
            and d.get("libraryIndexing") == "pending"
        ]

    async def put_notification(self, ctx, doc: dict) -> None:
        body = {**_c(doc), "type": "notification", "tenantId": ctx.tenant_id}
        self.docs[(ctx.tenant_id, doc["id"])] = (body, self._tag())

    async def get_notification(self, ctx, notification_id: str) -> dict | None:
        found = self.docs.get((ctx.tenant_id, notification_id))
        if found is None or found[0].get("type") != "notification":
            return None
        return _c(found[0])

    async def list_notifications(self, ctx, recipient_id: str, since: str) -> list[dict]:
        recipients = {recipient_id, *(["role:owner"] if "owner" in ctx.roles else [])}
        rows = [
            _c(d)
            for (t, _), (d, _e) in self.docs.items()
            if t == ctx.tenant_id
            and d.get("type") == "notification"
            and d["recipientId"] in recipients
            and d["createdAt"] >= since
        ]
        return sorted(rows, key=lambda d: d["createdAt"], reverse=True)


class FakeCallerVerifier:
    TOKEN = "trusted-web-token"

    def verify(self, token: str) -> dict[str, Any]:
        if token != self.TOKEN:
            raise JrError("UNAUTHENTICATED")
        return {"oid": "00000000-0000-0000-0000-00000000web1"}


class MemGenerationRepository:
    """`image_generation` docs keyed by (tenantId, id) like the tenant-first HPK."""

    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], dict] = {}

    async def create(self, ctx, doc: dict[str, Any]) -> None:
        assert doc["tenantId"] == ctx.tenant_id
        key = (ctx.tenant_id, doc["id"])
        if key in self.docs:
            raise Conflict(doc["id"])
        self.docs[key] = _c(doc)

    async def update(self, ctx, doc: dict[str, Any]) -> None:
        assert doc["tenantId"] == ctx.tenant_id
        self.docs[(ctx.tenant_id, doc["id"])] = _c(doc)

    async def get(self, ctx, generation_id: str) -> dict | None:
        doc = self.docs.get((ctx.tenant_id, generation_id))
        return _c(doc) if doc else None

    async def list_for_run(self, ctx, run_id: str) -> list[dict]:
        return [
            _c(d) for (t, _), d in self.docs.items() if t == ctx.tenant_id and d["runId"] == run_id
        ]


class MemUsageRepository:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    async def add(self, ctx, entry: dict[str, Any]) -> None:
        self.entries.append({**_c(entry), "tenantId": ctx.tenant_id})

    async def list_for_run(self, ctx, run_id: str) -> list[dict]:
        return [e for e in self.entries if e["tenantId"] == ctx.tenant_id and e["runId"] == run_id]


class MemImageBlobStore:
    def __init__(self) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}

    async def put(self, ctx, relative: str, data: bytes, mime: str) -> dict[str, str]:
        from app.tenancy.blob_paths import resolve

        loc = resolve(ctx, "raw-generations", relative)
        self.blobs[(loc.container, loc.blob_name)] = data
        return {"container": loc.container, "blob": loc.blob_name}

    async def delete(self, ctx, ref: dict[str, str]) -> None:
        from app.tenancy.blob_paths import BlobLocation, assert_owned

        assert_owned(ctx, BlobLocation(ref["container"], ref["blob"]))
        self.blobs.pop((ref["container"], ref["blob"]), None)

    async def read_link(self, ctx, ref: dict[str, str], minutes: int = 15) -> str:
        from app.tenancy.blob_paths import BlobLocation, assert_owned

        assert_owned(ctx, BlobLocation(ref["container"], ref["blob"]))
        if (ref["container"], ref["blob"]) not in self.blobs:
            raise JrError("NOT_FOUND")
        return f"https://blob.test/{ref['container']}/{ref['blob']}?sig=test"


class FakeContentSafety:
    """Content Safety double: fixed severities per call; `fail` raises."""

    def __init__(self, severity: int = 0, category: str = "Violence") -> None:
        self.severity = severity
        self.category = category
        self.fail = False
        self.text_calls = 0
        self.image_calls = 0
        self.blocklist_hit = False

    async def analyze(self, image: bytes):
        from app.guardrails.image_safety import SAFETY_CATEGORIES, SafetyResult

        self.image_calls += 1
        if self.fail:
            raise RuntimeError("content safety down")
        severities = dict.fromkeys(SAFETY_CATEGORIES, 0)
        severities[self.category] = self.severity
        flagged = [self.category] if self.severity >= 2 else []
        return SafetyResult(self.severity, flagged, severities)

    async def analyze_text(self, text: str, blocklists: list[str]):
        from app.guardrails.image_safety import TextSafetyResult

        self.text_calls += 1
        if self.fail:
            raise RuntimeError("content safety down")
        return TextSafetyResult(0, [], self.blocklist_hit)


def png_bytes(width: int = 64, height: int = 64, c2pa: bool = False) -> bytes:
    import io
    import struct
    import zlib

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (width, height), (200, 180, 150)).save(out, format="PNG")
    data = out.getvalue()
    if not c2pa:
        return data
    body = b"jumbc2pa"
    chunk = struct.pack(">I", len(body)) + b"caBX" + body
    chunk += struct.pack(">I", zlib.crc32(b"caBX" + body) & 0xFFFFFFFF)
    return data[:33] + chunk + data[33:]


class ScriptedAdapter:
    """Provider adapter double: plays a script of outcomes per call (bytes, ProviderError).
    Registered through `ProviderRegistry(adapters=...)`, so it is always wrapped by SafeProvider."""

    scripts: dict[str, list] = {}
    calls: list[tuple[str, Any]] = []

    def __init__(self, caps, *, endpoint, model, request_style, token, timeout, **_):
        from app.images.providers.base import BaseAdapter

        self._base = BaseAdapter(
            caps,
            endpoint=endpoint,
            model=model,
            request_style=request_style,
            token=token,
            timeout=timeout,
        )
        self.engine_id = caps.engine_id

    def capabilities(self):
        return self._base.capabilities()

    def plan_size(self, target, gen_request=None):
        return self._base.plan_size(target, gen_request)

    async def _play(self, req):
        from app.images.providers.base import ImageEvent

        ScriptedAdapter.calls.append((self.engine_id, req))
        script = ScriptedAdapter.scripts.get(self.engine_id) or ["ok"]
        step = script.pop(0) if len(script) > 1 else script[0]
        if isinstance(step, Exception):
            raise step
        if step == "partial":
            yield ImageEvent("partial", png_bytes(32, 32), index=0)
        yield ImageEvent("final", png_bytes(req.size.width // 16, req.size.height // 16))

    def generate(self, req):
        return self._play(req)

    def edit(self, req):
        return self._play(req)
