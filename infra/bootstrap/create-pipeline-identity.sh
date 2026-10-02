#!/usr/bin/env bash
# Bootstraps the CD pipeline identity sp-jr-gh-dev (feature 002, research R5, task T059).
#
# Idempotent. Run once by the Operator after `az login` and `gh auth login`:
#   1. App registration and service principal `sp-jr-gh-dev` (create or reuse).
#   2. Federated credential `gh-env-dev` for `repo:<repo>:environment:<env>`.
#   3. Role assignments on RG-RnD-JagaRupa only: Contributor, Role Based Access Control
#      Administrator (ABAC condition: only the role ids of the role matrix, principal type
#      ServicePrincipal) and AcrPush. The subscription-scope Cognitive Services Usages Reader
#      is skipped unless --with-usages-reader is given (no changes outside the RG by default).
#      When the caller cannot write role assignments, the exact commands for an Owner are
#      printed and the script continues.
#   4. GitHub environment `<env>` (deployment branch main only) and its variables.
#
# Prints no secret: the app has no client secret (OIDC only) and only allowlisted,
# non-secret azd values are copied to GitHub variables (names are printed, values are not).
#
# Usage: infra/bootstrap/create-pipeline-identity.sh [--repo OWNER/NAME] [--env dev]
#          [--dry-run] [--with-usages-reader] [--skip-github]
set -euo pipefail

REPO="ShinyQ/jagarupa"
ENV_NAME="dev"
DRY_RUN=false
WITH_USAGES_READER=false
SKIP_GITHUB=false

SUBSCRIPTION_ID="c0f8e8db-df85-4636-89a4-6f7f749a9791"
RESOURCE_GROUP="RG-RnD-JagaRupa"
APP_NAME="sp-jr-gh-dev"
FIC_NAME="gh-env-dev"
FIC_ISSUER="https://token.actions.githubusercontent.com"
FIC_AUDIENCE="api://AzureADTokenExchange"

ROLE_CONTRIBUTOR="b24988ac-6180-42a0-ab88-20f7382dd24c"
ROLE_RBAC_ADMIN="f58310d9-a9f6-439a-9e8d-f62e7b41a168"
ROLE_ACR_PUSH="8311e382-0749-4cb8-b61a-304f252e45ec"
ROLE_USAGES_READER="bba48692-92b0-4667-a9ad-c31c7b334ac2"

# Role ids the pipeline may assign (contracts/role-matrix.md, doc 04). The Cosmos DB
# Built-in Data Contributor is a Cosmos SQL role, not an ARM role, so it is not listed.
ASSIGNABLE_ROLE_IDS=(
  5e0bd9bd-7b93-4f28-af87-19fc36ad61bd # Cognitive Services OpenAI User
  a97b65f3-24c7-4388-baec-2e87135dc908 # Cognitive Services User
  25fbc0a9-bd7c-42a3-aa1a-3b75d497ee68 # Cognitive Services Contributor
  53ca6127-db72-4b80-b1b0-d745d6d5456d # Foundry User
  eadc314b-1a2d-4efa-be10-5d325db5065e # Foundry Project Manager
  8ebe5a00-799e-43f5-93ac-243d3dce84a7 # Search Index Data Contributor
  1407120a-92aa-4202-b7e9-c0e197c71c8f # Search Index Data Reader
  7ca78c08-252a-4471-8644-bb5ff32d4ba0 # Search Service Contributor
  ba92f5b4-2d11-453d-a403-e96b0029c9fe # Storage Blob Data Contributor
  2a2b9908-6ea1-4ae2-8e65-a410df84e7d1 # Storage Blob Data Reader
  db58b8e5-c6ad-4a2a-8342-4190687cbf4a # Storage Blob Delegator
  4633458b-17de-408a-b874-0445c86b69e6 # Key Vault Secrets User
  b86a8fe4-44ce-4948-aee5-eccb2c155cd7 # Key Vault Secrets Officer
  12338af0-0e69-4776-bea7-57ae8d297424 # Key Vault Crypto User (011, A13, M8, D9)
  7f951dda-4ed3-4680-a7ca-43fe172d538d # AcrPull
  73c42c96-874c-492b-b04d-ab87d138a893 # Log Analytics Reader (016, A14)
)

# Non-secret azd values copied to the GitHub environment when present.
AZD_VARIABLES=" JR_API_APP_ID JR_WEB_APP_CLIENT_ID JR_OWNER JR_OPERATOR_OIDS JR_SELLER_ALLOWLIST
  AZURE_LOCATION AZURE_AI_LOCATION AZURE_VISION_LOCATION AZURE_SEARCH_LOCATION
  JR_TEXT_MODEL_SKU JR_CHAT_CAPACITY JR_JUDGE_CAPACITY JR_FALLBACK_CAPACITY JR_KB_CAPACITY
  JR_EMBED_CAPACITY CHAT_REASONING_EFFORT JUDGE_REASONING_EFFORT FALLBACK_REASONING_EFFORT
  JUDGE_BORDERLINE_MARGIN JR_IMAGE_MODEL_DEFAULT JR_IMAGE_GPT2_CAPACITY JR_DEPLOY_IMAGE_FLARE
  JR_DEPLOY_IMAGE_FLUX JR_DEPLOY_IMAGE_KONTEXT JR_DEPLOY_IMAGE_MINI JR_DEPLOY_IMAGE_GPT15
  JR_DEPLOY_IMAGE_MAI JR_IMAGE_ALLOW_PREVIEW JR_DEMO_LOGIN_ENABLED JR_PASSWORD_LOGIN_ENABLED JR_RUN_GLOBAL_CONCURRENCY
  JR_BUDGET_AMOUNT JR_BUDGET_START_DATE JR_DEPLOY_ROLE_ASSIGNMENTS JR_RBAC_READY JR_AUTH_MODE JR_GUARDRAIL_BLOCKLISTS_READY
  JR_PLATFORM_OPS_ALLOWLIST "

usage() {
  sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="${2:?--repo needs OWNER/NAME}"; shift 2 ;;
    --env) ENV_NAME="${2:?--env needs a name}"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    --with-usages-reader) WITH_USAGES_READER=true; shift ;;
    --skip-github) SKIP_GITHUB=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

RG_SCOPE="/subscriptions/${SUBSCRIPTION_ID}/resourceGroups/${RESOURCE_GROUP}"
SUB_SCOPE="/subscriptions/${SUBSCRIPTION_ID}"
FIC_SUBJECT="repo:${REPO}:environment:${ENV_NAME}"
NEW_APP_ID="<new-app-id>"
NEW_SP_ID="<new-sp-object-id>"

log() { printf '%s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }

# Runs a mutating command, or prints it in dry-run mode.
run() {
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] %s\n' "$*" >&2
  else
    "$@"
  fi
}

# Shell-quotes one argument for copy and paste (single quotes, safe in bash and zsh).
quote_arg() {
  local escaped="'\\''"
  case "$1" in
    *[!A-Za-z0-9_./:=@,+-]*|"") printf "'%s'" "${1//\'/$escaped}" ;;
    *) printf '%s' "$1" ;;
  esac
}

require() {
  command -v "$1" > /dev/null 2>&1 || { echo "Missing required tool: $1" >&2; exit 1; }
}

require az
require jq
if [ "$SKIP_GITHUB" = false ]; then require gh; fi

# ABAC condition for the RBAC Administrator assignment: role assignment writes and deletes
# are allowed only for the listed role ids and for principal type ServicePrincipal.
build_condition() {
  local ids
  ids=$(printf '%s, ' "${ASSIGNABLE_ROLE_IDS[@]}")
  ids="${ids%, }"
  printf '%s' \
    "((!(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})) OR " \
    "(@Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${ids}} " \
    "AND @Request[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'})) " \
    "AND " \
    "((!(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'})) OR " \
    "(@Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${ids}} " \
    "AND @Resource[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'}))"
}
CONDITION=$(build_condition)

# ---------------------------------------------------------------------------------------
step "Azure context"
az account set --subscription "$SUBSCRIPTION_ID"
TENANT_ID=$(az account show --query tenantId -o tsv)
log "Subscription: $SUBSCRIPTION_ID"
log "Tenant:       $TENANT_ID"
log "Scope:        $RG_SCOPE"
if [ "$DRY_RUN" = true ]; then log "Mode:         dry run (no changes)"; fi

az group show --name "$RESOURCE_GROUP" --query name -o tsv > /dev/null \
  || { echo "Resource group $RESOURCE_GROUP not found or not readable." >&2; exit 1; }

# ---------------------------------------------------------------------------------------
step "App registration and service principal ($APP_NAME)"
APP_ID=$(az ad app list --display-name "$APP_NAME" --query "[0].appId" -o tsv)
if [ -n "$APP_ID" ]; then
  log "Reusing app registration $APP_NAME (appId $APP_ID)."
elif [ "$DRY_RUN" = true ]; then
  log "[dry-run] az ad app create --display-name $APP_NAME --sign-in-audience AzureADMyOrg"
  APP_ID="$NEW_APP_ID"
else
  APP_ID=$(az ad app create --display-name "$APP_NAME" --sign-in-audience AzureADMyOrg --query appId -o tsv)
  log "Created app registration $APP_NAME (appId $APP_ID)."
fi

SP_ID=""
if [ "$APP_ID" != "$NEW_APP_ID" ]; then
  SP_ID=$(az ad sp list --filter "appId eq '$APP_ID'" --query "[0].id" -o tsv)
fi
if [ -n "$SP_ID" ]; then
  log "Reusing service principal (object id $SP_ID)."
elif [ "$DRY_RUN" = true ]; then
  log "[dry-run] az ad sp create --id $APP_ID"
  SP_ID="$NEW_SP_ID"
else
  SP_ID=$(az ad sp create --id "$APP_ID" --query id -o tsv)
  log "Created service principal (object id $SP_ID)."
fi

# ---------------------------------------------------------------------------------------
step "Federated credential ($FIC_NAME)"
FIC_JSON=$(jq -cn --arg name "$FIC_NAME" --arg issuer "$FIC_ISSUER" --arg subject "$FIC_SUBJECT" \
  --arg audience "$FIC_AUDIENCE" \
  '{name: $name, issuer: $issuer, subject: $subject, audiences: [$audience],
    description: "GitHub Actions deploy.yml"}')
EXISTING_SUBJECT=""
if [ "$APP_ID" != "$NEW_APP_ID" ]; then
  EXISTING_SUBJECT=$(az ad app federated-credential list --id "$APP_ID" \
    --query "[?name=='$FIC_NAME'].subject | [0]" -o tsv)
fi
if [ "$EXISTING_SUBJECT" = "$FIC_SUBJECT" ]; then
  log "Federated credential $FIC_NAME already targets $FIC_SUBJECT."
elif [ -n "$EXISTING_SUBJECT" ]; then
  log "Federated credential $FIC_NAME has subject $EXISTING_SUBJECT; updating to $FIC_SUBJECT."
  run az ad app federated-credential update --id "$APP_ID" --federated-credential-id "$FIC_NAME" \
    --parameters "$FIC_JSON" > /dev/null
else
  run az ad app federated-credential create --id "$APP_ID" --parameters "$FIC_JSON" > /dev/null
  log "Federated credential $FIC_NAME: subject $FIC_SUBJECT."
fi

# ---------------------------------------------------------------------------------------
step "Role assignments"

# True when the caller's effective permissions at $1 include roleAssignments/write.
can_write_role_assignments() {
  local scope="$1"
  az rest --method get \
    --url "https://management.azure.com${scope}/providers/Microsoft.Authorization/permissions?api-version=2022-04-01" \
    -o json 2> /dev/null \
    | jq -e --arg op "microsoft.authorization/roleassignments/write" '
        def matches($pattern):
          ($pattern | ascii_downcase | gsub("\\."; "\\.") | gsub("\\*"; ".*")) as $re
          | $op | test("^" + $re + "$");
        [.value[] | (.actions // []) as $a | (.notActions // []) as $n
          | select(any($a[]; matches(.)) and (any($n[]; matches(.)) | not))]
        | length > 0' > /dev/null
}

PENDING_OWNER_COMMANDS=()
CAN_ASSIGN=false

assign_role() {
  local role_id="$1" label="$2" scope="$3" condition="${4:-}"
  local existing=""
  if [ "$SP_ID" != "$NEW_SP_ID" ]; then
    existing=$(az role assignment list --assignee "$SP_ID" --scope "$scope" \
      --role "$role_id" --query "[0].id" -o tsv 2> /dev/null || true)
  fi
  if [ -n "$existing" ]; then
    log "  $label: already assigned."
    return
  fi
  local cmd=(az role assignment create --assignee-object-id "$SP_ID"
    --assignee-principal-type ServicePrincipal --role "$role_id" --scope "$scope")
  if [ -n "$condition" ]; then
    cmd+=(--condition "$condition" --condition-version 2.0)
  fi
  if [ "$CAN_ASSIGN" = true ]; then
    run "${cmd[@]}" > /dev/null
    log "  $label: assigned."
  else
    local line="" arg
    for arg in "${cmd[@]}"; do line+="$(quote_arg "$arg") "; done
    PENDING_OWNER_COMMANDS+=("${line% }")
    log "  $label: not assigned (caller lacks roleAssignments/write); command printed below."
  fi
}

if can_write_role_assignments "$RG_SCOPE"; then
  CAN_ASSIGN=true
  log "Caller can write role assignments on $RESOURCE_GROUP."
else
  log "Caller cannot write role assignments on $RESOURCE_GROUP; an Owner must run the printed commands."
fi

assign_role "$ROLE_CONTRIBUTOR" "Contributor ($RESOURCE_GROUP)" "$RG_SCOPE"
assign_role "$ROLE_RBAC_ADMIN" "Role Based Access Control Administrator, ABAC conditioned ($RESOURCE_GROUP)" \
  "$RG_SCOPE" "$CONDITION"
assign_role "$ROLE_ACR_PUSH" "AcrPush ($RESOURCE_GROUP)" "$RG_SCOPE"

if [ "$WITH_USAGES_READER" = true ]; then
  if can_write_role_assignments "$SUB_SCOPE"; then CAN_ASSIGN=true; else CAN_ASSIGN=false; fi
  assign_role "$ROLE_USAGES_READER" "Cognitive Services Usages Reader (subscription)" "$SUB_SCOPE"
else
  log "  Cognitive Services Usages Reader (subscription): skipped. It is the only change outside"
  log "  $RESOURCE_GROUP, so it needs --with-usages-reader. Without it the pre-provision quota"
  log "  check run by CD cannot read usage and reports quota as unknown."
fi

if [ "${#PENDING_OWNER_COMMANDS[@]}" -gt 0 ]; then
  log ""
  log "Ask an Owner of $RESOURCE_GROUP to run:"
  for c in "${PENDING_OWNER_COMMANDS[@]}"; do
    log "  $c"
  done
fi

# ---------------------------------------------------------------------------------------
if [ "$SKIP_GITHUB" = true ]; then
  step "GitHub environment: skipped (--skip-github)"
  exit 0
fi

step "GitHub environment $ENV_NAME in $REPO"
run gh api --method PUT "repos/${REPO}/environments/${ENV_NAME}" \
  -F "deployment_branch_policy[protected_branches]=false" \
  -F "deployment_branch_policy[custom_branch_policies]=true" > /dev/null
log "Environment $ENV_NAME uses custom deployment branch policies."

HAS_MAIN_POLICY=""
if [ "$DRY_RUN" = false ]; then
  HAS_MAIN_POLICY=$(gh api "repos/${REPO}/environments/${ENV_NAME}/deployment-branch-policies" \
    --jq '.branch_policies[] | select(.name == "main" and (.type // "branch") == "branch") | .id' \
    2> /dev/null || true)
fi
if [ -n "$HAS_MAIN_POLICY" ]; then
  log "Deployment branch policy 'main' already present."
else
  run gh api --method POST "repos/${REPO}/environments/${ENV_NAME}/deployment-branch-policies" \
    -f name=main -f type=branch > /dev/null
  log "Deployment branch policy: main only."
fi

set_variable() {
  local name="$1" value="$2"
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] gh variable set %s --env %s --repo %s --body <value>\n' "$name" "$ENV_NAME" "$REPO"
  else
    gh variable set "$name" --env "$ENV_NAME" --repo "$REPO" --body "$value" > /dev/null
    log "  $name set."
  fi
}

step "GitHub environment variables"
set_variable AZURE_CLIENT_ID "$APP_ID"
set_variable AZURE_TENANT_ID "$TENANT_ID"
set_variable AZURE_SUBSCRIPTION_ID "$SUBSCRIPTION_ID"
set_variable JR_CI_PRINCIPAL_ID "$SP_ID"

AZD_VALUES=""
if command -v azd > /dev/null 2>&1; then
  AZD_VALUES=$(azd env get-values -e "$ENV_NAME" 2> /dev/null || true)
fi
ROLE_FLAG_SET=false
if [ -z "$AZD_VALUES" ]; then
  log "  No local azd environment '$ENV_NAME'; only identity variables were set."
  log "  deploy.yml falls back to the schema defaults for the rest."
else
  # Reads KEY="value" lines; only allowlisted, non-secret names are copied.
  ALLOWED_NAMES=" $(printf '%s' "$AZD_VARIABLES" | tr -s '[:space:]' ' ') "
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    key="${line%%=*}"
    case "$ALLOWED_NAMES" in
      *" $key "*) ;;
      *) continue ;;
    esac
    value="${line#*=}"
    value="${value#\"}"
    value="${value%\"}"
    [ -z "$value" ] && continue
    set_variable "$key" "$value"
    if [ "$key" = "JR_DEPLOY_ROLE_ASSIGNMENTS" ]; then ROLE_FLAG_SET=true; fi
  done <<< "$AZD_VALUES"
fi
if [ "$ROLE_FLAG_SET" = false ]; then
  set_variable JR_DEPLOY_ROLE_ASSIGNMENTS false
fi

step "Done"
log "Pipeline identity: $APP_NAME (appId $APP_ID, object id $SP_ID)."
log "Federated subject: $FIC_SUBJECT"
if [ "${#PENDING_OWNER_COMMANDS[@]}" -gt 0 ]; then
  log "Role assignments are pending an Owner (see above); keep JR_DEPLOY_ROLE_ASSIGNMENTS=false until then."
fi
