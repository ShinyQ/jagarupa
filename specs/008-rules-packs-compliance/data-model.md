# Data Model: 008 Rules Packs and Compliance Engine

Cosmos DB account `cosmos-jr-dev`, database `jr`. Every tenant-owned document is keyed `/tenantId` first (constitution II). Platform documents use the reserved partition value `_platform`, which no session can resolve to (tenant ids match `^t-`).

## 1. Rules Pack Version (`rules_packs`, new container, HPK `/tenantId,/id`)

| Field | Type | Notes |
|---|---|---|
| `tenantId` | string | `_platform` for global, tier and category packs; the bound tenant for tenant and brand packs |
| `id` | string | `<packId>@<version>`, for example `reg/halal-id@1` (slash allowed in Cosmos ids; `/` escaped as `~` if needed by SDK) |
| `type` | const | `rules_pack_version` |
| `packId`, `version`, `layer`, `kind` | | as `rules-pack.v1` |
| `body` | object | the validated pack JSON (rules-pack.v1) |
| `fingerprint` | string | SHA-256 of canonical JSON of `body` |
| `publishedAt`, `publishedBy`, `changeNote` | | publish metadata (`publishedBy` = operator principal name) |
| `publishSeq` | int | copy of `_meta.publishSeq` at publish |

`_meta` document (`tenantId: _platform`, `id: _meta`): `{publishSeq, lastPublishedAt, blocklistSync: {status ok|drift|failed, at, details}}`.

Validation (publish script and contract test): rules-pack.v1 schema; evaluator params per `rules-evaluators.v1`; version strictly increasing per `packId` and immutable (same id and version with a different fingerprint refused); tenant and brand packs require `binding.tenantId` (and `brandId` for brand); `ruleExtensions` tighten only (severity rank BLOCKER 3 > MAJOR 2 > MINOR 1; `addTerms` only; `removeExceptions` only; `widenConditions` only adds values to condition arrays that already exist); lexicons with `blocklist` have no `unless` use and no exceptions; rule id unique across all latest pack versions except via extensions; every rule has `explain.seller` and `explain.console` in both languages with placeholders that exist in the evaluator's finding params.

Lifecycle: `published` (immutable) > superseded by a higher version > inactive after `effectiveTo`. No deletes.

## 2. Pack Selection (`services/api/rules_packs/selection.yaml`, versioned config)

`{version, global: [packId], tiers: {umkm: [packId], enterprise: [packId]}, categories: {<category>: [packId]}, sectors: {bank: [packId]}, channels: {<channel>: [packId]}}`. Categories mirror 004 `category_packs.yaml`; a contract test asserts both agree.

## 3. Resolved Rule Set (in memory, cached; snapshot doc on the run)

Summary is `resolved-rules.v1`. Snapshot document in `runs` (HPK `/tenantId,/id`): `id: rrs-<runId>`, `type: run_rules_snapshot`, `{runId, summary (resolved-rules.v1), effectiveRules: [{ruleId, packId, packVersion, severity, checkType, evaluator, params, secondaryEvaluator?, secondaryParams?, fix, target, messageKey, verified, conditions, status active|notice, extendedBy[]}], lexicons: {id: {terms[], patterns[], exceptions[], normalization}}, disclaimers: {id: template}, parameters: {...}, tenantData: {legalName?, termsUrlPrefixes?}, createdAt}`. Written once at the 006 brand-context step; read by copy checks, Guardian hooks and the run rules view. Size budget under 200 KB.

Resolution steps: select > latest effective version per pack > merge by layer order (rules by id, `ruleExtensions` applied in layer order, lexicon term additions, brand kit banned terms per the note below) > apply date status > fingerprint.

Note: the 004 kit banned terms are merged as additions to the tier's superlative or banned lexicons according to their 004 group (`superlatives` to `superlatives_umkm`, `health` to `food_health_claims`), not as a new rule id.

## 4. Finding (`rule-finding.v1`)

Produced per stage; stored:

- pre-check at admission: inside the 006 run's admission record (`run.gate.precheck`), plus as `stage: precheck` findings in the run rules view;
- copy: inside the 006 copy document `findings[]` (already present) as rule-finding.v1 items;
- in-loop and final: mapped into guardian-verdict.v1 findings by 007 (ruleId, severity, fix, targetAgent, messageKey, params, verified, evidence summary; `fix: input` maps to `none` and `target: user` maps to `none`), with the full rule-finding (including `explanation`) kept in `guardian_verdict.rulesFindings[]` (007 doc, additive field).

`fingerprint` = first 16 hex chars of SHA-256(`ruleId|field|normalizedEvidence`). `confirmable` = severity MAJOR. `severity` may differ from `ruleSeverity` when capped (LLM) or in a notice window (INFO).

## 5. Required Disclaimer, Directive, Rule Result, Vision Rule

As `copy-rules.v1` `$defs`. Required disclaimers are attached to the 006 copy document `disclaimers[]` (`{ruleId, text, lang}` extended with `disclaimerId, placement, ocrProfile, packId, packVersion, supplement, channels`) and passed to the Composer hook (009). Directives are attached to the copy document `directives[]` (additive) and passed to the Composer hook.

## 6. Rule Confirmation (`runs`, `type: rule_confirmation`, `id: rc-<ulid>`)

`rule-confirmation.v1` plus `tenantId`, `type`, `_etag`. Unique per `(runId, findingFingerprint)` (idempotent create). Transitions:

```text
(create by owner, UMKM)                 -> final
(create by marketing|designer|admin)    -> pending_countersign --countersign by compliance--> countersigned
(create by compliance)                  -> countersigned
```

No delete; a changed finding (different fingerprint) needs a new confirmation; the old one stays for audit with `superseded: true` when the finding is no longer open.

Audit entries (001 `audit`): `rules.major_confirmed` `{runId, ruleId, packId, packVersion, reasonId, status}`, `rules.countersigned` `{runId, confirmationId}`; reason text excluded.

## 7. Brief additions (006 CampaignBrief v1, additive)

`majorConfirmations[] {ruleId, findingFingerprint, reasonId, reasonText?}`; `enterprise.productType` + `deposito`; `enterprise.hasConditions`, `enterprise.reward {type, prizeType, quantity, cashbackValue, minTransactionIdr, capIdr, startDate, endDate}`, `enterprise.rankingClaim {source, period}`, `enterprise.showsPastPerformance`. Derived flags (computed, not stored in the brief): `has_conditions`, `has_asterisk`, `has_prize`, `has_cashback`, `has_rate`, `rate_above_lps`, `has_past_performance`, `has_ranking_claim`, `has_money_visual` (from shot spec props or vision), `show_halal_mark`, `show_registration`, `ai_generated_pixels` (any channel not real-photo-only), `has_people`.

## 8. Tenant setting (001 `tenants`, additive)

`settings.sector`: `general` (default) or `bank`; seeded `bank` for `t-bank-nusantara-prima`. Read-only in this feature (admin editing is out of scope).

## 9. Configuration and data files

- `services/api/rules_packs/{global,tier,category,reg}/<name>@<version>.yaml`: platform packs (catalog in contracts/pack-catalog.md).
- `services/api/rules_packs/seed/tenants/t-bank-nusantara-prima@1.yaml`: demo tenant pack (legal name, terms URL prefix, extra superlatives, raised REG-PPL-02).
- `services/api/rules_packs/global/slop-detector.v1.yaml`: Slop definition body.
- `services/api/rules_packs/selection.yaml`, `_normalization.yaml`; generated blocklist sections in `infra/data/blocklists/{jr-id-terms,jr-brand-banned}.txt`.
- `messages/{id,en}.json`: generic `rules.*` chrome only (advice label, groups, warnings, confirm sheet, rules views); rule explanations live in packs.
- Tier profile (001/006 configuration, additive): `confirmations.countersignRequired` (enterprise true, UMKM false) and `confirmations.countersignRole` (`compliance`).

## 10. Relationships

- Tenant 1..1 settings.sector; Tenant 0..1 tenant pack (latest version active); Brand 0..1 brand pack.
- Run 1..1 run_rules_snapshot; Run 0..n rule_confirmation; confirmation n..1 finding fingerprint.
- Guardian verdict (007) n..1 run_rules_snapshot (via `packVersions` and `rulesFingerprint`).
- Rules Pack Version n..1 packId; Rule 1..1 owning pack (extensions n..1 rule).

## 11. Telemetry

Spans `jr.rules.resolve`, `jr.rules.precheck`, `jr.rules.copy_checks`, `jr.rules.text_checks`, `jr.rules.llm` with attributes `jagarupa.tenant.id`, `jagarupa.tenant.tier`, `jagarupa.run.id`, `jagarupa.rules.fingerprint`, `jagarupa.rules.pack_count`, `jagarupa.rules.findings.{blocker,major,minor,info}`, `jagarupa.rules.llm.status`, `jagarupa.rules.llm.dropped`, `gen_ai.*` for the LLM call; no text, quotes or reasons. Metric `jr_rules_findings_total{ruleId, severity, tier}` feeds the brand health dashboard.
