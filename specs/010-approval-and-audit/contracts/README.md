# Contracts: 010 Human Approval and Audit Trail

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. Changes to 001, 006 and 009 contracts are additive within v1. All JSON Schemas are flat (no schema combinators); nullable fields use type arrays.

| File | Repo location | CI check |
|---|---|---|
| [approval-workflow.v1.schema.json](approval-workflow.v1.schema.json) + [approval-state-machine.v1.json](approval-state-machine.v1.json) | `contracts/approval/`; instance `services/api/config/approval_workflow.yaml` | YAML validates and equals the frozen JSON; the engine transition function accepts exactly the listed `(action, from, tier, role)` tuples and refuses every other combination (exhaustive table test); every `sod: true` action is a review action; terminal states have no outgoing action |
| [approval-request.v1.schema.json](approval-request.v1.schema.json) | `contracts/approval/` | example and api responses in tests validate |
| [approval-review.v1.schema.json](approval-review.v1.schema.json) | `contracts/approval/` | review responses in tests validate; finding fields map from 006/007 `guardian-verdict.v1` and 008 `rule-finding.v1` |
| [approval-submit.request.v1.schema.json](approval-submit.request.v1.schema.json), [approval-decision.request.v1.schema.json](approval-decision.request.v1.schema.json), [approval-clearance.request.v1.schema.json](approval-clearance.request.v1.schema.json), [approval-comment.request.v1.schema.json](approval-comment.request.v1.schema.json) | `contracts/approval/` | examples validate |
| [notification.v1.schema.json](notification.v1.schema.json) | `contracts/approval/` | example validates; no field can carry comments or reasons |
| [revision-reasons.v1.schema.json](revision-reasons.v1.schema.json) | `contracts/approval/`; instance `services/api/config/revision_reasons.yaml` | instance validates; `maps006` values exist in 006 `reason_chips.yaml`; label keys exist in both message files |
| [asset-audit-record.v1.schema.json](asset-audit-record.v1.schema.json), [audit-export.v1.schema.json](audit-export.v1.schema.json), [audit-record-summary.v1.schema.json](audit-record-summary.v1.schema.json), [audit-chain-verify.v1.schema.json](audit-chain-verify.v1.schema.json) | `contracts/audit/` | examples validate; builder output in the golden test validates; canonical hash of the example recomputes (RFC 8785 vector test) |
| [audit-entry.v1.patch.json](audit-entry.v1.patch.json) | merged into the 001 audit entry model and `contracts/audit/audit-entry.v1.schema.json` (created from the 001 data model if absent) | every audit action used in code is listed; chain fields required |
| [campaign-result.v1.patch.json](campaign-result.v1.patch.json) | merged into `contracts/campaign/campaign-result.v1.schema.json` | 006 to 009 result examples still validate; enum equals the state machine states plus `not_applicable` |
| [campaign-brief.v1.patch.json](campaign-brief.v1.patch.json) | merged into `contracts/campaign/campaign-brief.v1.schema.json` | 006, 008, 009 brief examples still validate |
| [openapi.approval.yaml](openapi.approval.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Rules (inherited from 001 and 006 to 009): no tenant ids in request bodies, queries, paths, events or responses, with one documented exception: the audit export (`audit-export.v1`) carries the caller's own tenant id inside each record because external auditors need it and hashes cover it; paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only); comments, reasons and notes never appear in events, logs, telemetry or notifications.

## Hook implementations and additive changes

- `SaveApprovalHook.save(ctx, result, audit) -> SaveResult` (006) implemented by `SaveApprovalHookImpl`: creates the approval request (`pending_approval`, idempotent per `resultId`) or returns `not_applicable` for replays and results without composed assets; writes `approvalId` and `approval` on the result; notifies the UMKM owner.
- 006 `campaign_result.approval` mirrors the request state; 009 `ExportGate.status` reads it (mapping `not_applicable` to its `not_available`).
- 009 `composed_asset` gains `approved`, `approvalId`, `approvedAt` (written only by the 010 decision service); 009 `ExportGate` additionally requires `approved == true` per asset for download and share purposes.
- 008 `ConfirmationService.confirm` and `.countersign` are called in process by the clearance operation; 008 HTTP endpoints and their demo refusal are unchanged.
- 003 `library.add_approved(ctx, composedAssetId, candidateId)` (kind `approved_campaign`); library write APIs carry no approved field.
- 001: tenant settings gain `approval.requireMarketingSignoff` (enterprise, Admin only, existing settings endpoint and audit); demo users `u-demo-rina` and `u-demo-sari`; demo allowlist additions (research R14); the shared audit writer delegates to the 010 `AuditService` (chain fields on every entry).
- 011 (future): the `save_asset` MCP tool schema MUST NOT contain an approved field; this is asserted by a contract test when 011 lands.
