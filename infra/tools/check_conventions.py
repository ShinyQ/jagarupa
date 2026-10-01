"""Convention check for the JagaRupa IaC (FR-013, CI job `infra`).

Static mode (default, no Azure): builds `infra/main.bicep` and checks names, tags, ingress, replicas,
Cosmos containers, model deployments and forbidden strings against
`infra/contracts/resource-inventory.yaml`. `--live` compares the real resource group instead.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

INFRA = Path(__file__).resolve().parents[1]
INVENTORY = yaml.safe_load((INFRA / "contracts" / "resource-inventory.yaml").read_text())
# Files that enforce the forbidden list necessarily contain it.
SKIP_FORBIDDEN = {"resource-inventory.yaml", "check_conventions.py", "preprovision.py"}


def bicep_sources() -> dict[str, str]:
    return {str(p.relative_to(INFRA)): p.read_text() for p in INFRA.rglob("*.bicep")}


def build_arm() -> dict:
    cmd = ["bicep", "build", str(INFRA / "main.bicep"), "--stdout"]
    if shutil.which("bicep") is None:
        cmd = ["az", "bicep", "build", "-f", str(INFRA / "main.bicep"), "--stdout"]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def literal_prefix(pattern: str) -> str:
    return pattern.split("{", 1)[0]


def module_params(arm: dict, name: str) -> dict:
    for res in arm.get("resources", {}).values() if isinstance(arm.get("resources"), dict) else arm.get("resources", []):
        if res.get("type") == "Microsoft.Resources/deployments" and res.get("name") == name:
            params = res["properties"].get("parameters", {})
            return {k: v.get("value") if isinstance(v, dict) else v for k, v in params.items()} if isinstance(params, dict) else {}
    raise KeyError(name)


def playbook_checks() -> list[str]:
    """008: the UMKM playbook step and the prompt agent `jr-playbook-agent` (conventions doc)."""
    errors: list[str] = []
    step = INFRA / "hooks" / "postprovision.d" / "55-umkm-playbook.py"
    if not step.exists():
        return ["postprovision step 55-umkm-playbook.py missing (008 playbook and jr-playbook-agent)"]
    text = step.read_text()
    for name in ("jr-playbook-agent", "jr-kb-playbook-mcp", "kb-umkm-playbook", "ks-playbooks", "playbooks"):
        if f'"{name}"' not in text:
            errors.append(f"55-umkm-playbook.py must use the conventional name {name}")
    if not (INFRA / "data" / "foundry" / "jr-playbook-agent.instructions.md").exists():
        errors.append("infra/data/foundry/jr-playbook-agent.instructions.md missing")
    guardrail = json.loads((INFRA / "data" / "foundry" / "guardrails" / "jr-guardrail.json").read_text())
    if guardrail.get("policy") != INVENTORY["guardrail"]["policy"]:
        errors.append("guardrails/jr-guardrail.json must extend the jr-guardrail policy")
    if {f.get("source") for f in guardrail.get("contentFilters", [])} != {"PreToolCall", "PostToolCall"}:
        errors.append("guardrails/jr-guardrail.json may only add tool call and tool response controls")
    return errors


def static_checks() -> list[str]:
    errors: list[str] = []
    sources = bicep_sources()
    everything = "\n".join(sources.values())

    for res in INVENTORY["resources"]:
        pattern = res.get("name") or res.get("displayName")
        prefix = literal_prefix(pattern).replace("{env}", "")
        if prefix and f"'{prefix}" not in everything:
            errors.append(f"{res['id']}: no resource name starting with '{prefix}' in infra/*.bicep")

    main = sources["main.bicep"]
    for tag in INVENTORY["requiredTags"]:
        if not re.search(rf"'?{re.escape(tag)}'?\s*:", main.split("var roles", 1)[0]):
            errors.append(f"required tag {tag} missing from main.bicep tags")
    for key, value in INVENTORY["tagValues"].items():
        if not re.search(rf"{key}:\s*(namePrefix|'{value}')", main):
            errors.append(f"tag {key} must be {value}")

    for d in INVENTORY["textDeployments"]:
        if not re.search(rf"name: '{d['name']}', model: '{re.escape(d['model'])}', version: '{d['version']}'", main):
            errors.append(f"text deployment {d['name']} ({d['model']} {d['version']}) not found in main.bicep")

    cosmos = sources["modules/app/cosmos.bicep"]
    for c in INVENTORY["cosmosContainers"]:
        if f"name: '{c['name']}'" not in cosmos:
            errors.append(f"cosmos container {c['name']} missing")
    if not re.search(r"name: 'events', pk: \{ paths: \['/runId'\].*ttl: 604800", cosmos):
        errors.append("cosmos container events must use /runId and TTL 604800")
    if not re.search(r"name: 'rules_packs', pk: hpk, ttl: -2", cosmos):
        errors.append("cosmos container rules_packs must use /tenantId,/id and no TTL")
    if "disableLocalAuth: true" not in cosmos:
        errors.append("cosmos must disable local auth")
    # Local auth is off by default; only the dev-only keys mode (constitution XI v2.3.0) flips the param.
    st = sources["modules/app/storage.bicep"]
    if "param allowSharedKeyAccess bool = false" not in st or "allowSharedKeyAccess: allowSharedKeyAccess" not in st:
        errors.append("storage must disable shared key access by default")
    for f in ("modules/ai/foundry.bicep", "modules/ai/vision.bicep", "modules/search/search.bicep"):
        if "param allowLocalAuth bool = false" not in sources[f] or "disableLocalAuth: !allowLocalAuth" not in sources[f]:
            errors.append(f"{f} must disable local auth by default")
    if "param adminUserEnabled bool = false" not in (INFRA / "modules/app/registry.bicep").read_text():
        errors.append("registry must disable the admin user by default")
    if "allowInsecure: false" not in sources["modules/app/containerapp.bicep"]:
        errors.append("container apps must set allowInsecure: false")

    errors.extend(playbook_checks())
    arm = build_arm()
    api = module_params(arm, "jr-app-api")
    if api.get("external") is not False or api.get("minReplicas") != 1 or api.get("maxReplicas") != 1:
        errors.append("ca-jr-api must have internal ingress and exactly 1 replica (min 1, max 1)")
    mcp = module_params(arm, "jr-app-mcp")
    if mcp.get("external") is not True:
        errors.append("ca-jr-mcp must have external ingress (Foundry Agent Service reaches it)")
    if mcp.get("maxReplicas") != 1:
        errors.append("ca-jr-mcp must run at most 1 replica on dev (011 in-memory rate limits)")

    for path in INFRA.rglob("*"):
        if not path.is_file() or path.name in SKIP_FORBIDDEN or ".venv" in path.parts or "tests" in path.parts:
            continue
        if path.suffix not in {".bicep", ".json", ".py", ".sh", ".yaml", ".yml", ".txt", ".md"}:
            continue
        text = path.read_text(errors="ignore")
        if path == INFRA / "main.bicep":
            errors.extend(keys_mode_guard(text))
            # Constitution XI v2.3.0: main.bicep may read keys only for the dev-only keys mode.
            text = text.replace("listKeys(", "")
        for word in INVENTORY["forbidden"]:
            if word in text:
                errors.append(f"forbidden string '{word}' in {path.relative_to(INFRA)}")
    return errors


def keys_mode_guard(text: str) -> list[str]:
    """Account keys (JR_AUTH_MODE=keys) stay dev-only and never reach an output."""
    errors = []
    if "var keysMode = authMode == 'keys' && environmentName == 'dev'" not in text:
        errors.append("main.bicep: keysMode must be gated on environmentName == 'dev' (constitution XI v2.3.0)")
    for line in text.splitlines():
        if re.search(r"\blist(Keys|AdminKeys|Credentials)\(", line):
            if line.lstrip().startswith("output ") or "keysMode" not in line and "value:" not in line:
                errors.append(f"main.bicep: key read outside a keys-mode secret: {line.strip()[:80]}")
    if re.search(r"^output .*list(Keys|AdminKeys|Credentials)\(", text, re.M):
        errors.append("main.bicep: an output reads account keys")
    return errors


def live_checks() -> list[str]:
    rg = INVENTORY["resourceGroup"]["name"]
    out = subprocess.run(["az", "resource", "list", "-g", rg, "-o", "json"], check=True, capture_output=True, text=True)
    resources = json.loads(out.stdout)
    errors = []
    for res in INVENTORY["resources"]:
        if res.get("scope") == "resourceGroup" or "displayName" in res:
            continue
        rx = "^" + re.escape(res["name"]).replace(r"\{env\}", "dev").replace(r"\{token\}", "[a-z0-9]{13}")
        rx = rx.replace(r"\{token5\}", "[a-z0-9]{5}") + "$"
        match = [r for r in resources if r["type"].lower() == res["type"].lower() and re.match(rx, r["name"])]
        if not match:
            errors.append(f"{res['id']}: no {res['type']} named like {res['name']}")
            continue
        tags = match[0].get("tags") or {}
        missing = [t for t in INVENTORY["requiredTags"] if t not in tags]
        if missing:
            errors.append(f"{match[0]['name']}: missing tags {missing}")
    api = subprocess.run(
        ["az", "containerapp", "show", "-g", rg, "-n", "ca-jr-api", "-o", "json"], capture_output=True, text=True
    )
    if api.returncode == 0:
        props = json.loads(api.stdout)["properties"]
        if props["configuration"]["ingress"]["external"]:
            errors.append("ca-jr-api ingress must be internal")
        scale = props["template"]["scale"]
        if (scale.get("minReplicas"), scale.get("maxReplicas")) != (1, 1):
            errors.append("ca-jr-api must run exactly 1 replica")
    return errors


def main(argv: list[str]) -> int:
    errors = live_checks() if "--live" in argv else static_checks()
    mode = "live" if "--live" in argv else "static"
    if errors:
        print(f"Convention check ({mode}) failed:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"Convention check ({mode}) passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
