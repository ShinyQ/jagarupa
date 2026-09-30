"""T054 / SC-010 (FR-042): composition-eligible similarity never returns assets with unknown or
declined consent, needs_review safety, hidden duplicates or deleted assets, even when the index
is stale (the service re-checks the loaded records)."""

from __future__ import annotations

from app.library.search.documents import build_document
from tests.library.conftest import TENANT_A, LibEnv, seed_asset


async def eligible_ids(lib: LibEnv, **kwargs) -> set[str]:
    result = await lib.library.find_similar(
        lib.ctx(TENANT_A), composition_eligible=True, categories=None, **kwargs
    )
    return {item.id for item in result.items}


async def test_composition_eligible_excludes_blocked_assets(lib_env: LibEnv):
    query = await seed_asset(lib_env, TENANT_A, seed=1)
    ok = await seed_asset(lib_env, TENANT_A, seed=1)
    granted = await seed_asset(
        lib_env, TENANT_A, category="staff", people=1, consent="granted", seed=1
    )
    blocked = [
        await seed_asset(lib_env, TENANT_A, category="staff", people=1, consent="unknown", seed=1),
        await seed_asset(lib_env, TENANT_A, people=2, consent="declined", seed=1),
        await seed_asset(lib_env, TENANT_A, status="needs_review", safety="needs_review", seed=1),
        await seed_asset(
            lib_env,
            TENANT_A,
            status="duplicate",
            is_primary=False,
            group_id="g-x",
            primary_id=ok.id,
            seed=1,
        ),
        await seed_asset(lib_env, TENANT_A, status="quarantined", safety="quarantined", seed=1),
    ]
    deleted = await seed_asset(lib_env, TENANT_A, seed=1)
    ctx = lib_env.ctx(TENANT_A)
    _, etag = await lib_env.repo.get_asset(ctx, deleted.id)
    lib_env.search.fail = True  # the index keeps the deleted document (stale)
    await lib_env.library.delete_asset(ctx, deleted.id, etag)
    lib_env.search.fail = False
    assert deleted.id in lib_env.search.docs

    by_asset = await eligible_ids(lib_env, asset_id=query.id, text=None)
    by_text = await eligible_ids(lib_env, asset_id=None, text="sambal bawang botol")
    for found in (by_asset, by_text):
        assert ok.id in found and granted.id in found
        assert not found & {b.id for b in blocked}
        assert deleted.id not in found
    assert query.id not in by_asset

    # Without the flag, needs_review assets are usable, the rest stays excluded.
    usable = await lib_env.library.find_similar(
        ctx, asset_id=query.id, text=None, categories=None, composition_eligible=False
    )
    ids = {i.id for i in usable.items}
    assert blocked[2].id in ids and deleted.id not in ids and blocked[3].id not in ids


async def test_record_recheck_when_index_is_stale(lib_env: LibEnv):
    query = await seed_asset(lib_env, TENANT_A, seed=4)
    stale = await seed_asset(lib_env, TENANT_A, seed=4)
    ctx = lib_env.ctx(TENANT_A)
    record, etag = await lib_env.repo.get_asset(ctx, stale.id)
    record.people.count = 1
    record.people.consent = "declined"
    await lib_env.repo.replace_asset(ctx, record, etag)
    # The index still says "not_applicable" for this document.
    assert lib_env.search.docs[stale.id]["consentStatus"] == "not_applicable"
    assert build_document(record)["consentStatus"] == "declined"

    found = await eligible_ids(lib_env, asset_id=query.id, text=None)
    assert stale.id not in found
    eligible_filters = [f for f in lib_env.search.filters if "safetyStatus eq 'pass'" in f]
    assert eligible_filters and all(
        f.startswith(f"tenantId eq '{TENANT_A}' and kind eq 'library'") for f in eligible_filters
    )
