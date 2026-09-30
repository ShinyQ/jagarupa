#!/bin/sh
# azd postprovision hook: data-plane steps, extension steps, seeding, summary.
set -eu
cd "$(dirname "$0")/../.."
exec uv run --quiet --project infra/hooks python -m jrhooks.postprovision "$@"
