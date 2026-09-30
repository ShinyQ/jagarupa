"""Foundry IQ: knowledge source `ks-playbooks` then knowledge base `kb-umkm-playbook`.

Preview API first (KB model `kb-model`); on rejection fall back to the GA no-model knowledge base.
"""

from __future__ import annotations

from jrhooks import RESOURCE_GROUP, SUBSCRIPTION_ID
from jrhooks.azure import request
from jrhooks.steps._common import SEARCH_SCOPE, load_json, now, render, result

PREVIEW = "2026-08-01-preview"
GA = "2026-04-01"


def _put(ctx, kind: str, name: str, body: dict, api: str):
    url = f"{ctx.get('AZURE_SEARCH_ENDPOINT')}/{kind}/{name}?api-version={api}"
    return request("PUT", url, SEARCH_SCOPE, json_body=body)


def run(ctx) -> dict:
    started = now()
    if not ctx.role_assignments_deployed:
        # The knowledge source validates at creation that the Search identity can read `playbooks`.
        return result(
            "30_knowledge",
            "skip",
            "waiting for role assignments (Search identity cannot read blobs yet)",
            started,
            resource="ks-playbooks",
            missingRole="S1 Storage Blob Data Reader for the Search identity on container playbooks",
        )
    storage_id = (
        f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
        f"/providers/Microsoft.Storage/storageAccounts/{ctx.get('AZURE_STORAGE_ACCOUNT_NAME')}"
    )
    values = {"AOAI": ctx.get("AZURE_OPENAI_ENDPOINT").rstrip("/"), "STORAGE_ID": storage_id}
    ks = render(load_json("search/ks-playbooks.json"), values)
    kb = render(load_json("search/kb-umkm-playbook.json"), values)

    ks_resp = _put(ctx, "knowledgesources", "ks-playbooks", ks, PREVIEW)
    kb_resp = _put(ctx, "knowledgebases", "kb-umkm-playbook", kb, PREVIEW) if ks_resp.status_code < 400 else None
    if ks_resp.status_code < 400 and kb_resp is not None and kb_resp.status_code < 400:
        return result(
            "30_knowledge",
            "pass",
            "ks-playbooks and kb-umkm-playbook ready (preview API)",
            started,
            resource="kb-umkm-playbook",
        )

    first_error = kb_resp if kb_resp is not None else ks_resp
    if first_error.status_code in (401, 403):
        return result(
            "30_knowledge",
            "fail",
            f"HTTP {first_error.status_code}",
            started,
            resource="kb-umkm-playbook",
            missingRole="Search Service Contributor on srch-jr-*",
        )
    # GA fallback: no KB model, minimal extractive retrieval.
    ga_ks = {k: v for k, v in ks.items()}
    ga_ks["azureBlobParameters"] = {k: v for k, v in ks["azureBlobParameters"].items() if k != "ingestionParameters"}
    ga_kb = {k: kb[k] for k in ("name", "description", "knowledgeSources")}
    r1 = _put(ctx, "knowledgesources", "ks-playbooks", ga_ks, GA)
    r2 = _put(ctx, "knowledgebases", "kb-umkm-playbook", ga_kb, GA) if r1.status_code < 400 else r1
    if r2.status_code < 400:
        return result(
            "30_knowledge",
            "warn",
            f"preview rejected (HTTP {first_error.status_code}); GA no-model knowledge base created",
            started,
            resource="kb-umkm-playbook",
            fallbackApplied="ga-no-model-kb",
        )
    return result(
        "30_knowledge",
        "fail",
        f"preview HTTP {first_error.status_code}, GA HTTP {r2.status_code}: {r2.text[:120]}",
        started,
        resource="kb-umkm-playbook",
    )
