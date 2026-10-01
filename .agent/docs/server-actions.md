# Server Actions & Mutation Patterns

Last updated: 2026-09-30

Server Actions are the default interface for seller page reads and mutations. They call the api directly through server-only `internalFetch` / `apiJson` (`lib/api-client/`); they never loop through the browser-facing BFF.

## 1. Vertical Slices

| Slice | Files | Exposes |
| --- | --- | --- |
| `auth` | `auth.actions.ts`, `auth.service.ts`, `auth.repository.ts` (`jr_session`), `auth.types.ts` | `signOutAction`, `getCurrentUser`, `readSession` / `writeSession` / `clearSession` |
| `tenancy` | `tenancy.actions.ts`, `settings.actions.ts`, `tenancy.service.ts`, `tenancy.types.ts` | `getTenantContext`, `getSettingsData`, `updateTenantSettings`; `resolveIdentity` (sign-in only) |
| `runs` | `runs.actions.ts`, `runs.types.ts` | `startSelfTestRun`, `getRun`, `listRuns`, `cancelRun`; run and event types, `RUN_ID_PATTERN` |
| `credits` | `credits.actions.ts`, `credits.types.ts` | `getCredits` |
| `preferences` | `preferences.actions.ts` | `setLocaleAction` (writes the `jr_locale` cookie) |
| `library` (003) | `batches.actions.ts`, `assets.actions.ts`, `skus.actions.ts`, `similar.actions.ts`, `limits.actions.ts`, `library.service.ts`, `library.types.ts` | `createLibraryBatch`, `commitLibraryBatch`, `reingestLibraryAsset`, `listLibraryAssets`, `getLibraryAsset`, `updateLibraryAsset` / `deleteLibraryAsset` / `setLibraryAssetConsent` / `confirmLibraryAssetSafety` (`If-Match`), `overrideLibraryDuplicate`, `listSkuClusters`, `mergeSkuClusters`, `updateSkuCluster`, `splitSkuCluster`, `findSimilarLibraryAssets`, `getLibraryLimits`; id regexes checked before any path is built |
| `listing-pack` (009) | `listing-pack.actions.ts` | `getListingPack`, `getAssetLink` (`preview`, `download`, `share`), `getZipLink`, `getChannelCatalog`; all GET behind the api so demo sessions keep working |
| `rules` (008) | `getRunRules.ts`, `confirmFinding.ts`, `getActiveRules.ts`, `listPackVersions.ts`, `getPackVersion.ts`, `rules.service.ts`, `index.ts` | `getRunRules(runId)`, `confirmFinding(runId, {ruleId, findingFingerprint, reasonId, reasonText?})` (refused for demo), `getActiveRules(brandId?)`, `listPackVersions(namespace, name)`, `getPackVersion(namespace, name, version)`; types in `lib/types/rules.ts`. Pre-check MAJOR confirmations travel in the brief as `majorConfirmations` (`sanitizeBrief`) |
| `approval` (010) | `approval.actions.ts`, `approval.service.ts` | `getRunApproval`, `getApproval`, `decideApproval` (`seller_revise` with chips and note, `withdraw`; etag and round from the view), `approveByExport` (no separate approve step: the listing pack download, ZIP or share action records `approve_by_export` with its method and safety acknowledgements before any read link is requested; records nothing once approved), `confirmFinding` (owner confirmation of an open MAJOR finding), `getRevisionPrefill`; the service whitelists chips (`lib/approval/revision-chips.ts`) and bounds notes |
| `audit` (010) | `audit.actions.ts` | `listAuditRecords` (date, brand, channel, rule filters, 20 per page), `getAuditRecord`, `exportAudit` (JSON; `pdf` returns the same JSON and the browser renders it with `lib/audit/pdf.ts`), `verifyAuditChain` |
| `notifications` (010) | `notifications.actions.ts` | `getNotificationSummary` (polled every 5 s by the app bar bell), `listNotifications` (latest 50), `markNotificationsRead` (ids or all) |

Pattern: `{domain}.actions.ts` holds `"use server"` functions wrapped in `withActionResult()`; a `{domain}.service.ts` holds orchestration when needed; `{domain}.types.ts` holds contracts (aligned with `lib/api-client/generated/schema.d.ts`). A repository file exists only when the slice owns persistence (the session cookie). `lib/actions/index.ts` re-exports the shared infrastructure only.

Actions never accept a tenant id; `internalFetch` adds identity from the session. Validate and clamp inputs in the action (for example the self-test duration) and call `revalidatePath` after mutations.

## 2. `ActionResult<T>`

`lib/actions/action-result.ts`:

```typescript
export type ActionResult<T> =
  | { ok: true; data: T }
  | { ok: false; error: ActionErrorPayload };

export interface ActionErrorPayload {
  code: ActionErrorCode; // = ApiErrorCode (UNAUTHENTICATED, NO_ACCESS, DEMO_READ_ONLY, INSUFFICIENT_CREDITS, ...)
  message: string;       // developer fallback only
  details?: Record<string, unknown>;
  referenceId?: string;
}
```

- `withActionResult(fn)` (`middleware.actions.ts`) never throws to the client. `ApiError` (from `apiJson`) and `ActionError` keep their code and details; `DemoReadOnlyError` becomes `DEMO_READ_ONLY`; anything else becomes `INTERNAL_ERROR` with a logged `referenceId`.
- Throw `ActionError(code)` from a service to return a specific code without calling the api.
- The UI renders errors from the `errors.<CODE>` message keys via `localizeError()` (`lib/i18n/error-message.ts`), with detail lines such as `{available, required}` for `INSUFFICIENT_CREDITS`. Every code in `specs/001-platform-foundation/contracts/error-codes.md` must exist in both message files (checked by `scripts/check-i18n.mjs`).

## 3. Server Action vs BFF Route

- **Server Action**: RSC and form reads and mutations (everything on `/app`).
- **BFF Route Handler**: only when a URL is required: the run SSE proxy `app/api/v1/runs/[id]/events` (consumed by `EventSource`), the library file upload `app/api/v1/library/batches/[batchId]/files/[assetId]` (XHR `PUT` with progress, streamed with `proxyToBackend(..., { requestMode: "stream" })`), Entra start/callback, demo sign-in, logout, `app/api/v1/health` and the 008 "Tanya aturan" stream `app/api/v1/playbook/ask` (`POST`, read by `lib/hooks/use-playbook-ask.ts` over `fetch`, not resumable, on the demo allowlist). Use `proxyToBackend()`; keep handlers thin.

```mermaid
flowchart LR
    Page[RSC or form] --> Action[Server Action]
    Action --> Client[internalFetch / apiJson]
    ES[EventSource in use-run-events] --> BFF[app/api/v1/runs/id/events]
    BFF --> Proxy[proxyToBackend stream mode]
    Proxy --> Client
    Client --> API[FastAPI]
```

## Related Documentation

- [Architecture](architecture.md)
- [Authentication](authentication.md)
- [Backend](backend.md)
