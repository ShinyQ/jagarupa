# Research: 008 Rules Packs and Compliance Engine

All Technical Context unknowns are resolved below. Each item: Decision, Rationale, Alternatives considered.

## R1. Where packs live and how they are published

- **Decision**: Pack sources are YAML files in `services/api/rules_packs/<namespace>/<name>@<version>.yaml` (platform packs) and `services/api/rules_packs/seed/tenants/*.yaml` (demo tenant packs). An operator script `services/api/scripts/publish_rules_packs.py` validates them (schema, evaluator params, messages, tighten-only, id registry) and upserts immutable version documents into a new Cosmos container `rules_packs` (HPK `/tenantId,/id`; platform packs under the reserved partition value `_platform`, tenant and brand packs under their tenant id; `id` = `<packId>@<version>`), plus a `_meta` document with a monotonically increasing `publishSeq`. It runs from the 002 extension point `infra/hooks/postprovision.d/50_rules_packs.py` (every `azd provision` or `azd up`) and manually. The api loads packs at startup and polls `_meta.publishSeq` every 60 s (new versions visible within about 1 minute, SC-006 target 5 minutes).
- **Rationale**: Constitution III (wording changes without code changes or rebuilds), doc 19 section 3 ("versioned YAML in the `rules_packs` container"), synthesis architecture lists `rules_packs` in Cosmos; immutable ids give audit reproducibility; Cosmos point reads are cheap and already used.
- **Alternatives**: packs baked into the container image (a wording change needs a rebuild); Blob files (no transactional version check, extra SAS paths); packs in `brands` container (mixes platform data with tenant brand data).

## R2. Schema design and parameter validation without combinators

- **Decision**: `rules-pack.v1` keeps `params` as an open object; `rules-evaluators.v1` holds one `$def` per evaluator; validators select the `$def` by the rule's `evaluator` name in code. Tenant and brand changes to lower-layer rules use a separate `ruleExtensions` array whose fields can only tighten (raise severity, add terms, remove exceptions, widen conditions).
- **Rationale**: Constitution XIII (flat, no `anyOf`); per-evaluator validation stays strict; tighten-only becomes a static check at publish instead of a diff of arbitrary rule bodies.
- **Alternatives**: `oneOf` discriminated union (forbidden); free-form overrides of whole rules (hard to prove "tighten only").

## R3. Resolution algorithm

- **Decision**: (1) Select packs from `selection.yaml` by tier, category (UMKM brand category) or sector (enterprise tenant setting), channels (pass-through), tenant pack, brand pack, plus brand references; (2) for each pack take the latest published version with `effectiveFrom <= date <= effectiveTo`; the brand reference version is a minimum (lagging flagged); (3) merge in order global, tier, category, tenant, brand: rules by id (first definition owns it; later layers only via `ruleExtensions`), lexicons by id (extensions append terms), disclaimers by id (only platform packs define them), parameters by key (later layers may not change platform parameters); (4) apply rule effective dates and notice windows for the evaluation date; (5) compute fingerprint = SHA-256 over sorted `(packId, version, packFingerprint)` plus brand banned-term hash plus evaluation date. Snapshot stored on the run (`run_rules_snapshot` doc) with the full effective rule list for replay.
- **Rationale**: FR-009 to FR-017; clarification Q1 and Q2; deterministic and cacheable (cache key: tenant, brand, kit version, regulated revision, date, publishSeq).
- **Alternatives**: last-writer-wins full override (violates tighten-only); resolve on every check (inconsistent within a run).

## R4. Lexicon matching for Bahasa and English

- **Decision**: Python `re` with Unicode word boundaries on a normalized copy of the text that keeps an offset map to the original; normalization profiles `none`, `basic` (casefold, collapse whitespace, strip zero-width), `slang_id` (basic plus repeated letters collapsed to two, digit-for-letter map 0>o 1>i 3>e 4>a 5>s 7>t, abbreviation table `bkn>bukan`, `bgt>banget`, `yg>yang`, `bkin>bikin` in `services/api/rules_packs/_normalization.yaml`); multiword terms match across single spaces or line breaks; `patterns` are compiled per token for affix families (for example `^ter(baik|murah|besar|tinggi|percaya|depan|lengkap)$`) instead of a generic `ter\w+` that would flag "terima kasih"; exceptions are matched first and mask their spans. OCR text uses the same path.
- **Rationale**: FR-019; doc 13 language gap (Content Safety not trained on Bahasa); deterministic, fast (under 5 ms for a brief), explainable offsets for evidence.
- **Alternatives**: `rapidfuzz` fuzzy matching for all terms (false positives, not explainable); Content Safety blocklists only (no offsets, no context conditions, 1,000-character window).

## R5. Context conditions ("unless") evaluated in code

- **Decision**: A small fixed set: `brief_no_conditions` (bank: `enterprise.hasConditions` false and no reward and no asterisk), `promo_matches_free_offer` (UMKM: promo type `free_shipping` and the matched term is "gratis ongkir" or "free shipping", or promo type `bundle` with "gratis" plus the bundled item), `source_and_period_supplied` (`enterprise.rankingClaim` present), `valid_halal_certificate` (product halal status `valid` or `expiring` on the date). Derived brief flags (`has_conditions`, `has_prize`, `rate_above_lps`, ...) are computed once per evaluation from typed brief fields and the text (asterisk, "syarat dan ketentuan").
- **Rationale**: Keeps rule wording in data while the few semantic conditions are code (evaluators are the only code).
- **Alternatives**: expression language in packs (security and test burden).

## R6. LPS guarantee rate

- **Decision**: `reg/lps-id` carries parameter `lpsGuaranteeRatePercent` (type percent, effective dates, source LPS website) seeded with the value published by LPS at 2026-09-30 for rupiah deposits in commercial banks; `rate_above_lps` = `brief.enterprise.rateAboveLps` OR (`ratePercent` > parameter). If the parameter has expired, only the brief flag is used and INFO `RUL-DATA-02` is emitted.
- **Rationale**: FR-024; doc 04 REG-CLM-05 ("from brief"), stricter wins.
- **Alternatives**: brief flag only (relies on the marketer knowing the TBP); live scraping of LPS (fragile, outbound call).

## R7. Required disclaimers and composition directives

- **Decision**: The `required_disclaimer` evaluator renders templates with typed placeholders filled only from `brief.*`, `tenant.*` (tenant pack `tenantData`) and `pack.*`; locale formatting per brand book (ID `Rp1.250.000`, `4,25% p.a.`, dates `1 Oktober 2026`; EN `IDR 1,250,000`, `4.25% p.a.`, `1 October 2026`); English only when selected and marked `supplement`; missing values produce a finding on the owning rule with `missingField`. Directives (`halal_mark`, `registration_text`, `ai_label`, `specimen_on_money`, `no_regulator_logo`) are derived from brief toggles, profile data and rules. At the final stage, the same evaluator compares OCR text under the disclaimer's `ocrProfile` (`exact`, `exact_ws`, `exact_ws_punct`) using the 007 OCR lines of the composed asset.
- **Rationale**: FR-023, FR-039 to FR-041; constitution VI; 006 FR-054 (placeholders from data).
- **Alternatives**: model writes disclaimers (forbidden); fuzzy OCR ratio (would accept "terdaftar" for "berizin").

## R8. LLM-assisted pass

- **Decision**: One Agent Framework `FoundryChatClient` call per text subject (copy version) on deployment `chat` (`gpt-6-luna`, effort `xhigh`), strict structured output `rules-llm-judgment.v1`, timeout 45 s, one retry on `chat-fallback` (`gpt-6-sol`, `high`) on deployment error or timeout; the prompt lists only applicable LLM rules (id plus English instruction), the brief's typed facts and the product facts, with the copy inside delimiters marked as data (G3 style, prompt-injection safe); the engine keeps findings only when the rule id was requested and the quote is found verbatim in the named field (offsets computed in code), caps severity at MAJOR unless a deterministic finding on the same rule overlaps the span, and never lets the model set severity. Skipped when a deterministic BLOCKER exists for the subject. Usage to `usage_ledger` under the run's reservation.
- **Rationale**: FR-026 to FR-031; clarification Q5; constitution IX (models and effort ceilings).
- **Alternatives**: LLM at pre-check (latency 5 to 20 s at `xhigh` on every keystroke pause; FR-025 needs 1 s); Content Safety groundedness (English only, preview).

## R9. Findings, fingerprints and explanations

- **Decision**: `fingerprint` = first 16 hex of SHA-256 over `ruleId|field|normalized quote or expected/found`; stable across re-checks of unchanged text, so a confirmation binds to it (FR-050). User-facing rule text lives in the pack: each rule has `explain.seller` and `explain.console` in Bahasa and English with `{param}` placeholders; the engine fills them into `finding.explanation` (both languages, both audiences) and the web picks locale and audience. `messageKey` (`rules.<ruleId>`) stays the stable key for 006 and 007 shapes and telemetry. Generic UI chrome (advice label `rules.advice`, groups, confirm sheet, views, warnings) lives in `messages/{id,en}.json`. The pack schema makes both languages and audiences mandatory; the 007 Guardian report renders `explanation` from `rulesFindings[]` for pack rules.
- **Rationale**: FR-032 to FR-035; constitution III (adding or rewording a rule must not need a code change or web release) and XII (bilingual, Bahasa first); 007 R15 (rules bring their own texts through the hook).
- **Alternatives**: per-rule keys in `messages/*.json` (every new rule or wording change would need a web release, violating III); showing `fixHint` (agent-facing, mixes audiences).

## R10. Confirmation and countersign storage

- **Decision**: Cosmos `runs` container (HPK `/tenantId,/id`) doc type `rule_confirmation` (`id` = `rc-<ulid>`); pre-check confirmations from `brief.majorConfirmations` are written by admission right after the run id exists (same transaction scope as the 006 run creation, idempotent by fingerprint); in-run confirmations via `POST /api/v1/runs/{runId}/rules/confirmations`; countersign via its own operation (role `compliance` only). Audit entries `rules.major_confirmed` and `rules.countersigned` (001 audit container) with rule id, pack version, reason id (reason text stored only in the confirmation doc). Status: UMKM `final`; enterprise non-compliance `pending_countersign`; compliance `countersigned`. Whether a countersign is required is a tier profile setting (`confirmations.countersignRequired`, true for enterprise, false for UMKM) and the countersigning role is `confirmations.countersignRole: compliance`, so no code branches on tier.
- **Rationale**: FR-046 to FR-051; clarification Q4; 010 reads one place per run.
- **Alternatives**: `approvals` container (owned by 010, not yet designed); confirmation inside the run doc (etag contention with the workflow).

## R11. Blocklist sync with `jr-id-terms` and `jr-brand-banned`

- **Decision**: 002 owns blocklist application: its `10_blocklists` postprovision step reads `infra/data/blocklists/{jr-id-terms,jr-brand-banned}.txt` and makes the service match the files (adds missing, deletes absent). 008 therefore generates, from lexicons flagged `blocklist` (only unconditional must-refuse lexicons: no `unless`, no exceptions, no conditions), a marked section in those files between `# BEGIN rules-packs (generated, do not edit)` and `# END rules-packs`, via `publish_rules_packs.py --write-blocklists`; manually curated lines (slurs, competitor bank names from 006) stay outside the section. The publish script then calls the same `jrhooks.blocklists.sync()` function for immediate effect, so the next `azd provision` is a no-op. The contract test fails if the generated section differs from the packs (drift).
- **Rationale**: FR-057; synthesis L7 (G1 uses `jr-id-terms`); one source of truth and no fight with the 002 step that deletes items absent from the files.
- **Alternatives**: writing items directly to Content Safety (the 002 step would delete them on the next provision); syncing all lexicons (G1 `haltOnBlocklistHit` would refuse legitimate briefs like "aman" in security education).

## R12. Integration with 007 gates and vision judges

- **Decision**: 008 returns `ruleResults` for every resolved rule at each stage; 007's gate evaluator catalog maps `rules_hook` gates to them (text and code rules), passes `visionRules` into the first-pass and final-judge prompts as additional rubric items with their ids and severities (findings come back under pack rule ids), and adds `generationConstraints` to the Art Director shot spec constraints (006). `guardian_gates.yaml` gains entries for `HAL-01` (code then vision), `BPOM-FOOD-01`, `BPOM-COS-01`, and all enterprise gates now marked `rules_hook` or `vision`; `REG-AUD-01` and `REG-HITL-01` stay delegated to 010, `REG-PDP-01` to 003, `REG-AI-02` and CH to 009. A contract test resolves the enterprise fixture rubric and asserts no gate lacks an evaluator (FR-044, SC-012).
- **Rationale**: 007 FR-021, R13; closes the `not_evaluated` gaps honestly.
- **Alternatives**: 008 calling vision models itself (duplicate judges, cost, disagreement with 007).

## R13. Slop Detector as a pack

- **Decision**: Pack `global/slop-detector@1` with `kind: slop_definition` and `slopDefinitionRef` to `global/slop-detector.v1.yaml` (content equal to 007 `slop_detector.yaml`), validated against 007 `slop-detector.v1`; 008 registers a pack-backed `SlopDefinitionProvider`; 007's file provider stays as fallback only if the pack store is unreachable at startup (logged).
- **Rationale**: FR-058; 004 references `global/slop-detector`; one versioning mechanism.
- **Alternatives**: leave Slop definition file-only (004 reference would stay unresolved forever).

## R14. Halal lifecycle and dates

- **Decision**: All date logic uses `zoneinfo("Asia/Jakarta")` on the date of each check (pre-check date, copy date, final gate date). Halal status comes from 004 per product (`valid`, `expiring` within 30 days, `expired`, `none`). `HAL-05` uses `effectiveFrom 2026-10-18`, `noticeDays 60`, mandatory categories `makanan_olahan`, `minuman`, `katering`, `kosmetik`, exempt when the brand's `halalAnswer` is `tidak_perlu`. The official halal mark PNG is a platform asset at `assets/platform/marks/halal-bpjph.png` (operator-supplied), referenced by directives and given to the vision judge as the reference for `HAL-01`/`HAL-02`.
- **Rationale**: FR-059 to FR-061; clarification Q3; doc 08 timing.
- **Alternatives**: UTC dates (a certificate expiring at local midnight would be off by 7 hours).

## R15. Enterprise sector and pack selection

- **Decision**: Add optional tenant setting `sector` (001 tenant settings, additive; enum `general`, `bank`), seeded `bank` for `t-bank-nusantara-prima`; `selection.yaml` maps `sector: bank` to `reg/ojk-id` and `reg/lps-id`; UMKM brands use the 004 category mapping. The engine never compares tiers in code (lint test forbids `tier ==` in `app/rules/`).
- **Rationale**: FR-009; constitution III (tier differences are data); enterprise brands come from 012 later.
- **Alternatives**: enterprise always gets bank packs (wrong for non-bank enterprise tenants later).

## R16. UI

- **Decision**: Reuse and upgrade the 006 Studio pre-check panel into `components/rules/` primitives: `finding-card` (rule id chip, quoted evidence highlighted, fix suggestion, source citation disclosure, advice label), `finding-groups` (BLOCKER, MAJOR, MINOR, INFO), `confirm-major-sheet` (Radix Dialog on console, bottom Sheet on PWA; reason radio group from pack reasons plus "Lainnya" with textarea 10 to 300 characters), `advice-label`, `rules-table` (DataTableShell) and `rule-detail`. Console pages `app/(console)/console/rules/page.tsx` (active packs and preview) and `app/(console)/console/rules/[namespace]/[name]/page.tsx` (versions and rules); seller page `app/(seller)/app/rules/page.tsx`. All data via Server Actions in `lib/actions/rules/`. Fluent 2 pure flat, no icons as emoji, severity by text label plus color token.
- **Rationale**: FR-033 to FR-035, FR-062, FR-063; constitution I, VII, XII.
- **Alternatives**: separate compliance app (duplicated shell).

## R17. Performance

- **Decision**: Packs and resolved sets cached in memory (LRU 256 keys); deterministic pre-check budget: resolve under 20 ms cached, evaluation under 50 ms; debounce 400 ms in the Studio form; Server Action round trip keeps p95 under 1 s. Copy checks: deterministic under 100 ms; LLM pass p95 under 25 s (Luna `xhigh`).
- **Rationale**: FR-025, SC-003.
- **Alternatives**: client-side lexicon matching (would ship lexicons and rules to the browser; rules stay server-side per constitution I).
