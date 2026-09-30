# Folder Structure

Last updated: 2026-09-30

> Conventions for where code belongs (Server Action vs BFF route, single-home rule) live in
> `AGENTS.md` ("Data access convention", "Where code lives").

```text
jagarupa/
├── .agent/docs/                     # Project docs (this folder)
├── .agent/memory/                   # Session memory index (README.md + YYYY-MM-DD.md logs)
├── .github/
│   ├── agents/, prompts/            # Spec Kit agents and prompts (/speckit.*)
│   └── workflows/                   # ci.yml (PR checks, no Azure, ci-gate), deploy.yml (azd CD to dev)
├── .specify/memory/constitution.md  # JagaRupa constitution (v2.0.0, UMKM only)
├── specs/NNN-*/                     # Feature specs, plans, tasks, contracts (001 = platform foundation)
├── docs/                            # research/, architecture/, deployment/ (00-conventions.md = names source of truth)
├── contracts/                       # Frozen contracts consumed by CI
│   ├── openapi/api.snapshot.json    # generated from FastAPI, diffed in CI
│   ├── events/                      # run-event.v1.schema.json + examples/*.json
│   └── mcp/                         # MCP tool schemas (none yet; linted)
├── app/                             # App Router: pages + thin Route Handlers
│   ├── (public)/login/              # Entra ID + demo sign-in, language toggle
│   ├── (public)/no-access/          # Signed in without an active tenant
│   ├── (seller)/app/                # Seller surface: page (home), runs/, runs/[id]/, account/, settings/; layout = tenant guard
│   ├── offline/                     # PWA offline fallback
│   ├── api/auth/callback/azure-ad/  # Entra ID callback
│   ├── api/v1/auth/                 # demo/, entra/start/, logout/
│   ├── api/v1/runs/[id]/events/     # Resumable SSE proxy
│   ├── api/v1/health/               # Web liveness
│   ├── manifest.ts                  # PWA manifest
│   ├── layout.tsx                   # NextIntl provider, theme cookie, fonts
│   └── page.tsx                     # Redirects to /app
├── components/
│   ├── layout/                      # AppShell, sidebar (md+), command palette (Ctrl/Cmd+K, lazy), page container/header, theme + language toggles
│   ├── seller/                      # bottom-nav, seller-header, brand-mark, sw-register
│   ├── runs/                        # run-list, run-timeline, run-status-badge, run-kind-label, self-test-launcher
│   ├── tenancy/                     # settings-form, credit-balance
│   ├── charts/, data/               # Theme-aware chart wrappers, data-table shell + pagination (design system)
│   └── ui/                          # Design-system primitives (no app imports)
├── lib/
│   ├── actions/                     # Server Actions: auth, tenancy, runs, credits, preferences + ActionResult
│   ├── api-client/                  # internalFetch, caller-token, request-id, generated/schema.d.ts
│   ├── auth/                        # entra, require-auth, redirects, request-security
│   ├── bff/                         # proxyToBackend (json, empty, stream)
│   ├── config/                      # constants, env, backend URL
│   ├── demo/                        # Demo flag, identity, write allowlist
│   ├── hooks/                       # use-run-events (EventSource + Last-Event-ID), use-toast
│   ├── i18n/                        # next-intl request config, locale cookie, resolve-locale, formatters, error messages
│   ├── nav/                         # seller-menu
│   └── types/                       # api (error codes), session
├── messages/                        # id.json (default), en.json
├── public/                          # sw.js, icons/, images/
├── scripts/                         # check-i18n, lint-mcp-schemas (+ test, fixtures), check-no-em-dash.sh,
│                                    # check-seller-bundle, check-no-stub-todos, generate-icons
├── e2e/                             # Playwright happy path against dev (main/manual via 002)
├── azure.yaml                       # azd project (web, api, mcp on Container Apps; feature 002)
├── infra/                           # Bicep, azd hooks (jrhooks), scripts, bootstrap (see infra/README.md)
├── proxy.ts                         # Optimistic jr_session gate for /app
└── services/api/                    # FastAPI api
    ├── main.py                      # create_app, lifespan, restart recovery
    ├── app/
    │   ├── api/                     # health.py, deps.py, v1/{identity,me,tenant,engines,credits,runs,audit,schemas}.py
    │   ├── core/                    # config, caller_auth, errors, ids, telemetry
    │   ├── tenancy/                 # context, models, repository, service, allowlist, audit, blob_paths, engines
    │   ├── runs/                    # models, service, events, sse, registry, recovery, repository, kinds/
    │   ├── credits/                 # ledger, repository, pricing
    │   ├── queue/fair_queue.py
    │   ├── guardrails/input_gate.py
    │   ├── db/                      # cosmos, errors
    │   └── services.py              # composition root
    ├── config/                      # platform.yaml, image_engines.yaml
    ├── scripts/                     # export_openapi, seed_demo_tenants, sync_cosmos
    └── tests/                       # contract/, tenancy/, runs/, credits/, queue/, doubles.py, conftest.py
```

## Important Files

| Concern | File |
| --- | --- |
| Tenant guard for the seller surface | `app/(seller)/app/layout.tsx` |
| Session cookie | `lib/actions/auth/auth.repository.ts` |
| Caller headers, demo enforcement | `lib/api-client/internal-fetch.ts` |
| Demo allowlist | `lib/demo/demo.config.ts`, `services/api/app/tenancy/context.py` |
| SSE proxy and client | `app/api/v1/runs/[id]/events/route.ts`, `lib/hooks/use-run-events.ts` |
| Locale resolution | `lib/i18n/request.ts`, `lib/i18n/resolve-locale.ts` |
| Caller token verification | `services/api/app/core/caller_auth.py` |
| Run admission and execution | `services/api/app/runs/service.py` |
| Plans and prices | `services/api/config/platform.yaml` |

## Feature 003 additions

- `app/(seller)/app/library/` (grid, `upload/`, `[assetId]/`, `products/[skuId]/`), `app/api/v1/library/batches/[batchId]/files/[assetId]/route.ts` (streamed PUT proxy)
- `components/library/`, `lib/actions/library/`, `lib/library/` (downscale, hash, upload queue), `lib/hooks/use-library-upload.ts`
- `contracts/library/` (LibraryAsset v1, verbalization v1, index field set, examples)
- `services/api/app/library/`, `services/api/app/runs/kinds/library_ingest.py`, `services/api/config/library.yaml`, `services/api/seed/library/`, `services/api/scripts/{seed_demo_library,reindex_library,calibrate_library,fetch_segmenter_models}.py`
- `infra/hooks/postprovision.d/31-library-index.py` (additive index fields) and `60-seed-library.py` (demo library seed)

## Feature 004 additions

- `app/(seller)/app/brand/` (kit card, `setup/`, `review/`, `history/`, `regulated/`), `components/brand/`, `lib/actions/brand/`, `lib/brand/` (lazy `next/font/local` fonts, contrast), `public/fonts/` (10 OFL families, WOFF2)
- `contracts/brand/` (brand-kit-version, rubric, resolved-brand, photo-analysis, kit-synthesis v1 + examples); `brandkit.section_ready` in `contracts/events/`
- `services/api/app/brand/` (models, repository, storage, service, color, palette, logo, lut, rubric, validator, regulated, brandbook + templates, prompts, pipeline/, reconciler), `services/api/app/runs/kinds/brand_kit.py`, `services/api/app/api/v1/brand.py`
- `services/api/config/brand/*.yaml` (fonts, presets, registers, context pack, category and channel packs, rubric template, rule ids, banned phrases, regulated formats, tips, limits, warnings), `services/api/assets/fonts/` (static TTF + `fonts.yaml`)
- `services/api/seed/brand/`, `services/api/scripts/seed_demo_brand.py`, `infra/hooks/postprovision.d/61-seed-brand.py`

## Feature 010 additions (web)

- `app/(seller)/app/account/audit/` (record list with filters and chain verification, `[recordId]/` record view with decision history and exports); the approval panel mounts in the Studio run view and `?revisionOf=` prefills the Studio brief
- `components/approval/` (panel, open items, clearance dialog, revise sheet, excluded assets, state badge, request history), `components/audit/` (record list and dynamic grid, record detail, chain status badge, export buttons), `components/layout/notification-bell.tsx` (seller app bar)
- `lib/actions/{approval,audit,notifications}/`, `lib/types/{approval,audit}.ts`, `lib/approval/revision-chips.ts` (mirror of `services/api/config/revision_reasons.yaml`), `lib/audit/record-view.ts` (shared sections), `lib/audit/pdf.ts` (jsPDF + jspdf-autotable, loaded on demand)

## Feature 011 additions (infra)

- `infra/modules/app/keyvault-mcp.bicep` (key `mcp-tenant-context-signer`), `infra/modules/rbac/keyvault.bicep` (key-scoped assignments), A17/A18 in `infra/modules/ops/alerts.bicep`
- `infra/hooks/postprovision.d/33-campaign-index.py` (additive `assets-idx` fields, merged into `infra/data/search/assets-idx.json`), `34-mcp-tenant-keys.py` (Key Vault `mcp-key-<tenantId>`), `35-foundry-jr-mcp.py` (connection `jr-mcp` and the `jagarupa_campaigns` tool on `jr-playbook-agent`); tests in `infra/hooks/tests/test_campaign_library_steps.py`
- `infra/scripts/mcp-tenant-key.sh` (create, rotate, cleanup, list tenant keys), `infra/scripts/grant-rbac.sh --prune-mcp`
- `.github/workflows/deploy.yml` step "MCP live check (011)" runs `services/api/scripts/mcp_live_check.py`
## Feature 015 additions

- `services/api/app/voice/`, `services/api/app/api/v1/voice.py`, `services/api/config/{voice,voice_kit_channels}.yaml`, `services/api/tests/voice/`
- `contracts/voice/` (voice-brief, brief-mapping, voice-options, voice-consent, voice-config schemas, examples, audit patch)
- `app/api/v1/voice-briefs/route.ts`, `lib/actions/voice/`, `lib/hooks/use-voice-brief.ts`, `lib/voice/`, `lib/types/voice.ts`, `components/campaign/voice/`
- `infra/modules/ai/speech.bicep` (optional), `tests/demo/` (`bun test`)

## Feature 014 additions

- `app/(seller)/app/planner/` (calendar, `new/` wizard, `[planId]/`, `settings/`, `moments/`), `components/planner/`, `lib/actions/planner/`, `lib/types/planner.ts`, `lib/planner/format.ts`
- `contracts/planner/` (moment-calendar, calendar-view, campaign-plan, plan-estimate, series-check, planner-settings, custom-moment v1 + examples; `patches/` for the 010 notification and audit schemas); brief patch merged in `contracts/campaign/campaign-brief.v1.schema.json`
- `services/api/app/planner/` (see backend.md), `services/api/app/api/v1/planner.py`, `services/api/config/{moment_calendar,planner}.yaml`
- `services/api/scripts/{validate_moment_calendar,seed_demo_plan,run_planner_reminders}.py`, `infra/hooks/postprovision.d/62-seed-plan.py`
- Tests: `services/api/tests/planner/`, `tests/tenancy/test_planner_cross_tenant.py`, `tests/contract/test_{planner_contracts,brief_patch_014,notification_audit_patch_014,no_new_run_events_014,moment_calendar_data,planner_config}.py`, `tests/live/test_planner_live.py`
