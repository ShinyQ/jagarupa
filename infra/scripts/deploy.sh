#!/usr/bin/env bash
# Provision the full MII Template Dashboard stack via Bicep (subscription scope).
# Creates the resource group and all resources defined in infra/bicep/main.bicep.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BICEP_DIR="$(cd "$SCRIPT_DIR/../bicep" && pwd)"
DEPLOY_LOCATION="${DEPLOY_LOCATION:-indonesiacentral}"
DEPLOYMENT_NAME="${DEPLOYMENT_NAME:-mii-dashboard-$(date +%Y%m%d%H%M%S)}"
MODE="${1:-create}" # create | validate | what-if

command -v az >/dev/null || { echo "az CLI not found" >&2; exit 1; }
az account show >/dev/null 2>&1 || az login

case "$MODE" in
  validate)
    az deployment sub validate \
      --location "$DEPLOY_LOCATION" \
      --template-file "$BICEP_DIR/main.bicep" \
      --parameters "$BICEP_DIR/main.bicepparam"
    ;;
  what-if)
    az deployment sub what-if \
      --location "$DEPLOY_LOCATION" \
      --template-file "$BICEP_DIR/main.bicep" \
      --parameters "$BICEP_DIR/main.bicepparam"
    ;;
  create)
    az deployment sub create \
      --name "$DEPLOYMENT_NAME" \
      --location "$DEPLOY_LOCATION" \
      --template-file "$BICEP_DIR/main.bicep" \
      --parameters "$BICEP_DIR/main.bicepparam"
    ;;
  *)
    echo "Usage: $0 [create|validate|what-if]" >&2
    exit 1
    ;;
esac
