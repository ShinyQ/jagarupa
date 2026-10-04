"""Remove explicit campaign runs from the demo tenant `t-umkm-busari` (dev demo upkeep).

Only the demo tenant is accepted (and only when its tenant document is flagged `demo`). Every run
is given explicitly with `--run r-...` (repeatable). Default is a dry run that lists everything
that belongs to each run and what would happen to it; `--confirm` acts.

Inventory per run (every tenant-scoped container is scanned for documents that mention the run id,
plus the `events` partition of the run and the blob prefix `<tenant>/runs/<runId>/`):

- deleted (operational): the run document; run-scoped campaign documents in `runs` (candidates,
  copy, result, brand snapshot, replay, composed assets, listing pack exports, rules snapshot,
  Guardian verdicts, rule confirmations, image generations); run events; a pending approval
  request and its notifications; the run's entries in the brand `output_fingerprints` history;
  run blobs (candidates, composed files, exports, Guardian evidence, raw generations); saved
  `final_asset` documents of the run that were never approved, with their search documents
  (they point at the run's composed files, which go with it).
- kept (never modified): hash-chained `audit_entry` records (internal references only) and every
  `usage_ledger` document (credit entries and text and image usage are money history).
- skip the whole run when deleting would leave a user-visible dangling reference or touch sealed
  history: an approved request or sealed records, an `asset_audit_record`, an approved
  `final_asset`, campaign library or approved library documents in `assets`, a pinned
  candidate blob (replay), another run or a planner or tenant document that points at the run,
  or a run that is not finished.

The run document goes last, so an interrupted removal can simply be run again. Idempotent: a
second run finds nothing left to delete and only reports what is kept.

Usage: `PYTHONPATH=. uv run python -m scripts.remove_demo_runs --run r-... [--run r-...]
[--tenant t-umkm-busari] [--confirm]`
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from app.core.config import DEMO_TENANT_ID, get_settings
from app.db.cosmos import CONTAINER_SPECS, CosmosDb, clean, hpk
from app.tenancy.blob_paths import BLOB_CONTAINERS

RUN_ID = re.compile(r"^r-[0-9A-Za-z]{10,40}$")
TERMINAL_STATES = frozenset({"succeeded", "failed", "cancelled", "canceled"})
RUN_SCOPED_TYPES = frozenset(
    {
        "campaign_candidate",
        "campaign_copy",
        "campaign_result",
        "campaign_brand_snapshot",
        "campaign_replay",
        "composed_asset",
        "listing_pack_export",
        "run_rules_snapshot",
        "guardian_verdict",
        "rule_confirmation",
        "image_generation",
    }
)
# Tenant-scoped containers scanned for any mention of the run id (events is per run).
SCANNED = tuple(s.key for s in CONTAINER_SPECS if s.paths[0] == "/tenantId")
FINGERPRINTS = "output_fingerprints"


@dataclass
class Doc:
    container: str
    id: str
    type: str
    run_id: str | None
    body: dict[str, Any]


@dataclass
class Inventory:
    run_id: str
    run: dict[str, Any] | None = None
    delete_docs: list[Doc] = field(default_factory=list)
    fingerprints: list[tuple[Doc, int]] = field(default_factory=list)
    events: Counter = field(default_factory=Counter)
    blobs: dict[str, list[tuple[str, int]]] = field(default_factory=dict)
    kept: list[Doc] = field(default_factory=list)
    skip: list[str] = field(default_factory=list)
    index_ids: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return (
            self.run is None
            and not self.delete_docs
            and not self.fingerprints
            and not self.events
            and not any(self.blobs.values())
        )


def _mentions(doc: dict[str, Any], run_id: str) -> bool:
    return run_id in json.dumps(doc, default=str)


def _classify(inv: Inventory, container: str, raw: dict[str, Any]) -> None:
    run_id = inv.run_id
    doc = Doc(container, raw["id"], str(raw.get("type") or "-"), raw.get("runId"), raw)
    if container == "runs":
        if doc.id == run_id and doc.type == "run":
            inv.run = raw
            state = str(raw.get("state") or "")
            if state not in TERMINAL_STATES:
                inv.skip.append(f"run state is {state or 'unknown'} (not finished)")
        elif doc.run_id == run_id and doc.type in RUN_SCOPED_TYPES:
            inv.delete_docs.append(doc)
        else:
            inv.skip.append(f"runs/{doc.type} {doc.id} references the run")
    elif container == "approvals":
        if doc.type == "approval_request" and doc.run_id == run_id:
            if raw.get("state") == "approved" or raw.get("sealedRecords") or raw.get("sealing"):
                inv.skip.append(f"approval {doc.id} is {raw.get('state')} with sealed records")
            else:
                inv.delete_docs.append(doc)
        elif doc.type == "notification" and doc.run_id == run_id:
            inv.delete_docs.append(doc)
        else:
            inv.skip.append(f"approvals/{doc.type} {doc.id} references the run")
    elif container == "audit":
        inv.kept.append(doc)
        if doc.type == "asset_audit_record":
            inv.skip.append(f"sealed asset audit record {doc.id}")
    elif container == "usage_ledger":
        inv.kept.append(doc)
    elif container == "brands" and doc.type == FINGERPRINTS:
        n = sum(1 for e in raw.get("entries") or [] if e.get("runId") == run_id)
        if n:
            inv.fingerprints.append((doc, n))
        elif _mentions({k: v for k, v in raw.items() if k != "entries"}, run_id):
            inv.skip.append(f"brands/{doc.type} {doc.id} references the run")
    elif container == "assets" and doc.type == "final_asset" and doc.run_id == run_id:
        if raw.get("approvalState") == "approved":
            inv.skip.append(f"assets/final_asset {doc.id} is approved (sealed)")
        else:
            inv.delete_docs.append(doc)
            inv.index_ids.append(doc.id)
    else:
        # assets (campaign library, approved library assets), tenants (planner), other brand docs.
        inv.skip.append(f"{container}/{doc.type} {doc.id} references the run (user visible)")


async def _inventory(db: CosmosDb, blobs: Any, tenant_id: str, run_id: str) -> Inventory:
    inv = Inventory(run_id)
    for key in SCANNED:
        query = "SELECT * FROM c WHERE c.tenantId = @t"
        params = [{"name": "@t", "value": tenant_id}]
        async for raw in db[key].query_items(query, parameters=params):
            if _mentions(clean(raw), run_id):
                _classify(inv, key, raw)
    async for ev in db["events"].query_items(
        "SELECT c.id, c.type FROM c WHERE c.runId = @r",
        parameters=[{"name": "@r", "value": run_id}],
        partition_key=run_id,
    ):
        inv.events[str(ev.get("type") or "-")] += 1
    prefix = f"{tenant_id}/runs/{run_id}/"
    for name in sorted(BLOB_CONTAINERS):
        found: list[tuple[str, int]] = []
        async for blob in blobs.get_container_client(name).list_blobs(
            name_starts_with=prefix, include=["metadata"]
        ):
            found.append((blob.name, int(blob.size or 0)))
            if (blob.metadata or {}).get("pinned") == "true":
                inv.skip.append(f"pinned blob {name}/{blob.name} (kept by a replay)")
        if found:
            inv.blobs[name] = found
    return inv


def _report(inv: Inventory) -> None:
    run = inv.run or {}
    head = f"run {inv.run_id}"
    if inv.run is not None:
        brief = run.get("input") or {}
        outcome = (run.get("outcome") or {}).get("reason")
        head += (
            f" kind={run.get('kind')} state={run.get('state')} outcome={outcome}"
            f" sku={brief.get('productSkuClusterId')} channels={brief.get('channels')}"
            f" createdAt={run.get('createdAt')}"
        )
    else:
        head += " (run document already removed)"
    print(head)
    print("  delete:")
    print(f"    runs/run: {1 if inv.run is not None else 0}")
    for (container, doc_type), n in sorted(
        Counter((d.container, d.type) for d in inv.delete_docs).items()
    ):
        print(f"    {container}/{doc_type}: {n}")
    if inv.index_ids:
        print(f"    search documents: {len(inv.index_ids)} ({', '.join(inv.index_ids)})")
    for doc, n in inv.fingerprints:
        print(f"    brands/{FINGERPRINTS} {doc.id}: {n} entries of this run (entries pruned)")
    print(f"    events (partition {inv.run_id}): {sum(inv.events.values())}")
    for name, items in sorted(inv.blobs.items()):
        size = sum(s for _, s in items)
        print(f"    blobs {name}/<tenant>/runs/{inv.run_id}/: {len(items)} ({size / 1e6:.1f} MB)")
    print("  keep:")
    kept = Counter((d.container, d.type) for d in inv.kept)
    if not kept:
        print("    nothing")
    for (container, doc_type), n in sorted(kept.items()):
        why = "money history" if container == "usage_ledger" else "hash chain, internal refs"
        print(f"    {container}/{doc_type}: {n} ({why})")
    actions = Counter(str(d.body.get("action") or "-") for d in inv.kept if d.type == "audit_entry")
    if actions:
        print(f"    audit actions: {dict(sorted(actions.items()))}")
    if inv.skip:
        print("  SKIP (would leave dangling or sealed references):")
        for reason in inv.skip:
            print(f"    {reason}")


async def _delete(
    db: CosmosDb, blobs: Any, search: Any, ctx: Any, tenant_id: str, inv: Inventory
) -> int:
    from azure.core import MatchConditions
    from azure.core.exceptions import (
        ResourceModifiedError,
        ResourceNotFoundError,
    )

    removed = 0
    if inv.index_ids:
        # Index first: a search hit must never point at a deleted final asset.
        await search.delete(ctx, inv.index_ids)
        removed += len(inv.index_ids)
    for name, items in inv.blobs.items():
        client = blobs.get_container_client(name)
        for blob_name, _ in items:
            try:
                await client.delete_blob(blob_name, delete_snapshots="include")
                removed += 1
            except ResourceNotFoundError:
                pass
    ids = [
        ev["id"]
        async for ev in db["events"].query_items(
            "SELECT c.id FROM c WHERE c.runId = @r",
            parameters=[{"name": "@r", "value": inv.run_id}],
            partition_key=inv.run_id,
        )
    ]
    for event_id in ids:
        try:
            await db["events"].delete_item(event_id, partition_key=inv.run_id)
            removed += 1
        except ResourceNotFoundError:
            pass
    for doc in inv.delete_docs:
        try:
            await db[doc.container].delete_item(doc.id, partition_key=hpk(tenant_id, doc.id))
            removed += 1
        except ResourceNotFoundError:
            pass
    for doc, _ in inv.fingerprints:
        container = db["brands"]
        for _ in range(3):
            try:
                current = await container.read_item(doc.id, partition_key=hpk(tenant_id, doc.id))
            except ResourceNotFoundError:
                break
            entries = current.get("entries") or []
            keep = [e for e in entries if e.get("runId") != inv.run_id]
            if len(keep) == len(entries):
                break
            body = {**clean(current), "entries": keep}
            body.pop("_etag", None)
            try:
                await container.replace_item(
                    doc.id,
                    body,
                    etag=current["_etag"],
                    match_condition=MatchConditions.IfNotModified,
                )
                removed += len(entries) - len(keep)
                break
            except ResourceModifiedError:
                continue
    if inv.run is not None:
        try:
            await db["runs"].delete_item(inv.run_id, partition_key=hpk(tenant_id, inv.run_id))
            removed += 1
        except ResourceNotFoundError:
            pass
    return removed


async def _tenant_is_demo(db: CosmosDb, tenant_id: str) -> bool:
    async for doc in db["tenants"].query_items(
        "SELECT c.demo FROM c WHERE c.tenantId = @t AND c.type = 'tenant'",
        parameters=[{"name": "@t", "value": tenant_id}],
    ):
        return bool(doc.get("demo"))
    return False


async def _system_ctx(db: CosmosDb, tenant_id: str) -> Any:
    from app.tenancy.context import TenantContext
    from app.tenancy.models import Tenant

    async for doc in db["tenants"].query_items(
        "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'tenant'",
        parameters=[{"name": "@t", "value": tenant_id}],
    ):
        return TenantContext.system_for(Tenant.model_validate(clean(doc)))
    raise SystemExit(f"tenant {tenant_id} not found")


async def remove(tenant_id: str, run_ids: list[str], confirm: bool) -> int:
    if tenant_id != DEMO_TENANT_ID:
        print(f"refusing: only the demo tenant {DEMO_TENANT_ID} is accepted (got {tenant_id})")
        return 2
    bad = [r for r in run_ids if not RUN_ID.match(r)]
    if bad or not run_ids:
        print(f"refusing: give run ids as --run r-... (invalid: {bad or 'none given'})")
        return 2

    from azure.storage.blob.aio import BlobServiceClient

    from app.core.azure_auth import blob_credential, close_credential
    from app.library.search.client import AzureLibrarySearchIndex

    settings = get_settings()
    db = CosmosDb.connect(settings)
    credential = blob_credential(settings)
    blobs = BlobServiceClient(settings.azure_storage_blob_endpoint, credential=credential)
    search = AzureLibrarySearchIndex(settings)
    try:
        if not await _tenant_is_demo(db, tenant_id):
            print(f"refusing: {tenant_id} is missing or not flagged as a demo tenant")
            return 2
        ctx = await _system_ctx(db, tenant_id)
        failed = 0
        for run_id in dict.fromkeys(run_ids):
            inv = await _inventory(db, blobs, tenant_id, run_id)
            _report(inv)
            if inv.skip:
                print(f"  skipped {run_id}: nothing deleted")
                failed += 1
                continue
            if inv.empty:
                print(f"  nothing left to delete for {run_id}")
                continue
            if not confirm:
                print("  dry run: nothing deleted (pass --confirm to delete)")
                continue
            removed = await _delete(db, blobs, search, ctx, tenant_id, inv)
            after = await _inventory(db, blobs, tenant_id, run_id)
            left = (
                (1 if after.run is not None else 0)
                + len(after.delete_docs)
                + sum(after.events.values())
                + sum(len(v) for v in after.blobs.values())
                + sum(n for _, n in after.fingerprints)
            )
            print(f"  removed {removed} items; left to delete: {left}; kept: {len(after.kept)}")
            failed += 1 if left else 0
        return 1 if failed else 0
    finally:
        await search.close()
        await blobs.close()
        await close_credential(credential)
        await db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", default=DEMO_TENANT_ID)
    parser.add_argument(
        "--run", action="append", default=[], dest="runs", help="run id (repeatable)"
    )
    parser.add_argument("--confirm", action="store_true", help="delete (default is a dry run)")
    args = parser.parse_args()
    return asyncio.run(remove(args.tenant, args.runs, args.confirm))


if __name__ == "__main__":
    sys.exit(main())
