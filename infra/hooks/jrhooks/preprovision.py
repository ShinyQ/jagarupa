"""Pre-provision preflight (FR-036, research R9). Prints a pass/warn/fail table, exits 1 on fail.

Checks run in order; each one has a fix hint. Secrets are generated or read back, never printed.
"""

from __future__ import annotations

import re
import secrets
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

from jrhooks import RESOURCE_GROUP, SUBSCRIPTION_ID, context, engines, quota
from jrhooks.azure import RG_ID, AzError, az, can_write_role_assignments

PROVIDERS = [
    "Microsoft.App",
    "Microsoft.CognitiveServices",
    "Microsoft.Search",
    "Microsoft.DocumentDB",
    "Microsoft.OperationalInsights",
    "Microsoft.Insights",
    "Microsoft.ContainerRegistry",
    "Microsoft.KeyVault",
    "Microsoft.Storage",
    "Microsoft.ManagedIdentity",
]
ALLOWED_LOCATION_POLICIES = {
    "e56962a6-4747-49cd-b67b-bf8b01975c4c",
    "e765b5de-1225-4ba3-bd56-1ac6695af988",
}
FORBIDDEN_MODEL = "gpt-6-astra"
MIN_VERSIONS = {"az": (2, 60, 0), "azd": (1, 22, 1)}


@dataclass
class Check:
    name: str
    status: str  # pass | warn | fail
    detail: str
    hint: str = ""


# ---------------------------------------------------------------- pure rules (unit tested)


def effort_errors(values: dict[str, str]) -> list[str]:
    errors = []
    chat = (values.get("CHAT_REASONING_EFFORT") or "xhigh").lower()
    if chat != "xhigh":
        errors.append(f"CHAT_REASONING_EFFORT must be xhigh for gpt-6-luna (got {chat})")
    for key in ("JUDGE_REASONING_EFFORT", "FALLBACK_REASONING_EFFORT"):
        v = (values.get(key) or "high").lower()
        if v not in {"low", "medium", "high"}:
            errors.append(f"{key} must be at most high for gpt-6-sol (got {v})")
    for key, v in values.items():
        if (v or "").lower() == "max" and "EFFORT" in key.upper():
            errors.append(f"{key}=max is never allowed")
    return errors


def astra_hits(values: dict[str, str]) -> list[str]:
    return [k for k, v in values.items() if FORBIDDEN_MODEL in (v or "").lower()]


def default_engine_error(values: dict[str, str]) -> str | None:
    default = values.get("JR_IMAGE_MODEL_DEFAULT") or "gpt-image-2"
    settings = engines.compute(values)
    if default not in settings.enabled:
        return f"JR_IMAGE_MODEL_DEFAULT={default} is not an enabled engine ({','.join(settings.enabled)})"
    return None


def parse_allowed_locations(assignments: list[dict]) -> list[set[str]]:
    """Allowed-location sets from policy assignments of the two built-in definitions."""
    out = []
    for a in assignments:
        definition = (a.get("policyDefinitionId") or "").rsplit("/", 1)[-1].lower()
        if definition not in ALLOWED_LOCATION_POLICIES:
            continue
        params = a.get("parameters") or {}
        raw = (params.get("listOfAllowedLocations") or {}).get("value") or []
        out.append({str(x).lower().replace(" ", "") for x in raw})
    return out


def locations_blocked(allowed_sets: list[set[str]], regions: list[str]) -> list[str]:
    blocked = []
    for region in regions:
        r = region.lower()
        if any(r not in allowed and "global" != r for allowed in allowed_sets):
            blocked.append(region)
    return blocked


def parse_version(text: str) -> tuple[int, ...]:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


# ---------------------------------------------------------------- live checks


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout


def check_tools(_: context.Context) -> Check:
    missing, old = [], []
    for tool in ("az", "azd", "uv"):
        if shutil.which(tool) is None:
            missing.append(tool)
    if not missing:
        az_v = parse_version(_run(["az", "version", "--query", '"azure-cli"', "-o", "tsv"]))
        azd_v = parse_version(_run(["azd", "version"]))
        if az_v < MIN_VERSIONS["az"]:
            old.append(f"az {'.'.join(map(str, az_v))}")
        if azd_v < MIN_VERSIONS["azd"]:
            old.append(f"azd {'.'.join(map(str, azd_v))}")
    if missing or old:
        return Check("tools", "fail", f"missing {missing} old {old}", "install az >= 2.60, azd >= 1.22.1, uv")
    has_docker = shutil.which("docker") is not None
    return Check(
        "tools",
        "pass" if has_docker else "warn",
        "az, azd, uv ok" + ("" if has_docker else "; docker missing (set JR_REMOTE_BUILD=true)"),
    )


def check_target(ctx: context.Context) -> Check:
    acct = az("account", "show")
    if acct["id"] != SUBSCRIPTION_ID:
        return Check("subscription", "fail", f"signed in to {acct['name']}", f"az account set -s {SUBSCRIPTION_ID}")
    if ctx.get("AZURE_SUBSCRIPTION_ID") not in ("", SUBSCRIPTION_ID):
        return Check(
            "subscription",
            "fail",
            "AZURE_SUBSCRIPTION_ID differs",
            f"azd env set AZURE_SUBSCRIPTION_ID {SUBSCRIPTION_ID}",
        )
    exists = az("group", "exists", "-n", RESOURCE_GROUP)
    if not exists:
        return Check(
            "subscription", "fail", f"{RESOURCE_GROUP} not found", "the RG is pre-existing; ask the subscription owner"
        )
    return Check("subscription", "pass", f"{acct['name']} / {RESOURCE_GROUP}")


def check_env(ctx: context.Context) -> Check:
    errors = context.validate(ctx.values)
    if not ctx.flag("JR_MANAGE_ENTRA_APPS", True):
        for key in ("JR_API_APP_ID", "JR_WEB_APP_CLIENT_ID"):
            if not ctx.get(key):
                errors.append(f"{key} required when JR_MANAGE_ENTRA_APPS=false")
    if errors:
        return Check("env values", "fail", "; ".join(errors)[:300], "azd env set <KEY> <value> (see infra/README.md)")
    return Check("env values", "pass", "schema ok")


def check_providers(_: context.Context) -> Check:
    registered, pending = [], []
    for ns in PROVIDERS:
        state = az("provider", "show", "-n", ns, "--query", "registrationState")
        if state != "Registered":
            az("provider", "register", "-n", ns, parse=False)
            pending.append(ns)
        else:
            registered.append(ns)
    if pending:
        return Check("providers", "warn", f"registering {pending}", "re-run in a few minutes if provisioning fails")
    return Check("providers", "pass", f"{len(registered)} registered")


def check_policy(ctx: context.Context) -> Check:
    assignments = az("policy", "assignment", "list", "--scope", RG_ID, "--disable-scope-strict-match")
    regions = [
        ctx.get(k) for k in ("AZURE_LOCATION", "AZURE_AI_LOCATION", "AZURE_VISION_LOCATION", "AZURE_SEARCH_LOCATION")
    ]
    blocked = locations_blocked(parse_allowed_locations(assignments or []), regions)
    if blocked:
        return Check(
            "allowed locations",
            "fail",
            f"policy blocks {blocked}",
            "ask for a policy exemption or change the location env value",
        )
    return Check("allowed locations", "pass", ",".join(regions))


def check_soft_deleted(ctx: context.Context) -> Check:
    hits = []
    for acct in az("cognitiveservices", "account", "list-deleted") or []:
        name = acct.get("name", "")
        if name.startswith("ai-jr-") and RESOURCE_GROUP.lower() in acct.get("id", "").lower():
            hits.append(f"az cognitiveservices account purge -n {name} -g {RESOURCE_GROUP} -l {acct.get('location')}")
    for vault in az("keyvault", "list-deleted", "--resource-type", "vault") or []:
        name = vault.get("name", "")
        if name.startswith(f"kv-jr-{ctx.env_name}-"):
            hits.append(f"az keyvault purge -n {name}")
    if hits:
        return Check("soft-deleted names", "fail", f"{len(hits)} conflicting soft-deleted resources", " ; ".join(hits))
    return Check("soft-deleted names", "pass", "none")


def _existing_capacity() -> dict[str, int]:
    out: dict[str, int] = {}
    accounts = az("cognitiveservices", "account", "list", "-g", RESOURCE_GROUP) or []
    for acct in accounts:
        if not acct["name"].startswith("ai-jr-"):
            continue
        for d in (
            az("cognitiveservices", "account", "deployment", "list", "-g", RESOURCE_GROUP, "-n", acct["name"]) or []
        ):
            out[d["name"]] = int((d.get("sku") or {}).get("capacity") or 0)
    return out


def check_quota(ctx: context.Context) -> list[Check]:
    demand = quota.planned_demand(ctx.values)
    usages = {r: az("cognitiveservices", "usage", "list", "-l", r) or [] for r in {d.region for d in demand}}
    results = quota.evaluate(demand, usages, _existing_capacity())
    return [
        Check(
            f"quota {r.demand.deployment}",
            r.status,
            f"{r.demand.model} {r.demand.region}: {r.detail}",
            ""
            if r.status == "pass"
            else "request quota in Foundry, lower the capacity env value or turn the engine flag off",
        )
        for r in results
    ]


def check_rules(ctx: context.Context) -> Check:
    problems = effort_errors(ctx.values) + [f"{k} references {FORBIDDEN_MODEL}" for k in astra_hits(ctx.values)]
    err = default_engine_error(ctx.values)
    if err:
        problems.append(err)
    if problems:
        return Check(
            "model rules",
            "fail",
            "; ".join(problems),
            "Luna xhigh, Sol at most high, no max, no gpt-6-astra, default engine enabled",
        )
    return Check("model rules", "pass", "effort ceilings and default engine ok")


def check_entra(ctx: context.Context) -> Check:
    if not ctx.flag("JR_MANAGE_ENTRA_APPS", True):
        return Check("entra apps", "pass", "managed outside this run (JR_MANAGE_ENTRA_APPS=false)")
    try:
        az("ad", "app", "list", "--filter", "startswith(displayName,'jr-')", "--query", "[].appId")
        policy = az("rest", "--method", "get", "--url", "https://graph.microsoft.com/v1.0/policies/authorizationPolicy")
    except AzError as exc:
        return Check(
            "entra apps",
            "fail",
            f"cannot read applications: {exc}"[:200],
            "needs Application Developer or higher in the tenant",
        )
    if not (policy.get("defaultUserRolePermissions") or {}).get("allowedToCreateApps", False):
        return Check(
            "entra apps", "warn", "users cannot create apps by default", "needs Application Developer in the tenant"
        )
    return Check("entra apps", "pass", "app registration allowed")


def check_auth_mode(ctx: context.Context) -> Check:
    mode = ctx.get("JR_AUTH_MODE", "identity").strip().lower()
    if mode == "keys" and ctx.env_name != "dev":
        return Check(
            "auth mode", "fail", "JR_AUTH_MODE=keys is allowed only in env dev", "azd env set JR_AUTH_MODE identity"
        )
    if mode == "keys" and ctx.flag("JR_DEPLOY_ROLE_ASSIGNMENTS"):
        return Check(
            "auth mode",
            "warn",
            "JR_AUTH_MODE=keys with role assignments on: switch back to identity (runbook Part E)",
            "azd env set JR_AUTH_MODE identity",
        )
    if mode == "keys":
        return Check(
            "auth mode",
            "warn",
            "keys (dev-only exception, constitution XI v2.2.0, issue #30): keys only in Container App secrets",
            "switch back to identity once the Owner RBAC grant lands (runbook Part E)",
        )
    return Check("auth mode", "pass", "identity (keyless)")


def check_rbac(ctx: context.Context) -> Check:
    can_write = can_write_role_assignments()
    if ctx.keys_mode and not ctx.role_assignments_deployed:
        return Check(
            "role assignments", "pass", "not needed in JR_AUTH_MODE=keys (ACR admin user, access-policy vault)"
        )
    if ctx.flag("JR_RBAC_READY") and not ctx.flag("JR_DEPLOY_ROLE_ASSIGNMENTS"):
        return Check("role assignments", "pass", "created by an Owner (JR_RBAC_READY=true)")
    if ctx.flag("JR_DEPLOY_ROLE_ASSIGNMENTS") and not can_write:
        return Check(
            "role assignments",
            "fail",
            "JR_DEPLOY_ROLE_ASSIGNMENTS=true but the caller lacks roleAssignments/write",
            "set JR_DEPLOY_ROLE_ASSIGNMENTS=false and have an Owner run infra/scripts/grant-rbac.sh",
        )
    if not ctx.role_assignments_deployed:
        hint = (
            "run infra/scripts/grant-rbac.sh as an Owner after provisioning"
            if not can_write
            else "set JR_DEPLOY_ROLE_ASSIGNMENTS=true"
        )
        return Check(
            "role assignments", "warn", "ARM role assignments off: apps cannot pull images or read Key Vault yet", hint
        )
    return Check("role assignments", "pass", "caller can write role assignments")


def ensure_principal(ctx: context.Context) -> Check:
    if ctx.get("AZURE_PRINCIPAL_ID"):
        return Check("operator principal", "pass", ctx.get("AZURE_PRINCIPAL_TYPE", "User"))
    try:
        oid = az("ad", "signed-in-user", "show", "--query", "id")
        ptype = "User"
    except AzError:
        acct = az("account", "show")
        oid = az("ad", "sp", "show", "--id", acct["user"]["name"], "--query", "id")
        ptype = "ServicePrincipal"
    context.azd_env_set("AZURE_PRINCIPAL_ID", oid)
    context.azd_env_set("AZURE_PRINCIPAL_TYPE", ptype)
    return Check("operator principal", "pass", f"set AZURE_PRINCIPAL_ID ({ptype})")


def _vault_name(keys_mode: bool = False) -> str | None:
    """The vault the apps read: kv-jr-{env}-{token5}-k in keys mode, the RBAC vault otherwise."""
    vaults = az("keyvault", "list", "-g", RESOURCE_GROUP, "--query", "[?starts_with(name,'kv-jr-')].name") or []
    preferred = [v for v in vaults if v.endswith("-k") == keys_mode]
    return (preferred or vaults or [None])[0]


def ensure_secrets(ctx: context.Context) -> Check:
    """Keep secrets stable: env value, else Key Vault, else generate only when no vault exists yet."""
    wanted = {
        "JR_MCP_API_KEY": ("mcp-api-key", lambda: secrets.token_hex(32)),
        "JR_AUTH_SESSION_SECRET": ("auth-session-secret", lambda: secrets.token_urlsafe(48)),
    }
    notes = []
    vault = None
    for key, (secret_name, generate) in wanted.items():
        if ctx.get(key):
            notes.append(f"{key}: env")
            continue
        vault = vault or _vault_name(ctx.keys_mode)
        value = None
        if vault:
            try:
                value = az("keyvault", "secret", "show", "--vault-name", vault, "-n", secret_name, "--query", "value")
            except AzError:
                return Check(
                    "secrets",
                    "fail",
                    f"{key} missing locally and {secret_name} unreadable in {vault}",
                    "needs Key Vault Secrets Officer, or set the value with azd env set",
                )
            notes.append(f"{key}: key vault")
        else:
            value = generate()
            notes.append(f"{key}: generated")
        context.azd_env_set(key, value)
    return Check("secrets", "pass", ", ".join(notes))


CHECKS: list[Callable[[context.Context], Check | list[Check]]] = [
    check_tools,
    check_target,
    check_env,
    check_providers,
    check_policy,
    check_soft_deleted,
    check_quota,
    check_rules,
    check_entra,
    check_auth_mode,
    check_rbac,
    ensure_principal,
    ensure_secrets,
]


def print_table(rows: list[Check]) -> None:
    width = max(len(r.name) for r in rows)
    print(f"\nJagaRupa preflight ({RESOURCE_GROUP})")
    for r in rows:
        print(f"  {r.status.upper():4}  {r.name.ljust(width)}  {r.detail}")
        if r.hint and r.status != "pass":
            print(f"        {' ' * width}  fix: {r.hint}")


def main() -> int:
    started = time.monotonic()
    ctx = context.load()
    rows: list[Check] = []
    for check in CHECKS:
        try:
            result = check(ctx)
        except (AzError, OSError, subprocess.SubprocessError) as exc:
            result = Check(check.__name__.removeprefix("check_").removeprefix("ensure_"), "fail", str(exc)[:200])
        rows.extend(result if isinstance(result, list) else [result])
        if rows and rows[-1].name in {"tools", "subscription"} and rows[-1].status == "fail":
            break
    print_table(rows)
    failed = [r for r in rows if r.status == "fail"]
    print(f"\n{len(rows) - len(failed)} ok, {len(failed)} failed in {time.monotonic() - started:.0f}s")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
