# Implementation Plan: Rules Packs and Compliance Engine

**Branch**: `008-rules-packs-compliance` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/008-rules-packs-compliance/spec.md`

## Summary

Implement compliance rules as data and the engine that evaluates them, as a new `rules` slice in the api that registers the real implementation of the 006 `RulesHook`. Packs are YAML files (`services/api/rules_packs/`) validated against the frozen `rules-pack.v1` schema and a per-evaluator parameter catalog, published by an operator script (run from the 002 postprovision extension point and manually) into a new Cosmos container `rules_packs` as immutable versions, and loaded by the api with a 60-second publish poll. Resolution selects packs by data (global, tier, category or sector, channel pass-through, tenant, brand), takes the latest effective version of each, merges them in the order global > tier > category > tenant > brand with tighten-only extensions, and snapshots the result once per run (`run_rules_snapshot`), cited by fingerprint and pack versions on every pre-check, copy check, Guardian verdict, event and audit record. Evaluation is deterministic first (Bahasa and English lexicons with normalization and exceptions, brief comparisons, halal and registration profile consistency from 004, language rule, required disclaimers by product and promo type with exact filled LF strings, OCR verification at the final gate), then one LLM-assisted pass on model-written copy (`chat` Luna `xhigh`, fallback Sol `high`), capped at MAJOR unless corroborated. Vision rules are handed to the 007 judges as pack instructions; rules owned by other features are marked delegated. Override policy: BLOCKER never, MAJOR by recorded confirmation with a reason (enterprise countersign by Compliance), MINOR warn. Initial packs: 30 UMKM rules and 34 bank rules plus the LF-01 to LF-10 catalog, all `verified: false` with the advice label. Web: upgraded pre-check panel with explanations and a MAJOR confirmation sheet on both surfaces, a read-only console rules view and a seller rules list, all via Server Actions. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts; YAML 1.2 for packs.

**Primary Dependencies**: Api: existing `pyyaml`, `pydantic` v2, `jsonschema` (contract tests and publish script), `azure-cosmos`, `agent-framework-core` and `agent-framework-foundry` (`FoundryChatClient` structured output, pinned by 006), `azure-monitor-opentelemetry`, FastAPI; stdlib `re`, `hashlib`, `zoneinfo`; the 002 `jrhooks.blocklists` module for immediate blocklist sync from the publish script. No new runtime dependency. Web: existing `next-intl`, Radix/shadcn (`Dialog`, `Sheet`, `RadioGroup`, `Textarea`, `Tabs`, `Badge`, `Tooltip`), `components/ui/*`, `components/data/data-table-shell.tsx`; no new web dependency.

**Storage**: Cosmos `jr/rules_packs` (new container, HPK `/tenantId,/id`, platform partition `_platform`), `jr/runs` (new doc types `run_rules_snapshot`, `rule_confirmation`), 006 copy document (additive `disclaimers[]` fields and `directives[]`), 007 `guardian_verdict` (additive `rulesFindings[]`), 001 `tenants` (additive `settings.sector`), 001 `audit`. Blob: platform asset `assets/platform/marks/halal-bpjph.png`. Config under `services/api/rules_packs/`; generated sections in `infra/data/blocklists/*.txt`.

**Testing**: PR (no Azure): pytest contract tests (pack schema and evaluator params for every pack file, catalog equals `pack-catalog.md`, finding, resolved, copy-rules, confirmation, LLM judgment strictness, brief patch, event patch merged into the envelope, OpenAPI snapshot, flat lint, generated blocklist sections equal packs, selection agrees with the 004 category mapping), engine fixture suites (must-refuse 100%, benign set 0 BLOCKER, bank disclaimers exact strings per product type, halal date matrix, tighten-only and resolution order, snapshot pinning, enterprise gate coverage), no-tier-branch lint on `app/rules/`, explanation completeness for every rule and i18n parity for generic `rules.*` copy, cross-tenant suite (tenant packs, snapshots, confirmations, countersign). Real Azure (`dev`): `tests/live/test_rules_live.py` (LLM pass on 3 copies and the fallback path; manual dispatch) and the 006 Playwright happy path (still 1 image run) asserting the pre-check BLOCKER.

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` (East US 2: `chat`, `chat-fallback`, Content Safety blocklists). Mid-range Android Chrome and iOS Safari (seller PWA), desktop Chromium and Edge (console).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: pre-check p95 under 1 s end to end (engine under 70 ms with cached resolution); resolution under 20 ms cached, under 300 ms cold; copy checks deterministic under 100 ms, LLM pass p95 under 25 s; final-gate text checks under 100 ms per asset; new pack versions visible within about 1 minute of publish (target 5 minutes).

**Constraints**: browser never calls FastAPI or Cosmos; tenant only from the session `TenantContext`; no rule wording, thresholds or lexicons in code; `chat` Luna `xhigh` and `chat-fallback` Sol `high` only (006 startup policy guard); no model-written legal text; single api replica; no mock mode; quota-safe CI (no image calls added).

**Scale/Scope**: hackathon: 2 demo tenants plus pilot testers; 19 platform packs (6 global including `global/slop-detector`, 2 tier, 6 category, 5 regulatory) plus 1 tenant pack; 64 rules (30 UMKM, 34 bank) plus 11 disclaimer templates; 7 user stories, 69 FRs; screens: pre-check panel and confirm sheet (both surfaces), console rules list and pack detail, seller rules list; 8 api operations (1 extended); 1 new event type; 1 operator script; 1 Cosmos container.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Rules views, run rules, confirmations and countersign are Server Actions in `lib/actions/rules/` via `internalFetch`; the pre-check keeps the 006 Server Action; no new Route Handler; thin routes in `services/api/app/api/v1/rules.py`; lexicons and rules are never shipped to the browser. | Pass |
| II | Tenancy From the Token | No tenant id in requests, events or responses (pack `binding` stripped); tenant and brand packs stored under their tenant partition and readable only by that tenant; platform packs under `_platform` (not a tenant, unreachable from sessions); snapshots and confirmations under `/tenantId`; run ownership checked (404 otherwise); cross-tenant negative tests for packs, snapshots, confirmations and countersign. | Pass |
| III | Rules as Data, Code Before Models | Versioned YAML packs with stable ids, severity, fix hints, verified flags and effective dates; resolution global > tier > category > tenant > brand with tighten-only extensions; wording and explanation changes need only a new pack version (no code change or web release); `verified: false` rules carry the advice label; BLOCKER never overridable, MAJOR needs a recorded confirmation; tier differences come from `selection.yaml` and rule conditions, with a lint forbidding tier comparisons in `app/rules/`; deterministic evaluators run before the LLM, which can never clear a deterministic finding. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Not changed; `MKT-ALL-04` and CH-020 are delegated to the 007 and 009 fidelity checks. | Pass |
| V | Brand Guardian Order: Code, Then Text, Then Vision | Supplies the text phase (deterministic, then LLM) and rule results to 007; vision rules go to the 007 judges as instructions and are not judged here; findings cite rule ids with evidence and fix hints; human approval stays in 010, which reads open MAJOR items and countersign status. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Required disclaimers are exact filled strings in a separate field; the Copywriter never paraphrases them; the Composer renders them and the halal mark from the official file; the final gate verifies OCR text exactly; generation constraints forbid model-drawn halal, OJK or LPS logos and banknotes; halal mark only with a valid certificate on the check date; no OJK or LPS logos. | Pass |
| VII | Anti AI-Slop by Construction | Banned phrase lists EN and ID are pack lexicons shared with the Copywriter; the Slop Detector definition is published as `global/slop-detector`; UI Fluent 2 pure flat, no sparkle icons, emoji or gradients; explanations are native Bahasa message files. | Pass |
| VIII | Channel Packs Are the Output Contract | Channel packs remain 009: `channel/*` references are passed through unresolved and CH ids are only mapped; `channel_checks` delegates to a 009 provider (default `not_evaluated`). | Pass |
| IX | Model and Cost Ceilings | Only `chat` (Luna `xhigh`) and `chat-fallback` (Sol `high`); one batched call per copy version, skipped on a deterministic BLOCKER, never at pre-check; usage recorded in `usage_ledger`; about USD 0.004 per UMKM run. | Pass |
| X | Observability and Auditability | `jr.rules.*` spans with `jagarupa.*` attributes (no text); pack ids, versions and fingerprint on every verdict, pre-check, copy document, event and audit record; confirmations and countersigns audited; must-refuse golden cases 100% in fixtures and evals. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos, Content Safety and Foundry; the publish script uses the operator's Entra login (no keys); copy text sent to East US 2 is already disclosed by the 001 consent text; confirmation reason text stays in Indonesia Central and out of logs and events; demo tenants use fictional data; demo sessions cannot confirm outside run start or publish. | Pass |
| XII | Bahasa First, i18n From Day One | Generic UI copy (groups, confirm sheet, advice label, views, errors) in `messages/{id,en}.json`; rule titles and explanations are bilingual pack data (seller casual Bahasa and console formal, both mandatory in the schema) so rules change without releases; completeness test per rule; Bahasa disclaimers mandatory, English supplement only. Seller surfaces mobile-first, console desktop-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Pack schema, evaluator catalog, finding, resolved set, copy rules, confirmation, LLM judgment, brief and event patches, OpenAPI fragment and error codes frozen in Phase 1 (flat); PR contract, fixture, lint, i18n and cross-tenant tests without Azure; live tests on `dev` only; no mock mode. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, packs, messages and code checked by `scripts/check-no-em-dash.sh`; the pack contract test also rejects em dashes in pack text. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. The new Cosmos container, the reserved `_platform` partition value and the operator publish step are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/008-rules-packs-compliance/
├── plan.md              # This file
├── research.md          # Phase 0 decisions
├── data-model.md        # Entities, storage, resolution, confirmations
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md) and pack-catalog.md
├── checklists/          # requirements, rules-compliance-tenancy
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/rules/page.tsx                        # "Aturan yang dicek" (read-only)
└── (console)/console/rules/
    ├── page.tsx                                       # "Aturan & Kepatuhan": active packs, preview
    └── [namespace]/[name]/page.tsx                    # pack versions and rules

components/rules/                                      # finding-card, finding-groups, advice-label,
                                                       # confirm-major-sheet, rules-table, rule-detail,
                                                       # pack-version-list, preview-form
components/campaign/precheck-panel.tsx                 # 006 panel upgraded to components/rules primitives
lib/
├── actions/rules/                                     # getActiveRules, previewRules, listPackVersions,
│                                                      # getPackVersion, getRunRules, confirmFinding, countersign
└── types/rules.ts                                     # generated from contracts
messages/{id,en}.json                                  # generic rules.* UI copy (rule texts live in packs)

contracts/
├── rules/{rules-pack.v1,rules-evaluators.v1,rule-finding.v1,resolved-rules.v1,copy-rules.v1,
│          rule-confirmation.v1,rules-llm-judgment.v1}.schema.json + examples/
├── campaign/campaign-brief.v1.schema.json             # + 008 patch
├── events/run-event.v1.schema.json                    # + rules.resolved
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/rules.py                                # thin routes (views, run rules, confirmations)
│   ├── rules/
│   │   ├── models.py                                  # pydantic: Pack, Rule, Finding, ResolvedRuleSet, CopyRules,
│   │   │                                              # Confirmation, LlmJudgment
│   │   ├── store.py                                   # Cosmos rules_packs reads, publishSeq poll, cache
│   │   ├── selection.py                               # selection.yaml: tier, category, sector, channel mapping
│   │   ├── resolve.py                                 # merge, tighten-only enforcement, dates, fingerprint, snapshot
│   │   ├── validate.py                                # schema + params + tighten-only + registry (shared with script)
│   │   ├── normalize.py                               # normalization profiles with offset maps
│   │   ├── flags.py                                   # derived brief flags
│   │   ├── evaluators/{registry,lexicon,brief_compare,profile_halal,profile_registration,
│   │   │               language,required_disclaimer,llm_text,vision,delegated}.py
│   │   ├── engine.py                                  # precheck, copy_checks, text_checks, rule results
│   │   ├── llm.py                                     # FoundryChatClient call, prompt, verbatim span check, cap
│   │   ├── findings.py                                # fingerprints, message keys, mapping to 006 and 007 shapes
│   │   ├── confirmations.py                           # create, countersign, open MAJOR, audit
│   │   ├── hook_impl.py                               # RulesHookImpl + SlopDefinitionProvider registration
│   │   └── telemetry.py                               # jr.rules.* spans and metrics
│   ├── campaign/hooks/rules.py                        # 006 protocol: additive methods with defaults
│   ├── campaign/admission.py                          # additive: majorConfirmations, snapshot, PrecheckResultV8
│   ├── guardian/checks/text/rules_bridge.py           # 007: use text_checks, ruleResults, visionRules
│   └── core/errors.py                                 # + 008 error codes
├── config/guardian_gates.yaml                         # 007 catalog: rules_hook and vision entries for pack gates
├── rules_packs/
│   ├── global/{uupk-id,epi-id,pdp-id,ai-disclosure,safety-id,slop-detector}@1.yaml, slop-detector.v1.yaml
│   ├── tier/{umkm,enterprise}@1.yaml
│   ├── category/{food-id,beverage-id,cosmetics-id,fashion-id,craft-id,general-id}@1.yaml
│   ├── reg/{halal-id,bpom-food-id,bpom-cos-id,ojk-id,lps-id}@1.yaml
│   ├── seed/tenants/t-bank-nusantara-prima@1.yaml
│   └── selection.yaml, _normalization.yaml
├── scripts/publish_rules_packs.py                     # validate, diff, publish, blocklist sections + sync
└── tests/{contract,rules,tenancy}/ + tests/live/test_rules_live.py

infra/modules/app/cosmos.bicep                         # + container rules_packs (HPK /tenantId,/id)
infra/hooks/postprovision.d/50_rules_packs.py          # 002 extension point: publish packs on provision
infra/data/blocklists/{jr-id-terms,jr-brand-banned}.txt  # + generated rules-packs section
docs/deployment/00-conventions.md                      # + rules_packs container
.agent/docs/{architecture,backend}.md                  # rules slice, packs, hook
```

**Structure Decision**: Follow the 001 to 007 vertical slices: a `rules` slice in the api (thin routes in `api/v1/rules.py`, logic in `app/rules`, one module per evaluator), registered through the 006 hook registry and never imported by the workflow directly. Additive changes to 006 (hook protocol methods with safe defaults, admission handling of `majorConfirmations`, pre-check response fields, copy document `directives`) and 007 (the text bridge uses `text_checks`, `ruleResults` and `visionRules`; `guardian_gates.yaml` entries). One Bicep change (new Cosmos container) and one postprovision step through the 002 extension point. Server Actions in `lib/actions/rules`, UI in `components/rules`, pages under both surfaces.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| New Cosmos container `rules_packs` not in the 002 inventory | Immutable, versioned pack documents readable at runtime without rebuilds (constitution III), platform and tenant packs in one store with tenant-first keys | Baking packs into the image needs a rebuild per wording change; the `brands` container mixes platform data with tenant brand documents and complicates 012 |
| Reserved partition value `_platform` for non-tenant packs | Constitution II requires keys to start with `/tenantId`; platform packs belong to no tenant | A fake tenant id could collide with real tenant ids; tenant ids match `^t-` so `_platform` can never be resolved from a session |
| Operator publish step (script plus postprovision extension) writes to Cosmos and the generated blocklist sections | Keeps G1 blocklists and pack lexicons in sync from one source (FR-057) and makes publishing auditable | Runtime self-publish from the api at startup would let any deployment rewrite packs and blocklists implicitly |
