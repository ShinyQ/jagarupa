# Data Model: Platform Foundation

Cosmos DB database `jr` (Indonesia Central). All tenant-owned documents carry `tenantId`. Timestamps are ISO 8601 UTC. Ids use ULIDs unless stated. See [research.md](research.md) R5 for partitioning rationale.

## Container summary

| Container | Partition key | TTL | Documents |
|---|---|---|---|
| `tenants` | `/tenantId` | none | `tenant`, `membership` |
| `users` | `/userId` | none | `user`, `pending_index` |
| `runs` | `/tenantId`, `/id` (hierarchical) | none | `run` |
| `events` | `/runId` | 604800 s | `run_event` |
| `usage_ledger` | `/tenantId`, `/id` (hierarchical) | none | `credit_balance`, `credit_entry` |
| `audit` | `/tenantId`, `/id` (hierarchical) | none | `audit_entry` |

## Tenant (`tenants`, `type: "tenant"`, `id == tenantId`)

| Field | Type | Rules |
|---|---|---|
| `tenantId` | string | `t-` prefix, `^t-[a-z0-9-]{3,60}$`; demo: `t-umkm-busari`, `t-bank-nusantara-prima`; self-provisioned: `t-u-<ulid lowercase>` |
| `displayName` | string | 1 to 80 chars |
| `tier` | enum `umkm`, `enterprise` | immutable by members (FR-024) |
| `plan` | string | `free` (default UMKM), `demo`, `enterprise` |
| `status` | enum `active`, `suspended` | suspended tenants reject all requests except sign-out |
| `settings.imageEngineDefault` | string | must be in `imageEnginesAllowed`; default `gpt-image-2` |
| `settings.imageEnginesAllowed` | string[] | non-empty subset of the tier catalog; preview engines only if `IMAGE_ALLOW_PREVIEW_MODELS=true` |
| `settings.locale` | enum `id`, `en` | default `id` |
| `demo` | bool | true only for the two demo tenants |
| `createdAt`, `updatedAt`, `createdBy` | | |

## Membership (`tenants`, `type: "membership"`, `id: "m-" + userId` or `"m-email-" + sha256(email)[:24]` while pending)

| Field | Type | Rules |
|---|---|---|
| `tenantId` | string | partition |
| `userId` | string or null | null while `pending` |
| `email` | string | normalized lowercase; used to match pending memberships |
| `roles` | string[] | UMKM: exactly `["owner"]`; enterprise: non-empty subset of `marketing`, `designer`, `compliance`, `admin` |
| `status` | enum `pending`, `active`, `removed` | transitions below |
| `addedBy`, `createdAt`, `updatedAt`, `activatedAt` | | |

State transitions: `pending -> active` (first sign-in with matching verified work email, R4); `active -> removed` (Admin removes); `removed -> active` (Admin re-adds, same doc). Invariants: at least one `active` membership with `admin` per enterprise tenant (FR-015a); one membership per (tenant, email) (re-add updates roles).

Permission matrix (FR-014, FR-015):

| Action | owner | admin | marketing | designer | compliance |
|---|---|---|---|---|---|
| View home, runs, settings, credits | yes | yes | yes | yes | yes |
| Start or cancel runs | yes | no | yes | yes | no |
| Change settings | yes | yes | no | no | no |
| Manage members | n/a | yes | no | no | no |

## User (`users`, `type: "user"`, `userId == id`)

| Field | Type | Rules |
|---|---|---|
| `userId` | string | `u-` + hash of issuer and subject (R3); demo `u-demo` |
| `provider` | enum `entra`, `external-id`, `demo` | |
| `issuer`, `subject` | string | from verified id token |
| `email`, `emailVerified` | string, bool | only verified emails match allowlist or pending memberships |
| `displayName` | string | |
| `memberships` | `{tenantId, roles, status, tier, displayName}[]` | denormalized index for the switcher, updated with membership changes |
| `lastActiveTenantId` | string or null | chosen on sign-in when valid |
| `provisionedTenantId` | string or null | idempotency guard for allowlist provisioning |
| `createdAt`, `lastSignInAt` | | |

## Pending index (`users`, `type: "pending_index"`, `userId == id == "email:" + normalized email`)

`{pendingTenantIds: string[]}`; written when an Admin adds a member by email, cleared on activation.

## Run (`runs`, `type: "run"`)

| Field | Type | Rules |
|---|---|---|
| `id` | string | `r-<ulid>`; also the `runId` |
| `tenantId` | string | from `TenantContext` only |
| `kind` | string | registered run kind; this feature: `self_test` |
| `input` | object | kind-specific, validated by the kind; `self_test`: `{durationSeconds: 5..900, intervalSeconds: 1..30}` |
| `requestedBy` | string | userId |
| `state` | enum `queued`, `running`, `succeeded`, `failed`, `blocked`, `cancelled` | transitions below |
| `gate` | `{allow, reasonCode, gateVersion, checkedAt}` | G1 decision |
| `credits` | `{estimated, reserved, actual, entryIds[]}` | |
| `lastSeq` | int | last appended event seq |
| `outcome` | `{reason, code}` or null | on terminal states |
| `cancelRequested` | bool | |
| `createdAt`, `startedAt`, `endedAt` | | |

State machine: `queued -> running -> succeeded | failed | cancelled`; `queued -> cancelled | failed (system_restart)`; `running -> blocked` (later features' in-run guardrails). Admission refusals (permission, G1 block, insufficient credits, queue full) create no run document. Exactly one terminal event per run.

## Run Event (`events`, `type: "run_event"`, `id: "<runId>:<seq>"`)

Stored as `{id, runId, tenantId, seq, v, type, ts, data, ttl?}`; delivered envelope = [run-event.v1.schema.json](contracts/run-event.v1.schema.json) (`tenantId` is not sent to clients). `seq` starts at 1 and increments by 1; the document id makes duplicates impossible.

## Credit Balance (`usage_ledger`, `type: "credit_balance"`, `id: "balance"`)

`{tenantId, available, reserved, updatedAt, _etag}`; `available >= 0` always; updated only with `If-Match`.

## Credit Entry (`usage_ledger`, `type: "credit_entry"`, `id: "ce-<ulid>"`)

| Field | Type | Rules |
|---|---|---|
| `entryType` | enum `grant`, `reserve`, `settle`, `refund`, `adjust` | append-only |
| `amount` | int | positive credits; `adjust` may be negative |
| `runId` | string or null | required for reserve, settle, refund |
| `reason` | string | e.g. `free_plan_grant`, `demo_seed`, `system_restart`, `cancelled` |
| `actor` | string | userId or `system` |
| `createdAt` | | |

Invariant: `available = sum(grant) + sum(adjust) - sum(settle) - (sum(reserve) - sum(settled or refunded reserves))`; per run exactly one `reserve` and exactly one `settle` or `refund`.

## Queue Ticket (in memory)

`{runId, tenantId, tier, weight, enqueuedAt, virtualFinish, position}`; not persisted (runs in `queued` state are recovered as failed on restart, R9).

## Input Gate Decision

Embedded in `run.gate`; for refused admissions recorded only in traces and, when blocked, as an audit entry (`action: "g1.blocked"`).

## Audit Entry (`audit`, `type: "audit_entry"`, `id: "a-<ulid>"`)

`{tenantId, actor, actorProvider, demo, action, target, before, after, requestId, createdAt}`. Actions: `tenant.created`, `tenant.switched`, `settings.updated`, `membership.added`, `membership.roles_changed`, `membership.removed`, `membership.activated`, `demo.refused`, `g1.blocked`.

## Configuration data (not in Cosmos)

- `services/api/config/tiers.yaml`: per tier `weight`, `maxActiveRuns`, `maxQueuedRuns`, `freeGrantCredits`, `runKindPrices`.
- `services/api/config/image_engines.yaml`: engines `{id, label_key, tiers[], preview, default}`: `gpt-image-2` (both, default), `gpt-image-2.5-flare` (both), `FLUX.2-pro` (both), `MAI-Image-2.6-Flash` (both, preview), `gpt-image-2.5-sunburst` (enterprise).
- `SELLER_ALLOWLIST` app setting (R4).
