"""Redaction (T083, T062, FR-034, FR-056): revision notes, chips and confirmation reasons never
appear in audit entry before/after, notifications or span attributes."""

from __future__ import annotations

import json

from app.core.telemetry import ALLOWED_ATTRIBUTES
from tests.approval.conftest import finding
from tests.conftest import TENANT_A

NOTE = "Tolong ganti harga jadi 15rb"
REASON = "Sudah dicek dengan dinas kesehatan"


async def test_notes_and_reasons_stay_out_of_audit_and_notifications(aenv, caplog):
    seeded = await aenv.seed(findings={"ig_feed_4x5": [finding("BPOM-FOOD-02", "MAJOR")]})
    ctx = aenv.ctx()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    item = view["openItems"][0]
    await aenv.service.clear(
        ctx,
        seeded["approvalId"],
        {
            "kind": "confirm",
            "findingFingerprint": item["findingFingerprint"],
            "reasonId": "other",
            "reasonText": REASON,
        },
    )
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    await aenv.service.decide(
        ctx,
        seeded["approvalId"],
        {
            "action": "seller_revise",
            "etag": view["etag"],
            "round": 0,
            "reasonChips": ["harga_salah"],
            "note": NOTE,
        },
    )
    entries = [e for e in aenv.env.audit.entries if e.get("type") == "audit_entry"]
    blob = json.dumps([{k: e.get(k) for k in ("before", "after", "target")} for e in entries])
    assert NOTE not in blob and REASON not in blob and "harga_salah" not in blob
    notes = await aenv.service.notifications.list(ctx)
    assert notes["items"] and NOTE not in json.dumps(notes) and REASON not in json.dumps(notes)
    assert NOTE not in caplog.text and REASON not in caplog.text
    assert not {"note", "reason", "comment", "user", "email"} & set(ALLOWED_ATTRIBUTES)
