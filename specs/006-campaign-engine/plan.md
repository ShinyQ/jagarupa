# Implementation Plan: Campaign Engine and Studio

**Branch**: `006-campaign-engine` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/006-campaign-engine/spec.md`

## Summary

Build the shared, tier-agnostic campaign engine and the Studio on both surfaces. A new `campaign` slice in the api adds run kinds `campaign` and `campaign_replay` to the 001 lifecycle. Admission (Server Action to `POST /api/v1/runs`) validates the structured brief, runs the real G1 input gate (Content Safety Prompt Shields and text analysis with blocklists `jr-id-terms` and `jr-brand-banned`, name check, rules pre-check hook), resolves brand, product readiness, engine and estimate, reserves credits and enqueues. The background job builds a new Microsoft Agent Framework `WorkflowBuilder` graph per run: `brief` (Luna `xhigh`, structured output) > `brand_knowledge` (hook: `BrandService.resolve` default, Foundry IQ in 012) > `references` (library services, logo never) > `art_director` (Luna `xhigh`, shot spec v1 validated in code, prompt rendered by code) > `image` (`ImageService.render`, capability-aware edit or generate) > `composite` (Pillow + NumPy: paste original cutout, feathered alpha, keep shadow, Reinhard edge color match) > `pick` (N quota-aware drafts, contact sheet, wait up to 10 min via an in-process pick gate, auto-pick) > `refine_final` > `guardian` (hook, verdict v1) with mutually exclusive loop edges capped by the resolved tier profile > `copywriter` (Luna `xhigh`, register presets, code checks) > `composer` hook (009) > `final_gate` hook (007) > `save` hook (010). Function middleware applies G3 (schema validation, Prompt Shields documents, delimiters) to every tool output reaching a model. Executors emit progress through `ctx.yield_output` mapped to frozen event types (`agent.step`, `candidate.ready`, `pick.requested`, `pick.received`, `guardian.finding`, `guardian.verdict`, `loop.iteration`, `copy.ready`) persisted in Cosmos `events` and streamed by the existing SSE proxy. Web: Studio brief forms (seller mobile, console desktop) with the 005 engine picker, live timeline renderers, contact sheet with reason chips, result view, replay pinning and playback. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: Api: `agent-framework-core==1.19.0` and `agent-framework-foundry==1.13.1` (pinned; `WorkflowBuilder`, `Executor`, `@handler`, `FoundryChatClient`, function middleware), existing `azure-ai-contentsafety` (Prompt Shields via REST `text:shieldPrompt`, `text:analyze`, blocklists), Pillow and NumPy (composite-back, color match), `pydantic` v2 (structured outputs, shot spec validation), `pyyaml`, `azure-cosmos`, `azure-storage-blob`, `azure-monitor-opentelemetry`, FastAPI; internal services from 003 (`LibraryService`), 004 (`BrandService`), 005 (`ImageService`). Web: `next-intl`, Radix/shadcn primitives (`Form`, `Select`, `RadioGroup`, `Switch`, `Dialog`, `ToggleGroup`), `lib/hooks/use-run-events.ts` (001), engine picker component (005), `components/ui/*`.

**Storage**: Cosmos `jr/runs` (HPK `/tenantId,/id`): run doc gains `campaign` block (brief, structured brief, profile snapshot, brand snapshot ref, pick state, loop count, outcome, result refs); new documents in the same container: `campaign_candidate`, `campaign_copy`, `campaign_result`, `campaign_replay` (durable, no TTL). `jr/brands` (HPK `/tenantId,/id`): new `preset_preference` doc per brand. `jr/events`: new types (TTL 7 days, pk `/runId`); replays copy events into `campaign_replay` docs. `jr/usage_ledger` and `jr/audit`: entries per run. Blob via the 001 path helper: candidates and composites under `assets/<tenantId>/runs/<runId>/candidates/` (enterprise `ent-<tenantId>/assets/runs/...`); raw generations stay in `raw-generations` (005); cutouts read from `cutouts` (003). Configuration YAML in `services/api/config/`: `campaign_profiles.yaml`, `brief_catalog.yaml`, `context_pack_id.yaml`, `reason_chips.yaml`, `banned_phrases_copy.yaml` (seed until 008), `channel_packs.yaml` (seed fields only).

**Testing**: PR (no Azure): pytest contract tests (event patch and examples against the merged envelope, brief, structured brief, shot spec, Guardian verdict, campaign result, replay schemas, OpenAPI snapshot, flat lint), workflow edge truth-table test (`needs_refine` versus `finished` mutually exclusive over loop and verdict combinations, runaway guard), progress-event-per-node test with stub executors (catches silently dropped `yield_output`), shot spec validator table test, composite-back pixel test (pasted region equals cutout pixels inside the eroded mask), copy checker test (banned phrases, em dash, exclamation, length), N reduction test, cross-tenant suite (options, estimate, run detail, candidates, links, pick, chips, pin, replay), i18n parity. Real Azure (`dev`): `tests/live/test_campaign_live.py` (1 UMKM run on manual dispatch) and the 001 Playwright happy path extended to 1 campaign run on merge to `main` (quota-safe: exactly 1 image run, at most N drafts + 1 final + cap refines, no loop forced).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` (East US 2: `chat`, `chat-fallback`, `vision-judge` via 007, image deployments via 005, Content Safety). Mid-range Android Chrome and iOS Safari (seller PWA), desktop Chromium and Edge (console).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: admission `202` under 2 s p95 (G1 about 300 to 800 ms); contact sheet p50 60 s, p95 120 s (N = 4 drafts at `low` paced at about 5 RPM with concurrency 3); UMKM result p50 3 min, p95 5 min excluding pick wait; timeline event latency under 1 s from executor to browser; composite-back under 1 s per 1088x1920 candidate on 1 vCPU; replay under 90 s.

**Constraints**: browser never calls FastAPI, Foundry or Blob except per-blob 15-minute read links; tenant only from the session; single api replica (in-process pick gate and live fan-out, events persisted); 240 s ingress cap handled by 001 SSE; about 5 image RPM per AOAI deployment; Luna always `xhigh`, Sol at most `high`, no Astra; no free prompt box; logo never a reference; base images text-free; no mock mode; quota-safe CI.

**Scale/Scope**: hackathon: 2 demo tenants plus pilot testers; up to 4 drafts + 1 final + 2 or 3 refines per run; 9 user stories, 73 FRs; screens: seller Studio (brief, run timeline, contact sheet, result, replays), console Studio (brief, run detail two-pane, replays); 11 api operations (10 paths) plus 2 run kinds; 8 new event types; 13 workflow executors; 6 hooks.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Brief options, estimate, run start, pick, chips, pin, unpin, replay start, run detail and candidate links are Server Actions in `lib/actions/campaign/` via `internalFetch`; the timeline uses the existing `app/api/v1/runs/[id]/events` SSE proxy (resumable, closes at about 200 s). No new Route Handler. Runs are background jobs returning `202 {runId}`; the workflow runs only in the api with managed identity. Candidate images shown via per-blob read links (same justified interpretation as 003 to 005). | Pass (justified interpretation) |
| II | Tenancy From the Token | No tenant id in bodies, queries, paths, events or responses; `TenantContext` passed into every executor and hook; library, brand and image services called with the context; candidate, copy, result and replay docs keyed `/tenantId` first; pick, chips, pin and replay verify run ownership (404 otherwise); G3 keeps model-visible tool data tenant-scoped. Cross-tenant negative suite covers every new operation. Credits reserved at admission and settled at end; fair queue from 001 plus capacity release while awaiting pick. | Pass |
| III | Rules as Data, Code Before Models | Tier behavior comes from `campaign_profiles.yaml` merged with the resolved rubric (`refine.max_loops`) into one `CampaignProfile`; no `if tier` in the workflow (lint check). Brief fields, occasions, chips, context pack, copy limits, banned phrase seed and channel generation modes are YAML. Rule findings come from hooks (007, 008) with rule ids; BLOCKER findings are not overridable; MAJOR claim findings need recorded confirmation. Deterministic code first: shot spec validation, composite, copy checks. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Every product candidate is composited back in code from the 003 cutout (feather, shadow kept, color match); no reliance on `input_fidelity`, masks or model transparency; composite record per candidate for PROD-01/02 checks in 007. Food delivery channels use `real_photo_only`, marketplace main `cutout_on_white` (no model call). | Pass |
| V | Brand Guardian Order | The engine only routes on the hook verdict; 007 implements code > text > vision and escalation. Two stages via hook stages `in_loop` and `final`. Loop caps from data (UMKM 2, enterprise 3); `fix: post` never consumes a loop; exhaustion returns best candidate flagged; default hook returns `not_evaluated`, never pass. Content Safety for FLUX handled by 005 before candidates exist. No export here; approval hook stores `pending_approval`. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Shot spec constraints always include no text, letters, logos, signage; reference picking refuses `logo`; copy uses typed placeholders for prices, registration numbers and disclaimers, filled from data by the Composer (009); halal toggle only with a valid certificate. | Pass |
| VII | Anti AI-Slop by Construction | Library-first references, validated shot spec, brand style presets with rotation, Indonesian context pack, no free prompt box, banned phrase checks, register presets, pick 1 of N with reason chips. UI: contact sheet metaphor, red-pen findings, honest step narration, Fluent 2 pure flat, no sparkle icons or gradients. | Pass |
| VIII | Channel Packs Are the Output Contract | Channel ids, ratios, generation sizes, safe zones and generation mode read from `channel_packs.yaml` (versioned, doc 09 fields); negative space in shot specs follows pack safe zones; export stays in 009. | Pass |
| IX | Model and Cost Ceilings | `chat` Luna `xhigh`, `chat-fallback` Sol `high`, startup guard refuses effort above `high` for Sol and any `max` or Astra; image engine selectable via 005 with visible switches; tier qualities from profile (UMKM `low` drafts / `medium` final, enterprise `medium` / `high`); IDR estimate before start; N reduced by quota and credits; usage ledger entries per call. | Pass |
| X | Observability and Auditability | OTel spans per executor (`jr.campaign.<node>`) with `jagarupa.*` attributes; `enable_instrumentation(enable_sensitive_data=False)`; audit record per run with brief, library assets used, pack versions, models, engines, findings, loops, cost; golden-set runner (10 UMKM + 10 enterprise incl. must-refuse) as an operator script. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Foundry, Content Safety, Cosmos, Blob; G1 real checks fail closed; G2 `jr-guardrail` on deployments (002); G3 function middleware on tool outputs; G4 via 005; human approval hook. Candidates stay in Indonesia Central; brief text leaves Indonesia only to East US 2 models (disclosed by 001 consent text). No free text in logs or events. Demo sessions: start, cancel, pick, replay allowed; pins and chips refused. | Pass |
| XII | Bahasa First, i18n From Day One | All Studio, timeline, chip, refusal and error copy in `messages/{id,en}.json` from the first commit; copy engine writes Bahasa natively, English derived; seller casual, console formal. Mobile-first seller Studio, desktop console. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Event patch, brief, structured brief, shot spec, Guardian verdict, campaign result, replay, OpenAPI fragment and error codes frozen in Phase 1 (flat, no combinators); PR contract, edge, validator, composite, copy, cross-tenant and i18n tests without Azure; live runs only on `dev` (manual and merge, 1 run each); no mock mode. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, copy, prompts and code checked by `scripts/check-no-em-dash.sh`; the copy checker also rejects em dashes in generated copy. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; the justified interpretation (I, read links) and the inherited test-fixture practice are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/006-campaign-engine/
├── plan.md              # This file
├── research.md          # Phase 0 decisions
├── data-model.md        # Entities, config, state machines
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md)
├── checklists/          # requirements, engine-safety-tenancy, studio-ux-i18n
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/studio/page.tsx                  # brief form (mobile), "Mulai"
├── (seller)/app/studio/runs/[id]/page.tsx        # timeline, contact sheet, result
├── (seller)/app/studio/replays/page.tsx          # pinned replays, "Putar ulang"
├── (console)/console/studio/page.tsx             # enterprise brief (desktop)
├── (console)/console/studio/runs/[id]/page.tsx   # two-pane timeline + findings
└── (console)/console/studio/replays/page.tsx

components/campaign/                              # brief-form-umkm, brief-form-enterprise, product-picker,
                                                  # channel-picker, claims-field, regulated-toggles, preset-picker,
                                                  # estimate-bar, run-timeline (+ renderers per event type),
                                                  # contact-sheet, reason-chips, finding-overlay, loop-indicator,
                                                  # result-view, copy-card, replay-badge, cancel-dialog
lib/
├── actions/campaign/                             # options, estimate, start, detail, pick, chips, replays
├── types/campaign.ts                             # generated from OpenAPI + event schemas
├── demo/demo.config.ts                           # allowlist: campaign start, cancel, pick, replay start
└── nav/                                          # "Studio" entries (seller bottom nav, console sidebar)
messages/{id,en}.json                             # campaign.*, studio.*, timeline.*, chips.*, errors.CAMPAIGN_*

contracts/
├── campaign/{campaign-brief.v1,structured-brief.v1,shot-spec.v1,guardian-verdict.v1,campaign-result.v1,campaign-replay.v1}.schema.json
├── campaign/examples/*.json
├── events/run-event.v1.schema.json               # + 8 campaign event types
├── events/examples/{agent.step,candidate.ready,pick.requested,pick.received,guardian.finding,guardian.verdict,loop.iteration,copy.ready}.json
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/campaigns.py                       # options, estimate, detail, pick, candidate link, replays (thin)
│   ├── campaign/
│   │   ├── models.py                             # pydantic: CampaignBrief, StructuredBrief, ShotSpec, Candidate,
│   │   │                                         # CompositeRecord, GuardianVerdict, CopyPack, CampaignResult
│   │   ├── profile.py                            # CampaignProfile = tier config + rubric (no tier branches)
│   │   ├── admission.py                          # brief validation, brand/product/engine/estimate checks, claims hook
│   │   ├── plan.py                               # render plan from channels, N reduction (quota, credits, caps)
│   │   ├── workflow.py                           # build_workflow(deps) per run, edges, conditions, runaway guard
│   │   ├── executors/{brief,brand_knowledge,references,art_director,image,composite,pick,refine_final,
│   │   │              guardian,copywriter,composer,final_gate,save}.py
│   │   ├── shot_spec.py                          # validator, context pack, rotation, prompt renderer
│   │   ├── composite.py                          # canvas + mask build, paste-back, feather, shadow, color match
│   │   ├── copy_checks.py                        # banned phrases, em dash, punctuation, length, emoji, facts
│   │   ├── pick_gate.py                          # in-process awaitable per run, expiry, capacity release
│   │   ├── preferences.py                        # reason chips, bounded preset weights
│   │   ├── hooks/{base,guardian,rules,composer,final_gate,save_approval,brand_knowledge}.py  # interfaces + defaults
│   │   ├── events.py                             # executor progress -> event types (+ i18n keys)
│   │   ├── replay.py                             # pin, unpin, replay run kind player
│   │   ├── repository.py                         # candidate, copy, result, replay, preference docs
│   │   ├── storage.py                            # candidate blobs via tenancy.blob_paths, read links
│   │   ├── agents.py                             # FoundryChatClient agents (brief, art director, copywriter), fallback
│   │   └── telemetry.py                          # jr.campaign.* spans, jagarupa.* attributes, redaction
│   ├── guardrails/input_gate.py                  # 001 hook now real: Prompt Shields, text analyze, blocklists, names
│   ├── guardrails/tool_output.py                 # G3 function middleware (schema, shieldPrompt documents, delimiters)
│   ├── runs/kinds/{campaign,campaign_replay}.py
│   └── core/errors.py                            # + campaign error codes
├── config/{campaign_profiles,brief_catalog,context_pack_id,reason_chips,banned_phrases_copy,channel_packs}.yaml
├── scripts/golden_campaigns.py                   # operator golden-set runner (report JSON)
└── tests/{contract,campaign,tenancy}/ + tests/live/test_campaign_live.py

e2e/studio.spec.ts                                # merge-only happy path: brief -> 1 run -> pick -> result
```

**Structure Decision**: Follow the 001 to 005 vertical slices: a `campaign` slice in the api (thin routes in `api/v1/campaigns.py`, logic in `app/campaign`, one executor per node, hooks as protocols with defaults), two run kinds, Server Actions in `lib/actions/campaign`, UI in `components/campaign` and route pages under both surfaces. Later features replace hook defaults by registering implementations (`hooks.register("guardian", ...)`), never by editing the workflow. Contracts go to the repo-level `contracts/` directory. No Bicep change: 002 already provisions deployments, Content Safety, blocklists, containers and settings; new app settings (`CAMPAIGN_*`) are added to `ca-jr-api` configuration in the same PR.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| I (interpretation): the browser loads candidate images through per-blob, read-only, 15-minute links issued by the api | Constitution II prescribes short-lived per-blob SAS; 001 built the helper; candidates are 0.5 to 3 MB each and 4 appear at once on the contact sheet | Proxying bytes through the BFF doubles egress on 4G and loads the single api replica; no list, write or delete access reaches the browser |
| In-process pick gate (run awaits a user pick inside the job) | The single api replica (001, 002) already owns the job; an awaitable per run with expiry is the simplest way to pause and resume the workflow | Agent Framework `request_info` plus checkpoint storage adds a checkpoint store and resume path for a 10-minute wait; restart recovery (001) already fails runs cleanly |
| Test doubles for Cosmos, Blob, chat and image calls in `services/api/tests` (inherited from 001 to 005) | Contract, edge, composite, copy and cross-tenant tests must run on every PR without Azure (XIII) | Doubles are fixtures only, never a runtime mode; the same paths run live against `dev` on manual dispatch and the merge happy path |
