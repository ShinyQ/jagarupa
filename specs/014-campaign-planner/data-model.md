# Data Model: Campaign Planner

All tenant documents are keyed `/tenantId` first (constitution II). Ids use prefixes with 10 to 40 alphanumerics. Tenant ids never appear in API bodies, events or responses. Schemas referenced below are frozen in [contracts/](contracts).

## 1. Moment calendar (config `moment_calendar.yaml`, schema `moment-calendar.v1`)

| Field | Type | Notes |
|---|---|---|
| `schemaVersion` | const 1 | |
| `version` | string `^[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,3}$` | Recorded on plans and items |
| `publishedAt` | date | |
| `moments[]` | Moment | Unique `id` |

**Moment**: `id` (`^[a-z][a-z0-9_]{2,40}$`), `nameKey` (i18n key), `kind` (`payday`, `shopping_day`, `religious`, `national_day`, `new_year`, `regional`), `rule` (`fixed`, `monthly_window`, `configured`), `month` and `day` (fixed), `startDay`, `endDay`, `endMonthOffset` (monthly window), `dates[]` (configured: `{year, date, endDate?, verified, source}`), `windowDaysBefore`, `windowDaysAfter`, `leadDays`, `occasion` (CampaignBrief occasion), `suggestedGoal` (`occasion`, `promo`), `suggestedChannels[]`, `provinces[]` (regional only, ISO 3166-2:ID codes such as `ID-BA`), `hintKey`, `sourceNote`.

Validation: fixed needs `month`/`day`; monthly window needs `startDay`/`endDay`; configured needs `dates` with unique years; regional needs `provinces`. Enforced by the loader (flat schema with required-if checks in code and CI script).

## 2. Occurrence (computed, not stored alone)

`{occurrenceId: "<momentId>:<YYYY-MM-DD>" or "cm-...:<date>", momentId | customMomentId, source: calendar|custom, date, endDate, windowStart, windowEnd, leadStart, latestStart, dateStatus: set|unverified|unset, calendarVersion}`. `latestStart = date - approvalBufferDays` (config, default 2); `leadStart = date - leadDays`.

## 3. `planner_settings` (`jr/tenants`, id `planner-settings`)

`{tenantId, timeZone: Asia/Jakarta|Asia/Makassar|Asia/Jayapura, province: string|null, momentReminders: bool (default true), updatedAt, updatedBy, _etag}`. Absent document means defaults.

## 4. `custom_moment` (`jr/tenants`, id `cm-...`)

`{tenantId, name (1..40, G1 screened), date, endDate (<= date + 13 days), createdAt, createdBy, g1: {decision, gateVersion}}`. Max 10 per tenant. Delete refused while an unfinished item references it.

## 5. `campaign_plan` (`jr/runs`, HPK `/tenantId,/id`, type `campaign_plan`, id `pl-...`)

| Field | Type | Notes |
|---|---|---|
| `name` | string 1..60 | Default from moments, for example "Promo 11.11 dan 12.12" |
| `brandId` | string | Tenant brand |
| `state` | enum | `draft`, `active`, `completed`, `cancelled` |
| `period` | object | `{startMonth: YYYY-MM, months: 1..3}` |
| `calendarVersion` | string | At creation; updated when re-resolved |
| `seriesLook` | SeriesLook | `{presetId, styleReferenceAssetIds[0..2], useStorePhotos, imageEngine, allowFallback, changedAt}` |
| `items[]` | PlanItem | 1..24 (demo 3) |
| `estimate` | object | `{estimateKey, maxCredits, typicalIdr, typicalUsd, perkiraan, coveredCount, computedAt}` |
| `totals` | object | `{creditsSettled, creditsRefunded, idrActual}` from ledger, refreshed on read |
| `seriesCheck` | SeriesCheck or null | Cache with `inputHash` |
| `nextDueAt` | datetime or null | Earliest eligible time of any schedulable item |
| `confirmedAt`, `confirmedBy`, `cancelledAt`, `cancelledBy` | | |
| `notices[]` | array | `{code, at, params}` (for example `MOMENT_DATE_UPDATED`, `STYLE_REF_DROPPED`, `SERIES_LOOK_CHANGED`) |
| `createdAt`, `updatedAt`, `_etag` | | Optimistic concurrency |

**PlanItem** (`pi-...`): `occurrenceId`, `momentId` or `customMomentId`, `occurrenceDate`, `productSkuClusterId`, `channels[]`, `brief` (CampaignBrief v1 with 014 patch), `briefHash`, `startMode` (`scheduled`, `now`), `window {start, latestStart}`, `state`, `estimate {maxCredits, typicalIdr, typicalUsd, perkiraan}`, `precheck {briefHash, findings[{ruleId, severity, packVersion}], g1: allow|block, reasonCode, checkedAt}`, `confirmedMajorRuleIds[]`, `attempts[{attempt, runId, origin: plan|revision|recreate, admittedAt, outcome, reasonCode}]`, `latestRunId`, `approvalId`, `approvalState`, `attention {code, ruleId?, fixHintKey?}`, `retriesUsed (0..1)`, `claim {token, at}` (transient).

**Item state machine**:

```text
draft -> scheduled (plan confirm or item add confirm)
scheduled -> admitting (dispatcher claim) -> queued (run admitted)
admitting -> waiting_credits (INSUFFICIENT_CREDITS) | needs_attention (other refusal) | scheduled (stale claim released)
waiting_credits -> admitting (next tick while window open) | missed (after latestStart)
queued -> running (run.started) -> ready (result pending_approval) | needs_attention (failed after retry, safety, content) | scheduled (system failure, retry once)
ready -> approved | changes_requested (010) ; changes_requested -> queued (revision run linked) | approved
missed | needs_attention -> admitting (start now or retry) ; any unstarted -> cancelled ; queued|running -> cancelled (run cancelled)
ready|approved|changes_requested -> admitting (recreate "Buat ulang" creates a new attempt; previous attempt kept)
```

`admitting` is internal and shown as `scheduled`. Editable states: `draft`, `scheduled`, `waiting_credits`, `needs_attention`, `missed`.

**Plan state**: `draft` > `active` (confirm) > `completed` (every item terminal: `approved`, `cancelled`, or past its moment in `missed`/`needs_attention`/`ready`/`changes_requested`) ; `draft|active` > `cancelled`. Only drafts may be deleted.

## 6. Run document addition (`jr/runs`, kind `campaign`)

`campaign.plan: {planId, itemId, attempt, origin: plan|revision|recreate, calendarVersion}`; set only by server admission (R6). 006 audit record gains the same reference.

## 7. SeriesCheck (cached on the plan, schema `series-check.v1`)

`{inputHash, computedAt, itemsIncluded, score (0..100) | null, target: 70, status: seragam|kurang_seragam|not_enough_items, metrics: {presetMatch, paletteSpreadDeltaE, brightnessSpread, contrastSpread, embeddingAvailable}, nearDuplicates[{itemA, itemB, cosine|null, phashDistance}]}`.

## 8. Notifications (010 `notification`, `jr/approvals`)

Kinds added: `moment_upcoming`, `plan_items_waiting`, `plan_item_attention`; fields `planId` (optional), `momentId` (optional), params (`count`, `daysLeft`, `date`, `momentNameKey`). Deterministic ids (research R14).

## 9. Audit (`jr/audit`)

Actions `plan.confirmed` `{planId, itemCount, maxCredits, typicalIdr, calendarVersion}`, `plan.edited` `{planId, added, removed, edited, seriesLookChanged}`, `plan.cancelled` `{planId, cancelledItems, startedItemsCancelled}`, `plan.item_cancelled` `{planId, itemId, runId}`.

## 10. Configuration `planner.yaml`

`limits {maxItemsPerPlan: 24, maxActivePlans: 3, maxMonths: 3, viewMonthsAhead: 12, maxCustomMoments: 10, customRangeMaxDays: 14}`, `demo {maxItemsPerPlan: 3, maxActivePlans: 1}`, `dispatch {tickSeconds: 60, globalMaxInflight: 1, claimStaleTicks: 2, retryableReasons: [SYSTEM_RESTART, IMAGE_TIMEOUT, IMAGE_THROTTLED, IMAGE_PROVIDER_ERROR], maxRetries: 1}`, `schedule {approvalBufferDays: 2, typicalItemMinutes: 4}`, `reminders {momentUpcomingDays: 14, itemsWaitingDays: 3, notBeforeLocalHour: 8}`, `seriesCheck {target: 70, minItems: 2, weights {preset: 0.3, palette: 0.35, brightness: 0.2, contrast: 0.15}, caps {paletteDeltaE: 25, brightness: 20, contrast: 15}, nearDuplicate {cosineMin: 0.92, phashMax: 10}}`, `estimate {concurrency: 6}`. Validated by `planner-config` checks in CI.

## 11. Validation rules (from spec)

- Items: 1 to 24 per plan (demo 3), unique (occurrence, product) per plan; channels non-empty and from options; brief valid against merged CampaignBrief; `candidateCount` 1.
- Occurrences with `dateStatus: unset` cannot be added (`MOMENT_DATE_UNSET`); outside the 3-month plan period (`MOMENT_OUT_OF_PERIOD`).
- Confirm: current `estimateKey`, no BLOCKER findings, all MAJOR confirmed, no item with product or engine issue, balance covers the first item.
- Edits: `If-Match` required; only editable item states.
