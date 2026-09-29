# UX and i18n Checklist: Platform Foundation

**Purpose**: Unit tests for the requirements on the two surfaces, Bahasa-first copy, PWA behavior and anti-slop UI rules.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md) | [plan.md](../plan.md)

**Chosen assumptions (no user interaction available)**: focus = seller PWA and console UX, i18n, anti-slop (constitution VII, XII); depth = standard; audience = PR reviewer and designer; visual polish of later feature screens excluded.

## Requirement Completeness

- [ ] CHK001 Are the destinations of the seller bottom navigation in this feature listed, with the rule for how later features add items without exceeding 5? [Completeness, Spec §FR-028, Plan R14]
- [ ] CHK002 Are the console navigation entries for this feature listed? [Gap, Plan R14]
- [ ] CHK003 Are empty, loading and error states specified for home, runs, settings and members screens? [Gap]
- [ ] CHK004 Is the "no access yet" page content (guidance, sign-out, language toggle) specified? [Completeness, Spec §FR-011]
- [ ] CHK005 Are requirements defined for how run progress is described to users (localized message keys, no raw codes)? [Completeness, Contracts §run.progress]

## Requirement Clarity

- [ ] CHK006 Is "3 taps from home" defined with the list of primary actions it applies to in this feature? [Clarity, Spec §FR-028]
- [ ] CHK007 Are Bahasa registers (santai for seller, formal Anda for console) defined with examples? [Clarity, Spec §FR-031]
- [ ] CHK008 Is "restrained motion" quantified (duration, easing, reduced motion)? [Clarity, Spec §FR-030]
- [ ] CHK009 Is the Rupiah and date format specified per language? [Clarity, Spec §FR-035]

## Requirement Consistency

- [ ] CHK010 Is surface selection by tenant tier consistent across spec assumptions, edge cases and plan routing? [Consistency, Spec §FR-027]
- [ ] CHK011 Do language precedence rules (device choice, tenant default, pre-sign-in default) agree between FR-036 and US6? [Consistency]
- [ ] CHK012 Are Fluent 2 pure flat rules consistent with the anti-slop rules of doc 20 where they differ (fonts, palette)? [Conflict, Spec §FR-030]

## Acceptance Criteria Quality

- [ ] CHK013 Is the 200 KB first-load budget measurable with a defined measurement point? [Measurability, Spec §FR-032]
- [ ] CHK014 Can "0 hard-coded strings" be objectively checked, with the excluded areas (design system primitives) stated? [Measurability, Spec §SC-006, Plan R13]
- [ ] CHK015 Is "usable within 3 seconds" defined with device and network profile? [Measurability, Spec §SC-005]

## Scenario and Edge Case Coverage

- [ ] CHK016 Are offline behaviors defined beyond the offline notice (for example an in-progress run page when connectivity drops)? [Coverage, Spec §FR-028, §US3]
- [ ] CHK017 Are requirements defined for the console opened on a phone and the seller surface on desktop? [Coverage, Spec §Edge Cases]
- [ ] CHK018 Is the fallback for a missing English string at runtime specified? [Coverage, Spec §Edge Cases]

## Non-Functional (Accessibility)

- [ ] CHK019 Are WCAG AA contrast, visible focus and minimum touch target requirements specified for both surfaces and both themes? [Completeness, Spec §FR-028, §FR-030]
- [ ] CHK020 Are screen reader requirements (language attribute per locale, labels for icon-only buttons) specified? [Gap]
