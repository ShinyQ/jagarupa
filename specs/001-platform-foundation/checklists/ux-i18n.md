# UX and i18n Checklist: Platform Foundation

**Purpose**: Unit tests for the requirements on the seller surface, Bahasa-first copy, PWA behavior and anti-slop UI rules.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md) | [plan.md](../plan.md)

**Chosen assumptions (no user interaction available)**: focus = seller PWA UX (mobile and desktop widths), i18n, anti-slop (constitution VII, XII); depth = standard; audience = PR reviewer and designer; visual polish of later feature screens excluded.

## Requirement Completeness

- [x] CHK001 Are the destinations of the seller bottom navigation in this feature listed, with the rule for how later features add items without exceeding 5? [Completeness, Spec §FR-028, Plan R14]
- [x] CHK003 Are empty, loading and error states specified for home, runs and settings screens? [Gap]
- [x] CHK004 Is the "no access yet" page content (guidance, sign-out, language toggle) specified? [Completeness, Spec §FR-011]
- [x] CHK005 Are requirements defined for how run progress is described to users (localized message keys, no raw codes)? [Completeness, Contracts §run.progress]

## Requirement Clarity

- [x] CHK006 Is "3 taps from home" defined with the list of primary actions it applies to in this feature? [Clarity, Spec §FR-028]
- [x] CHK007 Is the santai Bahasa register for the seller surface defined with examples? [Clarity, Spec §FR-031]
- [x] CHK008 Is "restrained motion" quantified (duration, easing, reduced motion)? [Clarity, Spec §FR-030]
- [x] CHK009 Is the Rupiah and date format specified per language? [Clarity, Spec §FR-035]

## Requirement Consistency

- [x] CHK010 Is the single seller surface (no tier-based routing) consistent across spec assumptions, edge cases and plan routing? [Consistency, Spec §FR-027]
- [x] CHK011 Do language precedence rules (device choice, tenant default, pre-sign-in default) agree between FR-036 and US6? [Consistency]
- [x] CHK012 Are Fluent 2 pure flat rules consistent with the anti-slop rules of doc 20 where they differ (fonts, palette)? [Conflict, Spec §FR-030]

## Acceptance Criteria Quality

- [x] CHK013 Is the 200 KB first-load budget measurable with a defined measurement point? [Measurability, Spec §FR-032]
- [x] CHK014 Can "0 hard-coded strings" be objectively checked, with the excluded areas (design system primitives) stated? [Measurability, Spec §SC-006, Plan R13]
- [x] CHK015 Is "usable within 3 seconds" defined with device and network profile? [Measurability, Spec §SC-005]

## Scenario and Edge Case Coverage

- [x] CHK016 Are offline behaviors defined beyond the offline notice (for example an in-progress run page when connectivity drops)? [Coverage, Spec §FR-028, §US3]
- [x] CHK017 Are requirements defined for the seller surface on desktop widths? [Coverage, Spec §FR-027, §Edge Cases]
- [x] CHK018 Is the fallback for a missing English string at runtime specified? [Coverage, Spec §Edge Cases]

## Non-Functional (Accessibility)

- [x] CHK019 Are WCAG AA contrast, visible focus and minimum touch target requirements specified for the seller surface in both themes? [Completeness, Spec §FR-028, §FR-030]
- [x] CHK020 Are screen reader requirements (language attribute per locale, labels for icon-only buttons) specified? [Gap]

Removed by descope (2026-09-30): CHK002 (console navigation).

## Verification against the implementation (2026-09-30)

Every item was checked against the spec and the code on `feat/001-platform-foundation-impl`:

- CHK001: bottom nav Beranda, Proses, Akun (`lib/nav/seller-menu.ts`), max 5 rule in FR-028.
- CHK003: `app/(seller)/app/{loading,error}.tsx` plus localized empty and error copy for home, runs, run detail, credits and settings.
- CHK005: `components/runs/run-timeline.tsx` renders `messageKey` through next-intl, never the raw key.
- CHK013: `scripts/check-seller-bundle.mjs` measures gzip first-load JS per `/app` route after `next build` (CI step).
- CHK014: `i18next/no-literal-string` (jsx-text-only) on `app/` and `components/` excluding `components/ui`, `components/charts`, `components/data` (unused template primitives).
- CHK015, CHK019: device and network measurement on a real phone is part of quickstart E, tracked in #20.
- CHK018: `lib/i18n/request.ts` merges Bahasa under English so a missing English key shows Bahasa at runtime, fixed during this review; CI parity check prevents it.
