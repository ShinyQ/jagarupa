"""Create or update the Search index `assets-idx` (PUT; field removal needs --recreate-index)."""

from __future__ import annotations

from jrhooks.azure import request, with_vectorizer_key
from jrhooks.steps._common import SEARCH_SCOPE, load_json, now, render, result

API = "2026-04-01"


def run(ctx) -> dict:
    started = now()
    body = render(load_json("search/assets-idx.json"), {"AOAI": ctx.get("AZURE_OPENAI_ENDPOINT").rstrip("/")})
    body = with_vectorizer_key(body, ctx.get("AZURE_AI_ACCOUNT_NAME"))
    url = f"{ctx.get('AZURE_SEARCH_ENDPOINT')}/indexes/assets-idx?api-version={API}"
    if getattr(ctx, "recreate_index", False):
        request("DELETE", url, SEARCH_SCOPE, ok_statuses=(404,))
    resp = request("PUT", url, SEARCH_SCOPE, json_body=body)
    if resp.status_code in (401, 403):
        return result(
            "20_search_index",
            "fail",
            f"HTTP {resp.status_code}",
            started,
            resource="assets-idx",
            missingRole="Search Service Contributor on srch-jr-*",
        )
    if resp.status_code >= 400:
        hint = " (breaking change? re-run with --recreate-index)" if resp.status_code == 400 else ""
        return result(
            "20_search_index",
            "fail",
            f"HTTP {resp.status_code}: {resp.text[:150]}{hint}",
            started,
            resource="assets-idx",
        )
    changes = 1 if resp.status_code == 201 else 0
    return result(
        "20_search_index",
        "pass",
        f"assets-idx ready (HTTP {resp.status_code})",
        started,
        resource="assets-idx",
        changes=changes,
    )
