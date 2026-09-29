# Data Model: Human Approval and Audit Trail

All documents live in Cosmos database `jr` (Indonesia Central) with hierarchical keys `/tenantId`, `/id` (002). `tenantId` is set only from `TenantContext` (001) and never appears in api responses except the documented audit export (section 7). Ids use ULIDs.

## 1. Approval Request (`approvals`, `type: approval_request`, `id: ap-<ulid>`)

Contract: [approval-request.v1](contracts/approval-request.v1.schema.json) is the api view; the stored doc adds `tenantId`, `type`, `_etag`.

| Field | Type | Rules |
|---|---|---|
| `approvalId` | string | `ap-` prefix; equals `id` |
| `runId`, `resultId`, `brandId` | string | from the 006 result; one request per `resultId` (idempotent create in `SaveApprovalHookImpl`) |
| `tier` | enum `umkm`, `enterprise` | from the tenant |
| `policy` | object | snapshot `{workflowVersion, steps: [seller_decision] or [submit, compliance_review] + optional marketing_signoff, requireMarketingSignoff}`; enterprise `requireMarketingSignoff` re-snapshotted at each submit |
| `state` | enum | `pending_approval`, `in_review`, `awaiting_signoff`, `changes_requested`, `approved`, `rejected`, `withdrawn` |
| `round` | int | 0 before the first submit (enterprise) or seller decision; +1 on every submit or resubmit (enterprise) and on each UMKM decision |
| `runStartedBy` | string | person id (001 user id) from the run |
| `submitters` | string[] | every person who submitted or resubmitted |
| `assets` | array | per round: `[{round, composedAssetId, channelId, contentHash}]` frozen at submit (enterprise) or at seller decision (UMKM) |
| `excluded` | array | `[{composedAssetId, channelId, reason: blocked, missing, blocker_finding, final_gate_missing}]` recomputed on view |
| `revisionOf` | string or null | `ap-...` of the revised request (same tenant) |
| `supersededBy` | string or null | `ap-...` of the revision that withdrew it |
| `decisions` | array of Decision | append-only (section 2) |
| `comments` | array of Review Comment | append-only (section 3) |
| `sealedRecords` | array | `[{composedAssetId, recordId, seq}]` set when `approved` |
| `libraryIndexing` | enum `none`, `pending`, `done`, `failed` | approved-asset library entry (R15), `attempts` int |
| `createdAt`, `submittedAt`, `decidedAt` | date-time | `submittedAt` of the current round drives queue order and overdue |
| `titleKey`, `titleParams` | object | display title from the brief (product and goal), no free text |

State transitions (frozen in [approval-state-machine.v1.json](contracts/approval-state-machine.v1.json)):

```text
UMKM (policy seller_decision)
  pending_approval  --seller_approve (owner)-->   approved
  pending_approval  --seller_revise (owner)-->    changes_requested
  changes_requested --seller_approve (owner)-->   approved
  changes_requested --seller_revise (owner)-->    changes_requested
  pending_approval | changes_requested --withdraw (owner) or superseded (system)--> withdrawn

Enterprise (policy submit, compliance_review, [marketing_signoff])
  pending_approval  --submit (marketing)-->            in_review
  in_review         --approve (compliance, SoD)-->     approved | awaiting_signoff (if requireMarketingSignoff)
  in_review         --send_back (compliance, SoD)-->   changes_requested
  in_review         --reject (compliance, SoD)-->      rejected
  awaiting_signoff  --sign_off (marketing)-->          approved
  awaiting_signoff  --send_back (marketing)-->         changes_requested
  changes_requested --resubmit (marketing)-->          in_review
  pending_approval | changes_requested --withdraw (marketing) or superseded (system)--> withdrawn
```

Terminal: `approved`, `rejected`, `withdrawn`. Invariants: `approved` implies `sealedRecords` non-empty and one sealed record per asset of the final round; SoD actions refused for any person in `submitters` or equal to `runStartedBy` (enterprise); every write uses the doc etag.

## 2. Decision (embedded in the request)

`{decisionId: "d-<ulid>", action, fromState, toState, round, actorId, actorName, actorRole, at, comment?, reasonChips?, note?, acknowledgements: [{composedAssetId, kind: "safety_review"}], clearances: [confirmationId], supersededBy?}`

- `action` enum: `submit`, `resubmit`, `approve`, `sign_off`, `send_back`, `reject`, `withdraw`, `seller_approve`, `seller_revise`, `superseded`.
- `comment`: 10 to 1000 characters where required (send back, reject, resubmit), up to 1000 otherwise; `note` up to 200 characters (seller revise); tenant business data, never in events, logs or telemetry.
- `reasonChips`: ids from `revision_reasons.yaml` (at least one for `seller_revise`).

## 3. Review Comment (embedded)

`{commentId: "cm-<ulid>", round, authorId, authorName, authorRole, at, target: {kind: request|asset|finding, composedAssetId?, ruleId?, findingFingerprint?}, text (1 to 1000)}`. Allowed for tenant members with Compliance or Marketing roles while the request is `in_review` or `awaiting_signoff`; append-only.

## 4. Clearances (008 records, referenced)

- Owner confirmation (UMKM), Compliance waiver and Compliance countersign use the 008 `rule_confirmation` doc (`runs` container, `rc-<ulid>`, [008 rule-confirmation.v1](../008-rules-packs-compliance/contracts/rule-confirmation.v1.schema.json)). A waiver is a confirmation with `confirmedRole: compliance`, `status: countersigned`. 010 records the confirmation id in the decision or in a `clearance` entry of the request history (`decisions[].clearances` of the next decision and the audit entry `approval.cleared {kind, confirmationId, ruleId}`).
- No new document type; 008 invariants (BLOCKER never, reason rules, fingerprint uniqueness) apply.

## 5. Notification (`approvals`, `type: notification`, `id: n-<ulid>`)

Contract: [notification.v1](contracts/notification.v1.schema.json).

| Field | Type | Rules |
|---|---|---|
| `recipientId` | string | person id; queried with the tenant prefix and `recipientId` |
| `kind` | enum | `ready_for_approval`, `submitted`, `resubmitted`, `sent_back`, `rejected`, `approved`, `awaiting_signoff`, `no_reviewer` |
| `approvalId`, `runId` | string | link targets |
| `titleKey`, `params` | object | i18n key plus product name, brand name, round, counts; no comments, reasons or finding text |
| `createdAt`, `readAt` | date-time | `readAt` null until read; listed for 90 days |

## 6. Chained Audit Entry (`audit`, `type: audit_entry` 001, extended)

Patch: [audit-entry.v1.patch.json](contracts/audit-entry.v1.patch.json). 001 fields `{tenantId, actor, actorProvider, demo, action, target, before, after, requestId, createdAt}` plus:

| Field | Type | Rules |
|---|---|---|
| `seq` | int | per-tenant, gap-free, starts at 1 with `chain.genesis` |
| `prevHash` | string | hex sha256 of the previous entry; 64 zeros for genesis |
| `hash` | string | hex sha256 over the RFC 8785 canonical form of the entry without `hash`, `_etag`, `_ts`, `_rid`, `_self`, `_attachments` |
| `retainUntil` | date-time | `createdAt` + tier retention years (`config/audit.yaml`) |
| `chainVersion` | int | `1` |

New actions (010): `approval.created`, `approval.submitted`, `approval.resubmitted`, `approval.approved`, `approval.signed_off`, `approval.sent_back`, `approval.rejected`, `approval.withdrawn`, `approval.seller_approved`, `approval.seller_revised`, `approval.cleared`, `approval.self_review_refused`, `approval.comment_added`, `asset.audit_sealed`, `audit.exported`, `audit.verified`, `demo.persona_switched`, `chain.genesis`, `chain.checkpoint`. `before`/`after` carry states and ids only; comments and reasons are excluded (they live in the request and in 008 confirmations).

Special entries: `chain.genesis {count, digest}` (digest = sha256 over the concatenated canonical forms of pre-existing unchained entries in `(createdAt, id)` order); `chain.checkpoint {fromSeq, toSeq, lastRemovedHash}` written by the purge job.

## 7. Asset Audit Record (`audit`, `type: asset_audit_record`, `id: aar-<ulid>`)

Contract: [asset-audit-record.v1](contracts/asset-audit-record.v1.schema.json); stored with the chain fields of section 6 (it is a chain entry with `action: asset.audit_sealed`). Summary fields for listing: `sealedAt`, `brandId`, `channelId`, `approverIds`, `ruleIds`, `requestId`, `runId`. Sections copied (not referenced) at seal time:

- `tenant {tenantId, name, tier}`, `brand {brandId, name, kitVersion}`
- `request {approvalId, rounds, finalState, policy, revisionOf}`, `decisions[]` (person id, display name, role, action, time, round; comment presence flag and text), `comments[]`
- `run {runId, resultId, kind, startedBy, startedAt, endedAt, outcome, loopsUsed, loopCap}`
- `brief {campaignBrief, structuredBrief}` (as admitted)
- `libraryAssets[] {assetId, role, category, contentHash, consentAtUse, deleted}`
- `rules {packs[{packId, version}], rulesFingerprint, channelCatalogVersion, packGroups[{groupId, version}], rubricId, rubricVersion, slopDefinitionVersion, calibrationVersion}`
- `models[] {role, deployment, model, version, reasoningEffort}`, `imageEngine {requested, served, modelVersion, fallback, generationIds[]}`
- `guardian {inLoop[{loop, verdict, score, slopScore}], final {verdict, score, passMark, slopScore, slopBand, judge, gates[{gateId, status}], findings[{ruleId, severity, stage, messageKey, evidence, evidenceRef, region, verified, packId, packVersion, fingerprint}]}}`
- `clearances[] {confirmationId, ruleId, packId, packVersion, severity, stage, fingerprint, reasonId, reasonText, confirmedBy, confirmedRole, confirmedAt, status, countersignedBy, countersignedAt, kind: confirmation|waiver|countersign}`
- `safety {worstSeverity, source, acknowledgedBy, acknowledgedAt}`
- `asset {composedAssetId, channelId, width, height, format, bytes, contentHash, generationMode, approvedAt}`
- `provenance {rawGenerationRef, c2paManifestPresent, iptcDigitalSourceType, lineageRef, composedContentHash, fontsUsed[], logoVariant}`
- `cost {credits, idr, usdEstimate}`
- chain: `seq`, `prevHash`, `hash`, `retainUntil`

Size budget: under 256 KB per record (findings capped by 007 limits). Immutable after create (R17).

## 8. Chain Head (`audit`, `type: audit_chain_head`, `id: chain-head`)

`{tenantId, seq, hash, updatedAt, verifiedSeq, verifiedHash, verifiedAt, verifiedMode, lastBreak: {seq, kind} or null, _etag}`. The only replaceable doc in `audit`; replaced with etag by `AuditService` and by verification.

## 9. Configuration (data, not code)

- `services/api/config/approval_workflow.yaml`: [approval-workflow.v1](contracts/approval-workflow.v1.schema.json); frozen instance [approval-state-machine.v1.json](contracts/approval-state-machine.v1.json).
- `services/api/config/revision_reasons.yaml`: [revision-reasons.v1](contracts/revision-reasons.v1.schema.json) (`harga_salah`, `teks_kurang_pas`, `ganti_gaya`, `terlalu_ai`, `warna_norak`, `produknya_beda`, `kurang_lokal`, `terlalu_ramai`, `teks_tidak_natural`, `lainnya`; `maps006` for the last six except `lainnya`).
- `services/api/config/audit.yaml`: `{retentionYears: {umkm: 5, enterprise: 10}, purge: {enabled: false}, verify: {fullMaxAgeHours: 24}, overdue: {workingDays: 2, timezone: Asia/Jakarta}}`.
- 001 tenant settings (additive): `approval.requireMarketingSignoff: bool` (enterprise only, default false; Admin only; audited as `settings.updated`).

## 10. Additive changes to earlier features

- 006 `campaign_result`: `approval` enum widened to the section 1 states plus `not_applicable`; new optional `approvalId` ([campaign-result.v1.patch.json](contracts/campaign-result.v1.patch.json)). 009 `ExportGate` maps `not_applicable` to its `not_available`.
- 006 `campaign-brief.v1`: optional `revisionOf` ([campaign-brief.v1.patch.json](contracts/campaign-brief.v1.patch.json)); admission validates it.
- 009 `composed_asset`: `approved` (bool, default false), `approvalId`, `approvedAt`; written only by the 010 decision service. 009 `ExportGate` additionally requires `composed_asset.approved == true` for download and share purposes, so excluded assets of an approved request stay locked.
- 003 library: approved campaign assets (kind `approved_campaign`) created by `library.add_approved`; library write APIs carry no approved flag.
- 001: demo users `u-demo-rina`, `u-demo-sari` seeded with single-role memberships in `t-bank-nusantara-prima`; demo session in the bank tenant starts as `u-demo-rina`; `lib/demo/demo.config.ts` allowlist additions (research R14); shared audit writer delegates to `AuditService`.
