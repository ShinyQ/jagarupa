#!/usr/bin/env bash
# Rotate the MCP workflow x-api-key (api to mcp) with a dual-key window (research R8):
#   1. write "new,old" to Key Vault mcp-api-key and restart revisions (mcp accepts both),
#   2. update the local azd env,
#   3. write "new" only and restart again.
# The Foundry connection jr-mcp uses the tenant key mcp-key-t-umkm-busari since 011, never this key;
# rotate that one with infra/scripts/mcp-tenant-key.sh rotate t-umkm-busari.
# Needs Key Vault Secrets Officer. Never prints key values.
set -euo pipefail
cd "$(dirname "$0")/../.."

RG="RG-RnD-JagaRupa"
vault=$(azd env get-value AZURE_KEY_VAULT_NAME)
old=$(az keyvault secret show --vault-name "$vault" -n mcp-api-key --query value -o tsv)
old=${old%%,*}
new=$(openssl rand -hex 32)

restart() {
  for app in ca-jr-mcp ca-jr-api; do
    rev=$(az containerapp revision list -g "$RG" -n "$app" --query "[?properties.active].name | [0]" -o tsv)
    [[ -n "$rev" ]] && az containerapp revision restart -g "$RG" -n "$app" --revision "$rev" -o none
  done
}

az keyvault secret set --vault-name "$vault" -n mcp-api-key --value "$new,$old" -o none
restart
azd env set JR_MCP_API_KEY "$new" >/dev/null
echo "Dual-key window open; waiting 60 s for clients to pick up the new key"
sleep 60
az keyvault secret set --vault-name "$vault" -n mcp-api-key --value "$new" -o none
restart
echo "Rotation done: only the new key is accepted."
