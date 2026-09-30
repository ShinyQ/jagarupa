# Data Model: 008 Rules Packs and Compliance Engine

Cosmos DB account `cosmos-jr-dev`, database `jr`. Every tenant-owned document is keyed `/tenantId` first (constitution II). Platform documents use the reserved partition value `_platform`, which no session can resolve to (tenant ids match `^t-`).

## 1. Rules Pack Version (`rules_packs`, new container, HPK `/tenantId,/id`)

| Field | Type | Notes |
|---|---|---|
| `tenantId` | string | `_platform` for global and category packs; the bound tenant for tenant and brand packs |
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

`{version, global: [packId], categories: {<category>: [packId]}, channels: {<channel>: [packId]}}`. There is no tier or sector key. Categories mirror 004 `category_packs.yaml`; a contract test asserts both agree.

## 3. Resolved Rule Set (in memory, cached; snapshot doc on the run)

Summary is `resolved-rules.v1`. Snapshot document in `runs` (HPK `/tenantId,/id`): `id: rrs-<runId>`, `type: run_rules_snapshot`, `{runId, summary (resolved-rules.v1), effectiveRules: [{ruleId, packId, packVersion, severity, checkType, evaluator, params, secondaryEvaluator?, secondaryParams?, fix, target, messageKey, verified, conditions, status active|notice, extendedBy[]}], lexicons: {id: {terms[], patterns[], exceptions[], normalization}}, disclaimers: {id: template}, parameters: {...}, createdAt}`. Written once at the 006 brand-context step; read by copy checks, Guardian hooks and the run rules view. Size budget under 200 KB.

Resolution steps: select > latest effective version per pack > merge by layer order global > category > tenant > brand (rules by id, `ruleExtensions` applied in layer order, lexicon term additions, brand kit banned terms per the note below) > apply date status > fingerprint.

Note: the 004 kit banned terms are merged as additions to the global superlative or banned lexicons according to their 004 group (`superlatives` to `superlatives_umkm`, `health` to `food_health_claims`), not as a new rule id.

## 4. Finding (`rule-finding.v1`)

Produced per stage; stored:

- pre-check at admission: inside the 006 run's admission record (`run.gate.precheck`), plus as `stage: precheck` findings in the run rules view;
- copy: inside the 006 copy document `findings[]` (already present) as rule-finding.v1 items, with optional `playbookCitations` (section 12);
- in-loop and final: mapped into guardian-verdict.v1 findings by 007 (ruleId, severity, fix, targetAgent, messageKey, params, verified, evidence summary; `fix: input` maps to `none` and `target: user` maps to `none`), with the full rule-finding (including `explanation` and `playbookCitations`) kept in `guardian_verdict.rulesFindings[]` (007 doc, additive field).

`fingerprint` = first 16 hex chars of SHA-256(`ruleId|field|normalizedEvidence`). `confirmable` = severity MAJOR. `severity` may differ from `ruleSeverity` when capped (LLM) or in a notice window (INFO).

## 5. Required Disclaimer, Directive, Rule Result, Vision Rule

As `copy-rules.v1` `$defs`. Required disclaimers are attached to the 006 copy document `disclaimers[]` (`{ruleId, text, lang}` extended with `disclaimerId, placement, ocrProfile, packId, packVersion, supplement, channels`) and passed to the Composer hook (009). Directives are attached to the copy document `directives[]` (additive) and passed to the Composer hook.

## 6. Rule Confirmation (`runs`, `type: rule_confirmation`, `id: rc-<ulid>`)

`rule-confirmation.v1` plus `tenantId`, `type`, `_etag`. Unique per `(runId, findingFingerprint)` (idempotent create). Only the tenant `owner` confirms and the status is always `final`:

```text
(create by owner) -> final
```

No delete; a changed finding (different fingerprint) needs a new confirmation; the old one stays for audit with `superseded: true` when the finding is no longer open.

Audit entry (001 `audit`): `rules.major_confirmed` `{runId, ruleId, packId, packVersion, reasonId, status}`; reason text excluded.

## 7. Brief additions (006 CampaignBrief v1, additive)

`majorConfirmations[] {ruleId, findingFingerprint, reasonId, reasonText?}`. Derived flags (computed, not stored in the brief): `show_halal_mark`, `show_registration`, `ai_generated_pixels` (any channel not real-photo-only), `has_people`.

## 8. Tenant setting

None. (The former `settings.sector` and tier profile confirmation settings were removed by the 2026-09-30 descope.)

## 9. Configuration and data files

- `services/api/rules_packs/{global,category,reg}/<name>@<version>.yaml`: platform packs (catalog in contracts/pack-catalog.md).
- `services/api/rules_packs/seed/tenants/t-umkm-busari@1.yaml`: demo tenant pack (tighten-only extensions: extra superlatives, EPI-02 raised).
- `services/api/rules_packs/global/slop-detector.v1.yaml`: Slop definition body.
- `services/api/rules_packs/selection.yaml`, `_normalization.yaml`; generated blocklist section in `infra/data/blocklists/jr-id-terms.txt`.
- `messages/{id,en}.json`: generic `rules.*` and `playbook.*` chrome only (advice label, groups, warnings, confirm sheet, rules view, "Tanya aturan" panel); rule explanations live in packs.
- `infra/data/playbook/umkm/*.md`, `infra/data/playbook/manifest.json`, `infra/data/playbook/probes.yaml`: UMKM playbook sources, version and probe set (section 12).
- `infra/data/foundry/jr-playbook-agent.instructions.md` (the `ks-playbooks` and `kb-umkm-playbook` definitions belong to 002), `infra/data/foundry/guardrails/jr-guardrail.json` (tool call and tool response controls).
- api settings: `PLAYBOOK_ENABLED` (default true), `PLAYBOOK_KB_NAME` (`kb-umkm-playbook`), `PLAYBOOK_AGENT_NAME` (`jr-playbook-agent`), `PLAYBOOK_AGENT_MODEL` (`chat` or `kb-model`, written by the provisioning step), `SEARCH_ENDPOINT`.

## 10. Relationships

- Tenant 0..1 tenant pack (latest version active); Brand 0..1 brand pack.
- Run 1..1 run_rules_snapshot; Run 0..n rule_confirmation; confirmation n..1 finding fingerprint.
- Guardian verdict (007) n..1 run_rules_snapshot (via `packVersions` and `rulesFingerprint`).
- Rules Pack Version n..1 packId; Rule 1..1 owning pack (extensions n..1 rule).
- Finding 0..3 PlaybookCitation; PlaybookCitation n..1 PlaybookSource (file) at one playbook version.

## 11. Telemetry

Spans `jr.rules.resolve`, `jr.rules.precheck`, `jr.rules.copy_checks`, `jr.rules.text_checks`, `jr.rules.llm`, `jr.playbook.retrieve`, `jr.playbook.ask` with attributes `jagarupa.tenant.id`, `jagarupa.run.id`, `jagarupa.rules.fingerprint`, `jagarupa.rules.pack_count`, `jagarupa.rules.findings.{blocker,major,minor,info}`, `jagarupa.rules.llm.status`, `jagarupa.rules.llm.dropped`, `jagarupa.playbook.{status,mode,effort,model,documents,dropped,fallback}`, `gen_ai.*` for the LLM and agent calls; no text, quotes, questions, answers, passages or reasons. Metric `jr_rules_findings_total{ruleId, severity}` feeds the brand health dashboard; `jr_playbook_ask_total{mode, model, outcome}` counts questions.

## 12. UMKM playbook (Foundry IQ, platform data)

**PlaybookSource** (repository `infra/data/playbook/umkm/<file>.md`, uploaded to Blob `playbooks/umkm/<file>.md`, storage account in Indonesia Central):

| Field | Notes |
|---|---|
| `path` | `umkm/<slug>.md` (pattern `^umkm/[a-z0-9-]{3,60}\.md$`) |
| `title` | Bahasa title, English subtitle |
| `sections[]` | heading with bracketed rule ids, for example `## Klaim kesehatan pada makanan [BPOM-FOOD-01]`; body Bahasa first, English after; each section ends with the advice label |
| `ruleIds` | union of section tags; every id must exist in the pack catalog (contract test) |

`manifest.json`: `{playbookVersion: "pb-YYYYMMDD-<8 hex of content hash>", files: [{path, sha256}], publishedAt}`. The provisioning step uploads files and the manifest, and the knowledge source re-indexes; the api reads `playbookVersion` from the manifest blob (cached 5 minutes).

Foundry IQ objects (names fixed by configuration, never from requests; created by 002 except the agent, which 008 creates): knowledge source `ks-playbooks` (Blob `playbooks`, folder `umkm/`, `embed` vectors, no image verbalization), knowledge base `kb-umkm-playbook` (`kb-model` = `gpt-5.6-luna`, extractive, default effort `low`, `retrieveDefaults` 30 s / 8 docs / 6,000 tokens), project connection `jr-kb-playbook-mcp` (`RemoteTool`, `ProjectManagedIdentity`, audience `https://search.azure.com/`), prompt agent `jr-playbook-agent` (on `chat`, or `kb-model` when Agent Service rejects GPT-6; tool `knowledge_base_retrieve` used; the 011 tool `jagarupa_campaigns` is attached by 011 with approval `always` and every approval request is refused by the 008 client (FR-087); guardrail `jr-guardrail`).

**PlaybookCitation** (`playbook-guidance.v1` `$defs.playbookCitation`): `{refId, sourceFile, section, ruleIds[], excerpt (<=300), playbookVersion}`. Parsed from the extractive retrieve response (`ref_id`, title, content, `docKey`); `section` and `ruleIds` come from the chunk's heading tags; chunks without a tag for a requested rule id are not attached to that finding.

**Playbook guidance cache** (in memory, single api replica): key `(ruleId, playbookVersion)`, value up to 3 citations, TTL 24 hours; platform content only, so sharing across tenants leaks nothing.

**Ask session**: transient, browser tab only (last 6 turns); the api stores no question or answer text; `askId` is a random id used only in telemetry.

Validation: citations must reference a file in the manifest; `excerpt` trimmed to 300 characters; passages flagged by G3 are dropped before parsing into citations.
