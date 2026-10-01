#!/usr/bin/env bash
# Create every ARM role assignment infra/main.bicep makes when JR_DEPLOY_ROLE_ASSIGNMENTS=true.
# For an Owner (or User Access Administrator / RBAC Administrator) of RG-RnD-JagaRupa, as an
# alternative to granting the Operator roleAssignments/write. Idempotent and RG-scoped: every
# scope is a resource inside RG-RnD-JagaRupa. Reads the plan from the azd output
# JR_ROLE_ASSIGNMENT_PLAN (run `azd provision` first) or from --plan <file.json>.
#
# Usage: infra/scripts/grant-rbac.sh [--plan plan.json] [--dry-run] [--prune-mcp]
#   --prune-mcp  (011) also delete id-jr-mcp role assignments that are no longer in the plan
#                (the former M1 to M5 Blob, Search and Cosmos data roles)
# 016: the plan includes A14 (id-jr-api Log Analytics Reader on log-jr-{env}); the script also ensures G5,
# Cosmos DB Built-in Data Reader on database jr for sp-jr-gh-dev (azd value JR_CI_PRINCIPAL_ID), which
# Bicep creates too (Cosmos SQL role assignments need Contributor, not roleAssignments/write).
set -euo pipefail

RG_ID="/subscriptions/c0f8e8db-df85-4636-89a4-6f7f749a9791/resourceGroups/RG-RnD-JagaRupa"
plan_file=""
dry_run=false
prune_mcp=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --plan) plan_file="$2"; shift 2 ;;
    --dry-run) dry_run=true; shift ;;
    --prune-mcp) prune_mcp=true; shift ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "$plan_file" ]]; then
  plan=$(cat "$plan_file")
else
  plan=$(azd env get-value JR_ROLE_ASSIGNMENT_PLAN 2>/dev/null || true)
fi
if [[ -z "$plan" || "$plan" == "null" ]]; then
  echo "No role assignment plan found. Run 'azd provision' first or pass --plan <file>." >&2
  exit 1
fi

count=$(jq 'length' <<<"$plan")
echo "Role assignment plan: $count entries (all scoped inside $RG_ID)"
created=0; existing=0; failed=0; pending=0
while IFS=$'\t' read -r ref principal ptype role scope; do
  if [[ -z "$principal" ]]; then continue; fi
  case "$scope" in
    "$RG_ID"/*) ;;
    *) echo "  SKIP  $ref scope outside the resource group: $scope" >&2; failed=$((failed + 1)); continue ;;
  esac
  # 011: mcp-key-<tenantId> secrets are created by post-provision step 34 after the first provision.
  case "$scope" in
    */providers/Microsoft.KeyVault/vaults/*/secrets/*|*/providers/Microsoft.KeyVault/vaults/*/keys/*)
      if ! az resource show --ids "$scope" -o none --only-show-errors 2>/dev/null; then
        pending=$((pending + 1)); echo "  WAIT  $ref ${scope##*/providers/} does not exist yet (run azd provision, then this script again)"
        continue
      fi ;;
  esac
  found=$(az role assignment list --assignee-object-id "$principal" --role "$role" --scope "$scope" \
    --query "length([?scope=='$scope'])" -o tsv 2>/dev/null || echo 0)
  if [[ "$found" != "0" ]]; then
    existing=$((existing + 1)); echo "  OK    $ref $role ${scope##*/providers/}"; continue
  fi
  if $dry_run; then
    echo "  PLAN  az role assignment create --assignee-object-id $principal --assignee-principal-type $ptype --role $role --scope $scope"
    continue
  fi
  if az role assignment create --assignee-object-id "$principal" --assignee-principal-type "$ptype" \
      --role "$role" --scope "$scope" --description "jr $ref" -o none --only-show-errors; then
    created=$((created + 1)); echo "  NEW   $ref $role ${scope##*/providers/}"
  else
    failed=$((failed + 1)); echo "  FAIL  $ref $role ${scope##*/providers/}" >&2
  fi
done < <(jq -r '.[] | [.ref, .principalId, .principalType, .roleId, .scope] | @tsv' <<<"$plan")

# 016 G5: Cosmos DB Built-in Data Reader (SQL role ...0001) on /dbs/jr for the pipeline identity.
ci_oid=$(azd env get-value JR_CI_PRINCIPAL_ID 2>/dev/null || true)
cosmos_account=$(azd env get-value AZURE_COSMOS_ACCOUNT_NAME 2>/dev/null || true)
if [[ -n "$ci_oid" && -n "$cosmos_account" ]]; then
  reader_scope="/dbs/jr"
  reader_found=$(az cosmosdb sql role assignment list -a "$cosmos_account" -g RG-RnD-JagaRupa \
    --query "length([?principalId=='$ci_oid' && ends_with(roleDefinitionId, '00000000-0000-0000-0000-000000000001') && ends_with(scope, '$reader_scope')])" \
    -o tsv 2>/dev/null || echo 0)
  if [[ "$reader_found" != "0" ]]; then
    existing=$((existing + 1)); echo "  OK    G5 Cosmos DB Built-in Data Reader $cosmos_account$reader_scope"
  elif $dry_run; then
    echo "  PLAN  az cosmosdb sql role assignment create -a $cosmos_account -g RG-RnD-JagaRupa -p $ci_oid -d 00000000-0000-0000-0000-000000000001 -s $reader_scope"
  elif az cosmosdb sql role assignment create -a "$cosmos_account" -g RG-RnD-JagaRupa -p "$ci_oid" \
      -d 00000000-0000-0000-0000-000000000001 -s "$reader_scope" -o none --only-show-errors; then
    created=$((created + 1)); echo "  NEW   G5 Cosmos DB Built-in Data Reader $cosmos_account$reader_scope"
  else
    failed=$((failed + 1)); echo "  FAIL  G5 Cosmos DB Built-in Data Reader $cosmos_account$reader_scope" >&2
  fi
else
  echo "  SKIP  G5 Cosmos DB Built-in Data Reader (JR_CI_PRINCIPAL_ID or AZURE_COSMOS_ACCOUNT_NAME not set)"
fi

echo "created=$created existing=$existing failed=$failed pending=$pending"

if $prune_mcp; then
  mcp_oid=$(jq -r '[.[] | select(.ref | startswith("M"))][0].principalId // empty' <<<"$plan")
  if [[ -z "$mcp_oid" ]]; then
    echo "prune: no id-jr-mcp entries in the plan" >&2
  else
    keep=$(jq -c --arg oid "$mcp_oid" '[.[] | select(.principalId == $oid) | "\(.roleId|ascii_downcase) \(.scope|ascii_downcase)"]' <<<"$plan")
    while IFS=$'\t' read -r ra_id role_id scope; do
      [[ -z "$ra_id" ]] && continue
      key="$(tr '[:upper:]' '[:lower:]' <<<"${role_id##*/} $scope")"
      if jq -e --arg k "$key" 'index($k) != null' <<<"$keep" >/dev/null; then continue; fi
      if $dry_run; then
        echo "  PLAN  az role assignment delete --ids $ra_id"
      elif az role assignment delete --ids "$ra_id" -o none --only-show-errors; then
        echo "  DEL   id-jr-mcp ${role_id##*/} ${scope##*/providers/}"
      else
        failed=$((failed + 1)); echo "  FAIL  delete $ra_id" >&2
      fi
    done < <(az role assignment list --assignee "$mcp_oid" --all \
      --query "[?starts_with(scope, '$RG_ID')].[id, roleDefinitionId, scope]" -o tsv 2>/dev/null || true)
    cosmos=$(azd env get-value AZURE_COSMOS_ACCOUNT_NAME 2>/dev/null || true)
    if [[ -n "$cosmos" ]]; then
      while read -r sql_id; do
        [[ -z "$sql_id" ]] && continue
        if $dry_run; then
          echo "  PLAN  az cosmosdb sql role assignment delete -a $cosmos -g RG-RnD-JagaRupa -i ${sql_id##*/}"
        else
          az cosmosdb sql role assignment delete -a "$cosmos" -g RG-RnD-JagaRupa -i "${sql_id##*/}" --yes -o none --only-show-errors \
            && echo "  DEL   id-jr-mcp Cosmos SQL role ${sql_id##*/}"
        fi
      done < <(az cosmosdb sql role assignment list -a "$cosmos" -g RG-RnD-JagaRupa \
        --query "[?principalId=='$mcp_oid'].id" -o tsv 2>/dev/null || true)
    fi
  fi
fi
if [[ $failed -eq 0 ]] && ! $dry_run; then
  echo "Next (Operator): azd env set JR_RBAC_READY true && azd provision && azd deploy"
fi
[[ $failed -eq 0 ]]
