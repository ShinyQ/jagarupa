#!/usr/bin/env bash
# Tear down the JagaRupa dev environment but KEEP the resource group RG-RnD-JagaRupa, its tags,
# pre-existing role assignments and anything not tagged azd-env-name=dev (FR-064, research R20).
# `azd down` is never used because it deletes the whole group.
#
# Usage: infra/scripts/teardown.sh [--yes] [--skip-export] [--include-identities]
set -euo pipefail

RG="RG-RnD-JagaRupa"
ENV_TAG="dev"
yes=false; skip_export=false; include_identities=false
for arg in "$@"; do
  case "$arg" in
    --yes) yes=true ;;
    --skip-export) skip_export=true ;;
    --include-identities) include_identities=true ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

cd "$(dirname "$0")/../.."
list_ids() {
  az resource list -g "$RG" --tag "azd-env-name=$ENV_TAG" --query "[?type=='$1'].id" -o tsv
}

echo "Resources tagged azd-env-name=$ENV_TAG in $RG:"
az resource list -g "$RG" --tag "azd-env-name=$ENV_TAG" --query "[].{type:type, name:name}" -o table
if ! $yes; then
  read -r -p "Delete these resources (the resource group stays)? Type 'teardown dev': " answer
  [[ "$answer" == "teardown dev" ]] || { echo "aborted"; exit 1; }
fi

if ! $skip_export; then
  out="teardown-export/$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$out"
  echo "Exporting to $out"
  eval "$(azd env get-values 2>/dev/null | grep -E '^(AZURE_COSMOS_ENDPOINT|AZURE_STORAGE_ACCOUNT_NAME|AZURE_SEARCH_ENDPOINT)=' || true)"
  if [[ -n "${AZURE_COSMOS_ENDPOINT:-}" ]]; then
    uv run --quiet --project infra/hooks python infra/scripts/export_cosmos.py --out "$out/cosmos" || echo "WARN cosmos export failed"
  fi
  if [[ -n "${AZURE_STORAGE_ACCOUNT_NAME:-}" ]] && command -v azcopy >/dev/null; then
    AZCOPY_AUTO_LOGIN_TYPE=AZCLI azcopy copy "https://${AZURE_STORAGE_ACCOUNT_NAME}.blob.core.windows.net/*" "$out/blob" --recursive || echo "WARN blob export failed"
  fi
  if [[ -n "${AZURE_SEARCH_ENDPOINT:-}" ]]; then
    for kind in indexes knowledgesources knowledgebases; do
      az rest --method get --resource https://search.azure.com --url "$AZURE_SEARCH_ENDPOINT/$kind?api-version=2026-08-01-preview" > "$out/search-$kind.json" 2>/dev/null || true
    done
  fi
  az resource list -g "$RG" --tag "azd-env-name=$ENV_TAG" -o json > "$out/resources.json"
fi

# Dependency order: apps first, identities last.
order=(
  Microsoft.App/containerApps
  Microsoft.App/managedEnvironments
  Microsoft.Insights/metricAlerts
  Microsoft.Insights/scheduledQueryRules
  Microsoft.Insights/workbooks
  Microsoft.Insights/actionGroups
  Microsoft.Search/searchServices
  Microsoft.CognitiveServices/accounts
  Microsoft.DocumentDB/databaseAccounts
  Microsoft.Storage/storageAccounts
  Microsoft.KeyVault/vaults
  Microsoft.ContainerRegistry/registries
  Microsoft.Insights/components
  Microsoft.OperationalInsights/workspaces
  Microsoft.ManagedIdentity/userAssignedIdentities
)
for type in "${order[@]}"; do
  ids=()
  while IFS= read -r line; do [[ -n "$line" ]] && ids+=("$line"); done < <(list_ids "$type")
  [[ ${#ids[@]} -gt 0 ]] || continue
  for id in "${ids[@]}"; do
    [[ -n "$id" ]] || continue
    echo "Deleting ${id##*/providers/}"
    if [[ "$type" == Microsoft.OperationalInsights/workspaces ]]; then
      az monitor log-analytics workspace delete --ids "$id" --force true --yes -o none || true
    else
      for attempt in 1 2 3; do
        az resource delete --ids "$id" -o none && break
        echo "  retry $attempt"; sleep 20
      done
    fi
  done
done
az consumption budget delete --budget-name "budget-jr-$ENV_TAG" --resource-group "$RG" 2>/dev/null || true

echo "Purging soft-deleted AI accounts and the Key Vault"
az cognitiveservices account list-deleted --query "[?starts_with(name,'ai-jr-')].[name,location,id]" -o tsv |
  while read -r name location id; do
    [[ "$id" == *"/resourceGroups/$RG/"* ]] || continue
    az cognitiveservices account purge -n "$name" -g "$RG" -l "$location" -o none || true
  done
az keyvault list-deleted --resource-type vault --query "[?starts_with(name,'kv-jr-$ENV_TAG-')].name" -o tsv |
  while read -r name; do az keyvault purge -n "$name" -o none || true; done

if $include_identities; then
  for app in "jr-api-$ENV_TAG" "jr-web-$ENV_TAG"; do
    id=$(az ad app list --filter "displayName eq '$app'" --query "[0].id" -o tsv)
    [[ -n "$id" ]] && az ad app delete --id "$id" && echo "Deleted app registration $app"
  done
fi

left=$(az resource list -g "$RG" --tag "azd-env-name=$ENV_TAG" --query "length(@)" -o tsv)
exists=$(az group exists -n "$RG")
echo "Remaining tagged resources: $left; resource group exists: $exists"
if [[ "$left" == "0" && "$exists" == "true" ]]; then
  echo "PASS teardown"
else
  echo "FAIL teardown"; exit 1
fi
