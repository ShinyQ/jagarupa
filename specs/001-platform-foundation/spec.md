# Feature Specification: Platform Foundation

**Feature Branch**: `001-platform-foundation`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Platform foundation for JagaRupa on top of the MII template. Covers: (1) stripping template features JagaRupa does not need (chat playground, chat agents CRUD, example pages, items/hello endpoints) while keeping the BFF, internalFetch, design system and dashboards shell; (2) authentication: Entra ID for bank/enterprise staff, Entra External ID email OTP and Google for UMKM sellers, demo login kept as judge fallback that signs into seeded tenants t-umkm-busari (UMKM hero, Bu Sari seller) and t-bank-nusantara-prima (bank), disabled by flag for pilot; (3) multi-tenancy core: Tenant and membership/role model (UMKM owner; bank Marketing, Designer, Compliance, Admin), tenant id only from the session token, tenant resolver middleware in FastAPI, Cosmos hierarchical partition keys starting at /tenantId, Blob path prefixes, tenant switch for users with multiple memberships (demo switch UMKM to Nusantara Prima live), tenant settings (tier, imageEngineDefault, imageEnginesAllowed, locale); (4) two app surfaces on one Next.js app: mobile-first seller PWA (installable, Bahasa-first, 3-tap flows, bottom nav) and desktop enterprise console, both Fluent 2 pure flat, anti-slop UI rules; (5) i18n: Bahasa Indonesia default, English toggle, all copy in message files; (6) run lifecycle skeleton shared by later features: POST run returns 202 runId, background job registry in api, events persisted in Cosmos `events` (partition /runId, TTL 7 days) with monotonic seq, SSE endpoint in api plus BFF proxy `app/api/v1/runs/[id]/events` resumable via Last-Event-ID that closes at about 200 s; frozen SSE event envelope JSON Schema; (7) per-tenant credits ledger skeleton (reserve at admission, settle at end) and weighted fair queue interface; (8) contract test harness in CI (OpenAPI snapshot diff, SSE event JSON Schema validation, MCP schema anyOf lint) running on every PR without Azure, plus lint/typecheck; (9) G1 input gate hook point (implementation of checks can come later). Out of scope: infra/Bicep (002), actual campaign generation (006)."

## Context

JagaRupa is an on-brand campaign image studio with two tiers on one engine: UMKM sellers (primary, self-serve, phone) and banks or enterprises (secondary, desktop, approval workflow). This feature turns the inherited MII Template Dashboard into the JagaRupa platform skeleton that every later feature builds on: who the user is, which tenant they act for, which surface they see, which language they read, how long-running work is started, tracked, streamed and paid for, and how contracts are frozen and checked on every change. It produces no campaign imagery itself.

Terms used throughout:

- **Tenant**: one business (UMKM tier) or one company (enterprise tier). All data belongs to exactly one tenant.
- **Membership**: the link between a person and a tenant, carrying one or more roles.
- **Active tenant**: the single tenant a signed-in person is acting for right now; recorded in their session.
- **Seller surface**: the mobile-first installable app used by UMKM tenants.
- **Console**: the desktop-first app used by enterprise tenants.
- **Run**: one unit of long-running work (later: a campaign, a brand-kit build, a library ingest) that is admitted, queued, executed in the background and reports progress as an ordered event stream.
- **Credits**: the per-tenant allowance consumed by runs.

## Clarifications

### Session 2026-09-30

- Q: What happens to the inherited chat-usage dashboard pages (home, analytics, models, users, logs)? → A: Remove analytics, models, users and logs now; keep a minimal home per surface; the brand health dashboard is rebuilt in a later feature.
- Q: Does a first UMKM sign-in create a tenant automatically? → A: Yes, but only for allowlisted emails: an allowlisted seller gets a new UMKM tenant with an owner membership and the free-plan credit grant; everyone else sees "no access yet".
- Q: How do enterprise staff get memberships and roles? → A: The tenant Admin assigns members (work emails) and roles on an in-app members screen, every change audited; the first Admin of each enterprise tenant is seeded by platform operators.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Judge or evaluator signs in with demo login and sees both tenants (Priority: P1)

A hackathon judge opens JagaRupa on a phone or laptop, taps "Masuk sebagai demo" and lands in the seller surface as Bu Sari (seller) of the UMKM tenant `t-umkm-busari`, in Bahasa Indonesia. From the account menu the judge switches to the bank tenant `t-bank-nusantara-prima` and the app turns into the desktop console for Nusantara Prima, showing only that tenant's data. Switching back returns to Bu Sari's surface.

**Why this priority**: It is the only sign-in path guaranteed to work in front of judges, and the live tenant switch is a Must item in the demo storyline (UMKM to Nusantara Prima). Every other story is demonstrated through it.

**Independent Test**: With demo login enabled and the two demo tenants seeded, sign in with demo login, confirm the seller surface for `t-umkm-busari`, switch to `t-bank-nusantara-prima`, confirm the console, and confirm no data from the other tenant is visible in either.

**Acceptance Scenarios**:

1. **Given** demo login is enabled, **When** a visitor chooses demo login on the sign-in page, **Then** a session is created for the fixed demo identity with `t-umkm-busari` as active tenant and the seller surface home opens in Bahasa Indonesia.
2. **Given** a demo session active on `t-umkm-busari`, **When** the user selects "Nusantara Prima" in the tenant switcher, **Then** the session's active tenant becomes `t-bank-nusantara-prima`, the console opens, and every list, setting and run shown belongs to `t-bank-nusantara-prima` only.
3. **Given** demo login is disabled by configuration, **When** anyone opens the sign-in page, **Then** the demo option is not shown, the demo sign-in endpoint refuses with a "not available" response, and any previously issued demo session is rejected on its next request.
4. **Given** a demo session, **When** it attempts a change that is not on the demo allowlist, **Then** the change is refused with a clear Bahasa (or English) message and nothing is written.

---

### User Story 2 - Tenant isolation holds for every request (Priority: P1)

Any signed-in person can only ever read, list, stream or change data of their active tenant, and the tenant is decided solely by the server from the verified session, never from anything the browser sends.

**Why this priority**: Two tiers and many sellers share one engine and one data store. A single leak is a privacy incident under UU PDP and destroys trust with the bank partner. Every later feature inherits this guarantee.

**Independent Test**: Run the cross-tenant negative test suite: with a session for tenant A, attempt to read, list, stream events of, start runs for, and change settings of tenant B using every available lever (ids in paths, tenant ids in bodies, query strings and custom headers). Every attempt must be refused or return nothing from tenant B.

**Acceptance Scenarios**:

1. **Given** a session with active tenant A, **When** the browser sends a request that names tenant B in the body, query string or a header, **Then** the value is ignored or the request is rejected, and the operation acts on tenant A only.
2. **Given** a run that belongs to tenant B, **When** a tenant A session requests its status or its event stream by run id, **Then** the response is "not found" (no disclosure that the run exists).
3. **Given** a request reaches the business service without a valid server-issued identity and tenant context, **When** it is processed, **Then** it is rejected before any data access.
4. **Given** a person whose membership in tenant A is removed, **When** their next request arrives, **Then** it is refused for tenant A even though their session has not expired.
5. **Given** stored files for tenant A, **When** any file location or temporary download link is produced, **Then** it is scoped to tenant A's storage area and expires within a short time.

---

### User Story 3 - A run is started, survives disconnects and streams to completion (Priority: P1)

A signed-in user starts a run (in this feature, the platform self-test run; later features plug in real work). The request returns immediately with a run id. The user sees ordered progress events live. When the connection drops or the stream is closed by the platform after about 200 seconds, the client reconnects automatically and continues from the last event it saw, with no gaps and no duplicates, until the run ends.

**Why this priority**: Campaign runs take 1 to 4 minutes and can exceed the hosting platform's 240 second request cap. Every generating feature (brand kit, library ingest, campaign) depends on this lifecycle, and its event envelope must be frozen before parallel work starts.

**Independent Test**: Start a self-test run configured to last longer than 200 seconds, watch the stream through the web tier, force one or more disconnects, and verify the received sequence numbers are 1..N with no gaps or duplicates and that every event validates against the frozen event schema.

**Acceptance Scenarios**:

1. **Given** a signed-in user with enough credits, **When** they start a run, **Then** the response arrives in under 2 seconds with an "accepted" status and a run id, and the work continues in the background.
2. **Given** a run in progress, **When** the client subscribes to its events, **Then** it receives every event in increasing sequence order, each event carrying the run id, sequence number, type, timestamp and payload in the frozen envelope shape.
3. **Given** a subscribed client, **When** the stream is closed after about 200 seconds or the network drops, **Then** the client reconnects stating the last sequence number it received and receives only the events after it, then continues live.
4. **Given** a run that finished earlier (within the retention window), **When** a client subscribes, **Then** it receives the full recorded history ending with the terminal event, and the stream closes.
5. **Given** an idle stretch of more than 15 seconds with no events, **When** the client is subscribed, **Then** it receives keep-alive signals so intermediaries do not close the connection.
6. **Given** a run's events are older than 7 days, **When** anyone asks for them, **Then** they are no longer available and the response says the run history has expired.

---

### User Story 4 - UMKM seller signs in on a phone and uses the seller surface in Bahasa (Priority: P2)

Bu Sari (seller) opens JagaRupa on her mid-range Android phone, signs in with her email (one-time code) or her Google account, and sees a simple Bahasa home with a bottom navigation bar. She can add JagaRupa to her home screen and open it like an app. She can switch the language to English and back.

**Why this priority**: UMKM sellers are the primary customer. The seller surface shell, sign-in, installability and Bahasa-first copy are the frame for every UMKM feature, but the demo can proceed with demo login while real sign-in is completed.

**Independent Test**: On a mid-range Android phone over a throttled 4G profile, sign in with an email one-time code, confirm the seller home loads in Bahasa with bottom navigation, install to the home screen, reopen from the icon, toggle English and back.

**Acceptance Scenarios**:

1. **Given** a seller on the sign-in page, **When** they choose "Masuk dengan email", enter their email and the one-time code they receive, **Then** they are signed in and land on the seller home of their tenant.
1a. **Given** an allowlisted seller signing in for the first time with no membership, **When** sign-in completes, **Then** a new UMKM tenant is created with them as owner and the free-plan credit grant, and the seller home opens showing that balance.
1b. **Given** a seller whose email is not allowlisted and who has no membership, **When** sign-in completes, **Then** they see the "no access yet" page and no tenant is created.
2. **Given** a seller on the sign-in page, **When** they choose "Masuk dengan Google" and consent, **Then** they are signed in and land on the seller home of their tenant.
3. **Given** a signed-in seller on a supported mobile browser, **When** they use "Tambahkan ke layar utama", **Then** JagaRupa installs with its own name and icon and opens full screen without browser chrome.
4. **Given** the seller surface, **When** it is displayed, **Then** navigation is a bottom bar with at most 5 destinations, every primary action is reachable within 3 taps from home, and touch targets are at least 44 by 44 CSS pixels.
5. **Given** the app is opened without connectivity, **When** a page cannot load, **Then** a Bahasa offline notice is shown instead of a browser error page.
6. **Given** any screen, **When** the user switches language to English, **Then** all interface copy changes to English immediately and the choice is remembered on that device for later visits.

---

### User Story 5 - Bank staff sign in with their work account and use the console (Priority: P2)

Rina (Marketing) at Nusantara Prima signs in with her company Microsoft account and lands in the desktop console with the roles her membership grants. Sari (Compliance) sees the same tenant with Compliance permissions. The Admin maintains tenant settings.

**Why this priority**: The enterprise tier is secondary but paid; its roles gate approval flows in later features. It can be demonstrated with demo login until work-account sign-in is configured.

**Independent Test**: Sign in with a work account that has a Marketing membership in `t-bank-nusantara-prima`; confirm the console opens, Marketing permissions apply (start runs, view runs) and Admin-only actions (tenant settings changes) are refused.

**Acceptance Scenarios**:

1. **Given** a bank staff member with a membership, **When** they sign in with their organization's Microsoft account, **Then** they land in the console of their tenant with the roles of their membership.
2. **Given** a bank staff member without any membership, **When** they sign in, **Then** they see a Bahasa and English "no access yet" page with guidance to contact their tenant Admin, and no tenant data.
3. **Given** a Marketing or Designer member, **When** they open tenant settings, **Then** they can view but not change them; **Given** an Admin, **Then** they can change them.
3a. **Given** an Admin on the members screen, **When** they add a work email with the Compliance role, **Then** a pending membership is created and audited, and it becomes active when that person first signs in with a matching work account.
3b. **Given** an Admin who is the last active Admin, **When** they try to remove themselves or drop their Admin role, **Then** the change is refused with a reason.
3c. **Given** a non-Admin member, **When** they open the members screen, **Then** access is refused.
4. **Given** the console, **When** it is displayed on a desktop browser, **Then** it uses the Fluent 2 pure flat shell (side navigation, top bar, no shadows, blur, gradients, glows or sparkle icons).

---

### User Story 6 - Tenant settings control tier, image engines and language (Priority: P2)

A tenant's owner (UMKM) or Admin (enterprise) views and edits the tenant's settings: tier (read-only for them), default image engine, allowed image engines and default language. Later features read these settings when starting runs.

**Why this priority**: Image engine choice with a tenant default and allowlist is a locked product decision, and tier drives surface, queue weight and credit rules. Later features need the settings to exist.

**Independent Test**: As owner of `t-umkm-busari`, change the default image engine to another allowed engine and the default language to English; confirm the change is saved, audited, and that choosing a default outside the allowlist or a preview engine that is not enabled is refused.

**Acceptance Scenarios**:

1. **Given** an owner or Admin, **When** they set the default image engine to an engine in the tenant's allowed list, **Then** it is saved and an audit entry records who changed what and when.
2. **Given** an owner or Admin, **When** they try to set a default engine not in the allowed list, or allow an engine not offered for their tier, or allow a preview engine while preview engines are disabled platform-wide, **Then** the change is refused with a specific reason.
3. **Given** any member, **When** they try to change the tier, **Then** the change is refused (tier is set only by platform operators or seeding).
4. **Given** a tenant default language, **When** a member signs in for the first time on a device, **Then** the interface starts in that language until they toggle it.

---

### User Story 7 - Credits are reserved at admission and settled at the end (Priority: P3)

When a run is admitted, its estimated credit cost is reserved from the tenant's balance; when it ends, the reservation is settled to the actual cost, and refunded if the run was blocked by safety checks or failed for system reasons. A tenant without enough credits is told so, in Bahasa, before any work starts. When many tenants start runs at once, a weighted fair queue decides who goes next so one tenant cannot starve the others.

**Why this priority**: Image quota and cost ceilings are hard constraints, but full plans and pricing are later work. This feature provides the ledger and queue skeleton plus the "not enough credits" and "waiting for quota" behaviors.

**Independent Test**: Seed a tenant with a small balance, start runs until the balance is insufficient, verify the refusal message; verify each finished run has a reserve and a settle (or refund) entry and the balance equals grants minus settled amounts minus open reservations; start runs from two tenants concurrently and verify the waiting run emits a waiting-for-quota event.

**Acceptance Scenarios**:

1. **Given** a tenant whose available balance is lower than a run's estimated cost, **When** a member starts the run, **Then** it is refused with a "kredit tidak cukup" message stating the balance and the needed amount, and no run is created.
2. **Given** an admitted run, **When** it completes, **Then** the ledger has one reservation entry and one settlement entry for it, and the difference between reserved and actual is returned to the balance.
3. **Given** an admitted run that is blocked by the input gate after admission, fails for a system reason, or is cancelled before work starts, **When** it ends, **Then** its reservation is fully refunded.
4. **Given** two concurrent reservations for the same tenant that together exceed the balance, **When** both are attempted, **Then** at most the affordable one succeeds and the balance never goes below zero.
5. **Given** a UMKM tenant with a run already active, **When** a member starts another run, **Then** the second run waits in the queue (or is refused if the queue limit is reached) and its stream shows a waiting-for-quota status.
6. **Given** runs waiting from several tenants, **When** capacity frees up, **Then** the next run is picked by weighted fairness across tenants (enterprise weight higher than UMKM) rather than strictly first come, first served.

---

### User Story 8 - Every change is checked against frozen contracts without cloud access (Priority: P3)

A developer (or coding agent) opens a pull request. CI runs lint, typecheck, build and the contract checks: the service's API description is compared with the committed snapshot, sample and generated run events are validated against the frozen event schema, and every MCP tool schema in the repository is checked for forbidden union constructs. None of this needs cloud credentials.

**Why this priority**: Integration drift across parallel coding agents is the top delivery risk; the checks prevent it. They are needed before parallel feature work starts, but they do not affect end users directly.

**Independent Test**: Open a pull request that changes an endpoint's response shape without updating the snapshot; CI fails with a readable diff. Update the snapshot deliberately; CI passes. Add an MCP tool schema containing a union; CI fails naming the file and path.

**Acceptance Scenarios**:

1. **Given** a pull request, **When** CI runs, **Then** lint, typecheck, build and all contract checks run without any cloud credentials or network access to cloud resources.
2. **Given** a change to the service's API surface without a matching snapshot update, **When** CI runs, **Then** it fails and shows the difference.
3. **Given** an event type or payload that violates the frozen event schema, **When** CI runs, **Then** it fails and names the offending event.
4. **Given** an MCP tool schema containing `anyOf` (or `oneOf`/`allOf` unions), **When** CI runs, **Then** it fails and names the file and JSON path.
5. **Given** an interface string present in one language file but missing in the other, **When** CI runs, **Then** it fails and names the missing keys.

---

### User Story 9 - Template features JagaRupa does not need are gone (Priority: P3)

The chat playground, chat and agent management, example pages, the chat-usage dashboards (analytics, models, users, logs) and demo items/hello endpoints are removed from navigation, pages, web-tier routes, business-service endpoints, data bootstrap and documentation. What remains is the web-tier proxy, the server-side fetch helper with its demo policy, the design system, and the application shell.

**Why this priority**: Leftover chat features confuse judges, widen the attack surface and mislead coding agents. It is cleanup that can land in any order relative to other stories.

**Independent Test**: After the change, visiting any removed page returns "not found", no removed endpoint appears in the service's API description, the command palette and navigation contain no removed entries, and lint, typecheck and build pass.

**Acceptance Scenarios**:

1. **Given** the app, **When** a user opens any removed page path (chat, playground, agents, example, analytics, models, users, logs), **Then** the "not found" page is shown.
2. **Given** the business service's API description, **When** it is listed, **Then** it contains no chat, thread, thread file, agent, analytics, models, users, logs, items or hello operations.
3. **Given** navigation and the command palette, **When** they are opened, **Then** they contain no entries for removed features and no sparkle or AI-magic icons.

---

### Edge Cases

- A person has memberships in several tenants: the first sign-in selects the most recently used tenant (or the first alphabetically if none), and the switcher lists all memberships.
- A person's only membership is removed while signed in: the next request signs them out of that tenant and shows the "no access yet" page.
- A tenant switch happens while a run stream of the previous tenant is open: the old stream stops being authorized on its next reconnect and the client stops following it.
- The same person signs in with Google once and with email one-time code another time using the same email address: each identity provider account is a separate sign-in identity; they share memberships only if both are linked to the same person record by the platform (no silent automatic linking).
- Email one-time code is entered wrong or expires: the identity provider shows the retry; JagaRupa never sees the code.
- The work-account or seller identity provider is not configured in an environment: its sign-in option shows a "not available in this environment" message rather than failing silently.
- A client reconnects with a sequence number greater than the latest event: it receives no replay and continues live; with a non-numeric value: it is treated as 0 (full replay).
- The business service restarts while a run is in progress: the run is marked failed with a system reason on restart, its reservation is refunded, and a terminal event is appended so streams end cleanly.
- Two events are appended concurrently for the same run: sequence numbers stay strictly increasing and unique.
- A run produces an event larger than the allowed payload size: large content (images) is never embedded; events carry references instead.
- Credits reservation races (two runs, one balance): the balance never goes negative.
- The input gate hook raises an error: the run is refused (fail closed) with a generic Bahasa message, and the error is logged.
- A browser supplies `X-User-Id`, `X-Tenant-Id` or similar headers directly: they are stripped or ignored by the web tier; the business service is not reachable from the browser.
- A demo session tries to switch to a tenant that is not a demo tenant: refused.
- An allowlisted seller signs in twice at the same moment on two devices: exactly one tenant is created.
- An allowlisted seller already has a membership (for example added earlier): no new tenant is created; they land in their existing tenant.
- An email is removed from the allowlist after the tenant was created: the existing tenant and membership stay; only new tenant creation is affected.
- An enterprise Admin adds an email that already has an active membership in the tenant: the existing membership's roles are updated instead of creating a duplicate.
- The English toggle is used on a page whose English copy is missing: CI prevents this; at runtime the Bahasa string is shown rather than a raw key.
- The seller surface is opened on a desktop browser, or the console on a phone: the surface still follows the active tenant's tier and remains usable (responsive), it is not swapped by device.

## Requirements *(mandatory)*

### Functional Requirements

**Template cleanup**

- **FR-001**: The system MUST remove the inherited chat, chat thread and thread file features, the agent catalog and agent management, the playground, the example page and the items/hello demo endpoints from pages, web-tier routes, business-service endpoints, navigation, command palette, data bootstrap, seed scripts and documentation.
- **FR-002**: The system MUST keep and reuse the web-tier proxy helper, the server-side backend fetch helper with its central demo write policy, the signed session mechanism, the design system components, the application shell (navigation, top bar, page header, theme toggle, command palette) and the long-running job streaming hook, adapting them to JagaRupa.
- **FR-003**: The inherited analytics, models, users and logs pages, their business-service endpoints, the chat usage telemetry store and the dummy-data seeder MUST be removed. The template home dashboard MUST be replaced by a minimal home per surface (seller home and console home) showing the active tenant name, its credit balance and its recent runs; the brand health dashboard belongs to a later feature.
- **FR-004**: The inherited email-and-password sign-in that does not verify passwords MUST be removed.

**Authentication and sessions**

- **FR-005**: Enterprise staff MUST be able to sign in with their organization's Microsoft work account (Entra ID).
- **FR-006**: UMKM sellers MUST be able to sign in with an email one-time code or a Google account through the platform's customer identity service (Entra External ID); JagaRupa MUST NOT store passwords or one-time codes.
- **FR-007**: The system MUST offer a demo login, controlled by a single configuration flag that is on by default for the hackathon and turned off for pilot. When off, the demo option MUST be hidden, the demo sign-in endpoint MUST refuse, and existing demo sessions MUST be rejected.
- **FR-008**: The demo identity MUST have an owner membership in `t-umkm-busari` and Marketing plus Compliance memberships in `t-bank-nusantara-prima`, MUST start with `t-umkm-busari` active, and MUST NOT be able to switch to any other tenant.
- **FR-009**: Demo sessions MUST be read-mostly: all reads are allowed; writes are allowed only for operations on an explicit, centrally maintained allowlist (in this feature: starting a run, cancelling a run of the demo tenant, and switching between the two demo tenants); every other write MUST be refused with a 403 and a localized message. Later features extend the allowlist explicitly.
- **FR-010**: Sessions MUST be signed and HTTP-only, MUST record the person's identity and the active tenant, and MUST expire after at most 7 days (and after at most 12 hours for demo sessions).
- **FR-011**: A person who signs in and has no membership MUST see a localized "no access yet" page and MUST NOT see any tenant data.
- **FR-011a**: When a person signs in through the seller identity options (email one-time code or Google) for the first time, has no membership, and their verified email is on the seller allowlist, the system MUST create a new UMKM tenant (tier `umkm`, free plan, locale `id`, default engine settings) with that person as `owner`, record the free-plan credit grant in its ledger, write an audit entry, and open the seller home. If the email is not allowlisted, the person MUST see the "no access yet" page and no tenant is created. Tenant creation MUST be idempotent (a repeated or concurrent first sign-in creates at most one tenant).
- **FR-011b**: The seller allowlist MUST be configuration data maintained by platform operators (exact emails and optionally whole email domains), changeable without a code change.
- **FR-012**: Sign-out MUST end the session and return to the sign-in page.

**Tenancy, membership and roles**

- **FR-013**: The system MUST maintain Tenants (id, display name, tier `umkm` or `enterprise`, plan, status, settings) and Memberships (person, tenant, roles, status, created and updated metadata).
- **FR-014**: Roles MUST be: `owner` for UMKM tenants; `marketing`, `designer`, `compliance` and `admin` for enterprise tenants. A person MAY hold several roles in one enterprise tenant. Permissions in this feature: owner and admin may change tenant settings; only admin may manage enterprise members; all roles may view settings and runs; owner, marketing and designer may start runs; compliance may view runs.
- **FR-015**: Enterprise memberships and roles MUST be managed by the tenant's Admins on an in-app members screen in the console: list members with roles and status, add a member by work email with one or more roles, change roles, and remove (deactivate) a member. A pending membership added by email MUST activate when that person first signs in with a work account whose verified email matches. Every change MUST be audited. The first Admin of each enterprise tenant MUST be created by operator seeding. Roles from the bank's own directory claims are not used.
- **FR-015a**: The members screen MUST prevent removing or demoting the last active Admin of a tenant, and MUST be visible only to Admins (other roles are refused).
- **FR-016**: The active tenant id MUST come only from the verified session. The system MUST ignore or reject any tenant identifier supplied in request bodies, query strings, browser-set headers, tool arguments or MCP arguments. The only exception is the tenant switch request, which names a target tenant that MUST be validated against the caller's active memberships before a new session is issued; it never grants access by itself.
- **FR-017**: The web tier MUST forward identity and active tenant to the business service only through a server-to-server channel that the business service can verify; the business service MUST reject any request without a valid forwarded context before touching data, and MUST NOT be reachable from browsers.
- **FR-018**: The business service MUST resolve the tenant context for every request (tenant, tier, roles) by re-checking the membership, so a removed or suspended membership takes effect on the next request. Requests for a suspended tenant MUST be refused (except sign-out and tenant switch to another active membership) with a localized "tenant suspended" message.
- **FR-019**: Every stored tenant-owned record MUST carry its tenant id and be stored under a partition hierarchy whose first level is the tenant id; run events are the only exception (partitioned by run id), and every event read MUST first confirm the run belongs to the active tenant.
- **FR-020**: Every stored file MUST live under a tenant-specific location (a per-tenant path prefix for UMKM tenants, a per-tenant container for enterprise tenants); temporary download links MUST be per file, issued only after a tenant check, and expire within 15 minutes.
- **FR-021**: Data access code MUST make it impossible to query tenant-owned data without a tenant id (no cross-tenant queries on user paths).
- **FR-022**: Users with more than one membership MUST be able to switch the active tenant from the account menu; switching MUST reissue the session with the new active tenant, record an audit entry, and move the user to the surface of the new tenant's tier within 3 seconds.
- **FR-023**: Existing demo tenants `t-umkm-busari` (tier `umkm`, Bu Sari as seller, locale `id`) and `t-bank-nusantara-prima` (tier `enterprise`, locale `id`) MUST be created by an idempotent seeding step with settings and an initial credit grant, and contain no real customer data.

**Tenant settings**

- **FR-024**: Tenant settings MUST include: tier (read-only for members), default image engine, allowed image engines, and default locale (`id` or `en`).
- **FR-025**: The allowed engines MUST be a subset of the engines offered for the tenant's tier; preview engines MUST be allowed only while preview engines are enabled platform-wide; the default engine MUST be in the allowed list. When unset, the default engine is `gpt-image-2`.
- **FR-026**: Only UMKM owners and enterprise Admins MUST be able to change settings; every change MUST be written to the audit record with actor, time, old and new values.

**Surfaces and user experience**

- **FR-027**: The same web application MUST provide two surfaces selected by the active tenant's tier: the seller surface for `umkm` tenants and the console for `enterprise` tenants.
- **FR-028**: The seller surface MUST be mobile-first and installable to the home screen (app name, icons, standalone display, theme color), MUST show a localized offline notice when a page cannot load, MUST use a bottom navigation bar with at most 5 destinations (in this feature: Beranda, Proses, Akun; later features add destinations within the limit), MUST keep every primary action within 3 taps of home, and MUST use touch targets of at least 44 by 44 CSS pixels.
- **FR-029**: The console MUST be desktop-first with side navigation (in this feature: Beranda, Proses, Pengaturan, and Anggota for Admins only) and top bar, and MUST remain usable on narrow screens.
- **FR-030**: Both surfaces MUST follow the template Fluent 2 pure flat design system (solid fills and 1px borders; no shadows, blur, gradients or glows), MUST support light and dark themes, and MUST follow the anti-slop UI rules: no purple gradients, no sparkle or magic-wand icons, no emoji used as icons, no "AI is thinking" shimmer, restrained motion of 250 ms or less that respects reduced-motion preferences, WCAG AA contrast and visible focus states. Typography and palette follow the template Fluent 2 tokens (MII brand, system UI font stack), which take precedence over the font and palette suggestions in research doc 20. Every screen MUST define localized empty, loading and error states; the document language attribute MUST follow the active language, and icon-only controls MUST have localized accessible labels.
- **FR-031**: The seller surface MUST use plain, casual Bahasa (santai); the console MUST use formal Bahasa (Anda).
- **FR-032**: The seller surface first load MUST transfer no more than 200 KB of compressed script.

**Language (i18n)**

- **FR-033**: Bahasa Indonesia MUST be the default interface language; English MUST be available through a toggle on both surfaces and on the sign-in page.
- **FR-034**: All interface copy (labels, messages, errors, empty states, emails or notices sent by JagaRupa) MUST come from per-language message files; no user-visible strings in component code.
- **FR-035**: Money MUST be formatted as Indonesian Rupiah (for example `Rp25.000`) and dates and numbers per the active language.
- **FR-036**: The language choice MUST persist per device; the first visit uses the tenant's default locale (or Bahasa before sign-in).
- **FR-037**: Error messages returned by the business service that are shown to users MUST be identified by stable codes that map to message-file entries in both languages.

**Run lifecycle**

- **FR-038**: Starting a run MUST respond within 2 seconds with an "accepted" status and a new run id; the run's work MUST execute in the background, independent of the request.
- **FR-039**: Admission MUST perform, in order: tenant context resolution, permission check, input gate (G1), credit reservation, and queue placement. A refusal at any step MUST return a localized, coded reason and create no run (or, if the run was already recorded, end it with a terminal event and refund).
- **FR-040**: The business service MUST keep a registry of active runs (status, tenant, kind, timestamps) and MUST record each run in the tenant-partitioned store with states `queued`, `running`, `succeeded`, `failed`, `blocked` and `cancelled`.
- **FR-041**: Every run event MUST be persisted before it is delivered, with a per-run sequence number that starts at 1 and increases by exactly 1, and MUST be retained for 7 days and then expire automatically.
- **FR-042**: Every event MUST follow a single frozen envelope: schema version, event id equal to the sequence number, run id, sequence number, event type from a registered list, UTC timestamp, and a type-specific payload. Payloads MUST NOT embed binary images; they carry references. The envelope and the core types (`run.accepted`, `run.started`, `run.progress`, `status.waiting_quota`, `guardrail.blocked`, `run.succeeded`, `run.failed`, `run.cancelled`) MUST be published as a versioned JSON Schema; later features add types only by extending the registered list and schema.
- **FR-043**: The event stream MUST be available to browsers only through the web tier path for run events, MUST resume after the last sequence number the client reports, MUST replay stored events and then continue live, MUST send keep-alive signals at least every 15 seconds, MUST close itself after about 200 seconds with a reconnect hint, and MUST close after the terminal event.
- **FR-044**: A run's status (state, timestamps, last sequence number, outcome reason) MUST be retrievable by id for the owning tenant; other tenants MUST receive "not found".
- **FR-045**: Members allowed to start runs MUST be able to cancel their tenant's queued or running runs; cancellation MUST end with a `run.cancelled` terminal event and settle or refund credits.
- **FR-046**: On business-service restart, runs left `queued` or `running` MUST be marked `failed` with a system reason, get a terminal event, and be refunded.
- **FR-047**: The feature MUST provide a platform self-test run kind that exercises the whole lifecycle (admission, queue, credits, progress events over a configurable duration beyond 200 seconds, terminal event) without calling any AI model, so the lifecycle can be verified end to end and later features can reuse the harness.

**Credits and fair queue**

- **FR-048**: Each tenant MUST have a credit ledger of append-only entries (grant, reserve, settle, refund, adjust) with run references; the available balance MUST equal grants and adjustments minus settled amounts minus open reservations, and MUST never go below zero, including under concurrent admissions.
- **FR-049**: Admission MUST reserve the run's estimated credits; completion MUST settle to the actual amount and release the difference; safety blocks, system failures and cancellation before work starts MUST refund the full reservation.
- **FR-050**: Insufficient credits MUST refuse the run with a localized message (balance and required amount) and a "payment required" style status.
- **FR-051**: Runs MUST pass through a weighted fair queue across tenants before using shared model or image capacity, with weights and per-tenant concurrency taken from tier data (default: at most 1 active run per UMKM tenant, enterprise weight higher than UMKM); a run that waits MUST emit `status.waiting_quota` with its position when known.
- **FR-052**: Credit prices, grants, weights and limits MUST be configuration data, not code branches on tier.

**Guardrail hook**

- **FR-053**: Admission MUST call an input gate (G1) interface with the run's user-provided input and tenant context, receiving allow or block with a coded, localizable reason; a block MUST refuse the run (or end it with `guardrail.blocked`) and refund credits. In this feature the default gate allows all input and records its decision; actual checks come later.
- **FR-054**: If the input gate errors or times out, the run MUST be refused (fail closed).

**Contracts and CI**

- **FR-055**: The business service's API description MUST be committed as a snapshot; CI MUST fail when the live description differs from the snapshot and show the difference.
- **FR-056**: CI MUST validate the committed example events and events produced by a local self-test run against the frozen event schema.
- **FR-057**: CI MUST lint every MCP tool schema in the repository and fail on `anyOf`, `oneOf` or `allOf` constructs, naming file and JSON path.
- **FR-058**: CI MUST run lint, typecheck and build for web and business service, the contract checks, the message-file key parity check, and the cross-tenant negative tests on every pull request, without cloud credentials.
- **FR-059**: The inherited pull-request smoke suite that relies on a local database-less mode MUST be removed from pull-request CI; end-to-end tests run only against the real dev environment on merge to main and manual dispatch (defined with feature 002).
- **FR-060**: The business service MUST NOT offer a mode that fakes persistence or AI calls; when required configuration is missing it MUST fail fast with a clear message, except that generating the API description for contract checks MUST work without cloud access.

**Configuration guardrails, observability and audit**

- **FR-061**: The business service MUST refuse to start if any configured reasoning effort is `max`, if the judge or fallback model effort exceeds `high`, or if a `gpt-6-astra` deployment is configured.
- **FR-062**: Run admission, queueing, state changes, credit operations and tenant switches MUST emit traces with `jagarupa.tenant`, `jagarupa.tier`, `jagarupa.run` and outcome attributes. Traces and logs MUST NOT contain free-text user input, email addresses, tokens or session contents.
- **FR-063**: The audit record MUST capture tenant creation, tenant switches, settings changes, membership changes, input gate blocks and demo-policy refusals with actor, tenant, time and details. Demo refusals stopped in the web tier MUST be reported to the business service's audit endpoint for the demo tenant (fire and forget, never blocking the refusal).
- **FR-064**: Architecture, authentication, folder structure and development documentation MUST be updated to describe JagaRupa's platform (surfaces, tenancy, run lifecycle, contracts) and drop removed template features.

### Key Entities *(include if feature involves data)*

- **Person (User)**: a human who signs in; identified per identity provider account (issuer plus subject), with display name, email, preferred language, last active tenant. No passwords stored.
- **Tenant**: one UMKM business or one enterprise; id (for example `t-umkm-busari`), display name, tier (`umkm` or `enterprise`), plan, status (active, suspended), settings.
- **Tenant Settings**: default image engine, allowed image engines, default locale; part of Tenant; changes audited.
- **Membership**: links a Person to a Tenant with roles (`owner`; or any of `marketing`, `designer`, `compliance`, `admin`) and status (`pending` until the invited work email first signs in, `active`, `removed`); source of all authorization.
- **Seller Allowlist Entry**: operator-maintained email or email domain allowed to self-create a UMKM tenant on first sign-in.
- **Session**: signed, server-issued; holds person, active tenant, demo flag, expiry; the only source of tenant identity.
- **Run**: tenant-owned unit of background work; id, tenant, kind (self-test in this feature), requested by, state, timestamps, credit reservation, outcome reason, last sequence number.
- **Run Event**: ordered record of a run; run id, sequence number, type, timestamp, payload; frozen envelope; expires after 7 days.
- **Credit Ledger Entry**: tenant-owned, append-only; type (grant, reserve, settle, refund, adjust), amount, run reference, time, actor.
- **Queue Ticket**: a run waiting for shared capacity; tenant, tier weight, enqueue time, position.
- **Input Gate Decision**: allow or block with reason code, gate version, time; attached to the run.
- **Audit Entry**: tenant-owned record of a security-relevant action (actor, action, target, before, after, time).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A judge reaches Bu Sari's seller home through demo login in under 30 seconds from opening the sign-in page, and completes a switch to Nusantara Prima and back in under 10 seconds total.
- **SC-002**: 100% of cross-tenant negative tests (read, list, stream, start run, cancel run, change settings, with tenant ids injected in body, query and headers) are refused or return no data from the other tenant, on every pull request.
- **SC-003**: A self-test run lasting 10 minutes is followed from start to terminal event across at least 3 stream closures or disconnects with 0 missing and 0 duplicated events.
- **SC-004**: Starting a run returns an accepted response in under 2 seconds for 95% of requests.
- **SC-005**: On a mid-range Android phone over a 4G profile, the seller home becomes usable within 3 seconds after sign-in, and the seller surface passes the browser's installability criteria.
- **SC-006**: 100% of interface strings exist in both Bahasa Indonesia and English message files, and 0 user-visible strings are hard-coded in components (checked on every pull request).
- **SC-007**: Contract checks, lint, typecheck, build and cross-tenant tests complete on every pull request in under 15 minutes with no cloud credentials.
- **SC-008**: For every finished run, the credit ledger shows exactly one reservation and one settlement or refund, and tenant balances reconcile to 0 difference; no balance ever becomes negative in a concurrency test of 20 simultaneous admissions.
- **SC-009**: With runs waiting from 2 or more tenants, no tenant waits for more than 2 of another single tenant's runs to start ahead of it (fairness), measured in a queue test.
- **SC-010**: 0 routes, endpoints, navigation entries or seed records remain for the removed template features (chat, threads, agents, playground, example, analytics, models, users, logs, items, hello).
- **SC-012**: An allowlisted seller goes from first sign-in to a seller home showing their own new tenant and credit balance in under 60 seconds; 0 tenants are created for non-allowlisted emails.
- **SC-013**: An enterprise Admin adds a member with a role in under 1 minute, and 100% of membership changes appear in the audit record.
- **SC-011**: 100% of settings changes, tenant switches and demo refusals appear in the audit record within 5 seconds.

## Assumptions

- The two surfaces are chosen by the active tenant's tier, not by device; both are responsive.
- A pending enterprise membership matches on the verified work email claim; an Admin may add emails of any domain (the bank's Microsoft directory decides who can actually sign in).
- UMKM tenants have exactly one role (`owner`) in this feature; staff roles for UMKM tenants are out of scope.
- The demo identity is a single fixed identity shared by all judges; demo tenants are expected to accumulate demo runs, and a reseed restores their baseline.
- Identity providers (Entra ID for staff, Entra External ID with email one-time code and Google for sellers) are configured by platform operators; phone-number sign-in is not required.
- Separate identity provider accounts with the same email are not linked automatically.
- Credit amounts, plan allowances, queue weights, per-tenant limits and the engine catalog per tier are configuration data seeded with the values from the research (for example UMKM free plan about 5 assets per month; preview 1 credit, final 4 credits); exact pricing belongs to later features.
- The business service runs as a single instance during the hackathon, so the in-memory active run registry and live fan-out are sufficient; persisted events make streams resumable and allow later scale-out.
- The Cosmos containers, storage containers and identity resources this feature needs are provisioned by feature 002 in the existing `dev` environment; this feature defines what it needs and is validated against the real `dev` environment once provisioned (no mock mode).
- Existing MII template documentation in `.agent/docs/` is updated in place rather than rewritten from scratch.
- Consent text for processing outside Indonesia is shown on first sign-in as a notice; the full UU PDP consent flow belongs to a later feature.

## Dependencies

- Constitution v1.0.0 (`.specify/memory/constitution.md`), synthesis (`docs/research/99-synthesis.md`), flows (`docs/architecture/overall-flow.md`), conventions (`docs/deployment/00-conventions.md`).
- Feature 002 (infrastructure) provisions the dev environment, identity providers configuration, data stores and the main-branch end-to-end workflow.
- Later features (brand kit, library, campaign generation 006, approvals, MCP server) consume the run lifecycle, event schema, credits, queue, tenancy and input gate hook defined here.

## Out of Scope

- Infrastructure as code, deployment pipelines and cloud resource provisioning (feature 002).
- Any campaign, image or copy generation, Brand Guardian, Slop Detector, Composer, rules packs, channel packs (feature 006 and others).
- Actual G1 checks (Prompt Shields, moderation, blocklists); only the hook point is delivered.
- Plans, pricing pages, payments and top-ups; only the ledger skeleton and seeded grants.
- Membership invitation emails (Admins tell invitees to sign in; the pending membership activates on first sign-in), UMKM staff members, and a self-service allowlist editor (operators maintain it as configuration).
- The brand health dashboard and approval workflow.
- WhatsApp integration, voice brief, MCP server and its tools (only the schema lint is delivered).
- Rate limiting of sign-in and demo endpoints beyond the identity providers' own protections (revisit for pilot).
