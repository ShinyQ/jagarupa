"""Chain unit tests (T016, FR-046, FR-047) on the in-memory audit repository."""

from __future__ import annotations

import pytest

from app.audit.service import AuditService
from app.audit.verify import ChainVerifier
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.doubles import MemAuditRepository

TENANT = "t-umkm-chain"


def _ctx() -> TenantContext:
    return TenantContext.system_for(Tenant(tenant_id=TENANT, display_name="Chain"))


async def _chain(n: int = 200) -> tuple[MemAuditRepository, AuditService, TenantContext]:
    repo = MemAuditRepository()
    service = AuditService(repo)
    ctx = _ctx()
    for i in range(n):
        await service.append(ctx, "settings.updated", f"t:{i}", after={"i": i})
    return repo, service, ctx


def _entry(repo: MemAuditRepository, seq: int) -> dict:
    return next(e for e in repo.entries if e.get("seq") == seq)


async def test_appends_are_gap_free_and_linked():
    repo, service, ctx = await _chain()
    seqs = [e["seq"] for e in repo.entries]
    assert seqs == list(range(1, 202))  # genesis + 200
    assert repo.entries[0]["action"] == "chain.genesis"
    for prev, cur in zip(repo.entries, repo.entries[1:], strict=False):
        assert cur["prevHash"] == prev["hash"]
    result = await ChainVerifier(service).verify(ctx, "full")
    assert result["status"] == "intact" and result["entriesChecked"] == 201
    inc = await ChainVerifier(service).verify(ctx, "incremental")
    assert inc["mode"] == "incremental" and inc["status"] == "intact"


@pytest.mark.parametrize(
    ("tamper", "seq", "kind"),
    [
        ("alter", 57, "content_changed"),
        ("delete", 80, "sequence_gap"),
        ("insert", 120, "duplicate"),
        ("relink", 150, "link_broken"),
    ],
)
async def test_tampering_is_detected_at_position(tamper, seq, kind):
    repo, service, ctx = await _chain()
    target = _entry(repo, seq)
    if tamper == "alter":
        target["after"] = {"i": -1}
    elif tamper == "delete":
        repo.entries.remove(target)
    elif tamper == "insert":
        repo.entries.append({**target, "id": "a-forged000000", "after": {"forged": True}})
    else:
        from app.audit.canonical import entry_hash

        target["prevHash"] = "1" * 64
        target["hash"] = entry_hash(target)
    service._heads.clear()
    result = await ChainVerifier(service).verify(ctx, "full")
    assert result["status"] == "broken"
    assert result["breakKind"] == kind and result["firstBreakSeq"] == seq


async def test_head_repair_after_crash_between_create_and_head_replace():
    repo, service, ctx = await _chain(5)
    head, etag = repo.heads[TENANT]
    # Simulate a crash: the entry was created but the head still points one back.
    await service.append(ctx, "settings.updated", "t:crash")
    repo.heads[TENANT] = (head, etag)
    fresh = AuditService(repo)
    stored = await fresh.append(ctx, "settings.updated", "t:after")
    assert stored["seq"] == 8
    result = await ChainVerifier(fresh).verify(ctx, "full")
    assert result["status"] == "intact"


async def test_unknown_head_write_outcome_does_not_fork_the_chain():
    repo, service, ctx = await _chain(2)
    original = repo.put_head
    calls = {"n": 0}

    async def flaky(c, head, etag):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("503 from Cosmos")
        return await original(c, head, etag)

    repo.put_head = flaky
    with pytest.raises(RuntimeError):
        await service.append(ctx, "settings.updated", "t:x")
    await service.append(ctx, "settings.updated", "t:y")
    seqs = [e["seq"] for e in repo.entries]
    assert len(seqs) == len(set(seqs))
    result = await ChainVerifier(service).verify(ctx, "full")
    assert result["status"] == "intact"


def test_chain_head_is_excluded_from_sequence_queries():
    import inspect

    from app.audit.repository import CosmosAuditRepository

    for name in ("by_seq", "max_seq"):
        assert "audit_chain_head" in inspect.getsource(getattr(CosmosAuditRepository, name))
