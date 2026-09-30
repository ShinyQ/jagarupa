# Data Model: Platform Foundation

Cosmos DB database `jr` (Indonesia Central). All tenant-owned documents carry `tenantId`. Timestamps are ISO 8601 UTC. Ids use ULIDs unless stated. See [research.md](research.md) R5 for partitioning rationale. Descope 2026-09-30: no `tier` field anywhere, owner-only single-seller tenants, no pending memberships, no tenant switch, one demo tenant.

## Container summary

| Container | Partition key | TTL | Documents |
|---|---|---|---|
| `tenants` | `/tenantId` | none | `tenant`, `membership` |
| `users` | `/userId` | none | `user` |
| `runs` | `/tenantId`, `/id` (hierarchical) | none | `run` |
| `events` | `/runId` | 604800 s | `run_event` |
| `usage_ledger` | `/tenantId`, `/id` (hierarchical) | none | `credit_balance`, `credit_entry` |
| `audit` | `/tenantId`, `/id` (hierarchical) | none | `audit_entry` |

## Tenant (`tenants`, `type: "tenant"`, `id == tenantId`)

| Field | Type | Rules |
|---|---|---|
| `tenantId` | string | `t-` prefix, `^t-[a-z0-9-]{3,60}$`; demo: `t-umkm-busari`; self-provisioned: `t-u-<ulid lowercase>` |
| `displayName` | string | 1 to 80 chars |
| `plan` | string | `free` (default), `demo`; selects queue weight, limits and grant in `platform.yaml` |
| `status` | enum `active`, `suspended` | suspended tenants reject all requests except sign-out |
| `settings.imageEngineDefault` | string | must be in `imageEnginesAllowed`; default `gpt-image-2` |
| `settings.imageEnginesAllowed` | string[] | non-empty subset of the platform engine catalog; preview engines only if `IMAGE_ALLOW_PREVIEW_MODELS=true` |
| `settings.locale` | enum `id`, `en` | default `id` |
| `demo` | bool | true only for the demo tenant `t-umkm-busari` |
| `createdAt`, `updatedAt`, `createdBy` | | |

## Membership (`tenants`, `type: "membership"`, `id: "m-" + userId`)

| Field | Type | Rules |
|---|---|---|
| `tenantId` | string | partition |
| `userId` | string | the owner |
| `email` | string | normalized lowercase |
| `roles` | string[] | exactly `["owner"]` |
| `status` | enum `active`, `removed` | `active -> removed` and back only by platform operators (seeding or support scripts); no in-app member management |
| `createdAt`, `updatedAt` | | |

Invariants: one membership per tenant (single seller) and at most one membership per person.

Permission matrix (FR-014):

| Action | owner |
|---|---|
| View home, runs, settings, credits | yes |
| Start or cancel runs | yes |
| Change settings | yes |

## User (`users`, `type: "user"`, `userId == id`)

| Field | Type | Rules |
|---|---|---|
| `userId` | string | `u-` + hash of issuer and subject (R3); demo `u-demo` |
| `provider` | enum `entra`, `demo` | |
| `issuer`, `subject` | string | from verified id token |
| `email`, `emailVerified` | string, bool | only verified emails match the allowlist |
| `displayName` | string | |
| `tenantId` | string or null | the person's one tenant (active tenant on sign-in) |
| `provisionedTenantId` | string or null | idempotency guard for allowlist provisioning |
| `createdAt`, `lastSignInAt` | | |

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

`{runId, tenantId, plan, weight, enqueuedAt, virtualFinish, position}`; not persisted (runs in `queued` state are recovered as failed on restart, R9).

## Input Gate Decision

Embedded in `run.gate`; for refused admissions recorded only in traces and, when blocked, as an audit entry (`action: "g1.blocked"`).

## Audit Entry (`audit`, `type: "audit_entry"`, `id: "a-<ulid>"`)

`{tenantId, actor, actorProvider, demo, action, target, before, after, requestId, createdAt}`. Actions: `tenant.created`, `settings.updated`, `demo.refused`, `g1.blocked`.

## Configuration data (not in Cosmos)

- `services/api/config/platform.yaml`: per plan (`free`, `demo`) `weight`, `maxActiveRuns`, `maxQueuedRuns`, `grantCredits`; `runKindPrices`. No tier keys.
- `services/api/config/image_engines.yaml`: one catalog for every tenant. Feature 005 rewrote it with the 002 engine ids `gpt-image-2` (default), `gpt-image-2.5-flare`, `flux-2-pro`, `flux-1-kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `mai-image-2.6-flash` (preview); model-name aliases (`FLUX.2-pro`, `MAI-Image-2.6-Flash`) stored by 001 or sent by 002 app settings are normalized. One allowlist (`IMAGE_MODELS_ALLOWED_UMKM`); there is no enterprise allowlist. Tenant settings gain `imageAutoFallback` (default `true`), see `specs/005-image-engine-providers/data-model.md`.
- `SELLER_ALLOWLIST` app setting (R4).
