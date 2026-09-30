"""Rules test doubles: an in-process `rules_packs` repository seeded through the real publish
logic from the pack YAML files (or from inline pack bodies)."""

from __future__ import annotations

import copy
from typing import Any

from app.rules.publish import plan_publish
from app.rules.store import META_ID, PLATFORM, PackStore, local_pack_bodies


class MemPackRepository:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, str], dict[str, Any]] = {}
        self.meta: dict[str, Any] | None = None
        self.fail = False
        self.meta_reads = 0

    async def list_versions(self) -> list[dict[str, Any]]:
        if self.fail:
            raise RuntimeError("cosmos unavailable")
        return [copy.deepcopy(d) for d in self.docs.values()]

    async def get_meta(self) -> dict[str, Any] | None:
        self.meta_reads += 1
        if self.fail:
            raise RuntimeError("cosmos unavailable")
        return copy.deepcopy(self.meta)

    async def create_version(self, doc: dict[str, Any]) -> None:
        key = (doc["tenantId"], doc["id"])
        if key in self.docs:
            raise ValueError("conflict")
        self.docs[key] = copy.deepcopy(doc)

    async def put_meta(self, doc: dict[str, Any]) -> None:
        self.meta = {**copy.deepcopy(doc), "tenantId": PLATFORM, "id": META_ID}


def seed(repo: MemPackRepository, bodies: list[dict[str, Any]]) -> None:
    seq = int((repo.meta or {}).get("publishSeq") or 0) + 1
    plan = plan_publish(
        bodies, list(repo.docs.values()), published_by="test", publish_seq=seq, now="2026-09-30Z"
    )
    assert plan.ok, plan.errors
    for doc in plan.new:
        repo.docs[(doc["tenantId"], doc["id"])] = doc
    repo.meta = {"tenantId": PLATFORM, "id": META_ID, "publishSeq": seq}


def store_for(bodies: list[dict[str, Any]] | None = None, **kwargs: Any) -> PackStore:
    repo = MemPackRepository()
    seed(repo, local_pack_bodies() if bodies is None else bodies)
    return PackStore(repo, **kwargs)
