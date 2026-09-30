# App settings contract (dev)

Set by provisioning from outputs (FR-031); never edited by hand. `kv:` = Key Vault reference through the app identity. Names match `docs/deployment/00-conventions.md`, doc 04 section 4, doc 22 section 5.2 and 001.

## ca-jr-web

| Setting | Value |
|---|---|
| `AZURE_CLIENT_ID` | `id-jr-web` client id |
| `APP_URL`, `NEXT_PUBLIC_APP_URL` | `https://ca-jr-web.<defaultDomain>` (read at runtime) |
| `INTERNAL_API_URL` | `https://ca-jr-api.internal.<defaultDomain>` |
| `API_AUDIENCE` | `api://jr-api-dev` (web requests tokens for it) |
| `AUTH_SESSION_SECRET` | kv:`auth-session-secret` |
| `DEMO_LOGIN_ENABLED` | `true` |
| `ENTRA_CLIENT_ID` | `jr-web-dev` app id |
| `ENTRA_TENANT_ID` | `organizations` |
| `ENTRA_REDIRECT_URI` | `https://ca-jr-web.<defaultDomain>/api/auth/callback/azure-ad` |
| `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` | `id-jr-web` client id (federated credential, no secret) |
| `EXTERNAL_ID_*` | never set (External ID and Google sign-in removed; Entra ID serves all users) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTEL_SERVICE_NAME=jr-web`, `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=dev` | telemetry |
| `NODE_ENV` | `production` |

## ca-jr-api

| Group | Settings |
|---|---|
| Identity | `AZURE_CLIENT_ID` (`id-jr-api`), `AZURE_TENANT_ID`, `APP_ENV=dev` |
| Caller trust (001) | `API_AUDIENCE=api://jr-api-dev`, `API_TRUSTED_CALLER_OIDS=<id-jr-web oid>,<JR_OPERATOR_OIDS>` |
| Tenancy and runs (001) | `SELLER_ALLOWLIST`, `DEMO_LOGIN_ENABLED`, `RUN_GLOBAL_CONCURRENCY=2`, `RUN_STREAM_MAX_SECONDS=200`, `RUN_REGISTRY=memory` |
| Endpoints | `AZURE_AI_ENDPOINT`, `AZURE_OPENAI_ENDPOINT`, `AZURE_AI_PROJECT_ENDPOINT`, `AZURE_CONTENT_SAFETY_ENDPOINT` (= AI endpoint), `AZURE_VISION_ENDPOINT` |
| Voice brief (015) | `VOICE_BRIEF_ENABLED` (`true`), `AZURE_SPEECH_ENDPOINT` (AI endpoint, or `spch-jr-*` with `JR_DEPLOY_SPEECH_DEDICATED`), `SPEECH_API_VERSION` (`2025-10-15`), `SPEECH_LOCATION_LABEL`, `AZURE_COSMOS_VOICE_CONTAINER` (`voice_briefs`) |
| Deployments | `AOAI_DEPLOYMENT_CHAT=chat`, `AOAI_DEPLOYMENT_VISION_JUDGE=vision-judge`, `AOAI_DEPLOYMENT_CHAT_FALLBACK=chat-fallback`, `AOAI_DEPLOYMENT_KB_MODEL=kb-model`, `AOAI_DEPLOYMENT_EMBED=embed` |
| Effort | `CHAT_REASONING_EFFORT=xhigh`, `JUDGE_REASONING_EFFORT=high`, `FALLBACK_REASONING_EFFORT=high`, `GUARDIAN_FIRST_PASS_DEPLOYMENT=chat`, `JUDGE_BORDERLINE_MARGIN=8`, `CAMPAIGN_AGENT_TIMEOUT_SECONDS=60` (006) |
| Image engines | `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT=gpt-image-2`, `IMAGE_MODELS_ALLOWED_UMKM=gpt-image-2,gpt-image-2.5-flare,FLUX.2-pro` (the single allowlist, filtered to enabled), `IMAGE_MODEL_FALLBACK_ORDER` (filtered), `IMAGE_ALLOW_PREVIEW_MODELS=false`, `IMAGE_AUTO_FALLBACK=true`, `IMAGE_DEPLOYMENTS` (JSON), `IMAGE_ENDPOINTS` (JSON), `IMAGE_RATE_LIMITS_RPM` |
| Safety | `GUARDRAIL_POLICY=jr-guardrail`, `CONTENT_SAFETY_BLOCKLISTS=jr-id-terms,jr-brand-banned` |
| Search | `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_INDEX=assets-idx`, `AZURE_SEARCH_KNOWLEDGE_BASE=kb-umkm-playbook`, `AZURE_SEARCH_KNOWLEDGE_SOURCE=ks-playbooks`, `AZURE_SEARCH_API_VERSION=2026-04-01` |
| Data | `AZURE_COSMOS_ENDPOINT`, `AZURE_COSMOS_DATABASE=jr`, `AZURE_COSMOS_EVENTS_CONTAINER=events`, `AZURE_STORAGE_BLOB_ENDPOINT`, `STORAGE_CONTAINERS=originals,library,assets,brandkits,playbooks,raw-generations,cutouts` |
| MCP | `MCP_SERVER_URL=https://ca-jr-mcp.<defaultDomain>/mcp`, `MCP_API_KEY`=kv:`mcp-api-key` |
| Telemetry | `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTEL_SERVICE_NAME=jr-api`, `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=dev`, `ENABLE_INSTRUMENTATION=true`, `ENABLE_SENSITIVE_DATA=true`, `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental` |

## ca-jr-mcp

| Setting | Value |
|---|---|
| `AZURE_CLIENT_ID` | `id-jr-mcp` client id |
| `MCP_API_KEYS` | kv:`mcp-api-key` (comma list during rotation) |
| `MCP_REQUIRE_API_KEY` | `true` |
| `MCP_ALLOWED_HOSTS` | `ca-jr-mcp.<defaultDomain>` |
| `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_INDEX=assets-idx` | search |
| `AZURE_STORAGE_BLOB_ENDPOINT`, `STORAGE_ASSETS_CONTAINER=assets`, `STORAGE_LIBRARY_CONTAINER=library`, `STORAGE_CUTOUTS_CONTAINER=cutouts` | storage |
| `AZURE_COSMOS_ENDPOINT`, `AZURE_COSMOS_DATABASE=jr`, `AZURE_COSMOS_CONTAINER=assets` | data |
| `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTEL_SERVICE_NAME=jr-mcp`, `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=dev` | telemetry |

## azd outputs (for `azd env get-values`, no secrets)

`AZURE_RESOURCE_GROUP`, `AZURE_TENANT_ID`, `AZURE_CONTAINER_REGISTRY_ENDPOINT`, `AZURE_CONTAINER_REGISTRY_NAME`, `AZURE_CONTAINER_ENVIRONMENT_NAME`, `AZURE_CONTAINER_ENVIRONMENT_DEFAULT_DOMAIN`, `AZURE_AI_ACCOUNT_NAME`, `AZURE_AI_ENDPOINT`, `AZURE_OPENAI_ENDPOINT`, `AZURE_AI_PROJECT_ENDPOINT`, `AZURE_AI_PROJECT_ID`, `AZURE_VISION_ACCOUNT_NAME`, `AZURE_VISION_ENDPOINT`, `AZURE_SEARCH_ENDPOINT`, `AZURE_SEARCH_NAME`, `AZURE_COSMOS_ENDPOINT`, `AZURE_STORAGE_BLOB_ENDPOINT`, `AZURE_STORAGE_ACCOUNT_NAME`, `AZURE_KEY_VAULT_ENDPOINT`, `AZURE_KEY_VAULT_NAME`, `APPLICATIONINSIGHTS_CONNECTION_STRING`, `SERVICE_WEB_URI`, `SERVICE_API_URI` (internal), `SERVICE_MCP_URI`, `AZURE_{WEB,API,MCP}_IDENTITY_CLIENT_ID`, `AZURE_WEB_IDENTITY_PRINCIPAL_ID`, `JR_API_APP_ID`, `JR_WEB_APP_CLIENT_ID`, `API_AUDIENCE`, all `IMAGE_*` values, the three effort values.
