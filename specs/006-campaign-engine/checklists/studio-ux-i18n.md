# Studio UX, Copy and i18n Requirements Checklist: Campaign Engine and Studio

**Purpose**: Unit tests for the requirements text of the Studio brief, timeline, contact sheet, copy engine and localization
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): seller mobile UX (and desktop layout of the same PWA), anti-slop UI rules, Bahasa-first copy quality and i18n; depth: standard review; audience: web implementers and the product reviewer. Assumptions: engine safety and tenancy are covered by `engine-safety-tenancy.md`.

## Brief Form

- [ ] CHK001 Is the absence of any free scene prompt stated, with explicit bounds on every free-text item? [Clarity, Spec §FR-001]
- [ ] CHK002 Are all UMKM brief fields and their option catalogs listed? [Completeness, Spec §FR-002]
- [ ] CHK003 Are the data-driven visible and required brief field sets defined? [Completeness, Spec §FR-002, §FR-015] (FR-003 removed by descope 2026-09-30)
- [ ] CHK004 Are field validation rules (prices, periods, URLs) specified with localized error expectations? [Clarity, Spec §FR-005]
- [ ] CHK005 Is the halal and registration display behavior defined for missing, expired and valid data? [Coverage, Spec §FR-004, US2 scenario 4]
- [ ] CHK006 Is the pre-start estimate content (IDR, credits, N, loop cap) and the disabled state without an estimate specified? [Completeness, Spec §FR-006]
- [ ] CHK007 Is the tap and time budget for starting a run quantified? [Measurability, Spec §SC-001]

## Timeline and Contact Sheet

- [ ] CHK008 Is every event type mapped to a visible timeline behavior on mobile and desktop layouts? [Coverage, Spec §FR-060, §FR-059]
- [ ] CHK009 Are reconnect, reload and expired-events states specified with user-visible text? [Completeness, Spec §FR-061, US5]
- [ ] CHK010 Is the contact sheet interaction (open, pick, chips, timeout, duplicate pick) fully specified? [Completeness, US6, Spec §FR-039 to §FR-041]
- [ ] CHK011 Is the "Hemat kuota" explanation for reduced N required in the UI? [Clarity, US6 scenario 3, Spec §FR-038]
- [ ] CHK012 Are findings rendering requirements (outlined regions, short notes, rule ids in the desktop two-pane layout) defined? [Clarity, Spec §FR-060, US5 scenario 6]
- [ ] CHK013 Are cancel confirmation and refund display requirements specified? [Completeness, US5 scenarios 3 and 4]
- [ ] CHK014 Are replay labels required on every surface that shows a replay run? [Consistency, Spec §FR-068, US9]

## Anti-Slop UI and Accessibility

- [ ] CHK015 Are the anti-slop UI prohibitions (gradients, sparkle icons, emoji-as-icons, shimmer "AI is thinking") explicit? [Completeness, Spec §FR-062]
- [ ] CHK016 Are motion limits and reduced-motion behavior specified? [Clarity, Spec §FR-062]
- [ ] CHK017 Are touch target, contrast and focus requirements for the contact sheet and brief form defined? [Gap]
- [ ] CHK018 Is mobile data usage for candidate previews addressed (image sizes, lazy loading)? [Gap, constitution XII]

## Copy Engine

- [ ] CHK019 Are register presets, sapaan and emoji budgets tied to the brand data rather than hard-coded? [Consistency, Spec §FR-052]
- [ ] CHK020 Are copy limits quantified in the campaign profile (words, exclamations, hashtags, em dashes)? [Measurability, Spec §FR-053, §SC-009]
- [ ] CHK021 Is "Bahasa written natively, English derived" stated as a testable order of operations? [Clarity, Spec §FR-052, US7 scenario 3]
- [ ] CHK022 Is the placeholder rule for prices, registration numbers and disclaimers unambiguous? [Clarity, Spec §FR-054]
- [ ] CHK023 Is the behavior after a failed rewrite (flagged copy) defined and visible to the user? [Coverage, Spec §FR-053, US7 scenario 2]

## Localization

- [ ] CHK024 Is the requirement that all Studio, timeline, chip, refusal, error and progress strings live in both message files explicit? [Completeness, Spec §FR-073]
- [ ] CHK025 Are refusal messages required to name the field and a suggested fix in Bahasa? [Clarity, Spec §FR-011]
- [ ] CHK026 Is the casual seller register for UI copy specified? [Consistency, Spec §FR-073]
- [ ] CHK027 Is Rupiah formatting required wherever cost appears (estimate, actual, refund)? [Consistency, Spec §FR-006, §FR-066]
