# Output Fidelity, Compliance, Tenancy and Export UX Requirements Checklist: Composer and Channel Export

**Purpose**: Unit tests for the requirements text of exact typesetting, channel packs as the output contract, non-generative channels, provenance and metadata, final-gate handoff, tenancy and the listing pack export UX (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): exact text and legal footers (constitution VI), channel packs as data and CH checks (III, VIII), real-product and real-photo guarantees (IV), provenance and personal metadata (VIII, XI), Guardian handoff and post fixes (V), tenancy and demo policy (II, XI), plus seller and console export UX with i18n (XII); depth: formal release gate; audience: PR reviewers and implementers of 009 and consumers in 007, 008, 010 and 011. Assumptions: the approval gate (010) and MCP registration (011) are out of scope and judged only as interfaces; doc 09 platform values are research and are judged for completeness and traceability, not for platform correctness.

## Requirement Completeness

- [ ] CHK001 Are all catalog fields named in the feature request (size, ratio, max file size, format, overlay allowed, safe zones, text-area rules, prohibited content, verified flag, real-photo-only flag) required for every pack? [Completeness, Spec §FR-001, contracts/channel-pack-catalog.v1.schema.json]
- [ ] CHK002 Is every doc 09 placement and every brand book enterprise format listed with its group, and is the Tokopedia and TikTok Shop split explained? [Completeness, Spec §FR-002, §FR-004, contracts/channel-pack-catalog.md]
- [ ] CHK003 Is every text source on images (headline, subhead, CTA, price, promo values, registration number, required disclaimers, AI label) tied to an exact origin? [Completeness, Spec §FR-017, §FR-029]
- [ ] CHK004 Are missing-asset reasons enumerated for every way a channel can fail to produce a file? [Completeness, Spec §FR-009, Data Model §4]
- [ ] CHK005 Is a mapping from every `post` rule id that 007 and 008 can emit with target `composer` to a Composer operation specified, including the behavior for unmapped ids? [Completeness, Spec §FR-040, §FR-041, Research R17]
- [ ] CHK006 Are all 27 CH checks defined with activation, method, severity, fix route and owner registration? [Completeness, Spec §FR-042 to §FR-044, contracts/channel-pack-catalog.md]
- [ ] CHK007 Are audit contents for composed assets and for downloads and shares enumerated? [Completeness, Spec §FR-054, §FR-058]
- [ ] CHK008 Are requirements defined for the 12 unverified doc 09 items and how they surface to users? [Completeness, Spec §FR-007, §FR-008]

## Requirement Clarity

- [ ] CHK009 Is "effective safe zone" defined unambiguously (per-side maximum of pack and brand margins, union for a shared vertical file)? [Clarity, Spec §FR-020]
- [ ] CHK010 Is contrast measurement defined with a formula, background sampling rule and role-specific thresholds? [Clarity, Spec §FR-023, Research R9, Assumptions]
- [ ] CHK011 Are legal and headline minimum sizes quantified for both tiers and every layout class? [Clarity, Spec §FR-021, Assumptions, contracts/channel-pack-catalog.md]
- [ ] CHK012 Is the grade order (LUT, vignette, sharpen, grain after resize, overlays on top) stated so a reviewer can verify it from output? [Clarity, Spec §FR-014, §FR-015]
- [ ] CHK013 Is the upscale limit and the no-padding rule stated for crops from masters and real photos? [Clarity, Spec §FR-010, §FR-012, Edge Cases]
- [ ] CHK014 Is "exportable" defined as a combination of approval status and open BLOCKER findings, with lock reasons? [Clarity, Spec §FR-049, contracts/listing-pack.v1.schema.json]

## Requirement Consistency

- [ ] CHK015 Are the 006 seed ids, fields and values preserved by the extended catalog, with a stated rule for conflicts between the seed and this feature's table? [Consistency, Spec §FR-001, contracts/channel-pack-catalog.md Notes]
- [ ] CHK016 Do `generationMode` and the platform AI rule agree for every pack (real photo only for `none`, Mode A for marketplace mains)? [Consistency, Spec §FR-005, Research R3]
- [ ] CHK017 Is the composed-asset handoff consistent with the 007 `composed-asset-input.v1` role enum, including roles this feature adds? [Consistency, Spec §FR-036, contracts/README.md]
- [ ] CHK018 Is CH-011 (no QR codes) consistent with bank assets that need a terms URL or QR (brand book section 7), given CH-011 activates only from pack prohibitions? [Consistency, Conflict, contracts/channel-pack-catalog.md]
- [ ] CHK019 Are the C2PA statements in the constitution, doc 09 CH-018 and the 005 pilot-only re-sign reconciled in one rule? [Consistency, Spec §FR-033, §FR-034, Clarifications Q3]
- [ ] CHK020 Is the brand book story safe zone (top 250, bottom 340) reconciled with the Meta pack zone (269, 672) through the per-side maximum rule? [Consistency, Spec §FR-020, contracts/channel-pack-catalog.md]

## Acceptance Criteria Quality

- [ ] CHK021 Can SC-001 to SC-005 be measured on the golden set without implementation knowledge (sizes, caps, overlay absence, OCR exactness, metadata read-back)? [Measurability, Spec §SC-001 to §SC-005]
- [ ] CHK022 Is the composition time target (SC-006) defined from a clear start and end event? [Measurability, Spec §SC-006]
- [ ] CHK023 Is the tap count for share and ZIP (SC-007) defined from a named starting screen? [Measurability, Spec §SC-007]

## Scenario Coverage

- [ ] CHK024 Are requirements defined for runs whose selected channels are all non-generative (Mode A and food only), including candidate absence in the handoff? [Coverage, Spec §US2, §US5, contracts/README.md]
- [ ] CHK025 Are re-compose requirements defined for the final-gate post route, including which assets change and the attempt limit? [Coverage, Spec §FR-039, §US6]
- [ ] CHK026 Are co-brand refusal paths defined (non-enterprise tenant, missing permission, deleted partner asset)? [Coverage, Spec §FR-030, §US7, Edge Cases]
- [ ] CHK027 Are halal certificate changes between run start and composition covered? [Coverage, Spec §FR-028, Edge Cases]

## Edge Case Coverage

- [ ] CHK028 Is the behavior defined when the quality search cannot meet a tight cap (300 KB, 200 KB)? [Edge Case, Spec §FR-031, Edge Cases]
- [ ] CHK029 Is text overflow behavior defined separately for headlines and legal text, with no truncation? [Edge Case, Spec §FR-022, Clarifications Q4]
- [ ] CHK030 Are missing glyphs, emoji and ALL CAPS handling specified? [Edge Case, Spec §FR-018, Edge Cases]
- [ ] CHK031 Is the catalog version used by a re-compose after a new deploy specified? [Edge Case, Spec §FR-006, Edge Cases]

## Non-Functional Requirements

- [ ] CHK032 Are tenancy requirements explicit for composed assets, ZIPs, read links, validation references and partner assets, each with a negative test obligation? [Security, Spec §FR-046, §FR-059, §SC-009]
- [ ] CHK033 Is personal metadata removal specified as a closed list and verified by read-back? [Privacy, Spec §FR-032, §FR-035]
- [ ] CHK034 Are Content Safety requirements for composed assets specified with failure behavior? [Safety, Spec §FR-037, Clarifications Q5]
- [ ] CHK035 Is determinism of composition specified, including the grain seed? [Reliability, Spec §FR-063]
- [ ] CHK036 Are demo-session behaviors for listing packs specified without widening the demo mutation allowlist? [Security, Spec §FR-060, Plan Complexity Tracking]
- [ ] CHK037 Are observability attributes and counters for composition specified? [Observability, Spec §FR-061]

## UX and i18n

- [ ] CHK038 Are listing pack card contents (preview, file facts, status, advice label, captions, missing reasons with retake tips) specified for both surfaces? [UX, Spec §FR-047]
- [ ] CHK039 Is the safe-zone overlay specified as flat outlines that never alter files, consistent with the pure flat design rules? [UX, Spec §FR-048, §FR-062]
- [ ] CHK040 Are share fallbacks specified for browsers without file sharing, with no WhatsApp Business API? [UX, Spec §FR-051]
- [ ] CHK041 Are upload guides specified per marketplace, catalog and food channel with i18n keys checked in CI? [i18n, Spec §FR-052, §FR-005]
- [ ] CHK042 Are all user-facing strings (labels, reasons, CH explanations, advice labels) required to live in message files or catalog-referenced keys in Bahasa and English? [i18n, Spec §FR-062, §FR-044]

## Dependencies and Assumptions

- [ ] CHK043 Are the interfaces consumed from 006, 007, 008 and 003 listed with the additive changes this feature makes to each? [Dependency, contracts/README.md, Plan Structure Decision]
- [ ] CHK044 Is the dependency on 010 approval status specified with the behavior before 010 exists? [Dependency, Spec §FR-049, Clarifications Q2]
- [ ] CHK045 Is the `validate_channel_spec` contract frozen in a form 011 can register unchanged (flat, no combinators)? [Dependency, Spec §FR-045, contracts/mcp/validate_channel_spec.json]
