"""Sync blocklist items to the guardrail (ARM raiBlocklistItems) and Content Safety text blocklists."""

from __future__ import annotations

from jrhooks import blocklists, context
from jrhooks.azure import arm, request
from jrhooks.steps._common import COGNITIVE_SCOPE, RG_PATH, now, result

POLICY_API = "2025-06-01"


def _accounts(ctx) -> list[tuple[str, str]]:
    out = [(ctx.get("AZURE_AI_ACCOUNT_NAME"), ctx.get("AZURE_AI_ENDPOINT"))]
    if ctx.flag("JR_DEPLOY_IMAGE_MAI"):
        out.append((ctx.get("AZURE_VISION_ACCOUNT_NAME"), ctx.get("AZURE_VISION_ENDPOINT")))
    return out


def _sync_arm(account: str, name: str, items: list[blocklists.Item]) -> int:
    base = f"{RG_PATH}/providers/Microsoft.CognitiveServices/accounts/{account}/raiBlocklists/{name}/raiBlocklistItems"
    resp = arm("GET", base, blocklists.ARM_API)
    resp.raise_for_status()
    current = {
        i["name"]: (i["properties"]["pattern"], bool(i["properties"].get("isRegex")))
        for i in resp.json().get("value", [])
    }
    to_put, to_delete = blocklists.diff(items, current)
    for item in to_put:
        r = arm(
            "PUT",
            f"{base}/{item.item_id}",
            blocklists.ARM_API,
            {"properties": {"pattern": item.pattern, "isRegex": item.is_regex}},
        )
        r.raise_for_status()
    for item_id in to_delete:
        arm("DELETE", f"{base}/{item_id}", blocklists.ARM_API).raise_for_status()
    return len(to_put) + len(to_delete)


def _sync_content_safety(endpoint: str, name: str, items: list[blocklists.Item]) -> int:
    base = f"{endpoint.rstrip('/')}/contentsafety/text/blocklists/{name}"
    api = f"api-version={blocklists.CS_API}"
    request("PATCH", f"{base}?{api}", COGNITIVE_SCOPE, json_body={"description": f"JagaRupa {name}"}).raise_for_status()
    resp = request("GET", f"{base}/blocklistItems?{api}&maxpagesize=1000", COGNITIVE_SCOPE)
    resp.raise_for_status()
    current = {i["text"]: i["blocklistItemId"] for i in resp.json().get("value", [])}
    wanted = {i.pattern: i for i in items if not i.is_regex}
    add = [{"text": t, "description": wanted[t].item_id} for t in wanted if t not in current]
    remove = [iid for text, iid in current.items() if text not in wanted]
    if add:
        request(
            "POST", f"{base}:addOrUpdateBlocklistItems?{api}", COGNITIVE_SCOPE, json_body={"blocklistItems": add}
        ).raise_for_status()
    if remove:
        request(
            "POST", f"{base}:removeBlocklistItems?{api}", COGNITIVE_SCOPE, json_body={"blocklistItemIds": remove}
        ).raise_for_status()
    return len(add) + len(remove)


def _attach(account: str) -> int:
    """Reference the blocklists from jr-guardrail (Bicep does it once JR_GUARDRAIL_BLOCKLISTS_READY=true)."""
    path = f"{RG_PATH}/providers/Microsoft.CognitiveServices/accounts/{account}/raiPolicies/jr-guardrail"
    resp = arm("GET", path, POLICY_API)
    resp.raise_for_status()
    policy = resp.json()
    props = policy["properties"]
    wanted = [
        {"blocklistName": b, "blocking": True, "source": src}
        for b in blocklists.BLOCKLISTS
        for src in ("Prompt", "Completion")
    ]
    have = {(c["blocklistName"], c["source"]) for c in props.get("customBlocklists") or []}
    if all((w["blocklistName"], w["source"]) in have for w in wanted):
        return 0
    props["customBlocklists"] = wanted
    body = {"properties": {k: v for k, v in props.items() if k not in {"type"}}}
    arm("PUT", path, POLICY_API, body).raise_for_status()
    return 1


def run(ctx) -> dict:
    started = now()
    changes = 0
    for account, endpoint in _accounts(ctx):
        for name in blocklists.BLOCKLISTS:
            items = blocklists.load(name)
            changes += _sync_arm(account, name, items)
            if ctx.role_assignments_deployed or ctx.keys_mode:
                changes += _sync_content_safety(endpoint, name, items)
        changes += _attach(account)
    if not ctx.flag("JR_GUARDRAIL_BLOCKLISTS_READY"):
        context.azd_env_set("JR_GUARDRAIL_BLOCKLISTS_READY", "true")
    if not (ctx.role_assignments_deployed or ctx.keys_mode):
        return result(
            "10_blocklists",
            "warn",
            "guardrail items synced; Content Safety text blocklists skipped",
            started,
            changes=changes,
            missingRole="Cognitive Services User on ai-jr-eus2-*",
        )
    return result("10_blocklists", "pass", "guardrail and Content Safety blocklists in sync", started, changes=changes)
