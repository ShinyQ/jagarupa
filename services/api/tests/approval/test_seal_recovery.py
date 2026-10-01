"""Seal-then-commit (T023, FR-037): a crash after sealing and before the request commit is
completed by `recover`; a failing seal never commits `approved`."""

from __future__ import annotations

import pytest

from app.db.errors import PreconditionFailed
from tests.conftest import TENANT_A


async def test_recover_completes_an_interrupted_approval(aenv, monkeypatch):
    seeded = await aenv.seed()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    repo = aenv.service.deps.repo
    original = repo.replace

    async def crash(ctx, doc, etag):
        if doc.get("state") == "approved":
            raise RuntimeError("process died before commit")
        return await original(ctx, doc, etag)

    monkeypatch.setattr(repo, "replace", crash)
    with pytest.raises(RuntimeError):
        await aenv.service.decide(
            aenv.ctx(),
            seeded["approvalId"],
            {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
        )
    monkeypatch.setattr(repo, "replace", original)
    sealed = [e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record"]
    assert len(sealed) == 2
    stored, _ = await repo.get(aenv.ctx(), seeded["approvalId"])
    assert stored["state"] == "pending_approval"

    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert view["state"] == "approved" and view["round"] == 1
    assert {a["auditRecordId"] for a in view["eligibleAssets"]} == {e["id"] for e in sealed}
    # Idempotent: no second set of records.
    await aenv.view(TENANT_A, seeded["approvalId"])
    assert len([e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record"]) == 2


async def test_seal_failure_never_commits(aenv, monkeypatch):
    seeded = await aenv.seed()
    view = await aenv.view(TENANT_A, seeded["approvalId"])

    async def broken(*args, **kwargs):
        raise PreconditionFailed("audit unavailable")

    monkeypatch.setattr(aenv.service.deps.audit, "append", broken)
    with pytest.raises(PreconditionFailed):
        await aenv.service.decide(
            aenv.ctx(),
            seeded["approvalId"],
            {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
        )
    stored, _ = await aenv.service.deps.repo.get(aenv.ctx(), seeded["approvalId"])
    assert stored["state"] == "pending_approval"
    assert not any(a.get("approved") for a in aenv.repo.of(TENANT_A, "composed_asset"))


async def test_partial_seal_is_never_committed_and_not_exported(aenv, monkeypatch):
    seeded = await aenv.seed()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    audit = aenv.service.deps.audit
    original = audit.append
    calls = {"n": 0}

    async def second_fails(*args, **kwargs):
        calls["n"] += 1
        if kwargs.get("doc_type") == "asset_audit_record" and calls["n"] == 2:
            raise RuntimeError("audit unavailable")
        return await original(*args, **kwargs)

    monkeypatch.setattr(audit, "append", second_fails)
    with pytest.raises(RuntimeError):
        await aenv.service.decide(
            aenv.ctx(),
            seeded["approvalId"],
            {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
        )
    monkeypatch.setattr(audit, "append", original)
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert view["state"] == "pending_approval"  # one of two records: no recovery
    view = await aenv.service.decide(
        aenv.ctx(),
        seeded["approvalId"],
        {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
    )
    assert view["state"] == "approved"
    export = await aenv.env.services.approval.viewer.export(aenv.ctx(), seeded["approvalId"])
    assert len(export["records"]) == 2


async def test_post_commit_effects_are_retried_on_read(aenv, monkeypatch):
    from app.approval import approved_assets

    seeded = await aenv.seed()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    original = approved_assets.mark_approved

    async def boom(*args, **kwargs):
        raise RuntimeError("cosmos 503")

    monkeypatch.setattr(approved_assets, "mark_approved", boom)
    with pytest.raises(RuntimeError):
        await aenv.service.decide(
            aenv.ctx(),
            seeded["approvalId"],
            {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
        )
    monkeypatch.setattr(approved_assets, "mark_approved", original)
    assert not any(a.get("approved") for a in aenv.repo.of(TENANT_A, "composed_asset"))
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert view["state"] == "approved"
    assert all(a.get("approved") for a in aenv.repo.of(TENANT_A, "composed_asset"))
    assert aenv.repo.of(TENANT_A, "campaign_result")[0]["approval"] == "approved"
