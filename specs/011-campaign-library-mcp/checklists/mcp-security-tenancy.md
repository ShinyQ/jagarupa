# MCP Security, Tenancy and Campaign Library UX Requirements Checklist: Campaign Library and MCP Server

**Purpose**: Unit tests for the requirements text of the MCP server's authentication and tenant resolution, tool contracts, guardrails, approval boundary, style reference safety and the campaign library UX (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): security and tenancy of an externally reachable MCP server (constitution II, XI; doc 15 risks), contract flatness and freezing (XIII), approval boundary (V, 010 FR-032), style reference safety (VI), observability (X) and the campaign library UX with i18n and accessibility (VII, XII). Depth: formal release gate. Audience: PR reviewers and implementers of 011 and consumers in 006, 008 and 010. Assumptions: Foundry agent definition (`jr-playbook-agent`, 008) is judged only as an interface; rate limit values are judged for completeness and configurability, not for capacity sizing.

## Requirement Completeness

- [x] CHK001 Are all four tools specified with inputs, outputs, annotations, caller classes allowed and error codes? [Completeness, Spec §FR-003, §FR-013, §FR-016 to §FR-020, contracts/mcp/]
- [x] CHK002 Is every refusal case of tenant resolution enumerated (missing key, unknown key, missing token, expired, wrong audience, wrong class, ambiguous caller, suspended tenant)? [Completeness, Spec §FR-008 to §FR-011, US2]
- [x] CHK003 Are key rotation requirements defined for the workflow key, tenant keys and the signing key? [Completeness, Spec §FR-009, Edge Cases]
- [x] CHK004 Are fallback requirements defined for every workflow use of MCP (save, style memory, Art Director tools)? [Completeness, Spec §FR-023, §FR-024, §FR-025]
- [x] CHK005 Are audit entries listed for every write and security-relevant event (save, G3 drop, key rotation, style reference use)? [Completeness, Spec §FR-033]
- [x] CHK006 Are index field additions and their writers (011 save, 010 add_approved) specified? [Completeness, Spec §FR-046, contracts/assets-idx.campaign-fields.json]
- [x] CHK007 Are empty, loading, error and unavailable-search states defined for the grid, detail, "Mirip ini" and the Studio style section? [Completeness, Spec §FR-035, US3-4, US4-6, Edge Cases]
- [x] CHK008 Are permissions for viewing, reusing and opening the audit link specified for the tenant owner and demo sessions? [Completeness, Spec §FR-040]

## Requirement Clarity

- [x] CHK009 Is "tenant from server context" defined precisely for each caller class, including where the tenant is re-verified? [Clarity, Spec §FR-010, §FR-011, §FR-014]
- [x] CHK010 Is the token lifetime, skew, audience and binding (tenant, run) quantified? [Clarity, Spec §FR-010, contracts/tenant-context-token.v1.schema.json]
- [x] CHK011 Is "flat schema" defined with testable rules (combinators, type arrays, nullables, sentinels, bounds)? [Clarity, Spec §FR-004]
- [x] CHK012 Is the derivation of `ready_for_approval` versus `needs_review` stated in terms of 007 and 008 outcomes? [Clarity, Spec §FR-020]
- [x] CHK013 Are similarity exclusions (self, duplicates, same campaign and channel) and the image-vector fallback stated unambiguously? [Clarity, Spec §FR-016]
- [x] CHK014 Is the style slot order (pins, memory, library fallback) and the total cap stated with the engine limit interaction? [Clarity, Spec §FR-042]

## Requirement Consistency

- [x] CHK015 Do the tool argument names and id patterns match 003, 006, 009 and 010 identifiers (`la-`, `sku-`, `cr-`, `ca-`, `r-`, channel and occasion ids)? [Consistency, contracts/mcp/, 009 data model §11]
- [x] CHK016 Is `validate_channel_spec` identical to the frozen 009 schema, and are its error semantics consistent with the other tools? [Consistency, Spec §FR-019, contracts/error-codes.md]
- [x] CHK017 Is "never approved" consistent across the spec, tool schemas, final asset schema and 010 FR-032? [Consistency, Spec §FR-021, contracts/final-asset.v1.schema.json]
- [x] CHK018 Are the MCP identity's roles in 002 reconciled with the no-direct-data-access design? [Consistency, Spec §FR-048, data-model §11]
- [x] CHK019 Are the constitution XI secret rule and the new per-tenant key secrets reconciled explicitly? [Consistency, Plan Constitution Check XI, research R3, R4]

## Acceptance Criteria Quality

- [x] CHK020 Can SC-001 and SC-002 be verified by an automated test matrix on every PR? [Measurability, Spec §SC-001, §SC-002, §FR-051]
- [x] CHK021 Are latency targets stated per caller class and tool with percentiles? [Measurability, Spec §SC-005]
- [x] CHK022 Is SC-009 (style memory quality) defined with a sample size and comparison rule? [Measurability, Spec §SC-009]
- [x] CHK023 Is SC-006 (MCP visible in trace) testable from telemetry with a time bound? [Measurability, Spec §SC-006]

## Scenario and Edge Case Coverage

- [x] CHK024 Are requirements defined for the MCP server being down, slow, rate-limited or serving a changed tool list during a run? [Coverage, Edge Cases, Spec §FR-023, §FR-025]
- [x] CHK025 Are requirements defined for approved assets later deleted, consent changes and approval withdrawal reaching all tool results and the UI? [Coverage, Edge Cases, Spec §FR-047]
- [x] CHK026 Are replay runs and re-composed assets addressed for save and idempotency? [Coverage, Edge Cases, data-model §1]
- [x] CHK027 Are oversized inputs (4 MiB transport cap versus the 009 inline image limit) addressed? [Coverage, Spec §FR-007, US7-3]
- [x] CHK028 Is it specified that style memory and pins are limited to the brief's brand? [Coverage, Spec §FR-041, §FR-042]

## Security and Privacy

- [x] CHK029 Is it specified that tool outputs contain no links, paths, tenant ids, personal data or generated reason text? [Security, Spec §FR-006, §FR-017, §FR-026]
- [x] CHK030 Are G3 requirements specified for both the in-process workflow path and the Foundry-hosted path, including fail-closed behavior? [Security, Spec §FR-027, §FR-028]
- [x] CHK031 Is it specified that keys and tokens never appear in logs, spans or errors? [Security, Spec §FR-008, §FR-030]
- [x] CHK032 Is `save_asset` unreachable from any Foundry-hosted model by requirement, not only by configuration? [Security, Spec §FR-013]
- [x] CHK033 Is it specified that composed images and logos are never sent to an image engine as style references? [Security/Brand, Spec §FR-043, §SC-008]
- [x] CHK034 Is the data residency of screening and search processing for connection callers disclosed or covered by existing consent text? [Privacy, Assumptions]

## UX, i18n and Accessibility

- [x] CHK035 Are all new UI strings required to be in i18n files with Bahasa default and English toggle? [i18n, Spec §FR-034]
- [x] CHK036 Are accessibility requirements (keyboard, focus, touch targets, alt text, not color alone) stated for grid, filters and detail? [Accessibility, Spec §FR-034]
- [x] CHK037 Are the Studio style section states (pinned, memory, none available, off) and their copy defined? [UX, Spec §FR-044, US4]
- [x] CHK038 Is the seller flow to find a past campaign bounded in taps and time? [UX, Spec §SC-007]

## Dependencies and Assumptions

- [x] CHK039 Is the dependency on 008 for `jr-playbook-agent` creation, guardrail attachment and the in-app approval denial stated with a fallback verification path? [Dependency, Assumptions, Spec §FR-048, quickstart §5]
- [x] CHK040 Is the assumption that demo library content comes only from real human approvals stated and reflected in the quickstart? [Assumption, Assumptions, quickstart Prerequisites]

## Walk (implementation, 2026-09-30)

All items answered by spec, plan, research and contracts; implementation evidence: CHK002, CHK009, CHK010 `services/mcp/app/auth/*`, `services/api/app/tenancy/tool_context.py`, tests `services/mcp/tests/auth/`, `services/api/tests/tenancy/test_tool_context.py`; CHK011 `scripts/lint-mcp-schemas.mjs` tool rules; CHK012 `final_assets.derive_review` (table test); CHK017 no `approved` property test and approval reset on new content; CHK018 mcp data roles removed in `infra/main.bicep`; CHK020 cross-tenant tests for every tool and library operation run on every PR; CHK024 `test_fallback.py` (connect, timeout, 5xx, 429, drift, signing failure); CHK030 `screening.py` and G3 on style memory captions; CHK033 base-only tests and engine flow test. Deferred: CHK004 Art Director tools (#46). Live-only: CHK021, CHK023 (#45).
