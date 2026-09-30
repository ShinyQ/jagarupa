"""Retention and purge (T066, FR-048, FR-049): 5 years for every tenant; a dry run writes
nothing; an enabled purge leaves a checkpoint from which verification is intact."""

from __future__ import annotations

from app.audit.retention import retain_until, retention_years
from app.audit.service import AuditService
from app.audit.verify import ChainVerifier
from scripts.audit_purge import purge_tenant
from scripts.audit_tenants import system_ctx
from tests.doubles import MemAuditRepository

TENANT = "t-umkm-purge"


async def test_retain_until_is_five_years_for_every_entry():
    assert retention_years() == 5
    assert retain_until("2026-09-30T03:00:00Z") == "2031-09-30T03:00:00Z"
    assert retain_until("2028-02-29T00:00:00Z") == "2033-02-28T00:00:00Z"
    repo = MemAuditRepository()
    service = AuditService(repo)
    await service.append(system_ctx(TENANT), "settings.updated", "x")
    assert all(
        e["retainUntil"].startswith("2031") or e["retainUntil"] > "2030" for e in repo.entries
    )


async def _old_chain(monkeypatch) -> tuple[MemAuditRepository, AuditService]:
    import app.audit.service as audit_service

    repo = MemAuditRepository()
    service = AuditService(repo)
    ctx = system_ctx(TENANT)
    with monkeypatch.context() as m:
        m.setattr(audit_service, "iso", lambda *a: "2019-01-01T00:00:00Z")
        for i in range(6):
            await service.append(ctx, "settings.updated", f"old:{i}")
    for i in range(4):
        await service.append(ctx, "settings.updated", f"new:{i}")
    return repo, service


async def test_dry_run_writes_nothing(monkeypatch):
    repo, service = await _old_chain(monkeypatch)
    before = [dict(e) for e in repo.entries]

    async def delete(ctx, entry):  # pragma: no cover - must not be called
        raise AssertionError("dry run deleted")

    count, checkpoint = await purge_tenant(service, delete, TENANT, execute=False)
    assert count == 7 and checkpoint is None  # genesis + 6 old entries
    assert repo.entries == before


async def test_enabled_purge_leaves_a_verifiable_checkpoint(monkeypatch):
    repo, service = await _old_chain(monkeypatch)

    async def delete(ctx, entry):
        repo.entries.remove(next(e for e in repo.entries if e["id"] == entry["id"]))

    count, checkpoint = await purge_tenant(service, delete, TENANT, execute=True)
    assert count == 7 and checkpoint["after"]["fromSeq"] == 1 and checkpoint["after"]["toSeq"] == 7
    assert min(e["seq"] for e in repo.entries) == 8
    result = await ChainVerifier(service).verify(system_ctx(TENANT), "full")
    assert result["status"] == "intact" and result["startKind"] == "checkpoint"
