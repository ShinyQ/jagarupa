# Implementation Plan: Enterprise Brand Book, Foundry IQ and Rubric Editor

**Branch**: `012-enterprise-brand-book` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/012-enterprise-brand-book/spec.md`

## Summary

Give the enterprise tier its brand source on the shared engine. An operator provisioning step (002 post-provision extension, per enterprise tenant) creates the tenant's Foundry IQ objects in Sweden Central: a Blob knowledge source over `ent-<tenantId>/brandbooks/active/` (only the active version's PDF and `brand-rules.md`), a KB on `kb-model` (`gpt-5.6-luna`) with extractive output, effort `low` and `retrieveDefaults` (30 s, 8 docs, 6,000 tokens), the KB MCP project connection and the tenant's prompt agent (`jr-brand-agent` for Nusantara Prima, on `chat` with fallback to `kb-model`), and writes a knowledge registry that is the only runtime source of those names. A new api slice `brandbook` provides: the brand book manager (declared upload through one streamed BFF route, validation run with `pypdf`, a rules grammar parser and Prompt Shields screening, activation and re-index runs that stage files, synchronize the knowledge source, purge orphans and run a probe set, indexing status), the enterprise and UMKM implementations of the 006 Brand Knowledge hook (direct retrieve, one `low` call per run, 24-hour tenant cache keyed with a cache epoch, `minimal` refine lookups, G3 screening, version-pinned citations with rule ids, degraded path flagged for Compliance), the "Tanya brand book" streaming endpoint (Foundry Responses with the agent reference, no stored conversation, `[ref:N]` citation mapping from MCP tool output, direct-mode fallback, 90 s cap) behind one BFF streaming Route Handler, and the rubric editor (enterprise brand versions and drafts on the 004 documents, lock map from tier data and 008 packs, validation, tightening versus loosening classification, Compliance co-approval for loosening, diff, rollback, audit), sub-brand overlays with tighten-only rubrics and co-brand rules consumed by 009 and 007. A seed renders the Nusantara Prima brand book PDF, `brand-rules.md`, section 12 rubric, logos, "Prima Muda" and probes, and activates them through the same services. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for `services/api` and provisioning hooks; TypeScript 5 with Next.js 16 App Router and React 19; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: api: `azure-search-documents==12.1.0b2` (knowledge base retrieval aio client, pinned preview), `azure-ai-projects>=2.7,<3` (Responses with agent reference, streaming), `azure-identity`, `azure-storage-blob` (server-side copy, OAuth), `azure-cosmos`, `pypdf` (page count, encryption, text), `defusedxml` (SVG), Pillow (logo checks, seed logos), existing 006 Content Safety wrapper (`text:shieldPrompt`), 001 run lifecycle, 010 `AuditService`, `pyyaml`. Hooks: `azure-mgmt-authorization`, ARM REST for `RemoteTool` connections (`2025-10-01-preview`), `azure-search-documents` index and indexer clients, `azure-ai-projects` agent definitions. Web: existing Next.js stack, `components/ui`, `components/data/data-table-shell.tsx`, `next-intl` messages (001), `proxyToBackend` stream mode. Seed rendering: Playwright Chromium (existing dev dependency) and `marked` via a bun script.

**Storage**: Cosmos `jr/tenants`: `knowledge_registry` (`kr-<tenantId>`). Cosmos `jr/brands`: enterprise `brand` (plus `kind`, `parentBrandId`, `slug`), `brand_kit_version` with `source: brand_book_pdf`, `brand_kit_draft` (enterprise shape), `sub_brand_overlay_version`, `brand_book_version`, `brand_context_cache`. Cosmos `jr/runs`: `brand_context` (`bctx-<runId>`), run kinds `brand_book_validate`, `brand_book_activate`, `brand_book_reindex`, additive run pin and result flag. `jr/audit`, `usage_ledger` additive kinds. Blob `ent-<tenantId>`: `brandbook-uploads/`, `brandbooks/active/`, `brandbooks/archive/`, `brandbooks/logos/`; shared `brandbooks`: `platform/umkm-playbook/`. Search `srch-jr-dev-*`: per-tenant knowledge sources and KBs, `ks-umkm-playbook`, `kb-umkm-playbook`. Foundry `proj-jr-dev`: `jr-kb-brand-mcp` (and suffixed), `jr-brand-agent` (and suffixed). No new Azure resource.

**Testing**: PR, no Azure: contract tests for all 012 schemas, examples, patches and the OpenAPI snapshot; flat lint; seed rubric equals section 12; `brand-rules.md` grammar; lock map and loosening classification tables; citation parsing and version filter on recorded retrieval fixtures; Ask event mapping on recorded Responses stream fixtures; cross-tenant negative suite with the 001 recording doubles (Search, agent and Blob doubles record object names and containers); i18n parity; em dash check. Live on `dev` only (manual dispatch and merge to `main`): `scripts/brandbook_live_check.py` (probes, out-of-scope questions, direct mode, no-transcript scan, registry sweep) and the `@pytest.mark.live` cross-tenant suite; the existing single-image e2e gains an assertion that the enterprise run's `brand_knowledge.context` status is `ok` or `reused`.

**Target Platform**: `ca-jr-api` (internal ingress, 1 replica), `ca-jr-web`; Search in Sweden Central; Foundry project and `kb-model`, `chat`, `embed` in East US 2; desktop Chromium and Edge (console).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`, provisioning hooks in `infra/hooks`).

**Performance Goals**: `minimal` retrieval median under 3 s (probes, refine lookups); Brand Knowledge median under 10 s on a miss, under 1 s on reuse; Ask first text median under 8 s, stream cap 90 s; overview and editor pages p95 under 2 s; activation of a 40-page PDF under 15 minutes end to end.

**Constraints**: tenant only from the session; KB, connection and agent names only from the registry; api never creates Search objects, connections, agents or role assignments; browser never calls Search, Foundry, Blob or FastAPI directly; exact legal strings only from 008; brand terms never in the global blocklist; no stored Ask text; flat schemas; pinned preview versions with GA minimal fallback; single api replica (in-process rate limits and playbook cache are acceptable); quota-safe CI (no extra image runs).

**Scale/Scope**: 8 user stories, 65 FRs; 22 api paths (2 through BFF Route Handlers); console screens: Brand Book overview, upload, version detail, probes, Rubrik Guardian editor (weights, gates, terms, packs, locked values), diff, history, approval entry, sub-brands, co-brand rules, "Tanya brand book" panel; 3 run kinds; 4 new event types; 5 new Cosmos doc types; 1 knowledge source and KB per enterprise tenant (limit 10) plus the playbook pair; 2 demo tenants plus the test enterprise tenant.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | JSON operations are Server Actions in `lib/actions/brandbook/` and `lib/actions/brands/` via `internalFetch`. Two Route Handlers because a URL is required: the streamed file PUT (same pattern as 003) and the Ask stream (streaming answer); both are transport-only `proxyToBackend` stream proxies. Validation, activation and re-index are background runs returning `202 {runId}` with progress on the existing runs SSE route. The Ask stream is short (90 s cap, under the 240 s ingress cap) and not a background job by design (no persisted text). Files are opened through 001 per-blob read links. No credentials in client code. | Pass (justified interpretation) |
| II | Tenancy From the Token | Tenant from `TenantContext`; registry resolved from it; no tenant, KB, agent or path in requests or tool arguments; one KB per enterprise tenant with its own container and folder; Search identity read role scoped per container; agent tools bound to the tenant's KB connection and tenant-keyed `jr-mcp` connection; caches keyed by tenant; objects of other tenants return not found. Cross-tenant negative tests (PR and live) plus a registry sweep. | Pass |
| III | Rules as Data, Code Before Models | Rubric, profile, co-brand rules, sub-brand overlays, locks, ranges, probes, query templates and topics are versioned data; rule wording changes need no deploy; locked regulatory gates and pack terms cannot be edited or loosened; loosening needs Compliance; brand gates are evaluated through data-driven catalog patterns; tier values come from `tiers.yaml` and are never branched on in code (the hook is chosen by the brand's `source`, not by tier). | Pass |
| IV | Real Product Fidelity (Composite-Back) | Unchanged; brand knowledge only shapes shot specs and checks; co-brand partner products still come from 009 partner assets through composite-back. | Pass |
| V | Brand Guardian Order | Guardian order unchanged; the curated rubric keeps section 12 shape, loop cap 3, escalation `always` (locked); degraded brand knowledge never passes silently (flag plus Compliance review); human approval unchanged. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Retrieved text is never used as legal strings, prices or rule parameters (FR-023, SC-009); logo files are stored for the Composer and never sent to a model (seed logos rendered in code). | Pass |
| VII | Anti AI-Slop by Construction | No free prompt box added to the Studio; the Ask panel is a knowledge tool, not a generator. UI: Fluent 2 pure flat, no sparkle icons, no gradients, honest labels ("Tanpa rujukan", "mode langsung"). | Pass |
| VIII | Channel Packs Are the Output Contract | Channel minimum legal sizes in the profile mirror brand book section 8; 009 packs remain the output contract; effective values take the stricter of pack and brand. | Pass |
| IX | Model and Cost Ceilings | Only existing deployments: `kb-model` (the documented exception) for KB planning and verbalization, `chat` at `xhigh` for the agent (fallback `kb-model`), no Sol use, no `max`, no Astra. Retrieval and Ask usage recorded in `usage_ledger`; one `low` retrieval per run; `minimal` elsewhere; 0 credits. | Pass |
| X | Observability and Auditability | Spans for retrieval, activation steps and Ask (mode, model, latency, citations, guardrail notices) with `jagarupa.*` attributes; audit entries for every brand book and editor action; runs pin brand, overlay and brand book versions so asset audit records list them. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity everywhere (api to Search, Blob, Cosmos, Foundry; Search to Blob and `ai-jr-eus2`; project to Search); no new secrets. Guardrails: G1 on questions and editor texts, G3 on retrieved passages, `jr-guardrail` tool call and tool response controls on the agent, Prompt Shields at upload. Files stay in Indonesia Central; Search index (Sweden Central) and model processing (East US 2) disclosed on the upload screen and privacy notice. No stored Ask transcripts. Demo: reads plus Ask only. Seed is fictional. | Pass |
| XII | Bahasa First, i18n From Day One | All console copy, validation messages, lock reasons, disclosures and Ask UI in `messages/{id,en}.json` from the first commit; agent instructions Bahasa first; answers follow question language. Console desktop-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | 15 contract files frozen in Phase 1 (flat); PR contract, tenancy, grammar, lock and mapping tests without Azure; live checks on `dev` only; no extra image generation; no mock mode (recorded fixtures are parser inputs, not a runtime mode). | Pass |
| XIV | Writing Style: No Em Dashes | Specs, copy, agent instructions, seed files and code checked by the repo em dash check. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. Justified interpretations are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/012-enterprise-brand-book/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (OpenAPI fragment, schemas, patches, grammar, error codes, examples)
├── checklists/          # requirements.md, brand-knowledge-governance.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
contracts/
├── brandbook/{ask-request.v1,ask-event.v1,knowledge-registry.v1,brand-book-version.v1}.schema.json, examples/
├── brand/{enterprise-profile.v1,enterprise-brand-version.v1,enterprise-brand-draft.v1,sub-brand-overlay.v1}.schema.json, rubric.v1 (patched), examples/
├── campaign/brand-context.v1.schema.json
├── events/run-event.v1.schema.json            # + brandbook.* and brand_knowledge.* events
└── openapi/api.snapshot.json                  # + 012 paths

services/api/
├── app/
│   ├── api/v1/{brand_books.py, brand_ask.py, brands_editor.py}     # thin routes
│   ├── brandbook/
│   │   ├── registry.py            # KnowledgeRegistry.get, cache epoch, operation lock
│   │   ├── uploads.py             # declare, streamed PUT, commit
│   │   ├── validate.py            # run kind brand_book_validate (pypdf, logos, screening)
│   │   ├── rules_md.py            # brand-rules.md grammar
│   │   ├── activate.py            # run kinds brand_book_activate and brand_book_reindex
│   │   ├── indexing.py            # knowledge source sync, status, orphan purge
│   │   ├── probes.py
│   │   ├── retrieval.py           # KB retrieve (low, minimal), fallback, parsing, version filter
│   │   ├── citations.py           # rule id extraction, topics
│   │   ├── knowledge_hook.py      # EnterpriseBrandKnowledge, UmkmPlaybookKnowledge (006 hook)
│   │   ├── cache.py               # brand_context_cache
│   │   ├── ask/{service.py, stream_map.py, direct.py, limits.py}
│   │   └── editor/{locks.py, validate.py, classify.py, drafts.py, publish.py, diff.py, subbrands.py, cobrand.py}
│   ├── brand/service.py           # 004 resolve: enterprise versions, sub-brand merge, optional brand_id
│   ├── campaign/{admission.py, executors/brand_knowledge.py, executors/art_director.py}  # 006 additive: pins, sub-brand pick, refine lookups
│   ├── guardian/catalog.py        # 007 pattern entries, co-brand checks
│   ├── composer/cobrand.py        # 009 reads profile.cobrand
│   └── core/errors.py             # + 012 codes
├── config/brandbook/{limits,queries,topics,rule_id_patterns,subbrand_allowlist,cobrand}.yaml
├── config/tiers.yaml              # + enterprise.rubricLocks, run kind prices
├── scripts/{seed_enterprise_brandbook.py, brandbook_live_check.py, brand_knowledge_check.py, render_kawung_logo.py}
└── tests/{contract,brandbook,tenancy}/, tests/fixtures/brandbook/

app/
├── (console)/console/brand-book/{page.tsx, upload/page.tsx, versions/[versionId]/page.tsx, probes/page.tsx}
├── (console)/console/brands/{page.tsx, [brandId]/page.tsx, [brandId]/edit/page.tsx, [brandId]/diff/page.tsx, [brandId]/history/page.tsx}
├── api/v1/brand-books/uploads/[versionId]/files/[fileKey]/route.ts   # streamed PUT proxy
└── api/v1/brand-book/ask/route.ts                                      # Ask stream proxy
components/brandbook/   # overview, status-card, upload-panel, validation-report, probe-table, ask-panel, citation-chip
components/brands/      # rubric-editor (weights, gates, terms, packs), locked-badge, diff-table, approval-bar, subbrand-list, cobrand-form
lib/actions/brandbook/  # overview, uploads, activate, reindex, probes, file links
lib/actions/brands/     # list, options, draft, submit, approve, reject, rollback, diff, sub-brands
lib/hooks/use-ask-stream.ts
lib/demo/demo.config.ts # + POST /api/v1/brand-book/ask
lib/nav/                # "Brand Book", "Rubrik Guardian" console entries
messages/{id,en}.json   # brandbook.*, brands.*, ask.*, errors.*

infra/
├── hooks/postprovision.d/{60_enterprise_knowledge.py, 61_umkm_playbook.py, 62_seed_enterprise_brandbook.py}
├── hooks/postprovision.d/35_foundry_jr_mcp.py      # 011, updated: attach to agents named in registries
├── data/search/{ks-brandbooks.template.json, kb-brand.template.json, kb-brand.instructions.md, ks-umkm-playbook.json, kb-umkm-playbook.json}
├── data/foundry/{jr-brand-agent.instructions.md, guardrails/jr-guardrail.json}
├── data/brandbooks/nusantara-prima/{nusantara-prima.brand-book.pdf, brand-rules.md, rubric.yaml, profile.json, probes.json, subbrand-prima-muda.json, logos/}
└── data/playbook/umkm/*.md
scripts/render-brandbook-pdf.ts
docs/deployment/{00-conventions.md, 05-*.md}, docs/architecture/overall-flow.md, .agent/docs/{architecture,agents-and-tools,backend}.md
```

**Structure Decision**: Follow the 001 to 011 vertical slices: a new `brandbook` api slice owns registry, files, indexing, retrieval, Ask and the editor; small additive edits land in the 004 brand service, 006 executors, 007 catalog and 009 co-brand code through their existing hooks. Provisioning is data-plane Python in `infra/hooks/postprovision.d/` (002 extension point). No new service or container app.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Justified interpretation of I: two Route Handlers (streamed upload PUT, Ask stream) and file read links | Constitution I allows Route Handlers when a URL is required (streaming); 003 precedent for uploads and read links | Server Actions cannot stream request bodies with progress or stream responses to an event-source style reader; proxying PDFs through the BFF for viewing doubles egress |
| Ask as a direct stream instead of a background run with persisted events | Answers are short (90 s cap) and must not be persisted (no-transcript decision, UU PDP minimization) | Run lifecycle persists every event in Cosmos, which would store answer text and add latency |
| Operator-only provisioning per enterprise tenant | Role assignments and project connections need rights the api identity must not hold | Self-service provisioning would grant the api role-assignment rights (privilege escalation) |
| Recorded retrieval and Responses stream fixtures in PR tests | Constitution requires cross-tenant and contract tests on every PR without Azure; fixtures only feed parsers and the recording doubles (inherited 001 practice) | Live-only tests would not run on PRs; this is not a runtime mock mode |
