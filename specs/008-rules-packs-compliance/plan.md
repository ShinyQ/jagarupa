# Implementation Plan: Rules Packs and Compliance Engine

**Branch**: `008-rules-packs-compliance` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/008-rules-packs-compliance/spec.md`

## Summary

Implement compliance rules as data and the engine that evaluates them, as a new `rules` slice in the api that registers the real implementation of the 006 `RulesHook`, plus the shared Foundry IQ UMKM playbook that explains the rules with citations. UMKM only (constitution v2.0.0): no tier layer, no bank packs, no countersign. Packs are YAML files (`services/api/rules_packs/`) validated against the frozen `rules-pack.v1` schema and a per-evaluator parameter catalog, published by an operator script (run from the 002 postprovision extension point and manually) into a new Cosmos container `rules_packs` as immutable versions, and loaded by the api with a 60-second publish poll. Resolution selects packs by data (global, business category, channel pass-through, tenant, brand), takes the latest effective version of each, merges them in the order global > category > tenant > brand with tighten-only extensions, and snapshots the result once per run (`run_rules_snapshot`), cited by fingerprint and pack versions on every pre-check, copy check, Guardian verdict, event and audit record. Evaluation is deterministic first (Bahasa and English lexicons with normalization and exceptions, brief comparisons, halal and registration profile consistency from 004, required disclaimers such as the AI label, OCR verification at the final gate), then one LLM-assisted pass on model-written copy (`chat` Luna `xhigh`, fallback Sol `high`), capped at MAJOR unless corroborated. Vision rules are handed to the 007 judges as pack instructions; rules owned by other features are marked delegated. Override policy: BLOCKER never, MAJOR by the owner's recorded confirmation with a reason (final), MINOR warn. Initial packs: 30 UMKM rules plus the `UL-01` AI label template, all `verified: false` with the advice label. The UMKM playbook (six Markdown files in Blob `playbooks`) is indexed by knowledge source `ks-playbooks` and knowledge base `kb-umkm-playbook` (AI Search Sweden Central, `kb-model` = `gpt-5.6-luna`, extractive): a `PlaybookRetriever` attaches up to 3 cited passages per finding at effort `minimal` for the Copywriter rewrite and the Guardian report (advisory only, degraded mode never changes a verdict), and the seller's "Tanya aturan" panel streams cited answers from the Foundry prompt agent `jr-playbook-agent` (on `chat`, fallback `kb-model`) using the knowledge base as MCP tool `jr-kb-playbook-mcp`, with a direct mode fallback. Web: upgraded pre-check panel with explanations and a MAJOR confirmation sheet, the seller rules list and the "Tanya aturan" panel, via Server Actions plus one streaming BFF route. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api and provisioning hooks; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts; YAML 1.2 for packs; Markdown for the playbook.

**Primary Dependencies**: Api: existing `pyyaml`, `pydantic` v2, `jsonschema` (contract tests and publish script), `azure-cosmos`, `agent-framework-core` and `agent-framework-foundry` (`FoundryChatClient` structured output, pinned by 006), `azure-monitor-opentelemetry`, FastAPI; new pinned `azure-search-documents==12.1.0b2` (aio knowledge base retrieval client, preview API `2026-08-01-preview`) and `azure-ai-projects>=2.7,<3` (agent Responses streaming); existing 006 Content Safety wrapper (Prompt Shields for G1 and G3); stdlib `re`, `hashlib`, `zoneinfo`; the 002 `jrhooks.blocklists` module. Hooks: `azure-storage-blob`, `azure-search-documents`, `azure-ai-projects`, `azure-mgmt-cognitiveservices` (project connection). Web: existing `next-intl`, Radix/shadcn (`Dialog`, `Sheet`, `RadioGroup`, `Textarea`, `Tabs`, `Badge`, `Tooltip`), `components/ui/*`, `components/data/data-table-shell.tsx`; no new web dependency.

**Storage**: Cosmos `jr/rules_packs` (new container, HPK `/tenantId,/id`, platform partition `_platform`), `jr/runs` (new doc types `run_rules_snapshot`, `rule_confirmation`), 006 copy document (additive `disclaimers[]` fields and `directives[]`), 007 `guardian_verdict` (additive `rulesFindings[]` with `playbookCitations`), 001 `audit`. Blob: platform asset `assets/platform/marks/halal-bpjph.png`; container `playbooks` (`umkm/*.md`, `manifest.json`). AI Search (Sweden Central): knowledge source `ks-playbooks` with its generated index, knowledge base `kb-umkm-playbook`. Config under `services/api/rules_packs/`, `infra/data/playbook/`, `infra/data/search/`, `infra/data/foundry/`; generated section in `infra/data/blocklists/jr-id-terms.txt`. No question or answer text stored anywhere.

**Testing**: PR (no Azure): pytest contract tests (pack schema and evaluator params for every pack file, catalog equals `pack-catalog.md`, finding, resolved, copy-rules, confirmation, LLM judgment strictness, playbook guidance, ask request and ask event schemas, brief patch, event patch merged into the envelope, OpenAPI snapshot, flat lint, generated blocklist section equals packs, selection agrees with the 004 category mapping, playbook tags exist in the catalog), engine fixture suites (must-refuse 100%, benign set 0 BLOCKER, UL-01 and registration text exact strings, halal date matrix, tighten-only and resolution order, snapshot pinning, UMKM gate coverage), playbook parsers on recorded retrieval and Responses stream fixtures (citation parsing, rule-id filter, degraded, `ga_minimal`, G3 drop, direct mode, uncited), a lint that no `tier` identifier appears in `app/rules/` or packs, explanation completeness for every rule and i18n parity for `rules.*` and `playbook.*`, cross-tenant suite (tenant packs, snapshots, confirmations, playbook queries free of tenant data). Real Azure (`dev`): `tests/live/test_rules_live.py` (LLM pass on 3 copies and the fallback path), `tests/live/test_playbook_live.py` (probe set through "Tanya aturan", one guided copy check), the S4 spike script, all manual dispatch; the 006 Playwright happy path (still 1 image run) asserting the pre-check BLOCKER.

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` and project `proj-jr-dev` (East US 2: `chat`, `chat-fallback`, `kb-model`, `embed`, Content Safety blocklists, `jr-guardrail`, prompt agent); AI Search `srch-jr-*` (Sweden Central: `kb-umkm-playbook`). Mid-range Android Chrome and iOS Safari (seller PWA), desktop Chromium and Edge.

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: pre-check p95 under 1 s end to end (engine under 70 ms with cached resolution); resolution under 20 ms cached, under 300 ms cold; copy checks deterministic under 100 ms, LLM pass p95 under 25 s; final-gate text checks under 100 ms per asset; playbook guidance median under 3 s per stage (under 50 ms when cached), 10 s timeout; "Tanya aturan" first text median under 8 s, 90 s cap; new pack versions visible within about 1 minute of publish (target 5 minutes).

**Constraints**: browser never calls FastAPI, Cosmos, Search or Foundry; tenant only from the session `TenantContext`; no tier anywhere; no rule wording, thresholds or lexicons in code; `chat` Luna `xhigh`, `chat-fallback` Sol `high` and the `kb-model` exception only (006 startup policy guard); no model-written or retrieved legal text; playbook guidance never changes findings; Search objects, connections and agents created only by provisioning; no stored ask text; single api replica (in-process rate limits and caches acceptable); no mock mode; quota-safe CI (no image calls added).

**Scale/Scope**: hackathon: 1 demo tenant plus pilot testers; 15 platform packs (6 global including `global/umkm-id` and `global/slop-detector`, 6 category, 3 regulatory) plus 1 demo tenant pack; 30 rules plus 1 disclaimer template; 7 active user stories (US2 removed), 81 active FRs (FR-001 to FR-087, 6 removed); screens: pre-check panel and confirm sheet, seller rules list and rule detail, "Tanya aturan" panel; 7 api operations (1 extended, 1 streaming); 1 BFF streaming route; 1 new event type; 1 operator publish script and 1 playbook provisioning step; 1 Cosmos container; playbook content in the 002 Blob container `playbooks` indexed by the 002 `ks-playbooks` and `kb-umkm-playbook` through the 002 connection `jr-kb-playbook-mcp`; 1 prompt agent; 70 active tasks (T001 to T075, 5 removed by descope).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Rules view, run rules and confirmations are Server Actions in `lib/actions/rules/` via `internalFetch`; the pre-check keeps the 006 Server Action; exactly one new Route Handler, `app/api/v1/playbook/ask/route.ts`, because streaming needs a URL, transport-only via `proxyToBackend`; thin api routes in `services/api/app/api/v1/{rules,playbook}.py`; lexicons, rules and Search or Foundry endpoints are never shipped to the browser. | Pass |
| II | Tenancy From the Token | No tenant id in requests, events or responses (pack `binding` stripped); tenant and brand packs stored under their tenant partition and readable only by that tenant; platform packs under `_platform` (unreachable from sessions); snapshots and confirmations under `/tenantId`; run ownership checked (404 otherwise); the playbook knowledge base holds platform content only and receives no tenant identifiers or tenant data; cross-tenant negative tests for packs, snapshots, confirmations and the ask route. | Pass |
| III | Rules as Data, Code Before Models | Versioned YAML packs with stable ids, severity, fix hints, verified flags and effective dates; resolution global > category > tenant > brand with tighten-only extensions and no tier field; wording and explanation changes need only a new pack version; `verified: false` rules carry the advice label; BLOCKER never overridable, MAJOR needs a recorded confirmation; deterministic evaluators run before the LLM, which can never clear a deterministic finding; playbook guidance is advisory and cannot change a finding. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Not changed; `MKT-ALL-04` and CH-020 are delegated to the 007 and 009 fidelity checks. | Pass |
| V | Brand Guardian Order: Code, Then Text, Then Vision | Supplies the text phase (deterministic, then LLM) and rule results to 007; vision rules go to the 007 judges as instructions; findings cite rule ids with evidence, fix hints and optional playbook citations; loop cap 2 and seller approval unchanged (010 reads open MAJOR items). | Pass |
| VI | Exact Text Is Typeset, Never Generated | Required disclaimers (AI label) and registration text are exact strings in separate fields; the Copywriter never paraphrases them; the Composer renders them and the halal mark from the official file; the final gate verifies OCR text exactly; generation constraints forbid model-drawn halal logos and marketplace badges; retrieved playbook text is never used as asset text. | Pass |
| VII | Anti AI-Slop by Construction | Banned phrase lists EN and ID are pack lexicons shared with the Copywriter; the Slop Detector definition is published as `global/slop-detector`; UI Fluent 2 pure flat, no sparkle icons for the AI panel, emoji or gradients; the "Tanya aturan" panel is a knowledge tool, not a free prompt box for generation. | Pass |
| VIII | Channel Packs Are the Output Contract | Channel packs remain 009: `channel/*` references are passed through unresolved and CH ids are only mapped; `channel_checks` delegates to a 009 provider (default `not_evaluated`). | Pass |
| IX | Model and Cost Ceilings | Only `chat` (Luna `xhigh`), `chat-fallback` (Sol `high`) and the `kb-model` (`gpt-5.6-luna`) exception for the playbook knowledge base and the agent fallback; workflow retrieval at `minimal` (no model); one batched LLM call per copy version; usage recorded in `usage_ledger`; about USD 0.004 per run for rules plus negligible retrieval tokens; asks cost 0 credits and are rate limited. | Pass |
| X | Observability and Auditability | `jr.rules.*` and `jr.playbook.*` spans with `jagarupa.*` attributes (no text, no tier); pack ids, versions and fingerprint on every verdict, pre-check, copy document, event and audit record; playbook version and status on the audit record; confirmations audited; must-refuse golden cases 100% in fixtures and evals. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos, Content Safety, Search, Blob and Foundry (project connection uses `ProjectManagedIdentity`); no keys; G1 on questions, G3 on passages, `jr-guardrail` tool call and tool response controls on the agent; playbook files and outputs stay in Indonesia Central, Search index in Sweden Central and model processing in East US 2 are covered by the 001 consent text; no question or answer text stored; confirmation reason text stays out of logs and events; demo tenant uses fictional data. | Pass |
| XII | Bahasa First, i18n From Day One | Generic UI copy (groups, confirm sheet, advice label, rules view, "Tanya aturan", errors) in `messages/{id,en}.json`; rule titles and explanations are bilingual pack data; playbook and agent instructions Bahasa first, answers follow the question's language; seller surfaces mobile-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Pack schema, evaluator catalog, finding, resolved set, copy rules, confirmation, LLM judgment, playbook guidance, ask request and ask event schemas, brief and event patches, OpenAPI fragment and error codes frozen in Phase 1 (flat); PR tests without Azure use recorded fixtures only for parsers; live tests and the S4 spike on `dev` only; no mock mode. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, packs, playbook files, agent instructions, messages and code checked by `scripts/check-no-em-dash.sh`; the pack contract test also rejects em dashes in pack text. | Pass |

Post-design re-check (after Phase 1 and the 2026-09-30 descope): unchanged, all Pass. The new Cosmos container, the reserved `_platform` partition value, the operator publish step, the playbook provisioning step and the streaming Route Handler are recorded in Complexity Tracking.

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
├── (seller)/app/rules/page.tsx                        # "Aturan yang dicek" (read-only) with rule detail
└── api/v1/playbook/ask/route.ts                       # "Tanya aturan" stream proxy (transport-only)

components/rules/                                      # finding-card, finding-groups, advice-label,
                                                       # confirm-major-sheet, rules-list, rule-detail,
                                                       # playbook-ask-panel, playbook-citation-chip
components/campaign/precheck-panel.tsx                 # 006 panel upgraded to components/rules primitives
lib/
├── actions/rules/                                     # getActiveRules, listPackVersions, getPackVersion,
│                                                      # getRunRules, confirmFinding
├── hooks/use-playbook-ask.ts                          # SSE reader for the ask stream
├── demo/demo.config.ts                                # + POST /api/v1/playbook/ask
└── types/rules.ts                                     # generated from contracts
messages/{id,en}.json                                  # generic rules.* and playbook.* UI copy

contracts/
├── rules/{rules-pack.v1,rules-evaluators.v1,rule-finding.v1,resolved-rules.v1,copy-rules.v1,
│          rule-confirmation.v1,rules-llm-judgment.v1,playbook-guidance.v1,
│          playbook-ask-request.v1,playbook-ask-event.v1}.schema.json + examples/
├── campaign/campaign-brief.v1.schema.json             # + 008 patch (majorConfirmations)
├── events/run-event.v1.schema.json                    # + rules.resolved
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/rules.py                                # thin routes (rules view, run rules, confirmations)
│   ├── api/v1/playbook.py                             # thin streaming route (ask)
│   ├── rules/
│   │   ├── models.py                                  # pydantic: Pack, Rule, Finding, ResolvedRuleSet, CopyRules,
│   │   │                                              # Confirmation, LlmJudgment, PlaybookGuidance, PlaybookCitation
│   │   ├── store.py                                   # Cosmos rules_packs reads, publishSeq poll, cache
│   │   ├── selection.py                               # selection.yaml: category and channel mapping
│   │   ├── resolve.py                                 # merge, tighten-only enforcement, dates, fingerprint, snapshot
│   │   ├── validate.py                                # schema + params + tighten-only + registry (shared with script)
│   │   ├── normalize.py                               # normalization profiles with offset maps
│   │   ├── flags.py                                   # derived brief flags
│   │   ├── evaluators/{registry,lexicon,brief_compare,profile_halal,profile_registration,
│   │   │               required_disclaimer,llm_text,vision,delegated}.py
│   │   ├── engine.py                                  # precheck, copy_checks, text_checks, rule results
│   │   ├── llm.py                                     # FoundryChatClient call, prompt, verbatim span check, cap
│   │   ├── findings.py                                # fingerprints, message keys, mapping to 006 and 007 shapes
│   │   ├── confirmations.py                           # create (owner, final), open MAJOR, audit
│   │   ├── playbook/{retriever,screening,citations,manifest}.py   # PlaybookRetriever, G3, parsing, version
│   │   ├── playbook/ask/{service,stream_map,direct,limits,approvals}.py  # agent call, events, direct mode, limits, tool refusal
│   │   ├── hook_impl.py                               # RulesHookImpl + SlopDefinitionProvider registration
│   │   └── telemetry.py                               # jr.rules.* and jr.playbook.* spans and metrics
│   ├── campaign/hooks/rules.py                        # 006 protocol: additive methods with defaults
│   ├── campaign/admission.py                          # additive: majorConfirmations, snapshot, PrecheckResultV8
│   ├── campaign/copywriter.py                         # additive: playbook passages as documents in the rewrite
│   ├── guardian/checks/text/rules_bridge.py           # 007: use text_checks, ruleResults, visionRules, citations
│   └── core/errors.py                                 # + 008 error codes
├── config/guardian_gates.yaml                         # 007 catalog: rules_hook and vision entries for pack gates
├── rules_packs/
│   ├── global/{uupk-id,epi-id,pdp-id,ai-disclosure,umkm-id,slop-detector}@1.yaml, slop-detector.v1.yaml
│   ├── category/{food-id,beverage-id,cosmetics-id,fashion-id,craft-id,general-id}@1.yaml
│   ├── reg/{halal-id,bpom-food-id,bpom-cos-id}@1.yaml
│   ├── seed/tenants/t-umkm-busari@1.yaml
│   └── selection.yaml, _normalization.yaml
├── scripts/publish_rules_packs.py                     # validate, diff, publish, blocklist section + sync
└── tests/{contract,rules,tenancy}/ + tests/live/{test_rules_live,test_playbook_live}.py

infra/modules/app/cosmos.bicep                         # + container rules_packs (HPK /tenantId,/id)
infra/hooks/postprovision.d/50_rules_packs.py          # 002 extension point: publish packs on provision
infra/hooks/postprovision.d/55_umkm_playbook.py        # upload to playbooks, ks-playbooks resync, jr-playbook-agent, probes
infra/data/playbook/{umkm/*.md,manifest.json,probes.yaml}
infra/data/foundry/{jr-playbook-agent.instructions.md,guardrails/jr-guardrail.json}
infra/tools/spike_s4_playbook.py                       # S4 cross-region check and fallback report
infra/data/blocklists/jr-id-terms.txt                  # + generated rules-packs section
docs/deployment/00-conventions.md                      # + rules_packs container, playbook names
.agent/docs/{architecture,backend,agents-and-tools}.md # rules slice, packs, hook, playbook
```

**Structure Decision**: Follow the 001 to 007 vertical slices: a `rules` slice in the api (thin routes in `api/v1/rules.py` and `api/v1/playbook.py`, logic in `app/rules` with one module per evaluator and a `playbook` subpackage), registered through the 006 hook registry and never imported by the workflow directly. Additive changes to 006 (hook protocol methods with safe defaults, admission handling of `majorConfirmations`, pre-check response fields, copy document `directives`) and 007 (the text bridge uses `text_checks`, `ruleResults` and `visionRules`; `guardian_gates.yaml` entries). One Bicep change (new Cosmos container) and two postprovision steps through the 002 extension point (packs, playbook). Server Actions in `lib/actions/rules`, one streaming Route Handler for "Tanya aturan", UI in `components/rules`, seller pages only.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| New Cosmos container `rules_packs` not in the 002 inventory | Immutable, versioned pack documents readable at runtime without rebuilds (constitution III), platform and tenant packs in one store with tenant-first keys | Baking packs into the image needs a rebuild per wording change; the `brands` container mixes platform data with tenant brand documents |
| Reserved partition value `_platform` for non-tenant packs | Constitution II requires keys to start with `/tenantId`; platform packs belong to no tenant | A fake tenant id could collide with real tenant ids; tenant ids match `^t-` so `_platform` can never be resolved from a session |
| Operator publish step (script plus postprovision extension) writes to Cosmos and the generated blocklist section | Keeps the G1 blocklist and pack lexicons in sync from one source (FR-057) and makes publishing auditable | Runtime self-publish from the api at startup would let any deployment rewrite packs and blocklists implicitly |
| Playbook provisioning step uploads content and creates the prompt agent (preview APIs pinned; container, knowledge source, KB and connection come from 002) | The api must never create them at request time (FR-071); one idempotent step keeps names fixed and records fallbacks (S4, R23) | Portal setup is not reproducible; creating objects lazily from the api needs broad management rights on the api identity |
| One BFF streaming Route Handler (`app/api/v1/playbook/ask`) | Constitution I allows Route Handlers when a URL is required; Server Actions cannot stream an event-source style response | A background run with persisted events would store answer text (FR-083) and add latency |
| Recorded retrieval and Responses stream fixtures in PR tests | Constitution XIII requires contract tests on every PR without Azure; fixtures only feed parsers and mappers | Live-only tests would not run on PRs; this is not a runtime mock mode |
