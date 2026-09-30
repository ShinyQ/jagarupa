# UX and i18n Checklist: Image Engine Providers

**Purpose**: Unit-test the requirements for the engine selector, settings screen, probe and run timeline copy on the seller surface (mobile and desktop).
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus and assumptions (autonomous run, no user questions): audience is the PR reviewer; depth is standard; focus on mobile-first seller UX that also works on desktop, Bahasa-first copy and the anti-slop UI rules (constitution VII, XII) for the selector and fallback visibility.

## Selector and settings

- [x] CHK001 Are the options, their labels and which engines are offered fully specified? [Completeness, Spec §FR-004, §FR-005]
- [x] CHK002 Are speed and capability badges defined as a closed set with meanings? [Clarity, Spec §FR-014, contracts/openapi.images.yaml ImageEngine]
- [x] CHK003 Is the estimate format (Rupiah, credits, approximation label) specified? [Clarity, Spec §FR-014, US1 AS1, AS5]
- [x] CHK004 Is the update latency of estimates when channels change measurable? [Measurability, Spec US1 AS2, SC-001]
- [x] CHK005 Are loading and failure states of the estimate defined, including blocking start without an estimate? [Coverage, Spec §FR-014]
- [x] CHK006 Is the per-run fallback toggle's default source and meaning specified? [Clarity, Spec §FR-014, §FR-011]
- [x] CHK007 Are the settings screen's contents (unavailable engines, parity status, notices) specified? [Completeness, Spec US5 AS1, AS4]
- [x] CHK008 Are keyboard, touch and screen-reader requirements for the selector defined? [Coverage, Spec §FR-015]
- [x] CHK009 Is the design system constraint (Fluent 2 pure flat, no sparkle or emoji icons, no gradients) stated for the new UI? [Consistency, Spec §FR-015, Constitution VII]

## Timeline and messages

- [x] CHK010 Is the switch notice required to be plain Bahasa with from, to, reason and new estimate, shown once? [Clarity, Spec US4 AS2, AS3, §FR-041]
- [x] CHK011 Are waiting-for-quota and synthetic progress messages defined for non-streaming engines? [Coverage, Spec §FR-032, §FR-036]
- [x] CHK012 Is the "perlu ditinjau" flag for severity-2 outputs defined as visible to the user? [Completeness, Spec §FR-045]
- [x] CHK013 Are all new strings (labels, badges, tooltips, reasons, errors, probe scene names) required in both message files? [Completeness, Spec §FR-004, Constitution XII]
- [x] CHK014 Is the casual seller register addressed for the selector copy? [Consistency, Spec §FR-015]
- [x] CHK015 Are error codes for refused engines mapped to localized reasons? [Completeness, Spec §FR-009, contracts/error-codes.md]
- [x] CHK016 Is the probe experience (fixed scenes, no free prompt, result, cost and safety shown) defined? [Completeness, Spec US5 AS5, §FR-057]
