# UX and Calendar Experience Checklist: Campaign Planner

**Purpose**: Unit tests for the requirements of the seller-facing planner experience: are calendar, wizard, plan progress, series look, reminders and localization requirements complete, clear and measurable.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: mobile-first seller UX in Bahasa (constitution XII), anti-slop UI (VII), cost transparency before confirm (IX), and empty, error and waiting states. Depth: standard. Audience: reviewer and designer at PR time.

## Calendar

- [ ] CHK031 Are month and quarter views defined for phone and desktop widths, including the breakpoint behavior? [Completeness, Spec §FR-007, research R16]
- [ ] CHK032 Is navigation range (current month to 12 months ahead) and plan horizon (3 months) consistent across spec, data model and contracts? [Consistency, Spec §FR-008, data-model §10]
- [ ] CHK033 Are empty states defined (no moments in a month, no province set, no custom moments)? [Gap]
- [ ] CHK034 Is the "already covered by a plan" indicator defined for occurrences? [Completeness, Spec §FR-007, calendar-view schema]

## Plan Wizard and Review

- [ ] CHK035 Is the "at most 6 steps to a confirmed plan" requirement traceable to concrete wizard steps? [Measurability, Spec §FR-056, SC-001, research R16]
- [ ] CHK036 Are per-item issue displays (BLOCKER, MAJOR confirmation, product not ready, date unset, engine) specified with the action the seller can take? [Completeness, Spec §FR-017, FR-019]
- [ ] CHK037 Is the estimate presentation (Rupiah format, credits, "perkiraan", covered count) specified for both item and total? [Clarity, Spec §FR-016, FR-018]
- [ ] CHK038 Are item brief edits limited to the 006 field rules with no free prompt box? [Consistency, Spec §FR-012, FR-013]

## Progress and Review

- [ ] CHK039 Are the seller-visible labels for every item state specified in Bahasa? [Completeness, Spec §US3, FR-029]
- [ ] CHK040 Is the refresh cadence and the live timeline behavior for the running item defined, including expired events? [Clarity, Spec §FR-030, FR-031, Edge Cases]
- [ ] CHK041 Is the per-item approval navigation defined (next and previous within plan) without bulk approve? [Clarity, Spec §FR-038]
- [ ] CHK042 Are series check results explained as advice with the metric breakdown and actions? [Clarity, Spec §FR-034 to FR-036, US4]

## Reminders

- [ ] CHK043 Are reminder kinds, offsets, local-time constraints and dedupe rules measurable? [Measurability, Spec §FR-040, FR-041, SC-009]
- [ ] CHK044 Is reminder copy restricted to titles, counts, dates and links (no custom names or brief text)? [Consistency, Spec §FR-041, research R14]

## Localization and Accessibility

- [ ] CHK045 Are all planner strings required in both message files from the first commit, with Bahasa default? [Completeness, Spec §FR-055]
- [ ] CHK046 Are accessibility requirements (contrast, touch targets, one-handed use at 360 px) specified measurably? [Measurability, Spec §FR-056]
- [ ] CHK047 Are anti-slop UI prohibitions (shadows, blur, gradients, sparkle icons, emoji icons) restated for planner components? [Consistency, Spec §FR-056]
