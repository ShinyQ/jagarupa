#!/usr/bin/env bash
# Manage MCP connection keys per tenant (feature 011, research R4). Key Vault secret
# mcp-key-<tenantId> holds one 64-hex key, or "new,old" during a rotation window (the MCP server
# accepts every entry; the first one is current and is what the Foundry connection jr-mcp uses).
#
# Usage: infra/scripts/mcp-tenant-key.sh create|rotate|cleanup|list [tenantId] [--show] [--vault <name>]
#   create  <tenantId> [--show]  new key when absent (--show prints it once; otherwise never printed)
#   rotate  <tenantId>           drop any previous old key, write "new,current", rotationWindowEnd=now+24h
#   cleanup <tenantId>           after rotationWindowEnd, keep only the current key
#   list    [tenantId]           names and tags only, never values
# Needs Key Vault Secrets Officer (row D8). Keyless (az login).
set -euo pipefail
cd "$(dirname "$0")/../.."

CONNECTION_TENANT="t-umkm-busari"
cmd="${1:-}"; shift || true
tenant=""; show=false; vault=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --show) show=true; shift ;;
    --vault) vault="$2"; shift 2 ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) tenant="$1"; shift ;;
  esac
done
case "$cmd" in
  create|rotate|cleanup|list) ;;
  *) sed -n '2,10p' "$0" >&2; exit 2 ;;
esac
if [[ "$cmd" != "list" ]] && [[ ! "$tenant" =~ ^t-[a-z0-9][a-z0-9-]{0,62}$ ]]; then
  echo "a tenant id like t-umkm-busari is required" >&2; exit 2
fi
if [[ "$show" == true && "$cmd" != "create" ]]; then
  echo "--show is only allowed with create" >&2; exit 2
fi
[[ -z "$vault" ]] && vault=$(azd env get-value AZURE_KEY_VAULT_NAME 2>/dev/null || true)
if [[ -z "$vault" ]]; then echo "Key Vault name unknown: run azd provision or pass --vault" >&2; exit 1; fi
name="mcp-key-$tenant"

current_value() {
  az keyvault secret show --vault-name "$vault" -n "$name" --query value -o tsv 2>/dev/null || true
}

# Writes the value through stdin so it never appears in the process list or the output.
write_value() {
  local value="$1" window_end="$2" by="$3"
  printf '%s' "$value" | az keyvault secret set --vault-name "$vault" -n "$name" --file /dev/stdin \
    --encoding utf-8 --content-type text/plain \
    --tags "tenantId=$tenant" "rotationWindowEnd=$window_end" "createdBy=$by" \
    --query id -o tsv --only-show-errors
}

audit_line() {
  local version="${1##*/}" window_end="$2"
  echo "AUDIT (record as mcp.tenant_key_rotated; no api operator route yet, add it to the 010 audit log):"
  echo "  {\"tenantId\":\"$tenant\",\"keyVersion\":\"$version\",\"rotationWindowEnd\":\"$window_end\",\"actor\":\"$(az account show --query user.name -o tsv 2>/dev/null || echo operator)\"}"
}

refresh_connection() {
  if [[ "$tenant" == "$CONNECTION_TENANT" ]]; then
    echo "Updating Foundry connection jr-mcp with the current key (value not printed)"
    uv run --quiet --project infra/hooks python infra/hooks/postprovision.d/35-foundry-jr-mcp.py | jq -r '.summary'
  fi
}

case "$cmd" in
  list)
    query="[?starts_with(name, 'mcp-key-')]"
    [[ -n "$tenant" ]] && query="[?name=='$name']"
    az keyvault secret list --vault-name "$vault" \
      --query "$query.{name:name, tenantId:tags.tenantId, rotationWindowEnd:tags.rotationWindowEnd, createdBy:tags.createdBy, updated:attributes.updated}" \
      -o table
    ;;
  create)
    if [[ -n "$(current_value)" ]]; then
      echo "$name already exists; use rotate" >&2; exit 1
    fi
    key=$(openssl rand -hex 32)
    id=$(write_value "$key" "" "operator")
    echo "Created $name (version ${id##*/})."
    if $show; then echo "Key (shown once, store it now): $key"; fi
    unset key
    echo "Next: add $tenant to JR_MCP_KEY_TENANTS (azd env), run azd provision (MCP_TENANT_KEY_SECRETS, row M9)."
    audit_line "$id" ""
    ;;
  rotate)
    old=$(current_value)
    if [[ -z "$old" ]]; then echo "$name does not exist; use create" >&2; exit 1; fi
    old=${old%%,*}
    new=$(openssl rand -hex 32)
    window_end=$(date -u -v+24H +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -d '+24 hours' +%Y-%m-%dT%H:%M:%SZ)
    id=$(write_value "$new,$old" "$window_end" "operator")
    unset new old
    echo "Rotated $name (version ${id##*/}); old key accepted until $window_end, then run: $0 cleanup $tenant"
    refresh_connection
    audit_line "$id" "$window_end"
    ;;
  cleanup)
    value=$(current_value)
    if [[ -z "$value" ]]; then echo "$name does not exist" >&2; exit 1; fi
    if [[ "$value" != *,* ]]; then echo "$name has a single key; nothing to clean up"; exit 0; fi
    window_end=$(az keyvault secret show --vault-name "$vault" -n "$name" --query tags.rotationWindowEnd -o tsv)
    if [[ -n "$window_end" && "$(date -u +%Y-%m-%dT%H:%M:%SZ)" < "$window_end" ]]; then
      echo "Rotation window open until $window_end; not dropping the old key yet" >&2; exit 1
    fi
    id=$(write_value "${value%%,*}" "" "operator")
    unset value
    echo "Dropped the old key of $name (version ${id##*/})."
    ;;
esac
