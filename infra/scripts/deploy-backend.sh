#!/usr/bin/env bash
# Package the FastAPI backend and zip-deploy it to Azure App Service.
# Oryx builds the Python env on the server from requirements.txt (exported from uv).
# App settings (Cosmos / OpenAI / provider) are provisioned by Bicep.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
API_ROOT="$(cd "$SCRIPT_DIR/../../services/api" && pwd)"

RESOURCE_GROUP="${AZURE_RESOURCE_GROUP:-RG-MII-Dashboard-AI}"
APP_NAME="${BACKEND_APP_NAME:-mii-dashboard-ai-be}"

command -v az >/dev/null || { echo "az CLI not found" >&2; exit 1; }
az account show >/dev/null 2>&1 || az login

echo "==> Exporting requirements.txt from uv"
pushd "$API_ROOT" >/dev/null
if command -v uv >/dev/null; then
  uv export --no-hashes --no-dev --format requirements-txt > requirements.txt
else
  echo "uv not found — provide requirements.txt manually." >&2
  [[ -f requirements.txt ]] || exit 1
fi

TMP_ZIP="$(mktemp /tmp/mii_backend_XXXXXX).zip"
echo "==> Packaging deployment zip"
# Ship source + requirements; exclude caches and local env files.
zip -rq "$TMP_ZIP" . \
  -x '*.venv*' '*/__pycache__/*' '*.ruff_cache/*' '*.env' '*.env.*' '*.pyc'
popd >/dev/null

echo "==> Deploying to $APP_NAME ($RESOURCE_GROUP)"
az webapp deploy \
  --name "$APP_NAME" \
  --resource-group "$RESOURCE_GROUP" \
  --src-path "$TMP_ZIP" \
  --type zip \
  --output none

rm -f "$TMP_ZIP"
URL="$(az webapp show -n "$APP_NAME" -g "$RESOURCE_GROUP" --query defaultHostName -o tsv)"
echo "==> Backend deployed: https://$URL"
