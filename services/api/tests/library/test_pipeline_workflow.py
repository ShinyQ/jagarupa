"""End-to-end ingest workflow over in-memory doubles and deterministic AI fakes (no Azure)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import jsonschema
from PIL import Image, ImageDraw

from app.core.config import SERVICE_ROOT
from app.library.ai import verbalizer as verbalizer_module
from app.library.models import LibraryIngestInput
from app.library.pipeline.verbalize import redact
from app.library.pipeline.workflow import run_ingest
from app.runs.kinds.base import ExecutionContext
from tests.library.ai_fakes import FakeSafety, FakeVerbalizer, fake_ai, make_jpeg
from tests.library.pipeline_doubles import make_deps, seed_asset, tenant_ctx

REPO_ROOT = SERVICE_ROOT.parents[1]
EVENT_SCHEMA = json.loads(
    (REPO_ROOT / "contracts" / "events" / "run-event.v1.schema.json").read_text(encoding="utf-8")
)
RUN_ID = "r-01J9ZK3M4N5P6Q7R8S9T0V1W2X"


def _reencode(data: bytes, quality: int) -> bytes:
    with Image.open(io.BytesIO(data)) as img:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality)
        return buf.getvalue()


def _logo() -> bytes:
    img = Image.new("RGB", (900, 900), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.ellipse([200, 200, 700, 700], fill=(3, 126, 197))
    draw.rectangle([380, 300, 520, 600], fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92)
    return buf.getvalue()


class Recorder:
    def __init__(self, ctx, run_id: str = RUN_ID) -> None:
        self.events: list[tuple[str, dict]] = []
        self.run = ExecutionContext(
            ctx=ctx, run_id=run_id, emit=self.emit, cancelled=lambda: False, sleep=self.sleep
        )

    async def emit(self, type_: str, data: dict) -> dict:
        self.events.append((type_, data))
        return {}

    async def sleep(self, seconds: float) -> None:
        return None

    def validate(self) -> None:
        for seq, (type_, data) in enumerate(self.events, start=1):
            envelope = {
                "v": 1,
                "id": str(seq),
                "runId": RUN_ID,
                "seq": seq,
                "type": type_,
                "ts": "2026-09-30T03:00:00Z",
                "data": data,
            }
            jsonschema.validate(envelope, EVENT_SCHEMA)

    def assets(self) -> dict[str, dict]:
        return {d["assetId"]: d for t, d in self.events if t == "library.asset_processed"}


async def _ingest(deps, ctx, ids, reason="upload", batch="lb-01J9ZK3M4N5P6Q7R8S9T0V1W2X"):
    rec = Recorder(ctx)
    result = await run_ingest(
        deps, rec.run, LibraryIngestInput(batchId=batch, assetIds=ids, reason=reason)
    )
    rec.validate()
    return rec, result


async def test_batch_groups_duplicates_clusters_products_and_indexes():
    ctx = tenant_ctx()
    deps = make_deps(fake_ai())
    photo = make_jpeg((200, 40, 30))
    a = await seed_asset(deps, ctx, photo, created_at="2026-09-30T01:00:00Z")
    b = await seed_asset(deps, ctx, _reencode(photo, 80), created_at="2026-09-30T01:00:01Z")
    logo = await seed_asset(deps, ctx, _logo(), slot="logo")

    rec, result = await _ingest(deps, ctx, [a.id, b.id, logo.id])

    events = rec.assets()
    assert set(events) == {a.id, b.id, logo.id}
    assert sorted(e["processed"] for e in events.values()) == [1, 2, 3]
    assert all(e["total"] == 3 for e in events.values())
    steps = [d["step"] for t, d in rec.events if t == "run.progress"]
    assert {"library.normalize", "library.assets", "library.cluster", "library.index"} <= set(steps)

    stored = {i: deps.repo.asset(ctx, i) for i in (a.id, b.id, logo.id)}
    statuses = sorted(x.status for x in (stored[a.id], stored[b.id]))
    assert statuses == ["duplicate", "ready"]
    primary = next(x for x in (stored[a.id], stored[b.id]) if x.status == "ready")
    dup = next(x for x in (stored[a.id], stored[b.id]) if x.status == "duplicate")
    assert dup.duplicate.primaryId == primary.id and not dup.duplicate.isPrimary
    assert dup.duplicate.groupId and dup.duplicate.groupId == primary.duplicate.groupId
    assert events[dup.id]["duplicateOf"] == primary.id

    assert primary.category == "product" and primary.productName == "Sambal Bawang"
    assert primary.skuClusterId and events[primary.id]["skuClusterId"] == primary.skuClusterId
    cluster, _ = await deps.repo.get_cluster(ctx, primary.skuClusterId)
    assert cluster.name == "Sambal Bawang" and cluster.memberCount == 1
    assert cluster.coverAssetId == primary.id and cluster.variants == ["Level 5"]
    assert primary.cutout.status in ("ready", "needs_review") and primary.cutout.file
    assert primary.quality is not None and primary.dominantColors
    assert "0812" not in (primary.description.ocrText or "")
    assert primary.lineage.runIds == [RUN_ID] and primary.processedAt

    assert stored[logo.id].category == "logo" and stored[logo.id].skuClusterId is None
    assert stored[logo.id].cutout.status == "none"

    indexed = {asset_id for (_, asset_id) in deps.search.docs}
    assert indexed == {primary.id, logo.id}
    assert stored[primary.id].indexState == "current"
    doc = deps.search.docs[(ctx.tenant_id, primary.id)]
    assert len(doc["imageVector"]) == 1024 and len(doc["textVector"]) == 3072

    assert result.actual_credits == 0 and result.reason == "all_processed"
    assert result.result["duplicates"] == 1 and result.result["products"] == 1
    assert result.result["usage"]["verbalizerCalls"] == 3


async def test_quarantine_writes_audit_and_skips_models_and_index():
    ctx = tenant_ctx()
    ai = fake_ai(safety=FakeSafety(severity=4))
    deps = make_deps(ai)
    asset = await seed_asset(deps, ctx, make_jpeg())

    rec, result = await _ingest(deps, ctx, [asset.id])

    stored = deps.repo.asset(ctx, asset.id)
    assert stored.status == "quarantined" and stored.safety.status == "quarantined"
    assert stored.safety.maxSeverity == 4
    assert ai.verbalizer.calls == 0 and ai.segmenter.calls == 0
    assert ai.image_embedder.calls == 0 and ai.text_embedder.calls == 0
    assert not deps.search.docs
    entries = [e for e in deps.audit._repo.entries if e["action"] != "chain.genesis"]
    assert [e["action"] for e in entries] == ["library.asset_quarantined"]
    assert entries[0]["target"] == asset.id
    assert rec.assets()[asset.id]["status"] == "quarantined"
    assert result.reason == "all_processed"


async def test_safety_needs_review_for_severity_two():
    ctx = tenant_ctx()
    deps = make_deps(fake_ai(safety=FakeSafety(severity=2)))
    asset = await seed_asset(deps, ctx, make_jpeg())
    await _ingest(deps, ctx, [asset.id])
    stored = deps.repo.asset(ctx, asset.id)
    assert stored.status == "needs_review" and stored.safety.status == "needs_review"


async def test_safety_failure_fails_closed():
    ctx = tenant_ctx()
    ai = fake_ai(safety=FakeSafety(fail=True))
    deps = make_deps(ai)
    asset = await seed_asset(deps, ctx, make_jpeg())

    rec, result = await _ingest(deps, ctx, [asset.id])

    stored = deps.repo.asset(ctx, asset.id)
    assert stored.status == "failed"
    assert stored.failure.code == "safety_unavailable" and stored.failure.step == "safety"
    assert ai.safety.calls == 4 and ai.verbalizer.calls == 0
    assert rec.assets()[asset.id] == {
        "assetId": asset.id,
        "status": "failed",
        "reasonCode": "safety_unavailable",
        "processed": 1,
        "total": 1,
    }
    assert result.reason == "partial" and result.result["failed"] == 1


async def test_verbalizer_output_is_redacted_before_storage_and_index():
    ctx = tenant_ctx()
    verbalizer = FakeVerbalizer(
        responder=lambda image, slot: {
            "captionId": "Botol sambal, pesan di 0812 3456 7890 atau sari@example.com.",
            "tags": ["sambal", "+62 812-3456-7890"],
        }
    )
    deps = make_deps(fake_ai(verbalizer=verbalizer))
    asset = await seed_asset(deps, ctx, make_jpeg())
    await _ingest(deps, ctx, [asset.id])

    stored = deps.repo.asset(ctx, asset.id)
    assert stored.description.ocrText == "SAMBAL BAWANG hubungi"
    assert "0812" not in stored.description.captionId
    assert "@" not in stored.description.captionId
    assert stored.description.tags == ["sambal"]
    assert verbalizer.users == [f"{ctx.tenant_id}:{RUN_ID}"]
    doc = deps.search.docs[(ctx.tenant_id, asset.id)]
    assert "0812" not in json.dumps({k: v for k, v in doc.items() if "Vector" not in k})


async def test_reingest_keeps_user_edited_fields():
    ctx = tenant_ctx()
    deps = make_deps(fake_ai())
    asset = await seed_asset(deps, ctx, make_jpeg())
    await _ingest(deps, ctx, [asset.id])

    edited, etag = await deps.repo.get_asset(ctx, asset.id)
    edited.productName = "Sambal Mbok Sari"
    edited.userEdited = ["productName"]
    edited.people.consent = "granted"
    await deps.repo.replace_asset(ctx, edited, etag)

    second = "r-01J9ZK3M4N5P6Q7R8S9T0V1W2Y"
    rec = Recorder(ctx, run_id=second)
    result = await run_ingest(
        deps,
        rec.run,
        LibraryIngestInput(
            batchId="lb-01J9ZK3M4N5P6Q7R8S9T0V1W2X", assetIds=[asset.id], reason="reingest"
        ),
    )
    stored = deps.repo.asset(ctx, asset.id)
    assert stored.productName == "Sambal Mbok Sari"
    assert stored.userEdited == ["productName"]
    assert stored.people.consent == "granted"
    assert stored.lineage.runIds == [RUN_ID, second]
    assert stored.status == "ready" and result.reason == "all_processed"
    # The product keeps its cluster and is not counted twice.
    cluster, _ = await deps.repo.get_cluster(ctx, stored.skuClusterId)
    assert cluster.memberCount == 1


def test_redact_phone_numbers_and_emails():
    text = "Hubungi 0812-3456-7890, +62 812 3456 7890, (021) 555-1234 atau bu.sari@mail.co.id"
    out = redact(text) or ""
    assert not any(ch.isdigit() for ch in out)
    assert "@" not in out
    assert redact("Sambal 250 ml Rp 15.000") == "Sambal 250 ml Rp 15.000"


def test_vendored_verbalization_schema_matches_contract():
    contract = REPO_ROOT / "contracts" / "library" / "verbalization.v1.schema.json"
    vendored = Path(verbalizer_module.__file__).with_name("verbalization.v1.schema.json")
    assert json.loads(vendored.read_text()) == json.loads(contract.read_text())
    assert vendored.read_bytes() == contract.read_bytes()
