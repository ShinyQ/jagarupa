"""Pack store (T011): immutable pack versions from Cosmos `rules_packs` (HPK `/tenantId,/id`).

Platform packs (global, category, reg) live in the reserved partition `_platform`, which no session
can resolve to (tenant ids match `^t-`); tenant and brand packs live under their tenant. Lookups
for a tenant never read `_platform` from the session: platform reads use the constant, tenant reads
require a `t-` tenant id.

`PackStore` keeps every version in memory, polls `_meta.publishSeq` at most every 60 s on use and
reloads when it changed. When the first load fails, every call raises `RULES_UNAVAILABLE` (pre-check
and admission fail closed) and the load is retried on the next use after the poll interval.

Sources: `CosmosPackRepository` (production, managed identity through `app.db.cosmos`) and
`local_pack_bodies()` (the YAML files in `services/api/rules_packs/`, input of the publish script
and of test doubles). There is no runtime file fallback.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

import yaml

from app.core.errors import JrError
from app.rules.normalize import RULES_PACKS_DIR
from app.rules.validate import jsonable

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

logger = logging.getLogger(__name__)

PLATFORM = "_platform"
META_ID = "_meta"
DOC_TYPE = "rules_pack_version"
POLL_SECONDS = 60.0
TENANT_ID = re.compile(r"^t-[a-z0-9-]{3,60}$")
PACK_DIRS = ("global", "category", "reg", "seed/tenants", "brand")


def canonical(body: dict[str, Any]) -> str:
    return json.dumps(jsonable(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def pack_fingerprint(body: dict[str, Any]) -> str:
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def doc_id(pack_id: str, version: int) -> str:
    """Cosmos ids cannot hold `/`: `reg/halal-id@1` is stored as `reg~halal-id@1`."""
    return f"{pack_id.replace('/', '~')}@{int(version)}"


def partition_of(body: dict[str, Any]) -> str:
    if body["layer"] in ("tenant", "brand"):
        tenant = (body.get("binding") or {}).get("tenantId") or ""
        if not TENANT_ID.match(tenant):
            raise ValueError(f"{body['packId']}: tenant and brand packs need binding.tenantId")
        return tenant
    return PLATFORM


def slop_definition_file(body: dict[str, Any], root: Path = RULES_PACKS_DIR) -> Path | None:
    ref = body.get("slopDefinitionRef") or {}
    if body.get("kind") != "slop_definition" or not ref.get("file"):
        return None
    namespace = body["packId"].split("/", 1)[0]
    return root / namespace / Path(str(ref["file"])).name


def version_doc(
    body: dict[str, Any],
    *,
    published_at: str,
    published_by: str,
    publish_seq: int,
    root: Path = RULES_PACKS_DIR,
) -> dict[str, Any]:
    body = jsonable(body)
    doc = {
        "tenantId": partition_of(body),
        "id": doc_id(body["packId"], body["version"]),
        "type": DOC_TYPE,
        "packId": body["packId"],
        "version": int(body["version"]),
        "layer": body["layer"],
        "kind": body.get("kind", "rules"),
        "body": body,
        "fingerprint": pack_fingerprint(body),
        "publishedAt": published_at,
        "publishedBy": published_by,
        "changeNote": body.get("changeNote"),
        "publishSeq": int(publish_seq),
    }
    slop_file = slop_definition_file(body, root)
    if slop_file is not None and slop_file.exists():
        # 007 Slop Detector body (slop-detector.v1), versioned with the pack (research R13).
        doc["slopDefinition"] = jsonable(yaml.safe_load(slop_file.read_text(encoding="utf-8")))
    return doc


def local_pack_files(root: Path = RULES_PACKS_DIR) -> list[Path]:
    files: list[Path] = []
    for sub in PACK_DIRS:
        folder = root / sub
        if folder.is_dir():
            files.extend(sorted(folder.glob("*@*.yaml")))
    return files


def load_pack_file(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: not a pack")
    return jsonable(data)


def local_pack_bodies(root: Path = RULES_PACKS_DIR) -> list[dict[str, Any]]:
    """Every pack YAML under `rules_packs/` (publish input and test seed)."""
    return [load_pack_file(p) for p in local_pack_files(root)]


class PackRepository(Protocol):
    async def list_versions(self) -> list[dict[str, Any]]: ...

    async def get_meta(self) -> dict[str, Any] | None: ...

    async def create_version(self, doc: dict[str, Any]) -> None: ...

    async def put_meta(self, doc: dict[str, Any]) -> None: ...


class CosmosPackRepository:
    """`rules_packs` container; keyless through the shared `CosmosDb` client."""

    def __init__(self, container: ContainerProxy) -> None:
        self.container = container

    async def list_versions(self) -> list[dict[str, Any]]:
        from app.db.cosmos import clean

        query = "SELECT * FROM c WHERE c.type = @type"
        items = self.container.query_items(
            query=query, parameters=[{"name": "@type", "value": DOC_TYPE}]
        )
        return [clean(doc) async for doc in items]

    async def get_meta(self) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        from app.db.cosmos import clean, hpk

        try:
            doc = await self.container.read_item(META_ID, partition_key=hpk(PLATFORM, META_ID))
        except CosmosResourceNotFoundError:
            return None
        return clean(doc)

    async def create_version(self, doc: dict[str, Any]) -> None:
        await self.container.create_item(doc)

    async def put_meta(self, doc: dict[str, Any]) -> None:
        await self.container.upsert_item({**doc, "tenantId": PLATFORM, "id": META_ID})


@dataclass(frozen=True)
class PackVersion:
    pack_id: str
    version: int
    layer: str
    tenant_id: str
    body: dict[str, Any]
    fingerprint: str
    published_at: str | None = None
    change_note: str | None = None
    slop_definition: dict[str, Any] | None = None

    @classmethod
    def from_doc(cls, doc: dict[str, Any]) -> PackVersion:
        return cls(
            pack_id=doc["packId"],
            version=int(doc["version"]),
            layer=doc["layer"],
            tenant_id=doc["tenantId"],
            body=doc["body"],
            fingerprint=doc.get("fingerprint") or pack_fingerprint(doc["body"]),
            published_at=doc.get("publishedAt"),
            change_note=doc.get("changeNote"),
            slop_definition=doc.get("slopDefinition"),
        )


class PackStore:
    def __init__(
        self,
        repo: PackRepository,
        *,
        poll_seconds: float = POLL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.repo = repo
        self.poll_seconds = poll_seconds
        self.clock = clock
        self._versions: dict[tuple[str, str], list[PackVersion]] = {}
        self._publish_seq: int | None = None
        self._loaded = False
        self._failed = False
        self._checked_at: float | None = None
        self._lock = asyncio.Lock()

    @property
    def publish_seq(self) -> int:
        return int(self._publish_seq or 0)

    @property
    def available(self) -> bool:
        return self._loaded

    async def start(self) -> bool:
        """Startup load (api lifespan); failure is logged and admissions fail closed."""
        try:
            await self.ensure_loaded()
        except JrError:
            return False
        return True

    async def _load(self) -> None:
        meta = await self.repo.get_meta()
        docs = await self.repo.list_versions()
        versions: dict[tuple[str, str], list[PackVersion]] = {}
        for doc in docs:
            if doc.get("type") != DOC_TYPE:
                continue
            pv = PackVersion.from_doc(doc)
            versions.setdefault((pv.tenant_id, pv.pack_id), []).append(pv)
        for items in versions.values():
            items.sort(key=lambda v: v.version)
        self._versions = versions
        self._publish_seq = int((meta or {}).get("publishSeq") or 0)
        self._loaded = True
        self._failed = False

    async def ensure_loaded(self) -> None:
        now = self.clock()
        due = self._checked_at is None or now - self._checked_at >= self.poll_seconds
        if self._loaded and not due:
            return
        if not self._loaded and self._failed and not due:
            raise JrError("RULES_UNAVAILABLE")
        async with self._lock:
            now = self.clock()
            if self._checked_at is not None and now - self._checked_at < self.poll_seconds:
                if self._loaded:
                    return
                raise JrError("RULES_UNAVAILABLE")
            self._checked_at = now
            try:
                if not self._loaded:
                    await self._load()
                    return
                meta = await self.repo.get_meta()
                if int((meta or {}).get("publishSeq") or 0) != self._publish_seq:
                    await self._load()
            except Exception as exc:  # noqa: BLE001 - store failures fail closed, never crash
                if self._loaded:
                    logger.warning("rules pack poll failed: %s", type(exc).__name__)
                    return
                self._failed = True
                logger.error("rules packs failed to load: %s", type(exc).__name__)
                raise JrError("RULES_UNAVAILABLE") from exc

    def _key(self, pack_id: str, tenant_id: str | None) -> tuple[str, str] | None:
        namespace = pack_id.split("/", 1)[0]
        if namespace in ("tenant", "brand"):
            if not tenant_id or not TENANT_ID.match(tenant_id):
                return None
            return (tenant_id, pack_id)
        return (PLATFORM, pack_id)

    def versions(self, pack_id: str, tenant_id: str | None = None) -> list[PackVersion]:
        key = self._key(pack_id, tenant_id)
        return list(self._versions.get(key, [])) if key else []

    def latest(self, pack_id: str, tenant_id: str | None = None) -> PackVersion | None:
        found = self.versions(pack_id, tenant_id)
        return found[-1] if found else None

    def latest_version(self, pack_id: str, tenant_id: str | None = None) -> int | None:
        """Sync lookup for the 004 resolve (FR-017); None before the first load."""
        found = self.latest(pack_id, tenant_id)
        return found.version if found else None

    def platform_packs(self) -> list[str]:
        return sorted(pid for (tid, pid) in self._versions if tid == PLATFORM)

    def tenant_packs(self, tenant_id: str) -> list[str]:
        if not TENANT_ID.match(tenant_id or ""):
            return []
        return sorted(pid for (tid, pid) in self._versions if tid == tenant_id)
