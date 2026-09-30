#!/bin/sh
# azd preprovision hook: preflight checks (infra/hooks/jrhooks/preprovision.py).
set -eu
cd "$(dirname "$0")/../.."
exec uv run --quiet --project infra/hooks python -m jrhooks.preprovision "$@"
