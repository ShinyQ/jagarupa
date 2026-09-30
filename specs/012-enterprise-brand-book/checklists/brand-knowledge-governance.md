# Brand Knowledge, Tenancy and Governance Requirements Checklist: Enterprise Brand Book, Foundry IQ and Rubric Editor

**Purpose**: Unit tests for the requirements text covering per-tenant Foundry IQ isolation, retrieval and citation integrity, the Ask agent's guardrails and privacy, rubric governance (locks, loosening, approval, audit), sub-brands and co-brand rules, and the console UX (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): tenancy and isolation of knowledge bases and agents (constitution II), security and privacy of uploads, retrieval and Ask (XI, doc 13), compliance governance of rubric edits (III, V; persona Sari as veto holder), exact-text integrity (VI), model ceilings (IX), observability and audit (X), and console UX with i18n (VII, XII). Depth: formal release gate. Audience: PR reviewers and implementers of 012 and consumers in 006, 007, 008, 009, 010 and 011. Assumptions: preview Foundry IQ and Agent Service behavior is judged for stated fallbacks, not for vendor correctness; rule wording of the brand book is fictional and judged only for traceability.

## Requirement Completeness

- [ ] CHK001 Are all per-tenant Foundry IQ objects (container folder, knowledge source, KB, KB MCP connection, agent, Search role scope) and who creates them specified? [Completeness, Spec §FR-001 to §FR-005, Clarifications Q1]
- [ ] CHK002 Are the states and transitions of a brand book version fully enumerated, including retry after failure and supersession? [Completeness, Spec §FR-010, §FR-013, data-model §2]
- [ ] CHK003 Are upload limits defined for every file kind (PDF, rules file, logos) including count, size, pages and format checks? [Completeness, Spec §FR-008, §FR-009]
- [ ] CHK004 Are requirements defined for what happens to runs admitted during an activation or re-index? [Completeness, Spec Edge Cases, §FR-022, §FR-049]
- [ ] CHK005 Is every retrieval call site listed with its effort, maximum count and budget (Brand Knowledge, refine, Guardian gap fill, probes, playbook, Ask direct mode)? [Completeness, Spec §FR-018, §FR-020, §FR-026, §FR-035]
- [ ] CHK006 Are all Ask stream event types and their terminal conditions specified? [Completeness, Spec §FR-032, §FR-036, contracts/ask-event.v1.schema.json]
- [ ] CHK007 Are every locked rubric value and its source enumerated, including pack-contributed banned terms and mandatory packs? [Completeness, Spec §FR-041, §FR-042, §FR-044, §FR-045]
- [ ] CHK008 Is every loosening change type listed so classification is exhaustive? [Completeness, Spec Terms "Loosening change", §FR-048, research R13]
- [ ] CHK009 Are audit entries listed for every brand book, probe, editor, sub-brand and co-brand action? [Completeness, Spec §FR-052, data-model §12]
- [ ] CHK010 Are empty, not-provisioned, indexing, degraded and failed states specified for the Brand Book page and the Ask panel? [Completeness, Spec US1, US3, §FR-014, §FR-029]
- [ ] CHK011 Are demo-session permissions specified for every operation of this feature? [Completeness, Spec §FR-062, contracts/openapi.brandbook.yaml]

## Requirement Clarity

- [ ] CHK012 Is "tenant KB" resolution defined so that no request, tool argument or retrieved text can select a KB? [Clarity, Spec §FR-001, §FR-060]
- [ ] CHK013 Is the citation shape defined precisely enough to render "Brand Book hlm. N" or a rule id without guessing? [Clarity, Spec §FR-027, contracts/brand-context.v1.schema.json]
- [ ] CHK014 Is "discard chunks of other versions" defined with a testable rule (file naming with version)? [Clarity, Spec §FR-022, research R5, R7]
- [ ] CHK015 Is the BrandContext cache key and invalidation specified unambiguously? [Clarity, Spec §FR-019, research R9]
- [ ] CHK016 Are weight, pass threshold and ratio ranges quantified with inclusive bounds? [Clarity, Spec §FR-043]
- [ ] CHK017 Is "Compliance member other than the author" defined for users holding both Admin and Compliance roles? [Clarity, Spec §FR-048, Clarifications Q2]
- [ ] CHK018 Is the sub-brand overlay allowlist explicit and is "tighten only" defined per field? [Clarity, Spec §FR-053, contracts/sub-brand-overlay.v1.schema.json]
- [ ] CHK019 Are co-brand rule ranges and defaults quantified and tied to rule ids for citations? [Clarity, Spec §FR-056, data-model §7]
- [ ] CHK020 Is the GPT-6 rejection condition for the agent model fallback defined in observable terms? [Clarity, Spec §FR-034, research R10]

## Requirement Consistency

- [ ] CHK021 Are the Foundry IQ names consistent with `docs/deployment/00-conventions.md` and the 002 post-provision objects, with the re-pointing of `ks-brandbooks` stated? [Consistency, Spec §FR-003, research R1, R3]
- [ ] CHK022 Are the rubric numbers (8 criteria, 22 hard gates, pass 80, loop cap 3, escalation always) consistent across spec, seed data and locks? [Consistency, Spec §FR-040, §FR-041, §FR-058, SC-010]
- [ ] CHK023 Is the enterprise Brand object consistent with 004 `resolved-brand.v1` and `rubric.v1` (additive only)? [Consistency, Spec §FR-038, contracts/rubric.v1.patch.json, research R12]
- [ ] CHK024 Do co-brand rules align with the 009 co-brand layout and partner permission requirements without redefining them? [Consistency, Spec §FR-056, §FR-057, 009 FR-030]
- [ ] CHK025 Is the Ask path consistent with constitution I (Route Handler only where a URL is required) and with the no-transcript decision? [Consistency, Spec §FR-030, §FR-037, plan Complexity Tracking]
- [ ] CHK026 Are the degraded-knowledge requirements consistent with 007's "never a silent pass" and 010's review routing? [Consistency, Spec §FR-024, Clarifications Q5]

## Acceptance Criteria Quality

- [ ] CHK027 Is the KB quality bar (6 of 6 probes, minimum 5 of 6) measurable and tied to a named probe set? [Measurability, Spec SC-001, §FR-016]
- [ ] CHK028 Are latency targets for retrieval and Ask stated as medians with a measurement method? [Measurability, Spec SC-004, SC-005]
- [ ] CHK029 Is "0 legal strings from retrieved text" verifiable with a named test set? [Measurability, Spec SC-009, §FR-023]
- [ ] CHK030 Is "no stored Ask text" verifiable across Cosmos, logs and traces? [Measurability, Spec SC-011, quickstart E]

## Scenario and Edge Case Coverage

- [ ] CHK031 Are requirements defined for concurrent activations and stale draft saves? [Coverage, Spec Edge Cases, §FR-012, §FR-047]
- [ ] CHK032 Are scanned PDFs without text layers covered with an explicit confirmation step? [Edge Case, Spec Edge Cases, contracts/openapi.brandbook.yaml ActivateRequest]
- [ ] CHK033 Are KB limit exhaustion and preview API rejection covered with named errors and fallbacks? [Edge Case, Spec §FR-004, §FR-025]
- [ ] CHK034 Is role loss during editing covered? [Edge Case, Spec Edge Cases]
- [ ] CHK035 Are conflicts between the UMKM playbook and rules packs resolved in favor of packs? [Edge Case, Spec §FR-026, Edge Cases]

## Security, Privacy and Guardrails

- [ ] CHK036 Are indirect prompt injection defenses specified at every entry point (upload screening, G3 on passages, agent tool response controls, direct mode documents)? [Coverage, Spec §FR-009, §FR-021, §FR-033, §FR-035]
- [ ] CHK037 Is it specified that brand banned terms never enter the global blocklist? [Security, Spec §FR-044, research R15]
- [ ] CHK038 Is the residency disclosure content specified (Indonesia Central files, Sweden Central index, East US 2 processing)? [Compliance, Spec §FR-011, research R19]
- [ ] CHK039 Are agent instructions required to refuse legal clearance claims and configuration disclosure? [Security, Spec §FR-033]
- [ ] CHK040 Are cross-tenant negative tests enumerated for every object and a registry sweep defined? [Coverage, Spec §FR-061, SC-006]
- [ ] CHK041 Are rate limits specified for Ask, re-index and uploads? [Security, Spec §FR-015, §FR-031]

## UX, i18n and Accessibility

- [ ] CHK042 Are locked values required to show a reason and source in the editor? [UX, Spec §FR-041, contracts/openapi.brandbook.yaml EditorOptions]
- [ ] CHK043 Is the diff presentation specified per section with loosening highlights? [UX, Spec §FR-050]
- [ ] CHK044 Are uncited answers and direct-mode answers visually distinguished with i18n labels? [UX, Spec §FR-036, US3]
- [ ] CHK045 Are all new strings required in i18n files with Bahasa default and English toggle? [i18n, Spec §FR-063]
- [ ] CHK046 Are keyboard and screen reader requirements stated for the streaming Ask panel and citation chips? [Gap, Accessibility]

## Dependencies and Assumptions

- [ ] CHK047 Is the dependency on spike S4 stated with the concrete fallback when cross-region KB or MCP connection fails? [Dependency, Spec Assumptions, research R3, R4]
- [ ] CHK048 Is the 007 gate catalog pattern extension stated as a dependency with a fallback if unavailable? [Dependency, Spec Assumptions, contracts/guardian-gate-catalog.patch.json]
- [ ] CHK049 Is the handoff to 011 for attaching campaign tools to per-tenant agents specified? [Dependency, Spec §FR-033, research R10]
