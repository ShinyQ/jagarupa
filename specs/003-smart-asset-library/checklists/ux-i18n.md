# UX and i18n Checklist: Smart Asset Library

**Purpose**: Unit tests for the requirements of the seller PWA library experience: mobile-first flow, feedback during long work, correction flows, localization and accessibility.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus and assumptions (autonomous run, no user input)**: depth = design review gate; audience = UI implementers and the demo owner; focus = UMKM hero flow on a mid-range Android over 4G, correction of AI output, Bahasa-first copy, anti AI-slop UI, accessibility. (Enterprise console removed by the 2026-09-30 descope.)

## Mobile-First Upload Flow

- [x] CHK001 Is the tap budget for starting an upload quantified? [Measurability, Spec §SC-002, US1-1]
- [x] CHK002 Are both camera capture and gallery multi-select required, plus a dedicated logo slot? [Completeness, Spec §FR-001]
- [x] CHK003 Is client-side downscaling specified with a size target and a fallback for undecodable formats? [Clarity, Spec §FR-002]
- [x] CHK004 Are per-file progress, automatic retry and leave-page confirmation specified? [Completeness, Spec §FR-004]
- [x] CHK005 Is the handling of more than 30 selected files defined? [Edge Case, Spec Edge Cases]
- [x] CHK006 Is the message for identical files already in the library defined? [Clarity, Spec §FR-020]

## Feedback During Processing

- [x] CHK007 Are live per-asset results and a batch counter required, with reconnect behavior? [Completeness, US1-2, US1-3, Spec §FR-010]
- [x] CHK008 Are time-to-first-result and time-to-complete targets quantified? [Measurability, Spec §SC-001]
- [x] CHK009 Is partial failure presentation (per-asset failed state with retry) defined? [Coverage, Spec §FR-024, Edge Cases]
- [x] CHK010 Is degraded behavior defined when search or the image similarity service is unavailable? [Edge Case, Spec Edge Cases, US7-2]

## Correcting the AI

- [x] CHK011 Are all product operations (rename, move, merge, split, cover) specified with outcomes? [Completeness, Spec §FR-034, US3]
- [x] CHK012 Is the persistence of user edits against later automatic processing required? [Clarity, Spec §FR-023, US3-6]
- [x] CHK013 Are duplicate overrides (choose primary, not a duplicate) specified? [Completeness, Spec §FR-035]
- [x] CHK014 Is the retake flow (link, compare, replace with confirmation) specified? [Completeness, Spec §FR-036, US2-3]
- [x] CHK015 Is concurrent-edit conflict messaging defined? [Edge Case, Spec §FR-039]

## Localization and Copy

- [x] CHK016 Are all user-facing strings (categories, bands, tips, consent, errors, progress) required to live in i18n files with Bahasa default and English toggle? [Completeness, Spec §FR-016, §FR-030, Plan XII]
- [x] CHK017 Is the retake tip catalog enumerated with stable ids and native Bahasa text? [Clarity, Spec §FR-016, Contracts retake-tips.md]
- [x] CHK018 Are quality bands named consistently across spec, UI copy and data ("Bagus", "Cukup", "Perlu foto ulang" = good, fair, poor)? [Consistency, US2, Spec §FR-015]
- [x] CHK019 Is the consent question wording and attestation defined? [Clarity, US5, Research R13, OpenAPI ConsentRequest]

## Visual Design and Accessibility

- [x] CHK020 Are Fluent 2 pure-flat and anti AI-slop UI rules required for the seller app? [Consistency, Spec §FR-030, Constitution VII]
- [x] CHK021 Are accessibility requirements (keyboard, focus, touch targets, alt text, not color alone) specified? [Gap, fixed: Spec §FR-030]
- [x] CHK022 Is an empty state defined for a new library? [Gap, fixed: Spec §FR-031]
- [x] CHK023 Is grid loading required to avoid full-size images and to page? [Clarity, Spec §FR-031, US6-5]
- [x] CHK024 Are desktop-viewport interactions (drag and drop, file picker, keyboard operation) specified? [Completeness, Spec §FR-001, §FR-030]
