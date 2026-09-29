# UX and i18n Checklist: Auto Brand Kit

**Purpose**: Unit-test the requirements for the mobile kit card, editing flow, progress and language before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus and assumptions (autonomous run): audience is the PR reviewer and designer; depth is release gate; focus on the UMKM mobile flow (constitution XII), anti-slop UI (VII) and Bahasa-first copy, because the kit card is the demo's onboarding moment.

## Flow and taps

- [x] CHK001 Is the number of taps to start a kit with defaults quantified? [Measurability, US1 scenario 1, SC-001]
- [x] CHK002 Is the end-to-end onboarding time and tap budget to a confirmed kit quantified? [Measurability, SC-001]
- [x] CHK003 Is the disabled state for too few eligible product photos specified with a remedy? [Edge Case, US1 scenario 6]
- [x] CHK004 Is the automatic first-onboarding start specified with its trigger condition? [Completeness, Spec §FR-007, Clarifications]
- [x] CHK005 Is live section-by-section fill and resume after reconnect specified? [Completeness, US1 scenario 2, §FR-009]

## Kit card editing

- [x] CHK006 Are the kit card sections and their order specified? [Completeness, Spec §FR-031]
- [x] CHK007 Are color edits (swap among candidates, custom color) and contrast feedback specified? [Clarity, Spec §FR-032, US2 scenarios 1 and 2]
- [x] CHK008 Is the number of font pairing choices specified? [Clarity, Spec §FR-017, §FR-033]
- [x] CHK009 Are preset toggling limits (4 to 6, one default) and previews on the seller's own photo specified? [Clarity, Spec §FR-020, §FR-021, US2 scenario 5]
- [x] CHK010 Is inline feedback for banned phrases specified, including which severities block confirmation? [Clarity, Spec §FR-035]
- [x] CHK011 Is conflict handling for concurrent edits specified with a user-facing outcome? [Edge Case, US2 scenario 7, §FR-036]
- [x] CHK012 Are diff markers and "keep from active" for regeneration drafts specified? [Completeness, Spec §FR-041]
- [x] CHK013 Are logo quality failures specified to degrade gracefully with a retake tip and wordmark option? [Edge Case, US1 scenario 5, §FR-011]

## Language and copy

- [x] CHK014 Is Bahasa the default with an English toggle and all copy in message files from the first commit? [Consistency, Spec §FR-057, SC-011]
- [x] CHK015 Is kit content required to be written natively in Bahasa with English rendered from it? [Clarity, Spec §FR-018, Assumptions]
- [x] CHK016 Are register presets, sapaan and emoji budgets defined per register? [Clarity, Spec §FR-018, contracts/catalogs.md]
- [x] CHK017 Are color names required in Bahasa? [Clarity, US1 scenario 3, §FR-015]
- [x] CHK018 Are error messages for caps, conflicts and invalid regulated formats required in Bahasa with the expected format? [Completeness, Spec §FR-006, US4 scenario 1]

## Visual design

- [x] CHK019 Is the Fluent 2 pure-flat constraint and the ban on sparkle icons, gradients and emoji icons stated for kit screens? [Consistency, Spec §FR-059, Constitution VII]
- [x] CHK020 Is the use of the seller's own photos instead of stock imagery required? [Clarity, Spec §FR-059]
- [x] CHK021 Is the brand book download available per version with language choice? [Completeness, Spec §FR-046, §FR-047, contracts/openapi.brand.yaml]

## Notes

- All items pass after the analyze pass.
