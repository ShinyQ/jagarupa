# Guardian UX and i18n Requirements Checklist: Brand Guardian and Slop Detector

**Purpose**: Unit tests for the requirements text of the seller result overlay, fidelity slider, Detail toggle and localization
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): explainability for UMKM sellers on mobile, rule-level detail behind the Detail toggle, Bahasa-first i18n and anti-slop UI rules; depth: standard review; audience: web implementers and reviewers. Assumptions: verdict logic is covered by `guardian-rules-safety-tenancy.md`; the 006 timeline renders events and this feature adds the result overlay and the report projection behind it.

## Requirement Completeness

- [x] CHK001 Are the three seller finding groups and their membership rules (post applied, regenerated and resolved, open or needs review) defined? [Completeness, Spec §FR-053]
- [x] CHK002 Is the behavior for findings without regions specified? [Completeness, US5 scenario 2]
- [x] CHK003 Are the fidelity slider inputs (original crop, result crop, same size, outcome text) specified, including products that are not applicable? [Completeness, Spec §FR-055]
- [x] CHK005 Are loading, empty (no verdict yet) and error states for the report specified? [Completeness, Spec §FR-076]

## Requirement Clarity

- [x] CHK006 Is "friendly Bahasa explanation" defined as reviewed message keys per rule id and audience, not model text? [Clarity, Spec §FR-054]
- [x] CHK007 Is the "Detail" toggle content (rule ids, scores, judges, versions) explicit for the seller view? [Clarity, Spec §FR-056]
- [x] CHK008 Is red-pen outline scaling across viewport sizes and orientations specified? [Clarity, US5 scenario 1]

## Requirement Consistency

- [x] CHK009 Do the seller groups and the Detail toggle use the same finding status values (`open`, `fixed_in_post`, `resolved`)? [Consistency, Data Model §2, §11]
- [x] CHK010 Is BLOCKER non-dismissibility consistent between the seller view and the 006 result view? [Consistency, Spec §FR-057, 006 §FR-047]
- [x] CHK011 Are UI rules consistent with the anti-slop constitution (Fluent 2 pure flat, no gradients, sparkle icons or shimmer)? [Consistency, Constitution VII]

## Accessibility and Localization

- [x] CHK012 Are keyboard and screen reader requirements defined for the overlay notes and slider? [Completeness, Spec §FR-075]
- [x] CHK013 Is color not the only signal for severity in red-pen marks and tables? [Completeness, Spec §FR-075]
- [x] CHK014 Is i18n parity required for every Guardian-owned rule id in both languages? [Completeness, Spec §FR-074]
- [x] CHK015 Are number formats (percent, delta E) localized in parameters? [Completeness, Spec §FR-075]

## Performance and Mobile

- [x] CHK016 Is evidence image loading bounded for 4G (size of crops, lazy loading)? [Completeness, Spec §FR-076]
- [x] CHK017 Is the report read latency target stated? [Measurability, Plan Performance Goals]

## Access

- [x] CHK018 Are the readers of the report (tenant owner, demo sessions) and the not-found rule for other tenants stated? [Completeness, Spec §FR-060]

Removed by descope (2026-09-30): CHK004 (enterprise console report sections).
