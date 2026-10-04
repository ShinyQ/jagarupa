"""`remove_demo_runs` classification (dev demo upkeep): a run's saved but never approved final
assets go with the run (and their search documents); an approved one keeps the whole run."""

from __future__ import annotations

from scripts.remove_demo_runs import Inventory, _classify

RUN = "r-01M4344PRCTT9MGX2GX48NE73F"


def _final(approval: str) -> dict:
    return {
        "id": "fa-FREP3UA4AVUKGG5SFCJNBXMIZH",
        "type": "final_asset",
        "runId": RUN,
        "approvalState": approval,
    }


def test_pending_final_asset_is_deleted_with_its_search_document():
    inv = Inventory(RUN)
    _classify(inv, "assets", _final("pending_approval"))
    assert [d.id for d in inv.delete_docs] == ["fa-FREP3UA4AVUKGG5SFCJNBXMIZH"]
    assert inv.index_ids == ["fa-FREP3UA4AVUKGG5SFCJNBXMIZH"]
    assert not inv.skip


def test_approved_final_asset_keeps_the_run():
    inv = Inventory(RUN)
    _classify(inv, "assets", _final("approved"))
    assert inv.skip and "approved" in inv.skip[0]
    assert not inv.delete_docs and not inv.index_ids


def test_other_library_documents_still_keep_the_run():
    inv = Inventory(RUN)
    _classify(
        inv,
        "assets",
        {"id": "la-7e5b725604f6a5b47e8205ce54", "type": "library_asset", "runId": RUN},
    )
    assert inv.skip and not inv.delete_docs
