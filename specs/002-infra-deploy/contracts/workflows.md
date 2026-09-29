# Workflow contract

## ci.yml (pull_request, push to main; no Azure)

| Job | Owner | Content |
|---|---|---|
| `frontend` | 001 | install, typecheck, lint, build, seller bundle check, i18n check, MCP schema lint, em dash check |
| `api` | 001 | uv sync, ruff, pytest contract, tenancy, runs, credits, queue |
| `mcp` | 002 | uv sync, ruff, pytest `services/mcp/tests` (API key middleware, empty tool list, no `anyOf`) |
| `infra` | 002 | bicep build, lint, build-params; shellcheck; hadolint (3 Dockerfiles); actionlint; `check_conventions.py`; pytest `infra/hooks/tests` |
| `workflow-guard` | 002 | no `azure/login` or `id-token: write` outside `deploy.yml` |
| `ci-gate` | 002 | `if: always()`, needs all; the only required status check |

Permissions: `contents: read`. No secrets, no `vars` holding Azure ids.

## deploy.yml (push to main, workflow_dispatch)

- Inputs (dispatch): `services` (`changed` default, `all`, `web`, `api`, `mcp`, comma list), `provision` (bool, default false), `skip_e2e` (bool, default false).
- `permissions: {id-token: write, contents: read}`; `environment: dev`; `concurrency: {group: jr-dev-deploy, cancel-in-progress: false}`.
- Provision runs when paths `infra/**`, `azure.yaml`, `infra/hooks/**` changed or `provision=true`; preview goes to the job summary first.
- Deploys only changed or selected services with `JR_IMAGE_TAG=${{ github.sha }}`.
- Runs `bunx playwright test --project=dev` with `E2E_BASE_URL=<SERVICE_WEB_URI>`, `E2E_MAX_IMAGE_RUNS=1`, `retries=0` for image specs; uploads `playwright-dev-report`.
- Job summary fields: trigger, commit, services deployed, image tags, provisioned (yes/no), web URL, e2e result, image runs used (0 or 1), note that api redeploys drop in-flight runs.

## GitHub environment `dev`

Deployment branches: `main` only. Variables only (list in [environment.schema.json](environment.schema.json) plus `AZURE_CLIENT_ID`); no secrets.
