#!/usr/bin/env bash
# Build the Next.js frontend (standalone) and zip-deploy it to Azure App Service.
# App settings are provisioned by Bicep; this script only ships code.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

RESOURCE_GROUP="${AZURE_RESOURCE_GROUP:-RG-MII-Dashboard-AI}"
APP_NAME="${FRONTEND_APP_NAME:-mii-dashboard-ai}"
SKIP_BUILD="${SKIP_BUILD:-false}"

command -v az >/dev/null || { echo "az CLI not found" >&2; exit 1; }
az account show >/dev/null 2>&1 || az login

if [[ "$SKIP_BUILD" != "true" ]]; then
  echo "==> Building Next.js (standalone)"
  pushd "$PROJECT_ROOT" >/dev/null
  if command -v bun >/dev/null; then bun run build; else npm run build; fi
  popd >/dev/null
fi

[[ -d "$PROJECT_ROOT/.next/standalone" ]] || {
  echo ".next/standalone not found — ensure next.config has output:'standalone'." >&2
  exit 1
}

TMP_ZIP="$(mktemp /tmp/mii_frontend_XXXXXX).zip"
echo "==> Packaging deployment zip"
( cd "$PROJECT_ROOT/.next/standalone" && zip -rq "$TMP_ZIP" . )
( cd "$PROJECT_ROOT" && zip -rq "$TMP_ZIP" public .next/static )

echo "==> Deploying to $APP_NAME ($RESOURCE_GROUP)"
az webapp deploy \
  --name "$APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --src-path "$TMP_ZIP" \
  --type zip \
  --output none

rm -f "$TMP_ZIP"
URL="$(az webapp show -n "$APP_NAME" -g "$RESOURCE_GROUP" --query defaultHostName -o tsv)"
echo "==> Frontend deployed: https://$URL"
