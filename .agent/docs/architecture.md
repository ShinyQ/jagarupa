# Architecture & System Topology

Last updated: 2026-09-30

JagaRupa keeps the template's strict separation: the browser talks only to the Next.js web app, and the web app talks to an internal FastAPI api on the user's behalf. Feature 001 adds tenancy from the token, the shared run lifecycle, credits, a fair queue and frozen contracts.

## 1. Runtime Topology

```mermaid
graph TD
    Browser[Browser / installed PWA]

    subgraph Web["Next.js 16 (web + BFF)"]
        UI["Seller surface /app\n(RSC, next-intl)"]
        SA["Server Actions\nlib/actions/{auth,tenancy,runs,credits,preferences}"]
        BFF["Route Handlers\napp/api/v1/runs/[id]/events, auth/*, health"]
        IF["internalFetch\ncaller token + X-JR-* headers"]
    end

    subgraph Api["FastAPI (internal ingress)"]
        CA["get_caller\nverify Entra token"]
        TC["TenantContext\nmembership re-check"]
        RUNS["runs: service, event store, SSE, recovery"]
        CR["credits ledger"]
        Q["weighted fair queue"]
        G1["G1 input gate"]
    end

    Cosmos[(Cosmos DB jr)]
    Blob[(Blob Storage)]

    Browser --> UI
    Browser -->|EventSource| BFF
    UI --> SA
    SA --> IF
    BFF --> IF
    IF --> CA --> TC
    TC --> RUNS
    RUNS --> G1
    RUNS --> CR
    RUNS --> Q
    RUNS --> Cosmos
    CR --> Cosmos
    TC --> Cosmos
    TC -.tenant path helper.-> Blob
```

Target hosting (feature 002): Azure Container Apps `ca-jr-web` (external) and `ca-jr-api` (internal ingress, max 1 replica because the run registry, queue and live fan-out are in-process). Data stores live in Indonesia Central.

## 2. Transport and Identity

- **Server Actions are the default** for page data and mutations. Route Handlers exist only where a URL is required: the run SSE proxy, Entra start/callback, demo sign-in, logout and `app/api/v1/health`.
- **`internalFetch`** (`lib/api-client/internal-fetch.ts`, server-only) is the single path to the api. It rejects absolute URLs, drops inbound `Authorization`, `X-JR-*`, `X-User-*` and `X-Tenant-*` headers, and builds fresh ones from the signed `jr_session` cookie:
  - `Authorization: Bearer <token>`: Entra access token of the web identity for `${API_AUDIENCE}/.default` (`DefaultAzureCredential`, cached in `caller-token.ts`).
  - `X-JR-User-Id`, `X-JR-Tenant-Id` (when the session has an active tenant), `X-JR-Demo` (`0` or `1`), `X-Request-Id`.
  - It also enforces the demo write policy before any request leaves the web tier.
- **`proxyToBackend()`** (`lib/bff/proxy.ts`) wraps `internalFetch` for Route Handlers: auth check, timeout, error envelope, and a `stream` mode that passes SSE through unbuffered and forwards `Last-Event-ID` (header or `?lastEventId=`).
- **Api side**: `get_caller` (`app/core/caller_auth.py`) verifies the token signature (JWKS), issuer, audience and trusted `oid` (`API_TRUSTED_CALLER_OIDS`) before parsing the `X-JR-*` headers. `get_tenant_context` (`app/tenancy/context.py`) then loads the tenant and membership on every request, so removal or suspension takes effect immediately.

## 3. Tenancy

- Tenant identity comes only from the verified session. Request bodies, query strings, browser headers and tool args never carry it, and event payloads sent to clients never include it.
- Tenants are single-seller: one `owner` membership per person, no tenant switch, no members screen. Permissions come from roles (`owner`: `runs.start`, `runs.cancel`, `settings.update`).
- Cosmos partition keys start at `/tenantId` (hierarchical `/tenantId,/id` for `runs`, `usage_ledger`, `audit`); `events` is keyed by `/runId` and read only after the run's ownership check.
- Blob paths are `<container>/<tenantId>/<relative>` via `app/tenancy/blob_paths.py`; read SAS is per blob, user delegation, at most 15 minutes.
- The seller layout (`app/(seller)/app/layout.tsx`) resolves the tenant context once per render and redirects to `/login` (`UNAUTHENTICATED`) or `/no-access` (`NO_ACCESS`, `TENANT_FORBIDDEN`). `proxy.ts` is only an optimistic cookie-presence gate for `/app`.

## 4. Run Lifecycle

```mermaid
sequenceDiagram
    participant UI as Seller UI
    participant SA as Server Action
    participant API as FastAPI
    participant Q as Fair queue
    participant EV as Event store (Cosmos events)

    UI->>SA: startSelfTestRun()
    SA->>API: POST /api/v1/runs
    API->>API: permission, G1 gate, queue check, reserve credits
    API->>EV: run.accepted (seq 1)
    API-->>SA: 202 {runId}
    API->>Q: wait for slot (status.waiting_quota with position)
    Q-->>API: slot granted
    API->>EV: run.started, run.progress ...
    API->>API: settle or refund credits
    API->>EV: exactly one terminal event
```

- **Admission order**: `TenantContext`, permission, G1 input gate (fail closed), queue placement check, credit reservation, run document `queued`, `run.accepted`. The call returns `202 {runId}` immediately; a background task waits for a fair-queue slot and runs the kind.
- **States**: `queued`, `running`, `succeeded`, `failed`, `blocked`, `cancelled`. Terminal events: `run.succeeded`, `run.failed`, `run.cancelled`, `guardrail.blocked`.
- **Event store**: each event is persisted before delivery with `seq = last + 1` under a per-run lock; the document id `<runId>:<seq>` makes duplicates impossible. TTL 7 days. Envelope fields `v, id, runId, seq, type, ts, data` (frozen in `contracts/events/run-event.v1.schema.json`).
- **SSE** (`app/runs/sse.py`): ownership check first (404 for other tenants, 410 `RUN_HISTORY_EXPIRED` after TTL), replay of stored events with `seq > Last-Event-ID`, then live tail, ping every 15 s, `retry: 1000`, close after the terminal event or after `RUN_STREAM_MAX_SECONDS` (200 s, under the 240 s ingress cap). The BFF proxy allows 210 s.
- **Client**: `lib/hooks/use-run-events.ts` uses `EventSource`, dedupes by `seq`, and after a hard failure reopens with `?lastEventId=<lastSeq>` with backoff.
- **Restart recovery** (`app/runs/recovery.py`): on startup, runs left `queued` or `running` are refunded and failed with `SYSTEM_RESTART` plus a terminal event, so open streams end cleanly.
- **Cancel**: `POST /api/v1/runs/{id}/cancel` (`RUN_NOT_CANCELLABLE` once ended); refunds when cancelled before start.

## 5. Credits, Queue and Guardrails

- **Credits** (`app/credits/`): balance doc `{available, reserved}` updated with ETag `If-Match` and a per-tenant lock, plus append-only entries (grant, reserve, settle, refund, adjust). `available` never goes negative; `INSUFFICIENT_CREDITS` carries `{available, required}`. Prices per run kind and plan grants come from `services/api/config/platform.yaml`.
- **Weighted fair queue** (`app/queue/fair_queue.py`): virtual-time WFQ across tenants with `RUN_GLOBAL_CONCURRENCY` global slots, per-plan `weight`, `maxActiveRuns` and `maxQueuedRuns` (`QUEUE_FULL`). Waiting runs get their position via `status.waiting_quota`.
- **G1 input gate** (`app/guardrails/input_gate.py`): protocol called at admission before any credit is reserved. The default gate allows and records its decision; a block returns 422 `INPUT_BLOCKED` (audited as `g1.blocked`), and gate errors or timeouts fail closed with `G1_UNAVAILABLE`.

## 6. Demo Policy

Demo login (on unless `DEMO_LOGIN_ENABLED` is `false` or `0`) signs in `u-demo` bound to `t-umkm-busari`. The allowlist is enforced in the web (`lib/demo/demo.config.ts`, checked by `internalFetch`) and mirrored in the api (`DEMO_WRITE_ALLOWLIST` in `app/tenancy/context.py`): reads plus `POST /api/v1/runs`, `POST /api/v1/runs/{id}/cancel`, `POST /api/v1/audit/demo-refusal`. Other writes fail with 403 `DEMO_READ_ONLY`; the web reports refusals to the audit endpoint and the api audits its own refusals. The api also rejects demo callers whose user or tenant is not the demo pair.

## 7. Contracts and CI

Frozen contracts live in `contracts/` (OpenAPI snapshot, run event schema v1 with examples, MCP schemas). CI checks them on every PR without Azure; see [development.md](development.md) and `contracts/README.md`.

## 8. Smart Asset Library (feature 003)

```
Phone -> Server Action createLibraryBatch -> api POST /library/batches (caps, hash dedupe)
      -> XHR PUT per file -> BFF app/api/v1/library/batches/[batchId]/files/[assetId] (stream) -> api PUT (Blob originals)
      -> Server Action commitLibraryBatch -> run kind library_ingest (0 credits, fair queue, SSE events)
```

- Ingest is one Agent Framework workflow per run: `prepare` fans out to one executor per asset (normalize, Content Safety screen before any model call, code metrics, `chat` verbalization with `chat-fallback`, Vision image vector, `embed` text vector, rembg cutout for product and packaging, quality and retake tips, dedupe), fans in to `cluster` (SKU products), then `index` (push to `assets-idx`, `kind: library`) and `finalize`. Each asset emits `library.asset_processed`; batch steps emit `run.progress` (`library.*`).
- Records in Cosmos `assets` are the source of truth; index writes follow inline and fall back to `indexState: stale`, repaired by the in-process `LibraryReconciler` (60 s) or `scripts/reindex_library.py`.
- Every search, filter and similarity query is built by `LibrarySearchQuery(ctx)`, which always injects `tenantId eq '<id>' and kind eq 'library'`. Images are shown only through 15 minute per-blob read links, never for quarantined or deleted assets.
- Composition-eligible (for 004, 006, 011): `status ready`, primary, safety `pass`, consent `not_applicable` or `granted` (`LibraryService.find_similar(..., composition_eligible=True)`).
- Rules as data in `services/api/config/library.yaml` (caps, categories, quality weights and bands, tips, thresholds, concurrency, segmenter).

## 9. Auto Brand Kit (feature 004)

```
Setup screen -> Server Action startBrandKitRun -> api POST /runs {kind: brand_kit} (0 credits, 1 active, 5 per 24 h)
      -> workflow prepare -> [logo_clean | palette | photo_analyst] -> kit_synthesizer -> kit_validator -> render
      -> draft (Cosmos brands) filled live: brandkit.section_ready events -> kit card refetches via Server Action
Seller edits (PATCH draft, If-Match) -> confirm -> immutable brand_kit_version n + brandbook.{id,en}.md (Blob brandkits)
Later features -> BrandService.resolve(ctx, version=None) -> Resolved Brand {profile, rubric, rules_packs}
```

- Exactly two logical model calls per kit (photo analysis, kit synthesis) on `chat` (Luna, `CHAT_REASONING_EFFORT`) with one repair retry and fallback to `chat-fallback`; strict structured outputs reference colors only by candidate index or derived key and fonts and presets only by enum, so hex values, fonts and LUT numbers are decided in code (`app/brand/validator.py`). The logo is cleaned in code (003 segmenter) and never sent to an image model.
- Palette, contrast and LUT math are shared modules for 006: `app/brand/color.py` (CIEDE2000, WCAG), `app/brand/lut.py` (recipe to 17 point LUT, grain, vignette, sharpen).
- The UMKM rubric is instantiated from `config/brand/rubric_templates/umkm-default.v1.yaml` (pass 75, loop cap 2, no tier field) with category gates and rules pack refs (`resolved: false` until 008).
- One brand per tenant (`brand_id_for(tenantId)`); versions are create-only, rollback is a new version; a `BrandReconciler` (5 min) repairs lagging pointers, stale run pointers and orphan draft folders.
- Auto-start: the first successful `library_ingest` run admits a `brand_kit` run and reports `followUpRunId` in its result.
- Regulated profile (halal certificates, PIRT/BPOM) is revised separately from kit versions, format checked from `config/brand/regulated.yaml` (advice, not legal clearance) and refused for demo sessions.

## 10. Image Engine Layer (feature 005)

```
Settings "Mesin gambar" / picker -> Server Actions (lib/actions/images) -> api /image-engines, /estimate
POST /runs {kind: image_probe | campaign (006)} -> admission: ImageService.admit (engine, estimate) -> reserve
run kind -> ImageService.render -> EngineGate (pacer, fair waiters) -> SafeProvider(adapter) -> Foundry
      -> raw + fit in raw-generations, image_generation doc, image_usage entry, image.* events -> SSE
```

- One entry point (`ImageService`); adapters are always wrapped by `SafeProvider`, so FLUX and MAI outputs never skip Content Safety.
- Pacing is in memory (single api replica); waiting emits `status.waiting_quota` with the engine id as resource.
- Fallback needs platform and run consent, is sticky and always visible (`image.engine_switched`).
- Tenant settings add `imageAutoFallback`; the engine settings page `/app/settings/engines` is the single home for engine settings. Details: [ai-integration.md](ai-integration.md).

## 11. Campaign Engine and Studio (feature 006)

```
Studio (/app/studio) -> Server Actions (lib/actions/campaign) -> api /campaigns/{options,estimate,precheck}
POST /runs {kind: campaign} -> admission: brief rules, brand, product cutout, regulated display, claims precheck,
      engine + estimate + quota-aware N -> G1 (Content Safety) -> reserve -> fair queue -> 202
job: Agent Framework graph per run (brief > brand_knowledge > references > art_director > image > composite > pick
      > refine_final > guardian (loop, cap 2) > copywriter > composer > final_gate > save) -> events -> SSE BFF
POST /runs/{id}/pick resolves the in-process pick gate; /runs/{id}/campaign detail; candidate read links (15 min)
```

- Campaign documents live in `runs` (`campaign_candidate`, `campaign_copy`, `campaign_result`, `campaign_brand_snapshot`, `campaign_replay`), preset weights in `brands` (`preset_preference`); the run doc carries a `campaign` block (profile snapshot, pick state, claim confirmations).
- Candidates are composited back in code from the 003 cutout and stored lossless under `runs/<runId>/candidates/` in the tenant's `assets` prefix.
- Feature 007 registers the Guardian and final gate hooks and adds one conditional edge `final_gate > composer` (route `composer_recompose`, at most once per run) back to `final_gate`; the Guardian report is `GET /api/v1/runs/{runId}/guardian`.
- Hooks are the extension points for 007 (Guardian, final gate), 008 (rules, playbook citations), 009 (composer), 010 (save and approval). See [agents-and-tools.md](agents-and-tools.md).
- Replays: owners pin up to 5 finished runs; `campaign_replay` runs re-emit the stored events at 0 credits within 90 s, labeled "Putar ulang".
- Demo sessions: start, cancel, pick, estimate, precheck and replay start allowed; pins and chips refused.

## 12. Rules Packs and Compliance Engine (feature 008)

```
rules_packs/*.yaml -> publish_rules_packs.py (postprovision 50-rules-packs) -> Cosmos rules_packs (+ jr-id-terms section)
PackStore (60 s publishSeq poll) -> resolve: global > category > tenant > brand (tighten-only) -> ResolvedRuleSet
RulesHookImpl: precheck (deterministic) | copy_checks (deterministic, then LLM pass) | text_checks (OCR, in_loop/final)
brand step: run_rules_snapshot rrs-<runId> + rules.resolved; admission: BLOCKER refuses, MAJOR needs a reason
```

- Rules are data: packs in `services/api/rules_packs/` (catalog `specs/008-rules-packs-compliance/contracts/pack-catalog.md`), evaluators are the only code. UMKM only, no tier layer; `_platform` partition for platform packs, tenant packs under their tenant.
- The run pins its resolved rule set at the brand-context step (`BrandContext.rules`); later publishes never change a running run. Pack versions and the fingerprint go to the run `campaign.rules` block, the audit record and every copy-rules result.
- MAJOR findings are confirmed by the owner with a reason (at run start through `majorConfirmations`, or standalone via `POST /runs/{id}/rules/confirmations`); BLOCKER never.
- Cited UMKM playbook guidance (Foundry IQ) is advisory only. Details: [backend.md](backend.md) section 7.

## MCP caller classes and internal tool hop (feature 011, infra view)

```
workflow:   api (MCP client) -> ca-jr-mcp /mcp  x-api-key (mcp-api-key) + X-JR-Tenant-Context (ES256, Key Vault key)
connection: Foundry jr-playbook-agent tool jagarupa_campaigns (approval always) -> jr-mcp -> ca-jr-mcp  x-api-key (mcp-key-t-umkm-busari)
both:       ca-jr-mcp -> POST {INTERNAL_API_URL}/internal/v1/tools/{tool}  Entra token of id-jr-mcp (API_TOOL_CALLER_OIDS)
            -> api tenant-scoped services (Search, Cosmos, Blob) -> tool output
```

- `id-jr-mcp` has no data roles (M1 to M5 removed): only `mcp-api-key` (M6), AcrPull (M7), Crypto User on `mcp-tenant-context-signer` (M8, public key) and Secrets User on each `mcp-key-<tenantId>` (M9). `id-jr-api` signs with Crypto User on the key (A13).
- Settings: mcp `MCP_TENANT_KEY_SECRETS`, `MCP_SIGNER_KEY_ID`, `INTERNAL_API_URL`, `API_AUDIENCE`, `AZURE_KEY_VAULT_ENDPOINT`; api `API_TOOL_CALLER_OIDS`, `MCP_SIGNER_KEY_ID`, `AZURE_KEY_VAULT_ENDPOINT`. `ca-jr-mcp` runs max 1 replica on `dev` (in-memory rate limits).
- Fallback: MCP unavailable means the workflow calls the same services in process (`jagarupa.mcp.fallback=true`); alerts A17 (tool list drift) and A18 (fallback burst). Details: [azure-deployment.md](azure-deployment.md), `docs/architecture/overall-flow.md` section 7.

## 12. Composer and Channel Export (feature 009)

- The channel pack catalog (`services/api/config/channel_packs.yaml`, schema `contracts/channels/channel-pack-catalog.v1.schema.json`) is the output contract: 33 UMKM placements from doc 09 in 6 groups (`channel/marketplace-id`, `channel/meta`, `channel/whatsapp`, `channel/food-delivery-id`, `channel/tiktok`, `channel/google-merchant`), CH-001 to CH-027 check metadata and the 12 open verification items. The 006 seed fields keep their values; runs snapshot `catalogVersion` and group versions in the run doc `campaign.composer` block.
- The Composer hook (registered at startup when composer storage exists) crops each channel from the single 006 master (at most 1.25x upscale, else `no_compatible_master`), grades with the brand preset (LUT, vignette, one sharpen, seeded grain after resize), typesets exact text (approved copy, brief prices, 008 disclaimers and directives, default AI label) with the vendored OFL fonts inside the effective safe zone, measures WCAG contrast on real pixels (palette pair, flat plate, footer strip), places the logo and the official halal mark (valid certificate only), encodes sRGB JPEG under the pack cap, writes IPTC `DigitalSourceType` XMP for generated pixels and reads it back. Mode A (`cutout_on_white`) is the real cutout on white with no model call and no overlays; food packs (`real_photo_only`) only orient, straighten, crop, white balance, expose and resize the real photo.
- Records: `composed_asset` and `listing_pack_export` in `jr/runs`; files under `assets/<tenantId>/runs/<runId>/composed/` and `.../exports/`. Events `composer.asset_ready` and `composer.completed`, `agent.step` phases `compose.*`.
- The listing pack (`/app/studio/runs/<id>/pack`) previews every channel with safe-zone outlines; download, ZIP and WhatsApp share (Web Share API with files, `wa.me` fallback) are offered for eligible assets (no open BLOCKER) while the approval is `pending_approval`, `changes_requested` or `approved`. There is no separate approve step (user, 2026-09-30): the seller's first download, ZIP or share records `approve_by_export` (010) with its method before any read link is requested, and the link and ZIP operations deliver only approved assets. All listing pack operations are GET (demo sessions can read); files reach the browser through 15-minute per-blob read links.
## 12. Campaign Planner (feature 014)

```
/app/planner (calendar, wizard, plan detail) -> Server Actions (lib/actions/planner) -> api /planner/*
confirm: G1 + rules pre-check per item, estimate key (006 quote, N = 1), balance covers the first item;
      no reservation, no run
PlanDispatcher (lifespan task, 60 s tick + kick on run end): due plans -> skip tenants with any active run
      -> global cap PLANNER_GLOBAL_MAX_INFLIGHT (1) -> owner membership re-check -> re-price (PLAN_ESTIMATE_CHANGED)
      -> etag claim -> CampaignKind.start_linked (normal 001/006 admission, credits reserved per item)
RunService terminal callback -> item ready | retry once (SYSTEM_RESTART, transient 005) | needs_attention | cancelled
```

- `campaign_plan` (`pl-`, items `pi-` embedded, max 24) lives in `runs`; `planner_settings` and `custom_moment` (`cm-`) in `tenants`. Plan mutations need `If-Match` (412 `PLAN_STALE`).
- Moments come from the versioned `config/moment_calendar.yaml` (schema `contracts/planner/moment-calendar.v1`): `fixed`, `monthly_window` and `configured` (Hijri and lunar dates entered per year with `verified`; never computed).
- Item runs carry the server-set `campaign.plan` link (planId, itemId, attempt, origin, calendarVersion), also in the 006 audit record; `POST /runs` never accepts it.
- Series check: code-only advice (palette CIEDE2000, L* spreads, preset match, near duplicates); never a gate.
- Ports (`app.planner.ports`) for later features: `notifications` and `approvals` (010), `style_refs` (011), `fingerprints` (007).
- Demo sessions: plans within 3 items and 1 active plan; settings and custom moments refused.

## 14. Human Approval and Audit Trail (feature 010)

- One approval request per campaign result (`jr/approvals`, `ap-<id>` derived from `cr-<id>`), created by `SaveApprovalHookImpl` (006 `save_approval` hook, registered in `app/approval/wiring.py`). Replays and results without composed assets are `not_applicable`.
- Frozen single seller-confirm state machine (`config/approval_workflow.yaml` equals `contracts/approval/approval-state-machine.v1.json`): `pending_approval` / `changes_requested` to `approved` (`approve_by_export`, method `download`, `zip` or `share`, taken only from the seller's explicit export action; workflowVersion 2, policy step `seller_export_approval`; workflowVersion 1 `seller_approve` records stay readable), `changes_requested` (seller revise with chips), `withdrawn` (withdraw or system `superseded` when a revision run's request is created). `approved` and `withdrawn` are terminal. No tier.
- Eligibility: 009 `composed_asset` with a file, a 007 final `guardian_verdict` (not `not_evaluated`) and no BLOCKER; open items are unconfirmed MAJOR findings (007 verdicts, copy findings and the 008 run rules view `RulesViews.run_rules`) and safety severity 2 without acknowledgement. Clearances go through the 008 `ConfirmationService`.
- Seal-then-commit: `approve_by_export` seals one `asset-audit-record.v1` per approved asset (brief, rules, models, engine, Guardian, confirmations, provenance, cost) through the chained `AuditService`, then commits `approved` with the etag; `recover` completes an interrupted approval on the next view.
- Effects: result `approval` mirror (read by the 009 export gate, which also requires `composed_asset.approved`), the 011 `on_decision` listener, and `library.add_approved` (`app/library/approved.py`, two `approved_campaign` entries per asset via 011 `campaign_fields`) with a persisted `libraryIndexing` flag and 3 attempts.
- Audit chain: every audit entry of every feature goes through `AuditService.append` (per-tenant lock, `seq`, `prevHash`, RFC 8785 `hash`, `retainUntil` 5 years, chain head with etag, lazy `chain.genesis`). Verification (`app/audit/verify.py`) is full (from genesis or the latest `chain.checkpoint`) or incremental. Operator scripts: `audit_genesis`, `audit_purge` (dry run by default, `purge.enabled: false` in dev), `audit_tamper_drill`.
- Web: approval panel on the Studio run page, revise sheet to `/app/studio?revisionOf=`, audit viewer under `/app/account/audit`, notification bell (5 s polling) in the seller header, PDF rendered in the browser from the JSON export.
## 14. Eval and Observability (feature 016)

- **Eval slice** `services/api/app/eval/`: golden set `services/api/evals/golden/v1/` (15 generative and 5 must-refuse UMKM briefs), dedicated platform tenant `t-jr-eval` (`EVAL_TENANT_ID`, never reachable from a seller or demo session), an in-process `EvalRunner` that drives real campaign runs through the normal admission path at background priority (one eval run at a time, yields to live runs and live image calls), an independent judge on `vision-judge` (`EVAL_JUDGE_DEPLOYMENT`), and the published `eval_summary` (`eval-summary.v1.1`) in Cosmos `tenants` partition `_platform`. Results files live in Blob `assets/platform/eval/runs/<evalRunId>/` (lifecycle delete after 365 days).
- **Gates**: PR-level offline must-refuse gate (`scripts.eval_gate_offline`, no Azure) and a post-deploy gate: the api runs the must-refuse suite for a new `CODE_VERSION` (image git SHA) and writes `eval_gate` `eg-<sha>`; `deploy.yml` waits for it with the OIDC identity (Cosmos Data Reader, row G5).
- **Telemetry standard**: registry `contracts/telemetry/telemetry-attributes.v1.yaml` (canonical `jagarupa.*`, `image.*`, `gen_ai.*`; deprecated aliases coalesced in queries until 2026-11-15; `jagarupa.tier` forbidden), span helpers `services/api/app/telemetry/` and `lib/telemetry/`, W3C `traceparent` through `internalFetch`, lint `scripts.lint_telemetry_attributes`. Eval spans carry `jagarupa.eval_run` and `jagarupa.golden_brief` and are excluded from live alerts. `ENABLE_SENSITIVE_DATA=false` in `dev` (FR-039).
- **Operator area**: `/ops` pages behind `PLATFORM_OPS_ALLOWLIST` (web session flag set only at Entra sign-in, header `X-JR-Platform-Ops: 1` only on `/api/v1/ops/*`, api re-checks its own allowlist in `app/eval/ops_guard.py`). One layout `app/(ops)/ops/layout.tsx` guards the area and renders the single shell `components/ops/ops-shell.tsx` with tabs Health (013), Eval, Labels, Studies, Calibration, Audit and Traces. Routes `/api/v1/ops/{eval,studies,calibration,traces}`; the trace view reads `log-jr-dev` by operation id (`LOG_ANALYTICS_WORKSPACE_ID`, Log Analytics Reader row A14). Public rater routes `/api/v1/study/*` (invite token, page `/rate/[token]`).
- **Alerts as data**: `infra/monitoring/alert-rules.yaml` loaded by `infra/modules/ops/alerts.bicep` (scheduled query rules on `appi-jr-dev`, `ag-jr-dev`); see `docs/deployment/08-observability-and-operations.md` section 4.1.

## 15. Brand Health Dashboard and Operator Scope (feature 013)

```mermaid
graph LR
    subgraph Web["Next.js"]
        CARD["Seller home card\n/app"]
        HP["/app/health, /app/health/rules/[ruleId]"]
        OPS["/ops/health\nroute group app/(ops)"]
        SAH["lib/actions/health"]
        SAO["lib/actions/ops-health"]
    end
    subgraph Api["FastAPI health slice"]
        BH["/api/v1/brand-health/* (8 GETs)\nTenantContext"]
        OBH["/api/v1/ops/brand-health/* (3 GETs)\nrequire_platform_ops"]
        SVC["service + reducers\nin-process cache 300 s / 900 s"]
    end
    CARD --> SAH
    HP --> SAH
    OPS --> SAO
    SAH -->|internalFetch| BH
    SAO -->|"internalFetch + X-JR-Platform-Ops: 1"| OBH
    BH --> SVC
    OBH --> SVC
    SVC --> Cosmos[("Cosmos jr: runs, usage_ledger,\napprovals, audit, tenants/_platform")]
    OPS -. OPS_WORKBOOK_URL .-> WB["wb-jr-{env} on appi-jr-{env}"]
```

- **Read only, computed on request**: the api `health` slice reads records features 001 to 011 already write with tenant-prefixed partition queries and reduces them with versioned YAML definitions (`services/api/config/{health_metrics,value_model,ops_budget}.yaml`). Results are cached in the api process (300 s per tenant and filter set, 900 s for the operator view), which is correct only because `ca-jr-api` runs a single replica. The only writes are audit entries (`health.exported`, `health.ops_viewed`, `health.ops_refused`, and the additive 008 `rules.precheck_refused`).
- **Seller scope**: the seller dashboard and home card use the normal `TenantContext`; filters (period, brand, channel, engine) live in the address; ids in drill-downs link only to pages of the same tenant. All routes are GET, so demo sessions can read them. CSV, Excel and PDF exports are built in the browser from `GET /api/v1/brand-health/export`.
- **Eval tile**: reads the 016 `eval_summary` (frozen `eval-summary.v1`) from partition `_platform` of `tenants`.
- **Operator scope**: MII operators are listed in `PLATFORM_OPS_ALLOWLIST` (app setting on `ca-jr-web` and `ca-jr-api`, not a secret; JagaRupa user ids `u-...`, checked the same way, case-insensitive, by both tiers through `lib/auth/ops.ts` and `Settings.platform_ops_ids`; shared with 016). The web sets `platformOps` in the signed session only at Entra ID sign-in (never demo), and `internalFetch` adds `X-JR-Platform-Ops: 1` only for `/api/v1/ops/*` when the flag is set; the api re-checks the user id against its own copy and answers `OPS_FORBIDDEN` otherwise. Operators need no tenant membership (an operator without a seller tenant is routed from "no access yet" to `/ops/health`). Operator routes never accept a tenant id, enumerate tenants server side and return aggregates without content fields. Views and refusals are audited in partition `_platform`.
- **Telemetry**: spans `jr.health.<section>`; App Insights feeds only the operator workbook `wb-jr-{env}` (parameters TimeRange, Tenant, Engine; doc 08 section 5), linked from `/ops/health` through `OPS_WORKBOOK_URL` (derived in Bicep, written to the azd env by post-provision step 70).

