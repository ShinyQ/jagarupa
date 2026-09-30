# Voice UX and Resilience Checklist: Voice Brief (Bahasa)

**Purpose**: Unit tests for the requirements of the seller-facing voice experience on mobile and 4G: capture, transcript review, mapping and highlights, failure states, localization and latency.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: mobile-first Bahasa UX for low-literacy sellers (constitution XII, doc 07), anti-slop UI (VII), 4G latency and failure states, demo readiness. Depth: standard. Audience: reviewer and designer at PR time.

## Capture

- [x] CHK030 Are all mic states listed with their copy and allowed transitions? [Completeness, Spec §FR-005, data-model §7]
- [x] CHK031 Is an accessible alternative to press-and-hold specified (tap toggle, keyboard, screen reader labels)? [Coverage, Spec §FR-002]
- [x] CHK032 Are recording limits (1 s minimum, 50 s warning, 60 s stop) consistent across spec, config and OpenAPI? [Consistency, Spec §FR-003, contracts/voice-config.v1]
- [x] CHK033 Are interruption cases (call, background, lock) defined with the resulting state? [Coverage, Spec §FR-006, US5 AS6]
- [x] CHK034 Is the mic button size and reach requirement measurable on a 360 px screen? [Measurability, Spec §FR-050]

## Transcript Review

- [x] CHK035 Is the transcript edit limit and the effect of an edit (re-screening, cleared mapping) specified? [Completeness, Spec §FR-015, FR-016, data-model §2]
- [x] CHK036 Is the visual treatment of low-confidence phrases and claim findings defined so they are distinguishable? [Clarity, Spec §FR-015, FR-018]
- [x] CHK037 Is re-sending the same recording in another spoken language bounded (once) and explained to the seller? [Clarity, Spec §FR-016, Edge Cases]

## Mapping and Highlights

- [x] CHK038 Are highlight triggers exhaustive and each tied to a measurable threshold? [Measurability, Spec §FR-031, research R8]
- [x] CHK039 Is the "do not overwrite typed values" rule defined for list fields (channels, facts, claims) as well as single fields? [Clarity, Spec §FR-032]
- [x] CHK040 Are defaults for unmentioned fields listed completely and labelled consistently ("dari pengaturan")? [Completeness, Spec §FR-029, US2 AS5]
- [x] CHK041 Is the "not usable" list defined with its reasons and where it appears? [Completeness, Spec §FR-030, brief-mapping.v1 notUsable kinds]
- [x] CHK042 Are Indonesian number words, slang amounts and relative dates specified with examples and ambiguity handling? [Clarity, Spec §Edge Cases, FR-028]
- [x] CHK043 Is the gating of "Mulai" by open highlights specified together with what remains available (estimate, pre-check)? [Completeness, Spec §FR-034, US2 AS9]

## Failure and Fallback

- [x] CHK044 Does every error code in the voice error table have a seller-facing message and next action? [Coverage, contracts/error-codes.md, Spec §FR-049]
- [x] CHK045 Is "typed brief always available" stated for every failure path including G1 unavailable and mapping failure? [Consistency, Spec §FR-001, FR-020, Edge Cases]
- [x] CHK046 Is retry after a lost upload response idempotent and specified with the key and window? [Completeness, Spec §FR-014]
- [x] CHK047 Is the resume-after-reload behavior specified (what is restored, for how long)? [Completeness, Spec §US5 AS8, FR-041]
- [x] CHK048 Are browser support expectations (Android Chrome, iOS Safari, in-app browsers) stated? [Gap, plan Target Platform]

## Latency

- [x] CHK049 Are latency targets defined per step and end to end, with network profile and percentile? [Measurability, Spec §SC-001, SC-002, US1 AS4, US2 AS10]
- [x] CHK050 Is behavior defined when the fallback model makes the target unreachable (honest progress, degraded flag)? [Coverage, Spec §Edge Cases]

## Language and Demo

- [x] CHK051 Are spoken language default, switch and persistence rules consistent with the English toggle? [Consistency, Spec §FR-049, US6]
- [x] CHK052 Is phrase list content defined and its success measured? [Measurability, Spec §FR-009, SC-006]
- [x] CHK053 Is the demo path complete for a laptop without a usable mic (sample clip, same pipeline, labelled)? [Completeness, Spec §US7, FR-048]
- [x] CHK054 Are anti-slop UI constraints (no sparkle icons, gradients, emoji icons) explicitly applied to the voice components? [Consistency, Spec §FR-050]

## Notes

- IDs continue from `privacy-safety-tenancy.md` (CHK001 to CHK029).

## Implementation walk

- Walked at implementation (2026-09-30): all items satisfied by the spec and implemented in `components/campaign/voice/`, `lib/hooks/use-voice-brief.ts` and `app/voice/`. Latency (CHK049) and browser behavior (CHK048) are measured live on dev (needs-azure #57).
