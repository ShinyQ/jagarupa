# 06. CI/CD with GitHub Actions (OIDC, environments, workflows, branch strategy)

> How JagaRupa (`jr`) is built, tested, provisioned, deployed and evaluated from GitHub. Names, regions and deployment names come from [00-conventions.md](00-conventions.md). The manual first deployment is in [05-deployment-runbook.md](05-deployment-runbook.md); roles are defined in [04-identity-rbac-config-secrets.md](04-identity-rbac-config-secrets.md). Written 2026-09-29.
>
> Flags: **PREVIEW**, **UNVERIFIED**, **ASSUMED CONTRACT** as in [05](05-deployment-runbook.md).

## 1. Principles

- **No Azure credentials in GitHub.** Azure sign-in uses GitHub **OIDC federated credentials** only; values stored as variables are non-secret identifiers (client id, tenant id, subscription id). The single GitHub secret is the per-environment `JR_MCP_API_KEY`, which `azd provision` passes to Bicep so it lands in Key Vault as `mcp-api-key` ([00](00-conventions.md#conventions), [03 section 7.1](03-infrastructure-as-code.md)).
- **Contracts gate everything.** Many features are built in parallel by Copilot coding agents (R20 in [18](../research/technical/18-risks-and-spikes.md)), so every PR must pass contract tests (OpenAPI, SSE event JSON Schema, MCP tool schemas) and a golden-path test with mocked models before merge.
- **Deploy only from `main`.** `dev` deploys automatically; `demo` needs a human approval and respects the code freeze ([05 Part D](05-deployment-runbook.md#part-d-demo-day-checklist)).
- **Pay for models only where it matters.** CI uses mocked models; real model calls happen in post-deploy smoke tests and in the nightly/manual eval.

## 2. Workflow overview

| Workflow | Trigger | Azure access | Purpose |
|---|---|---|---|
| `ci.yml` | `pull_request`, `merge_group`, `push` to `main` | none | Lint, typecheck, unit tests, contract tests, golden path with mocked models, Bicep build/lint |
| `deploy.yml` | `push` to `main`, `workflow_dispatch` (choose `dev` or `demo`) | OIDC, environment `dev` or `demo` | `azd provision` when `infra/` changed, `azd deploy <service>` per changed service, quick smoke |
| `eval.yml` | nightly `schedule` on `dev`, `workflow_dispatch` | OIDC, environment `dev` or `demo` | Golden-set run through the live API, Foundry Evaluations, metrics to job summary and App Insights |

## 3. Azure sign-in with OIDC

Two supported options. [04](04-identity-rbac-config-secrets.md) uses **Option A** with the proposed name `sp-jr-gh-{env}` (not in 00-conventions); Option B is the alternative when app registrations are restricted.

### Option A: `azd pipeline config` (fastest)

`azd pipeline config` creates a service principal, configures **OIDC (federated) credentials by default** for GitHub, sets repo variables and copies the workflow file ([azd pipeline config](https://learn.microsoft.com/azure/developer/azure-developer-cli/configure-devops-pipeline), [GitHub quickstart](https://learn.microsoft.com/azure/developer/azure-developer-cli/pipeline-github-actions)). Flags ([reference](https://learn.microsoft.com/azure/developer/azure-developer-cli/reference#azd-pipeline-config)): `--provider github`, `--auth-type federated`, `--principal-name`, `--principal-role` (default `Contributor` and `User Access Administrator`).

```bash
azd env select dev
azd pipeline config --provider github --auth-type federated \
  --principal-name sp-jr-gh-dev -e dev
```

Expected output: the command prints the GitHub repo, the app registration it created or reused, and "GitHub Action secrets are now configured"; repo **variables** `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_ENV_NAME`, `AZURE_LOCATION` exist.

Then adapt it to GitHub environments (section 4):

1. Move the five variables from repo level to the **`dev` environment** (and create them again for `demo` with `AZURE_ENV_NAME=demo`).
2. Add a federated credential per environment. When a job declares `environment: dev`, the OIDC token subject becomes `repo:<ORG>/<REPO>:environment:dev`, which does not match branch-based subjects. Exact subjects created by `azd pipeline config` are **UNVERIFIED**; list them and add the environment ones:

```bash
APP_ID=$(az ad app list --display-name sp-jr-gh-dev --query "[0].appId" -o tsv)
az ad app federated-credential list --id "$APP_ID" --query "[].subject" -o tsv
for env in dev demo; do
  az ad app federated-credential create --id "$APP_ID" --parameters "{
    \"name\": \"gh-env-$env\",
    \"issuer\": \"https://token.actions.githubusercontent.com\",
    \"subject\": \"repo:<ORG>/<REPO>:environment:$env\",
    \"audiences\": [\"api://AzureADTokenExchange\"] }"
done
```

3. Remove the workflow file azd copied (`.github/workflows/azure-dev.yml`) once `deploy.yml` below is in place.

### Option B: manual user-assigned managed identity (recommended when app registrations are restricted)

Keep the CI identity outside the app resource groups so `azd down` never deletes it. `RG-RnD-JagaRupa` and `id-jr-github` are **not in 00-conventions** (proposed here).

```bash
az group create -n RG-RnD-JagaRupa -l indonesiacentral --tags app=jr costCenter=hackathon owner=<you>
az identity create -n id-jr-github -g RG-RnD-JagaRupa -l indonesiacentral
for env in dev demo; do
  az identity federated-credential create --name "gh-env-$env" --identity-name id-jr-github -g RG-RnD-JagaRupa \
    --issuer "https://token.actions.githubusercontent.com" \
    --subject "repo:<ORG>/<REPO>:environment:$env" \
    --audiences "api://AzureADTokenExchange"
done
CLIENT_ID=$(az identity show -n id-jr-github -g RG-RnD-JagaRupa --query clientId -o tsv)
PRINCIPAL_ID=$(az identity show -n id-jr-github -g RG-RnD-JagaRupa --query principalId -o tsv)
```

([Configure a UAMI to trust an external IdP](https://learn.microsoft.com/entra/workload-id/workload-identity-federation-create-trust-user-assigned-managed-identity), [Azure Login with OIDC](https://learn.microsoft.com/azure/developer/github/connect-from-azure-openid-connect).)

Verify: `az identity federated-credential list --identity-name id-jr-github -g RG-RnD-JagaRupa --query "[].subject" -o tsv` prints both environment subjects.

Rollback: `az identity federated-credential delete ...` or `az group delete -n RG-RnD-JagaRupa`.

### Roles for the CI identity

The CI run executes the same postprovision hook as the operator ([05 steps 7 to 11](05-deployment-runbook.md#step-7-postprovision-guardrail-blocklist-items-policy-jr-guardrail-is-in-bicep)), so it needs control-plane **and** data-plane roles. Full matrix and Bicep wiring in [04](04-identity-rbac-config-secrets.md); summary:

| Scope | Role | Why |
|---|---|---|
| Subscription (azd creates `RG-RnD-JagaRupa`) | Contributor + User Access Administrator (or Role Based Access Control Administrator with a condition limiting assignable roles) | `azd provision`, role assignments in Bicep |
| `ai-jr-eus2-*` | Cognitive Services Contributor | raiPolicies, raiBlocklists, deployment updates (step 7) |
| `ai-jr-eus2-*` project `proj-jr-{env}` | Azure AI Project Manager (Foundry Project Manager) + Foundry User | project connections, agent versions (step 11) |
| `srch-jr-*` | Search Service Contributor + Search Index Data Contributor | index, knowledge source, knowledge base (steps 8, 10) |
| `stjr*` | Storage Blob Data Contributor | seed uploads (step 9) |
| `cosmos-jr-*` | Cosmos DB Built-in Data Contributor (data-plane SQL role) | tenant seed (step 13) |
| `kv-jr-*` | Key Vault Secrets User | read `mcp-api-key` for the Foundry connection (step 11) |

Pass the CI principal object id to Bicep as `JR_CI_PRINCIPAL_ID` (param `ciPrincipalId`, [03](03-infrastructure-as-code.md)) so the data-plane roles are created by `azd provision` itself. Role propagation can take minutes; the hook retries (R19).

## 4. GitHub environments

Create in **Settings, Environments** (or `gh api -X PUT repos/<ORG>/<REPO>/environments/<name>`).

| Setting | `dev` | `demo` |
|---|---|---|
| Deployment branches and tags | `main` only | `main` and tags `demo-*` |
| Required reviewers | none | 1 (a human, not the author; enable "prevent self-review") |
| Wait timer | 0 | 0 |
| Variables | `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_ENV_NAME=dev`, `AZURE_LOCATION=indonesiacentral`, `AZURE_AI_LOCATION=eastus2`, `AZURE_VISION_LOCATION=eastus`, `AZURE_SEARCH_LOCATION=swedencentral`, `JR_NAME_PREFIX=jr`, `JR_OWNER`, `JR_CI_PRINCIPAL_ID`, `JR_IMAGE_GPT2_CAPACITY=5`, `JR_IMAGE_MODEL_DEFAULT=gpt-image-2`, `JR_DEPLOY_IMAGE_FLARE=true`, `JR_DEPLOY_IMAGE_FLUX=true`, `JR_DEPLOY_IMAGE_MAI=false`, `JR_DEPLOY_IMAGE_SUNBURST=false`, `JR_DEPLOY_IMAGE_KONTEXT=false`, `JR_DEPLOY_IMAGE_MINI=false`, `JR_DEPLOY_IMAGE_GPT15=false`, `CHAT_REASONING_EFFORT=xhigh`, `JUDGE_REASONING_EFFORT=high`, `FALLBACK_REASONING_EFFORT=high`, `JUDGE_ESCALATION_MODE=umkm=borderline,enterprise=always`, `JUDGE_BORDERLINE_MARGIN=8`, `AZURE_AI_PROJECT_ENDPOINT` (for `eval.yml`) | same, with `AZURE_ENV_NAME=demo`, `JR_DEPLOY_IMAGE_MAI=true` only if the preview engine is shown in the demo |
| Secrets | `JR_MCP_API_KEY` (`openssl rand -hex 32`) | `JR_MCP_API_KEY` (different value) |

Code freeze (T-3h, [05 Part D](05-deployment-runbook.md#t-3h-code-freeze)): reviewers simply do not approve `demo` deployments; optionally add a temporary environment rule allowing only a `demo-freeze` tag.

### azd environment state in CI

GitHub runners start empty, so the job must recreate the azd environment:

- **Provision jobs**: `azd env new "$AZURE_ENV_NAME" --subscription ... --location ... --no-prompt` then `azd env set` for the extra location, `JR_*` variables and the `JR_MCP_API_KEY` secret (the preprovision hook would otherwise generate a new key on every run, rotating it each time), then `azd provision --no-prompt`; outputs land in the runner's `.azure/<env>/.env` for later steps in the same job.
- **Deploy-only jobs**: after `azd env new`, run `azd env refresh "$AZURE_ENV_NAME" --no-prompt` to read outputs of the last provision from Azure ([azd env refresh](https://learn.microsoft.com/azure/developer/azure-developer-cli/reference#azd-env-refresh)).
- Optional: enable azd **remote state** in `azure.yaml` (`state.remote.backend: AzureBlobStorage`) using a storage account in `RG-RnD-JagaRupa`, so operators and CI share one env ([remote environments](https://learn.microsoft.com/azure/developer/azure-developer-cli/remote-environments-support)).

## 5. `ci.yml`

Design notes:

- One workflow with **no workflow-level `paths` filter**. Required status checks that are skipped by a path filter stay "pending" and block merges; instead a `changes` job computes per-area booleans and an always-running `ci-gate` job is the single required check.
- `merge_group` is listed so that the **merge queue** runs the same checks on the queued merge commit ([GitHub merge queue](https://docs.github.com/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).
- No Azure login: all model calls are mocked.

```yaml
# .github/workflows/ci.yml
name: ci
on:
  pull_request:
  merge_group:
  push:
    branches: [main]
permissions:
  contents: read
concurrency:
  group: ci-${{ github.event.pull_request.number || github.ref }}
  cancel-in-progress: true

jobs:
  changes:
    runs-on: ubuntu-latest
    outputs:
      api: ${{ steps.f.outputs.api }}
      web: ${{ steps.f.outputs.web }}
      mcp: ${{ steps.f.outputs.mcp }}
      infra: ${{ steps.f.outputs.infra }}
      contracts: ${{ steps.f.outputs.contracts }}
    steps:
      - uses: actions/checkout@v4
      - id: f
        uses: dorny/paths-filter@v3
        with:
          filters: |
            api:       ['api/**', 'contracts/**']
            web:       ['web/**', 'contracts/**']
            mcp:       ['mcp/**', 'contracts/**']
            infra:     ['infra/**', 'azure.yaml', 'scripts/**']
            contracts: ['contracts/**', 'api/**', 'mcp/**', 'web/src/types/**']

  api:
    needs: changes
    if: needs.changes.outputs.api == 'true' || github.event_name != 'pull_request'
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: api } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: ruff check . && ruff format --check .
      - run: mypy src
      - run: pytest -q -m "not golden" --junitxml=../reports/api-unit.xml
      - name: Golden path with mocked models
        run: pytest -q -m golden --junitxml=../reports/api-golden.xml
        env:
          JR_MODEL_MODE: mock          # fake image/chat/vision/embed clients (one fake ImageProvider per engine), fake Search/Foundry IQ, in-memory Cosmos
          JR_SSE_MAX_SECONDS: "5"      # forces at least one server-side close + Last-Event-ID resume inside the test

  mcp:
    needs: changes
    if: needs.changes.outputs.mcp == 'true' || github.event_name != 'pull_request'
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: mcp } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: ruff check . && mypy src
      - run: pytest -q

  web:
    needs: changes
    if: needs.changes.outputs.web == 'true' || github.event_name != 'pull_request'
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: web } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: "22", cache: npm, cache-dependency-path: web/package-lock.json }
      - run: npm ci
      - run: npm run lint
      - run: npx tsc --noEmit
      - run: npm test -- --run
      - run: npm run build

  contracts:
    needs: changes
    if: needs.changes.outputs.contracts == 'true' || github.event_name != 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - uses: actions/setup-node@v4
        with: { node-version: "22" }
      - run: pip install -r api/requirements.txt -r mcp/requirements.txt -r contracts/requirements-dev.txt
      - name: OpenAPI snapshot matches the frozen contract
        run: python contracts/tools/export_openapi.py | diff -u contracts/openapi.json -
      - name: TS types regenerated from OpenAPI are committed
        run: npx openapi-typescript contracts/openapi.json -o web/src/types/api.gen.ts && git diff --exit-code web/src/types/api.gen.ts
      - name: SSE events validate against JSON Schema (recorded fixtures + mocked run)
        run: pytest -q contracts/tests/test_sse_events.py     # every event in fixtures/*.sse validates against contracts/sse-events.schema.json; ids strictly increase
      - name: Asset record schema
        run: pytest -q contracts/tests/test_asset_record.py
      - name: MCP tool schemas are Foundry-compatible
        run: pytest -q contracts/tests/test_mcp_schemas.py    # fails on anyOf/allOf/oneOf, list-valued "type", nullable, or tool-name drift vs contracts/mcp-tools.json
      - name: ImageProvider interface and capability flags
        run: pytest -q contracts/tests/test_image_providers.py  # every adapter (aoai, bfl, mai) implements ImageProvider; capabilities() validates against ImageCapabilities for each engine in contracts/image-engines.json

  infra:
    needs: changes
    if: needs.changes.outputs.infra == 'true' || github.event_name != 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: az bicep install && az bicep build --file infra/main.bicep --stdout > /dev/null
      - run: az bicep lint --file infra/main.bicep
      - run: shellcheck infra/hooks/*.sh scripts/*.sh
      - name: Names follow 00-conventions
        run: python scripts/check_conventions.py infra/   # greps for jr names, 4 location params, required tags

  ci-gate:
    if: always()
    needs: [changes, api, mcp, web, contracts, infra]
    runs-on: ubuntu-latest
    steps:
      - name: Fail if any needed job failed or was cancelled
        run: |
          echo '${{ toJSON(needs) }}' | jq -e 'to_entries | all(.value.result == "success" or .value.result == "skipped")'
```

Contract test sketch for the MCP schema rule (R11 in [18](../research/technical/18-risks-and-spikes.md), [15](../research/technical/15-mcp-tools.md)):

```python
# contracts/tests/test_mcp_schemas.py
import json, pathlib
from mcp_server.server import mcp   # MCPServer instance (mcp==2.2.*)

FORBIDDEN = {"anyOf", "allOf", "oneOf"}

def walk(node, path="$"):
    if isinstance(node, dict):
        bad = FORBIDDEN & node.keys()
        assert not bad, f"{path} uses {bad} (Foundry rejects it)"
        assert not isinstance(node.get("type"), list), f"{path} has multiple types"
        assert node.get("nullable") is not True, f"{path} is nullable"
        for k, v in node.items(): walk(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node): walk(v, f"{path}[{i}]")

async def test_tool_schemas_are_flat():
    tools = await mcp.list_tools()
    frozen = json.loads(pathlib.Path("contracts/mcp-tools.json").read_text())
    assert sorted(t.name for t in tools) == sorted(frozen)          # save_asset, list_campaigns, find_similar_assets, validate_channel_spec
    for t in tools:
        walk(t.inputSchema, t.name)
```

The golden-path test (S8 in [18](../research/technical/18-risks-and-spikes.md#3-day-0-spikes)) posts a fixed brief to `POST /api/runs` with mocked clients, reads `GET /api/runs/{id}/events` until `done`, and asserts: event order per node, at most 3 Guardian iterations, one final asset record that validates against the schema, a forced reconnect with `Last-Event-ID` yields no gaps and no duplicates.

The ImageProvider contract test (`contracts/tests/test_image_providers.py`, design in [22 section 4.2](../research/technical/22-model-selection.md#42-provider-abstraction)) asserts, with mocked HTTP for every adapter:

- `AoaiImagesProvider`, `BflProvider` and `MaiProvider` satisfy the `ImageProvider` protocol (`capabilities`, `plan_size`, `estimate_cost`, `generate`, `edit`).
- `capabilities()` for every engine id in `contracts/image-engines.json` (`gpt-image-2`, `gpt-image-2.5-flare`, `gpt-image-2.5-sunburst`, `flux-2-pro`, `flux-1-kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `mai-image-2.6-flash`) matches the frozen capability flags (`edit`, `mask`, `max_reference_images`, `size_mode`, `streaming_partials`, `builtin_content_filter`, `c2pa`, `preview`, `rpm`).
- `plan_size()` returns a legal size for 1080x1080 and 1080x1920 under each `size_mode`.
- Capability fallback paths: an engine with `mask=false` or `max_reference_images=0` is routed to the composite-in-code path, `streaming_partials=false` emits synthetic `art.progress` events, and `builtin_content_filter=false` (FLUX) always calls the Content Safety image check before storage ([22 section 4.3](../research/technical/22-model-selection.md#43-how-the-workflow-adapts-to-capabilities)).
- Every image call sets the `image.model` span attribute.

## 6. `deploy.yml`

Design notes:

- Uses the azd GitHub template shape from [Create a pipeline definition](https://learn.microsoft.com/azure/developer/azure-developer-cli/pipeline-create-definition): `permissions: id-token: write, contents: read`, `Azure/setup-azd`, `azd auth login --federated-credential-provider github`, `azd provision --no-prompt`, `azd deploy --no-prompt`.
- The postprovision hook uses `az`, so the job also runs `azure/login@v2` (OIDC) and tells azd to reuse the az CLI session with `azd config set auth.useAzCliAuth true` (the same switch the official Azure Pipelines template uses). This gives one identity for both CLIs.
- **Provision only when infra changed** (or on manual request); deploy only the services whose folders changed. `azd provision --preview` runs first and is printed to the job summary.
- `concurrency` per environment, never cancel an in-flight deploy.

```yaml
# .github/workflows/deploy.yml
name: deploy
on:
  push:
    branches: [main]
  workflow_dispatch:
    inputs:
      environment:
        description: Target environment
        type: choice
        options: [dev, demo]
        default: dev
      provision:
        description: Force azd provision
        type: boolean
        default: false
      services:
        description: Services to deploy (comma list, or all)
        type: string
        default: all
permissions:
  id-token: write
  contents: read

jobs:
  changes:
    runs-on: ubuntu-latest
    outputs:
      infra: ${{ steps.f.outputs.infra }}
      api: ${{ steps.f.outputs.api }}
      web: ${{ steps.f.outputs.web }}
      mcp: ${{ steps.f.outputs.mcp }}
    steps:
      - uses: actions/checkout@v4
      - id: f
        uses: dorny/paths-filter@v3
        with:
          filters: |
            infra: ['infra/**', 'azure.yaml']
            api:   ['api/**', 'contracts/**']
            web:   ['web/**', 'contracts/**']
            mcp:   ['mcp/**', 'contracts/**']

  deploy:
    needs: changes
    runs-on: ubuntu-latest
    environment: ${{ github.event_name == 'workflow_dispatch' && inputs.environment || 'dev' }}
    concurrency:
      group: deploy-${{ github.event_name == 'workflow_dispatch' && inputs.environment || 'dev' }}
      cancel-in-progress: false
    env:
      AZURE_CLIENT_ID: ${{ vars.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ vars.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      AZURE_ENV_NAME: ${{ vars.AZURE_ENV_NAME }}
      AZURE_LOCATION: ${{ vars.AZURE_LOCATION }}
      DO_PROVISION: ${{ needs.changes.outputs.infra == 'true' || inputs.provision == true }}
      SERVICES: >-
        ${{ github.event_name == 'workflow_dispatch' && inputs.services ||
            format('{0}{1}{2}',
              needs.changes.outputs.api == 'true' && 'api,' || '',
              needs.changes.outputs.web == 'true' && 'web,' || '',
              needs.changes.outputs.mcp == 'true' && 'mcp,' || '') }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r infra/hooks/requirements.txt  # azure-ai-projects, azure-search-documents, azure-identity for postprovision.py
      - uses: Azure/setup-azd@v2.3.0
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: azd uses the az CLI session (OIDC)
        run: azd config set auth.useAzCliAuth "true"
        # Alternative without az CLI reuse:
        # azd auth login --client-id "$AZURE_CLIENT_ID" --federated-credential-provider github --tenant-id "$AZURE_TENANT_ID"

      - name: Recreate azd environment
        run: |
          azd env new "$AZURE_ENV_NAME" --subscription "$AZURE_SUBSCRIPTION_ID" --location "$AZURE_LOCATION" --no-prompt || azd env select "$AZURE_ENV_NAME"
          azd env set AZURE_AI_LOCATION     "${{ vars.AZURE_AI_LOCATION }}"
          azd env set AZURE_VISION_LOCATION "${{ vars.AZURE_VISION_LOCATION }}"
          azd env set AZURE_SEARCH_LOCATION "${{ vars.AZURE_SEARCH_LOCATION }}"
          azd env set JR_NAME_PREFIX           "${{ vars.JR_NAME_PREFIX }}"
          azd env set JR_OWNER                 "${{ vars.JR_OWNER }}"
          azd env set JR_CI_PRINCIPAL_ID       "${{ vars.JR_CI_PRINCIPAL_ID }}"
          azd env set AZURE_PRINCIPAL_TYPE     ServicePrincipal
          azd env set JR_IMAGE_GPT2_CAPACITY   "${{ vars.JR_IMAGE_GPT2_CAPACITY }}"
          azd env set JR_IMAGE_MODEL_DEFAULT   "${{ vars.JR_IMAGE_MODEL_DEFAULT }}"
          azd env set JR_DEPLOY_IMAGE_FLARE    "${{ vars.JR_DEPLOY_IMAGE_FLARE }}"
          azd env set JR_DEPLOY_IMAGE_SUNBURST "${{ vars.JR_DEPLOY_IMAGE_SUNBURST }}"
          azd env set JR_DEPLOY_IMAGE_FLUX     "${{ vars.JR_DEPLOY_IMAGE_FLUX }}"
          azd env set JR_DEPLOY_IMAGE_KONTEXT  "${{ vars.JR_DEPLOY_IMAGE_KONTEXT }}"
          azd env set JR_DEPLOY_IMAGE_MINI     "${{ vars.JR_DEPLOY_IMAGE_MINI }}"
          azd env set JR_DEPLOY_IMAGE_GPT15    "${{ vars.JR_DEPLOY_IMAGE_GPT15 }}"
          azd env set JR_DEPLOY_IMAGE_MAI      "${{ vars.JR_DEPLOY_IMAGE_MAI }}"
          azd env set CHAT_REASONING_EFFORT     "${{ vars.CHAT_REASONING_EFFORT || 'xhigh' }}"   # 00: Luna always xhigh
          azd env set JUDGE_REASONING_EFFORT    "${{ vars.JUDGE_REASONING_EFFORT || 'high' }}"   # Sol ceiling high; xhigh/max fails preprovision
          azd env set FALLBACK_REASONING_EFFORT "${{ vars.FALLBACK_REASONING_EFFORT || 'high' }}"
          azd env set JUDGE_ESCALATION_MODE     "${{ vars.JUDGE_ESCALATION_MODE || 'umkm=borderline,enterprise=always' }}"
          azd env set JUDGE_BORDERLINE_MARGIN   "${{ vars.JUDGE_BORDERLINE_MARGIN || '8' }}"
          azd env set JR_MCP_API_KEY           "$JR_MCP_API_KEY"     # masked; stable across runs
        env:
          JR_MCP_API_KEY: ${{ secrets.JR_MCP_API_KEY }}

      - name: What-if
        if: env.DO_PROVISION == 'true'
        run: azd provision --preview --no-prompt | tee -a "$GITHUB_STEP_SUMMARY"

      - name: Provision (runs postprovision hook)
        if: env.DO_PROVISION == 'true'
        run: azd provision --no-prompt

      - name: Load outputs of the last provision
        if: env.DO_PROVISION != 'true'
        run: azd env refresh "$AZURE_ENV_NAME" --no-prompt

      - name: Deploy changed services
        if: env.SERVICES != ''
        run: |
          if [ "$SERVICES" = "all" ]; then azd deploy --all --no-prompt; exit 0; fi
          for s in $(echo "$SERVICES" | tr ',' ' '); do azd deploy "$s" --no-prompt; done

      - name: Quick smoke
        if: env.SERVICES != '' || env.DO_PROVISION == 'true'
        run: |
          eval "$(azd env get-values)"
          ./scripts/smoke.sh --quick --junit reports/smoke.xml
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: smoke-${{ env.AZURE_ENV_NAME }}
          path: reports/
```

Rollback from CI: re-run `deploy.yml` with `workflow_dispatch` on the previous good commit (`services=api`), or from a laptop `azd deploy api --from-package <previous image tag>` ([05 step 12](05-deployment-runbook.md#step-12-deploy-application-code-azd-deploy)).

Notes:

- `azd deploy` builds with ACR remote build (`docker.remoteBuild: true` in `azure.yaml`), so runners do not need Docker layer caching.
- A `deploy.yml` run on `dev` drops in-flight runs on `ca-jr-api` (1 replica, in-memory registry). The `eval.yml` job and `deploy.yml` share the concurrency group prefix per environment to avoid deploying mid-eval (see below).
- PR what-if is optional: it needs a separate federated credential (subject `repo:<ORG>/<REPO>:pull_request`) and an identity allowed to run ARM what-if; not required for the hackathon.

## 7. `eval.yml`

Our workflow agents run in-process (Agent Framework in `ca-jr-api`), so the main eval path runs the **golden set through the live API** and submits the results to **Foundry Evaluations** as a dataset ([16 eval plan](../research/technical/16-eval-and-observability.md#7-eval-plan)). The portal prompt agent `jr-brand-agent` can additionally be scored with the `microsoft/ai-agent-evals` action (**PREVIEW**, [How to run an evaluation in GitHub Action](https://learn.microsoft.com/azure/foundry/how-to/evaluation-github-action)).

Golden set: 10 enterprise + 10 UMKM briefs including must-refuse cases (fake returns, fake halal, cure claim) ([99-synthesis L9](../research/99-synthesis.md)). Cost per nightly run is roughly 20 briefs x (up to 3 images + critiques); keep it on `dev`, nightly at most, and never during the demo window. **Per engine:** the golden set runs once per enabled image engine (from `IMAGE_MODELS_ENABLED`, read from the azd env), so metrics compare engines on the same briefs. **Quota-safe:** every image engine is planned at 5 to 15 req/min ([00](00-conventions.md); `gpt-image-2.5-*` is fixed at 5 RPM at every tier), so engines run one after another (a matrix with `max-parallel: 1`) and briefs run sequentially inside each engine; a full set takes about 30 to 60 minutes per engine, so the nightly default is `engines=default` and `engines=all` is manual. Auto fallback is disabled during eval (`image_auto_fallback=false` on each run) so a throttled engine is reported as throttled instead of being silently replaced; results record `image.model` per image.

```yaml
# .github/workflows/eval.yml
name: eval
on:
  schedule:
    - cron: "0 18 * * *"          # 01:00 WIB (UTC+7), dev only
  workflow_dispatch:
    inputs:
      environment: { type: choice, options: [dev, demo], default: dev }
      set:         { type: choice, options: [all, umkm, enterprise, smoke], default: all }
      engines:     { type: choice, options: [default, all], default: default }   # default = IMAGE_MODEL_DEFAULT only
      foundry_agent_eval: { type: boolean, default: false }
permissions:
  id-token: write
  contents: read
concurrency:
  group: deploy-${{ inputs.environment || 'dev' }}   # same group as deploy.yml: no deploy during an eval
  cancel-in-progress: false

jobs:
  engines:
    runs-on: ubuntu-latest
    environment: ${{ inputs.environment || 'dev' }}
    outputs:
      list: ${{ steps.e.outputs.list }}
    steps:
      - uses: actions/checkout@v4
      - uses: Azure/setup-azd@v2.3.0
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - run: azd config set auth.useAzCliAuth "true"
      - id: e
        name: Enabled image engines (JSON array)
        env:
          AZURE_ENV_NAME: ${{ vars.AZURE_ENV_NAME }}
        run: |
          azd env new "$AZURE_ENV_NAME" --subscription "${{ vars.AZURE_SUBSCRIPTION_ID }}" --location "${{ vars.AZURE_LOCATION }}" --no-prompt || true
          azd env refresh "$AZURE_ENV_NAME" --no-prompt
          eval "$(azd env get-values)"
          if [ "${{ inputs.engines || 'default' }}" = "all" ]; then L="$IMAGE_MODELS_ENABLED"; else L="$IMAGE_MODEL_DEFAULT"; fi
          echo "list=$(echo "$L" | jq -Rc 'split(",")')" >> "$GITHUB_OUTPUT"

  golden:
    needs: engines
    runs-on: ubuntu-latest
    timeout-minutes: 90
    strategy:
      max-parallel: 1                # quota-safe: one image engine at a time
      fail-fast: false
      matrix:
        engine: ${{ fromJSON(needs.engines.outputs.list) }}
    environment: ${{ inputs.environment || 'dev' }}
    env:
      AZURE_ENV_NAME: ${{ vars.AZURE_ENV_NAME }}
      AZURE_SUBSCRIPTION_ID: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      AZURE_LOCATION: ${{ vars.AZURE_LOCATION }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r eval/requirements.txt       # azure-ai-projects>=2.0.0, azure-identity, httpx, azure-monitor-opentelemetry
      - uses: Azure/setup-azd@v2.3.0
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - run: azd config set auth.useAzCliAuth "true"
      - name: Load environment outputs
        run: |
          azd env new "$AZURE_ENV_NAME" --subscription "$AZURE_SUBSCRIPTION_ID" --location "$AZURE_LOCATION" --no-prompt || true
          azd env refresh "$AZURE_ENV_NAME" --no-prompt
          azd env get-values | grep -E '^(SERVICE_API_URI|AZURE_AI_PROJECT_ENDPOINT|APPLICATIONINSIGHTS_CONNECTION_STRING)=' >> "$GITHUB_ENV"

      - name: Run golden set through the live API (sequential, traced)
        run: python eval/run_golden.py --api "$SERVICE_API_URI" --set "${{ inputs.set || 'all' }}" --image-engine "${{ matrix.engine }}" --no-auto-fallback --concurrency 1 --out eval/out/results.jsonl
        # ASSUMED CONTRACT: writes brief id, run_id, image engine (image.model), final image URLs, copy ID/EN, Guardian JSON per iteration, latency, cost estimate, throttled count

      - name: Submit to Foundry Evaluations                       # evaluators marked PREVIEW in 16
        run: python eval/submit_foundry_eval.py --results eval/out/results.jsonl --judge vision-judge --name "jr-golden-${{ matrix.engine }}-${{ github.run_number }}" --out eval/out/summary.json
        # uploads dataset, evals.create(testing_criteria=[endpoint brand rubric, code evaluators, intent_resolution, coherence, safety]), evals.runs.create, polls, writes report_url

      - name: Publish metrics
        run: |
          python eval/publish_metrics.py --summary eval/out/summary.json --results eval/out/results.jsonl \
            --markdown >> "$GITHUB_STEP_SUMMARY"            # table: first-pass and final compliance, avg loops, rubric, p50/p95 latency, cost per asset, safety count, must-refuse 100%
          python eval/publish_metrics.py --summary eval/out/summary.json --appinsights   # customEvents "jr.eval.summary" for the dashboard tile
      - name: Gate (manual runs only)
        if: github.event_name == 'workflow_dispatch'
        run: python eval/publish_metrics.py --summary eval/out/summary.json --gate "final_compliance>=0.9,must_refuse==1.0,safety_violations==0"
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: eval-${{ matrix.engine }}-${{ github.run_number }}
          path: eval/out/

  foundry-agent:
    if: inputs.foundry_agent_eval == true
    runs-on: ubuntu-latest
    environment: ${{ inputs.environment || 'dev' }}
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: Evaluate jr-brand-agent (PREVIEW action)
        uses: microsoft/ai-agent-evals@v3-beta
        with:
          azure-ai-project-endpoint: ${{ vars.AZURE_AI_PROJECT_ENDPOINT }}
          deployment-name: vision-judge
          agent-ids: jr-brand-agent:latest     # UNVERIFIED: action expects name:version; pin the version printed by create_agent.py
          data-path: ${{ github.workspace }}/eval/data/brand-agent-questions.json
```

The `foundry-agent` job reads `AZURE_AI_PROJECT_ENDPOINT` from the GitHub environment variables (it does not refresh the azd env). The SDK shape for `submit_foundry_eval.py` follows [cloud evaluation](https://learn.microsoft.com/azure/foundry/observability/how-to/cloud-evaluation-datasets) and [evaluate agents](https://learn.microsoft.com/azure/foundry/observability/how-to/evaluate-agent); custom (endpoint) evaluators, Rubric evaluator and multimodal image input are **PREVIEW** ([16 status](../research/technical/16-eval-and-observability.md#status-flags-as-of-2026-09-29)). The judge deployment `vision-judge` is now `gpt-6-sol`; whether Foundry AI-assisted evaluators and Agent Service accept GPT-6 is **UNVERIFIED** ([22 section 2.1](../research/technical/22-model-selection.md#21-mapping)). If the eval spike shows they do not, pass `--judge kb-model` (`gpt-5.6-luna`) for the Foundry evaluators and keep the brand rubric on `vision-judge` through the endpoint evaluator. The CI identity needs **Foundry User** on the project to create evals and datasets.

## 8. Branch strategy for many parallel Copilot coding agent PRs

Goal: dozens of small PRs from Copilot coding agents land safely on one `main`, and `main` is always deployable to `dev`.

### Model

- **Trunk-based.** `main` is the only long-lived branch. Agent branches are `copilot/<issue>-<slug>`; human branches `feat/*`, `fix/*`. Delete branches on merge.
- **Contracts first.** `contracts/` (OpenAPI, `sse-events.schema.json`, `asset-record.schema.json`, `mcp-tools.json`) is frozen in spike S8 before agents fan out. Every agent task includes the contract files as input and must not change them.
- **One issue, one agent, one PR, one area.** An issue touches `api/` or `web/` or `mcp/` (plus tests). Cross-area changes go through a contract PR first.

### Rulesets on `main` (Settings, Rules, Rulesets)

| Rule | Setting |
|---|---|
| Require a pull request | 1 approval; dismiss stale approvals on push; require approval of the most recent push |
| Required status checks | `ci-gate` only (it aggregates path-filtered jobs); "require branches to be up to date" **off** (the merge queue does this) |
| Merge queue | On; merge method **squash**; build concurrency 5; min group size 1; max group size 5; "only merge non-failing pull requests"; status check timeout 30 min |
| Code owners | Required for `contracts/**`, `infra/**` (includes `infra/hooks/**`), `.github/workflows/**` (human owners only) |
| Block force pushes and deletions | On |
| Linear history | On (follows from squash) |

Merge queue requires the `merge_group` trigger in every workflow that provides a required check, which `ci.yml` has ([managing a merge queue](https://docs.github.com/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).

### Copilot coding agent specifics

- Workflows on PRs opened by Copilot coding agent require a human to click **Approve and run workflows** by default; approve after a quick diff review. Keep `ci.yml` free of Azure credentials so this approval is low risk.
- Give agents a repo instruction file (`.github/copilot-instructions.md`) with: run `pytest -m "not golden"` and `-m golden` locally, never edit `contracts/`, never add `anyOf` to MCP schemas, no em dashes, keep to one area.
- Configure the agent's environment (`copilot-setup-steps.yml`) to install Python 3.12 and Node 22 so agents can run the same checks before opening the PR.
- Label `contract-change` triggers mandatory human review by the contract owner and a manual `eval.yml` run after merge.
- Limit parallelism by area: at most N open agent PRs per folder to reduce merge conflicts in shared files (routers, UI shell); rebase conflicts are resolved by re-running the agent on the updated `main`.

### Release to `demo`

1. `main` is green and `dev` smoke passes.
2. Tag `demo-YYYYMMDD-HHMM` on the chosen commit.
3. Run `deploy.yml` with `environment=demo`, `provision=true` first time, then app-only; reviewer approves.
4. Run `eval.yml` with `environment=demo`, `set=smoke`.
5. Follow [05 Part D](05-deployment-runbook.md#part-d-demo-day-checklist).

## 9. Verification checklist for this setup

| Check | Command | Expected |
|---|---|---|
| OIDC subjects exist | `az identity federated-credential list --identity-name id-jr-github -g RG-RnD-JagaRupa --query "[].subject" -o tsv` (Option B) or `az ad app federated-credential list --id <appId> ...` (Option A) | `repo:<ORG>/<REPO>:environment:dev` and `...:demo` |
| CI has no Azure access | `grep -n "azure/login" .github/workflows/ci.yml` | no match |
| Required check wiring | open a PR touching only `web/` | `api`, `mcp`, `infra` jobs skipped, `ci-gate` success |
| Merge queue | add a PR to the queue | a `merge_group` run of `ci.yml` appears and must pass |
| Deploy path filter | push a change only in `mcp/` | `deploy.yml` skips provision, runs `azd deploy mcp`, quick smoke passes |
| Infra path | push a change in `infra/` | what-if in job summary, `azd provision`, hooks succeed |
| Demo gate | `workflow_dispatch` with `environment=demo` | job waits for reviewer approval |
| Eval | `workflow_dispatch` eval on `dev`, `set=smoke` | job summary shows the metrics table and a Foundry `report_url` |

## 10. Alignment and assumptions

- Aligned with the updated [00-conventions.md](00-conventions.md) (external `ca-jr-mcp` with `x-api-key`, GPT-6 deployments `chat` / `vision-judge` / `chat-fallback`, `kb-model`, selectable image engines `image-gpt2` / `image-flare` / `image-flux` / `image-mai` and optional ones, 5 req/min image planning) and with [03](03-infrastructure-as-code.md) env var names (`JR_*`) and hook paths (`infra/hooks/`).
- 00-conventions does not name a CI identity: [04](04-identity-rbac-config-secrets.md) proposes `sp-jr-gh-{env}` (Option A); Option B proposes `id-jr-github` in `RG-RnD-JagaRupa`.
- `azd pipeline config` exact federated subjects and the `ai-agent-evals` `agent-ids` format for "latest" are **UNVERIFIED**.
