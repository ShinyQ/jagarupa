# Implementation Plan: Auto Brand Kit

**Branch**: `004-auto-brand-kit` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-auto-brand-kit/spec.md`

## Summary

Turn a UMKM seller's logo and 3 to 10 library product photos (003) plus five optional quick answers into a versioned, explainable brand kit, and expose it as the Resolved Brand `{profile, rubric, rules_packs}` (UMKM only, no tier field; banking / enterprise and 012 hard-removed 2026-09-30) that every later feature consumes. A new run kind `brand_kit` (0 credits, 1 active and 5 per 24 h) on the 001 lifecycle runs a new Agent Framework workflow per run: code-only logo cleanup (rembg BiRefNet reuse, four variants, quality gate, wordmark fallback) and palette (foreground-weighted k-means, CIELAB merge at CIEDE2000 < 10, role ranking, derived neutrals, WCAG pairs) in parallel with one `gpt-6-luna` `xhigh` photo analysis call; then one Luna `xhigh` kit synthesis call with strict structured output that references colors, fonts and presets only by index or enum (Bahasa names, font pairing, tone and register, photography, 4 to 6 style presets with bounded LUT deltas, do and don't, tagline, bilingual text); then a code validator and the UMKM rubric instantiated from a versioned section 12 template (pass 75, loop cap 2) with category and channel rules pack references (placeholders until 008). The draft fills the mobile kit card live via a new `brandkit.section_ready` event; the seller edits (swap or custom color with recomputed contrast, font pairing, tone, presets, do and don't) and confirms, which creates an immutable version, renders `brandbook.{id,en}.md` into the `brandkits` Blob container, and audits. History, rollback (new version with old content) and version pinning for runs are supported. A regulated profile (halal certificates per brand with covered products, PIRT/BPOM per product) is captured with code format checks and attestation, revised independently of kit versions. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: Api (new): `jinja2` (brand book templates); reused from 003: `rembg[cpu]` + `onnxruntime` (segmenter already loaded), `numpy`, Pillow; existing: FastAPI, `agent-framework-core`, `openai` (Azure, Entra token provider), `azure-identity`, `azure-cosmos`, `azure-storage-blob`, `pydantic`, `pyyaml`, `azure-monitor-opentelemetry`. Web: existing `next-intl`, Radix/shadcn primitives, `components/ui`, `lib/hooks/use-run-events.ts`, `next/font/local` for the 10 bundled OFL fonts (lazy on the kit card); color picker from a native `<input type="color">` plus hex field (no new dependency).

**Storage**: Cosmos `jr/brands` (HPK `/tenantId`, `/id`): `brand`, `brand_kit_version`, `brand_kit_draft`, `brand_regulated` documents; 001 `runs`, `events`, `audit`, `usage_ledger` reused; 003 `assets` read-only. Blob `brandkits` container (prefix `<tenantId>/brandkits/<brandId>/`); there is no `brandbooks` container (removed by descope).

**Testing**: PR (no Azure): pytest contract tests (OpenAPI snapshot, event schema addition and example, `brand-kit-version.v1`, `rubric.v1` with the UMKM example (pass 75, loop cap 2, no tier field), `resolved-brand.v1`, `photo-analysis.v1` and `kit-synthesis.v1` strict-mode compatibility, flat lint, catalog enum parity, i18n parity), color math golden test (CIEDE2000 Sharma pairs, WCAG), rubric instantiation golden test, cross-tenant api suite with fixtures (001 precedent). Live (main/manual): `@pytest.mark.live` cross-tenant suite on `dev`; Playwright happy path "open seeded kit, swap color, confirm" (no kit run, no image engine).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` (East US 2: `chat`, `chat-fallback`). Mid-range Android Chrome and iOS Safari for the PWA.

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: kit draft median under 1 minute and p95 under 2 minutes for logo + 10 photos, first section under 30 s (code sections finish in seconds); resolve p95 under 300 ms (cached immutable versions plus 2 point reads); draft edit round trip p95 under 1 s; confirm under 5 s including brand book render; kit card first load within the 200 KB JS budget (fonts lazy).

**Constraints**: browser never talks to FastAPI or Blob except per-blob 15 min read links; tenant only from the session; exactly two logical model calls per kit run on `chat` at `xhigh` (at most one repair retry and one fallback to Sol at `high` each), no Astra, no `max`; no image generation model call; logo never sent to an image model; images to models at most 1536 px; no model-invented colors or fonts; Bahasa default with English toggle; Fluent 2 pure flat; no em dashes.

**Scale/Scope**: hackathon: 1 demo tenant (`t-umkm-busari`) plus a handful of pilot testers; 1 brand per tenant; up to about 50 versions per brand; 5 user stories, 58 FRs active (FR-008 removed by descope), 62 active tasks (none removed), 5 seller pages (kit card, setup, review, history, regulated), 15 api operations plus the `brand_kit` run kind.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | All brand reads and mutations are Server Actions in `lib/actions/brand/` via `internalFetch`; kit runs start through the 001 `createRun` (202 `{runId}`) and stream through the existing `app/api/v1/runs/[id]/events` SSE (resumable, 200 s close). No new Route Handler. Brand book, logo variants and previews are fetched through per-blob read links (same justified interpretation as 003, see Complexity Tracking). No credentials in client code. | Pass (justified interpretation) |
| II | Tenancy From the Token | No tenant in bodies, queries, paths, events or responses; `TenantContext` from 001; Cosmos pk `/tenantId` first; Blob paths via the 001 helper; input asset ids re-checked against the tenant (other-tenant ids look missing); read links per blob after tenant check. Cross-tenant negative tests for every operation incl. kit start with foreign asset ids, resolve and brand book links (FR-053, FR-054). Kit runs go through admission and the weighted fair queue; 0-credit reserve and settle entries. | Pass |
| III | Rules as Data, Code Before Models | UMKM rubric from a versioned template; category mapping, rules pack refs, fonts, presets, registers, context pack, banned phrases, regulated formats and kit run caps are YAML (`config/brand/limits.yaml`, template pass 75 and loops 2); there is no tier field or branch. Palette, contrast, logo cleanup and validation are code before the two model calls; regulated items `verified: false` with "advice, not legal clearance". Pack content is 008. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Kit references library product clusters and cutouts (003) instead of copying or regenerating pixels; palette samples original product pixels; preset previews grade the seller's real photo in code. No generation here. | Pass |
| V | Brand Guardian Order | No Guardian verdicts here; the rubric produced follows section 12 exactly with evaluation order code, text, vision, UMKM loop cap 2, pass 75, `return_best_with_notes`, and the template hard gates incl. PROD-01/02, HAL-01, REG-AI-03, REG-SAFE-01. The kit pipeline itself is code first, then Luna. | Pass |
| VI | Exact Text Is Typeset | Logo is only cleaned in code; never regenerated nor sent to an image model (sent only to the vision describer for its lettering class). Wordmark rendered in code with a bundled font. Halal and registration data captured so the Composer can typeset the mark only for covered products. | Pass |
| VII | Anti AI-Slop by Construction | Kit defines 4 to 6 style presets with LUT recipes (grain, vignette, sharpening in post), register presets, banned phrase lists EN and ID merged into the rubric, and an Indonesian context pack for the scene library; kit copy written natively in Bahasa with EN rendered from it. Kit card UI Fluent 2 pure flat, seller's own photos, no sparkle icons or emoji icons. | Pass |
| VIII | Channel Packs | Kit stores channel selections as channel pack references only; no export in this feature. | N/A |
| IX | Model and Cost Ceilings | `chat` = `gpt-6-luna` `xhigh` for both calls, fallback `chat-fallback` = `gpt-6-sol` `high`; no Astra, no `max`; no image engine calls. Kit runs cost 0 credits by explicit decision with kit run caps; usage (incl. reasoning tokens) recorded on the run and in telemetry; about USD 0.02 to 0.06 per kit estimated. No IDR estimate screen is needed because the price is 0 credits (shown as "Gratis" on the start button). | Pass |
| X | Observability and Auditability | Spans `jagarupa.brandkit.*` with tenant, run, kit version, stage latencies, deployment, usage, fallback; each version stores model deployments, template and catalog versions and palette algorithm id for later audit records; audit entries for confirm, rollback, discard, regulated updates, auto-start. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos, Blob, Foundry; no new secrets. Only composition-eligible assets (safety pass, people consent) go to models; free-text answers pass the G1 input gate; prohibited categories blocked. Kit records and files stay in Indonesia Central; processing in East US 2 disclosed on the kit screen. Demo: kit operations allowed for the storyline, regulated writes refused; demo seed fictional. | Pass |
| XII | Bahasa First, i18n | All kit copy (sections, presets, registers, categories, tips, progress, errors, disclaimers) in `messages/{id,en}.json` from the first commit; kit content bilingual with Bahasa as source; mobile-first kit card. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Brand kit version, rubric, Resolved Brand, both model output schemas, event addition, OpenAPI fragment, error codes and catalogs frozen in Phase 1 before parallel work; PR runs contract, flat lint, i18n parity, color golden, rubric golden and cross-tenant tests without Azure; live suite and e2e on `dev` only on main/manual; no mock mode (fixtures only in tests). | Pass |
| XIV | No Em Dashes | Checked by `scripts/check-no-em-dash.sh` (001), enforced in generated copy by the tone limits and the banned phrase scan, and by the pre-commit grep on specs. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; one justified interpretation (I, read links) and the inherited test-fixture practice recorded below.

## Project Structure

### Documentation (this feature)

```text
specs/004-auto-brand-kit/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── brand-kit-version.v1.schema.json
│   ├── rubric.v1.schema.json
│   ├── resolved-brand.v1.schema.json
│   ├── photo-analysis.v1.schema.json
│   ├── kit-synthesis.v1.schema.json
│   ├── run-event.brandkit.patch.json
│   ├── openapi.brand.yaml
│   ├── error-codes.md
│   ├── catalogs.md
│   └── examples/
├── checklists/
└── tasks.md
```

### Source Code (repository root)

```text
app/
└── (seller)/app/brand/
    ├── page.tsx                         # kit card of the active version, "Ubah", "Buat ulang", brand book download
    ├── setup/page.tsx                   # input picker (logo, products), 5 quick questions, start, disclosure
    ├── review/page.tsx                  # draft kit card, live fill from run events, edit sheets, confirm
    ├── history/page.tsx                 # versions, view, rollback
    └── regulated/page.tsx               # "Izin & Sertifikat": halal certificates, PIRT/BPOM, attestation

components/brand/                        # kit-card, logo-section, palette-section (swatch, contrast-badge,
                                         # color-swap-sheet, custom-color-field), typography-section
                                         # (font-pairing-preview), tone-section, photo-style-section
                                         # (preset-card with preview), do-dont-section, rules-summary,
                                         # section-skeleton, diff-marker, kit-progress, version-list,
                                         # regulated-form, halal-certificate-card, attestation-dialog
lib/
├── actions/brand/                       # brand, suggestions, draft, versions, resolved, regulated (Server Actions)
├── brand/fonts.ts                       # next/font/local declarations, lazy per family
├── demo/demo.config.ts                  # allowlist additions (R15)
└── nav/                                 # "Merek" entry (seller bottom nav)
public/fonts/                            # 10 OFL families (woff2) + OFL.txt
messages/{id,en}.json                    # brand.*, brandkit.progress.*, brandkit.tip.*, errors.BRANDKIT_*, errors.REGULATED_*

contracts/
├── brand/{brand-kit-version.v1,rubric.v1,resolved-brand.v1,photo-analysis.v1,kit-synthesis.v1}.schema.json
├── brand/examples/*.json
├── events/run-event.v1.schema.json      # + brandkit.section_ready
├── events/examples/brandkit.section_ready.json
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/brand.py                  # routes (thin)
│   ├── brand/
│   │   ├── models.py                    # pydantic: BrandKitVersion v1, Profile, Rubric v1, ResolvedBrand v1, Draft, Regulated, views
│   │   ├── repository.py                # Cosmos brands, tenant-first, ETags, create-only versions
│   │   ├── storage.py                   # brandkits paths via tenancy.blob_paths, read links
│   │   ├── service.py                   # suggest_inputs, drafts, edits, confirm, rollback, discard, resolve, regulated, autostart hook
│   │   ├── color.py                     # sRGB/Lab, CIEDE2000, WCAG (shared with 006)
│   │   ├── palette.py                   # sampling, k-means, merge, roles, neutrals, pairs
│   │   ├── logo.py                      # segmenter reuse, trim, pad, variants, quality, wordmark
│   │   ├── lut.py                       # recipe to 3D LUT, apply, grain, vignette, sharpen (shared with 006)
│   │   ├── rubric.py                    # template instantiation + category and channel mapping
│   │   ├── validator.py                 # code validator, banned phrase scan, rule id registry
│   │   ├── regulated.py                 # formats, status derivation, reminders
│   │   ├── brandbook.py + templates/brandbook.{id,en}.md.j2
│   │   ├── catalogs.py                  # loads config/brand/*.yaml with versions
│   │   ├── permissions.py, limits.py, telemetry.py, reconciler.py
│   │   └── pipeline/{prepare,logo_clean,palette_step,photo_analyst,kit_synthesizer,kit_validator,render,workflow}.py
│   ├── runs/kinds/brand_kit.py
│   └── core/errors.py                   # + BRANDKIT_*, REGULATED_*, BRAND_KIT_NONE
├── assets/fonts/                        # 10 OFL families (ttf) + OFL.txt + fonts.yaml
├── config/brand/*.yaml                 # incl. limits.yaml; brand_kit price 0 in the 001 pricing config `config/platform.yaml`
├── seed/brand/t-umkm-busari.json
├── scripts/seed_demo_brand.py
└── tests/{contract,brand}/

infra/hooks/postprovision.d/61_seed_brand.py
e2e/brand.spec.ts                        # seeded kit: swap color, confirm (main/manual)
```

**Structure Decision**: Follow the 001/003 vertical slices: a new `brand` slice in the api (thin routes, logic in `app/brand`, shared `color` and `lut` modules for 006), a run kind for the kit, Server Actions in `lib/actions/brand`, UI components in `components/brand` used by the seller route group. Contracts go to the repo-level `contracts/` directory. No Bicep change: 002 already provisions `brands`, `brandkits`, roles and deployments.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| I (interpretation): the browser loads logo variants, preset previews and the brand book from Blob through per-blob, read-only, 15-minute links issued by the api | Constitution II prescribes short-lived per-blob SAS; 001 built the helper and 002 set Blob CORS to `GET, HEAD` from the web origin only; previews are several images per kit card | Proxying bytes through the BFF doubles egress on 4G and loads the single api replica; no list, write or delete access reaches the browser |
| Test doubles for Cosmos and Blob in `services/api/tests` (inherited from 001 and 003) | Contract and cross-tenant tests must run on every PR without Azure (XIII) | Emulators lack HPK; doubles are fixtures only, never a runtime mode; the same tests run live against `dev` on main |
