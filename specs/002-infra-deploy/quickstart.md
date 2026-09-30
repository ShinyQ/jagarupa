# Quickstart: validate 002 infra-deploy

Real Azure only (no mock mode). Subscription `IUR-AI-ML-9K`, RG `RG-RnD-JagaRupa`, env `dev`. Names in `docs/deployment/00-conventions.md`; settings in [contracts/app-settings.md](contracts/app-settings.md).

## Prerequisites

- `az` >= 2.60, `azd` >= 1.22.1, Bicep CLI, `uv`, `bun` 1.3.9, Node 22, Docker (or `JR_REMOTE_BUILD=true`), `gh`.
- Owner (or Contributor + RBAC Administrator) on `RG-RnD-JagaRupa`, Cognitive Services Usages Reader on the subscription, Application Developer in the tenant.
- `az login --tenant 4d237fc5-b1dd-42ef-a9e2-64887cb44b21` and `azd auth login`.
- `gpt-image-2` quota increase filed (day 0, S10).

## A. CI without Azure (US4)

```bash
bicep build infra/main.bicep --stdout >/dev/null && bicep lint infra/main.bicep
uv run --project infra/hooks pytest -q infra/hooks/tests
uv run --project infra/hooks python infra/tools/check_conventions.py
shellcheck infra/**/*.sh && hadolint Dockerfile.web services/api/Dockerfile services/mcp/Dockerfile && actionlint
```

Expected: all green. Negative checks: set `maxReplicas: 2` on `ca-jr-api` or add a `gpt-6-astra` deployment; `check_conventions.py` fails naming the rule. `grep -l azure/login .github/workflows/*.yml` lists only `deploy.yml`.

## B. Provision dev (US1, US2, SC-001 to SC-003, SC-008)

```bash
azd env new dev --subscription c0f8e8db-df85-4636-89a4-6f7f749a9791 --location indonesiacentral
azd env set AZURE_RESOURCE_GROUP RG-RnD-JagaRupa
azd env set JR_OWNER you@company && azd env set JR_SELLER_ALLOWLIST you@company
azd env set JR_OPERATOR_OIDS "$(az ad signed-in-user show --query id -o tsv)"
azd provision --preview
azd provision
```

Expected: preflight prints a pass list in under 3 minutes; provisioning creates the inventory; post-provision prints a step summary with `pass` for blocklists, index, knowledge, connections, seed (a `warn` with a named fallback is acceptable for preview steps).

Negative preflight checks (each must fail before any resource change, naming the fix):
- `azd env set JUDGE_REASONING_EFFORT xhigh` then `azd provision --preview`.
- `azd env set JR_IMAGE_GPT2_CAPACITY 500`.
- `azd env set JR_IMAGE_MODEL_DEFAULT flux-2-pro` with `JR_DEPLOY_IMAGE_FLUX=false`.

Inventory check against live state: `uv run --project infra/hooks python infra/tools/check_conventions.py --live` (resources, tags, Cosmos keys and TTL, blob containers, deployments, guardrail attachment, role assignment counts, app settings keys). Re-run `azd provision`: the preview shows no changes (SC-002).

## C. Deploy and sign in (US3, SC-004, SC-005)

```bash
azd deploy --all
azd env get-values | grep -E 'SERVICE_(WEB|MCP)_URI'
```

1. Open `SERVICE_WEB_URI`, choose demo login. Expected: Bu Sari seller home in Bahasa; start a 10 s self-test run; it succeeds.
2. `curl -sS -o /dev/null -w '%{http_code}' https://ca-jr-api.internal.<defaultDomain>/health` from your laptop: DNS failure or refused.
3. `curl -s -o /dev/null -w '%{http_code}' $SERVICE_MCP_URI/mcp` returns 401; with `-H "x-api-key: $(az keyvault secret show --vault-name <kv> -n mcp-api-key --query value -o tsv)"` it is served; `http://` is redirected or refused.
4. Sign in with Microsoft as an email in `JR_SELLER_ALLOWLIST`: your UMKM owner tenant is auto-created with the free-plan credits; a non-allowlisted account sees "no access yet".
5. Login page offers only Microsoft sign-in and demo login; no `EXTERNAL_ID_*` setting exists.
6. `az containerapp show -n ca-jr-api -g RG-RnD-JagaRupa --query "properties.template.scale"` shows min 1, max 1; app settings contain no literal secret (`secretRef` / Key Vault URLs only).

## D. Pipeline identity and CD (US5, SC-007)

```bash
./infra/bootstrap/create-pipeline-identity.sh --repo ShinyQ/jagarupa --env dev
```

Expected: `sp-jr-gh-dev` exists with federated credential subject `repo:ShinyQ/jagarupa:environment:dev`, RG-scoped roles only (plus Usages Reader), GitHub environment `dev` with variables. Then merge a trivial web change: the `deploy` run deploys only web, runs the happy path, summary shows image runs used `0` (self-test) or `1`, report artifact present. Dispatch manually with `provision=true`: the preview appears in the summary. Two quick merges: the second run waits.

## E. Observability and budget (US6, SC-009)

- After a self-test run, in `appi-jr-dev` run `traces | union requests | where cloud_RoleName in ("jr-web","jr-api") | where timestamp > ago(10m)`; spans with `jagarupa.run` appear within 5 minutes.
- Action group `ag-jr-dev`: "Test action group" sends the owner email.
- `az consumption budget show --budget-name budget-jr-dev -g RG-RnD-JagaRupa` shows the amount and 50/80/100 actual plus 100 forecast.
- Workbook `wb-jr-dev` renders its tiles.

## F. Teardown and rebuild (US7, SC-010, SC-011)

```bash
./infra/scripts/teardown.sh --env dev        # asks for confirmation
```

Expected: export folder written; no resource tagged `azd-env-name=dev`; no soft-deleted `ai-jr-*` or `kv-jr-*`; `RG-RnD-JagaRupa` still exists with its tags and pre-existing role assignments; `sp-jr-gh-dev`, `jr-api-dev`, `jr-web-dev` still exist. Then `azd provision && azd deploy --all` succeeds with the same names.

## G. Template removal

`git ls-files infra/bicep infra/scripts/deploy*.sh .github/workflows/cd.yml` returns nothing; `grep -ri "publish_profile\|azurewebsites" --include=*.md --include=*.yml .` returns nothing outside `specs/` history.
