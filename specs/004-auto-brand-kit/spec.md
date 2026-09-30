# Feature Specification: Auto Brand Kit

**Feature Branch**: `004-auto-brand-kit`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Auto Brand Kit for UMKM tenants. From the logo plus 3 to 10 library product photos plus 5 optional quick questions (business category, target buyer, tone, halal/BPOM status, channels), a background job produces a versioned BrandKit in Cosmos (plus brandbook.md in Blob): palette computed in code (k-means + CIELAB merge + WCAG contrast pairs), GPT-6 Luna only names colors in Bahasa; font pairing from an OFL whitelist; tone of voice and register preset (Bahasa santai etc); photo style and 4 to 6 style presets with LUT recipes; do/don't list; a UMKM rubric instantiated in the brand book section 12 shape (weights, hard gates, pass 75, loop cap 2) and linked rules packs by category (placeholders resolved by 008); regulated profile fields (halal certificate number + expiry, BPOM/PIRT numbers) captured for later checks. HITL kit card on mobile: seller reviews, edits (swap color, font, tone), confirms; versioning with history and rollback; kit used by later features as the resolved `{profile, rubric, rules_packs}` Brand object. Bahasa-first copy, i18n. Out of scope: rules pack content (008)."

## Context

UMKM sellers have no brand book. The Auto Brand Kit turns what they already have (a logo and a few product photos in their Smart Asset Library) into a small, explainable brand system in under three minutes on a phone, and turns that system into a machine-readable Brand object. Every later generating feature (campaign engine 006, Guardian and Slop Detector, Composer, rules packs 008, MCP 011) reads only that resolved `{profile, rubric, rules_packs}` object; there is no tier field anywhere (constitution III, v2.0.0).

Depends on: feature 001 (tenancy from the session, roles, run lifecycle with `202 {runId}`, resumable progress events, credits ledger with 0-credit runs, fair queue, input gate G1, tenant-scoped storage paths and short-lived per-file read links, audit entries, i18n, seller PWA shell, demo policy in `internalFetch`), feature 002 (the `dev` environment: Cosmos container `brands` partitioned by tenant then id, Blob container `brandkits`, `chat` and `chat-fallback` deployments, app identities) and feature 003 (the `LibraryAsset` v1 record: logo slot and category, product assets with cutouts, SKU clusters, code-computed dominant colors, quality bands, safety and consent status, composition eligibility).

Sources of truth: `docs/research/technical/19-auto-brand-kit-and-umkm-flow.md` sections 1 and 6 (kit workflow, palette in code, logo cleanup, font whitelist, output schema, storage decision), `20-anti-ai-slop.md` (style presets, LUT, register presets, banned phrases EN and ID, Indonesian context pack), `docs/research/assets/brand-book-spec.md` section 12 (canonical rubric shape), `docs/research/business/07-umkm-segment.md` section 5 (UMKM rules, regulated fields) and section 8, `04-regulatory-and-brand-rules.md` (context), `22-model-selection.md` (Brand Kit on `chat` = `gpt-6-luna` at `xhigh`), `docs/research/99-synthesis.md`, `docs/architecture/overall-flow.md` section 2, `docs/deployment/00-conventions.md`, constitution v2.0.0 (UMKM only; banking / enterprise hard-removed 2026-09-30).

Terms used below:

- **Brand**: the tenant's brand record. A UMKM tenant has exactly one brand; there are no sub-brands.
- **Brand kit version**: an immutable, numbered snapshot of the brand's profile, rubric and rules pack references. Exactly one version is active at a time.
- **Draft**: an editable, unconfirmed kit produced by a kit run or by editing an existing version; becomes a new version only when the seller confirms it.
- **Kit run**: the background job that builds a draft from the chosen library assets and the quick answers, reported live as run progress events.
- **Kit card** ("Kartu Brand Kit"): the mobile review screen showing logo variants, palette, fonts, tone, photo style and presets, do and don't, and the confirm action.
- **Profile**: the human-facing part of the kit (name, category, logo, palette with Bahasa names, typography, tone of voice, photography style, style presets, scene library, do and don't, target buyer, channels, product references).
- **Rubric**: the Guardian-facing part of the kit, in exactly the shape of brand book section 12 (scoring, refine, evaluation order, hard gates, criteria with weights, banned terms, output schema).
- **Rules pack reference**: an identifier plus version of a versioned rules pack (for example `category/food-id@1`); pack content is authored in 008.
- **Resolved Brand**: the object later features consume: `{brandId, kitVersion, source, profile, rubric, rules_packs}` with `source` always `auto_brand_kit`; no tier field.
- **Regulated profile**: the seller's attested halal certificates (number, issuer, expiry, covered products) and product registration numbers (PIRT, BPOM MD/ML, BPOM NA), captured here and checked by later features.
- **Style preset**: a named photo style (lens and angle, light, surface and props, grade) with a LUT recipe (parametric color grade plus grain, vignette and sharpening) applied in post by the Composer.
- **Register preset**: a named copy voice (`santai_umkm`, `formal_baku`, `gaul_muda`) fixing sapaan, formality, emoji budget and punctuation limits.

## Clarifications

### Session 2026-09-30

- Q: Where do regulated fields live: per brand, per product, or both? → A: Halal certificates are recorded at brand level (number, issuer, expiry, optional certificate photo) and each certificate lists the products (SKU clusters) it covers; PIRT, BPOM MD/ML and BPOM NA registration numbers are recorded per product; the regulated profile is revised independently of kit versions (a certificate renewal never requires a new kit version) and every revision is audited (assumed, pending user review).
- Q: How are halal and registration numbers validated? → A: Code checks format and expiry only (PIRT 15 digits in the SPP-IRT pattern, BPOM MD/ML/NA prefix plus digits, halal certificate number pattern, expiry in the future) plus a mandatory seller attestation tap; no lookup against BPJPH or BPOM registries; every regulated item is marked `verified: false` and the UI says "advice, not legal clearance"; an expired certificate counts as not on file (assumed, pending user review).
- Q: How far may the seller edit colors on the kit card? → A: The seller can swap roles among the code-extracted candidate colors (up to 8) and can also pick a custom color with a color picker; contrast pairs are recomputed in code on every change, a pair below 4.5:1 is shown as a warning and excluded from approved pairs, and a custom color is recorded as `source: seller` (assumed, pending user review).
- Q: Does the kit run start automatically after onboarding? → A: On the first onboarding, the kit run starts automatically once the first library ingest completes with at least 3 composition-eligible product photos (logo optional), using pre-selected inputs and pre-filled answers; after that, regeneration is always a manual "Buat ulang" action (assumed, pending user review).
- Q: What do kit runs cost and how often can they run? → A: Kit runs cost 0 credits (as in doc 19) but are capped in configuration: 1 active kit run per tenant and at most 5 kit runs per rolling 24 hours (one set, no tier); actual model usage is still recorded on the run and in telemetry (assumed, pending user review).

### Session 2026-09-30 (descope)

- Q: Is the resolved Brand still shared with an enterprise brand source (012)? → A: No. Banking / enterprise is hard-removed and spec 012-enterprise-brand-book is deleted. The Brand object is UMKM-only: no `tier` field, `source` is always `auto_brand_kit`, the rubric has pass 75 and loop cap 2, and no enterprise fixture, brand book PDF ingestion, sub-brands, rubric editor or `brandbooks` container exists.
- Q: Is the auto kit still enabled per tier? → A: No. There is no tier concept; the auto kit is always available to every tenant, FR-008 and the `BRANDKIT_TIER_DISABLED` error are removed, and rules pack references have no tier pack (resolution order global > category > tenant > brand).
- Q: Who may write the kit and regulated profile? → A: The tenant `owner` only (single-seller tenant, signed in with Microsoft Entra ID or the demo login for `t-umkm-busari`); the Marketing, Designer and Admin roles are removed. The bank register preset `formal_bank` is renamed `formal_baku`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Draft kit from logo, product photos and quick questions (Priority: P1)

Bu Sari has just uploaded her logo and product photos to the library. The app offers "Buat Brand Kit" with her logo and the 3 to 10 best product photos pre-selected (one per product where possible) and five short questions already guessed from her photos ("Sepertinya Anda menjual keripik singkong pedas, benar?"): business category, target buyer, tone, halal/BPOM status and selling channels. She taps "Ya" on the guesses (or changes any of them, or skips them) and starts the kit. A live timeline narrates real steps ("Membersihkan logo", "Menghitung warna dari foto produk", "Memilih huruf", "Menyusun gaya bicara") and the kit card fills in section by section. On first onboarding this starts automatically after her first library ingest.

**Why this priority**: This is the UMKM onboarding moment in the demo storyline and the input for every generating feature. Without a kit, the campaign engine has no palette, fonts, tone, rubric or rules packs.

**Independent Test**: Sign in as a UMKM owner whose library holds a logo and at least 3 ready product photos, start a kit run with pre-filled answers, and verify a complete draft (logo variants, palette with Bahasa names and contrast pairs, font pairing with alternates, tone and register, photo style, 4 to 6 presets, do and don't, rubric, rules pack references) appears with live progress, including after a forced reconnect.

**Acceptance Scenarios**:

1. **Given** a UMKM owner with a ready logo and at least 3 composition-eligible product photos, **When** they open "Brand Kit", **Then** the logo and 3 to 10 product photos are pre-selected, the five questions are pre-filled from library descriptions, and the kit can be started in at most 2 taps.
2. **Given** a started kit run, **When** each stage finishes, **Then** a progress step and the matching kit card section appear live, and after a dropped connection the missed steps replay without duplicates.
3. **Given** a completed kit run, **When** the draft is shown, **Then** every palette color value exists in the code-extracted palette (or its code-derived neutrals), every font is in the approved font list, every approved contrast pair is at least 4.5:1, and color names are in Bahasa.
4. **Given** the seller chose "Belum punya logo", **When** the kit completes, **Then** the logo section shows a text wordmark of the business name in the chosen headline font, marked as a wordmark, and the palette is derived from product photos only.
5. **Given** a logo photo that fails the logo quality check (too small, skewed, or a screenshot), **When** the kit completes, **Then** the draft still completes, the logo section shows a Bahasa retake tip ("Foto logo dari depan, cahaya terang") and offers replacing the logo or using a wordmark.
6. **Given** a tenant whose library has fewer than 3 eligible product photos, **When** they open "Brand Kit", **Then** starting is disabled with a message stating how many more product photos are needed and a shortcut to upload.
7. **Given** a first onboarding where the first library ingest completes with at least 3 eligible product photos, **When** ingest finishes, **Then** a kit run starts automatically with pre-selected inputs and pre-filled answers, and the seller lands on the live kit card.

---

### User Story 2 - Review, edit and confirm the kit card on the phone (Priority: P1)

Bu Sari reviews the kit card: "Warna" (swatches named "Merah Cabai", "Krem Singkong" with a contrast badge for text pairs), "Huruf" (three font pairings previewed with her business name), "Gaya bicara" (register "Santai", sapaan "kak", emoji at most 2, sample captions in Bahasa and English), "Gaya foto" (style presets previewed on one of her own product photos), and "Boleh dan jangan". She swaps the accent color, picks the second font pairing, changes sapaan to "kamu", then taps "Pakai Brand Kit ini". Version 1 becomes active and she can download the brand book.

**Why this priority**: The seller must own and approve the kit (constitution V human approval spirit, doc 19 HITL). Without confirmation there is no active kit for later features.

**Independent Test**: With a draft present, perform one color swap, one font pairing change and one tone edit, confirm, and verify version 1 is active with the edits, the rubric reflects the edited palette and fonts, contrast pairs were recomputed, and a brand book file is downloadable.

**Acceptance Scenarios**:

1. **Given** a draft, **When** the seller swaps two palette roles or picks another extracted candidate, **Then** roles update, approved contrast pairs are recomputed immediately, and the rubric palette mirrors the change.
2. **Given** a draft, **When** the seller picks a custom color, **Then** it is accepted, labeled as chosen by the seller, and any text pair below 4.5:1 shows a warning and is excluded from approved pairs.
3. **Given** a draft, **When** the seller picks one of the three font pairings, **Then** headline, body and legal fonts update and remain within the approved font list.
4. **Given** a draft, **When** the seller changes register, sapaan, emoji budget, tone principles, tagline or do and don't items, **Then** the edits are saved, text containing banned phrases is flagged inline with a Bahasa explanation and cannot be confirmed until changed.
5. **Given** a draft, **When** the seller toggles style presets, **Then** between 4 and 6 presets must remain selected, exactly one is the default, and each preset preview shows the grade applied to one of the seller's own product photos.
6. **Given** a draft, **When** the seller taps "Pakai Brand Kit ini", **Then** a new immutable version is created and becomes active, a brand book file for that version is available for download, and an audit entry records who confirmed it.
7. **Given** two sessions editing the same draft, **When** the second saves based on a stale copy, **Then** the save is refused with a refresh message and no edit is lost silently.

---

### User Story 3 - Kit resolves to the Brand object with a UMKM rubric and rules packs (Priority: P1)

When the campaign engine (006) or any later feature needs the brand, it asks for the resolved Brand and receives `{profile, rubric, rules_packs}`: the rubric is the UMKM rubric template instantiated with the seller's palette, fonts, banned terms and category (weights summing to 100, hard gates, pass mark 75, loop cap 2, evaluation order code, text, vision), and the rules pack references are chosen by category and channels (for example food plus marketplace plus Instagram).

**Why this priority**: This is the contract every generating feature reads the brand from. Later features are built in parallel against it, so it must be frozen and available now.

**Independent Test**: Confirm a kit for a food seller selling on Shopee and Instagram, request the resolved Brand, and validate it against the frozen Brand and rubric schemas: weights sum to 100, pass 75, loop cap 2, hard gates include product fidelity, halal, health-claim and AI-text gates, rules pack references include the food, halal, marketplace and Meta packs, and the rubric palette equals the kit palette.

**Acceptance Scenarios**:

1. **Given** an active kit, **When** a later feature requests the resolved Brand without a version, **Then** it receives the active version; **When** it requests a specific version, **Then** it receives exactly that snapshot even after later versions or a rollback.
2. **Given** a kit for category "makanan olahan", **When** the rubric is instantiated, **Then** it contains the template hard gates plus the food health-claim gate, health terms are BLOCKER, superlatives are MINOR, and forbidden colors from the template are present.
3. **Given** a kit whose channels are Shopee, Tokopedia and WhatsApp, **When** rules pack references are chosen, **Then** they include the global packs, the category packs and the channel packs for those channels, each with a pinned version, and packs not yet authored are returned as unresolved placeholders rather than dropped.
4. **Given** any resolved Brand, **When** it is validated against the frozen schemas, **Then** it passes, and the schemas refuse any `tier` field, a pass mark other than 75 or a loop cap above 2.
5. **Given** a tenant without an active kit, **When** a later feature requests the resolved Brand, **Then** it receives a clear "no active brand kit" result so the caller can guide the seller to create one.

---

### User Story 4 - Halal and registration details captured for later checks (Priority: P2)

Bu Sari answers the halal/BPOM question "Sudah punya sertifikat halal" and then opens "Izin & Sertifikat". She adds her halal certificate number, issuer and expiry date, ticks which products it covers, optionally attaches a photo of the certificate, and enters the PIRT number for her keripik. She taps the attestation ("Saya menyatakan data ini benar"). Later, the Guardian will allow the halal mark only on covered products with a valid certificate.

**Why this priority**: Halal certification becomes mandatory for micro and small businesses on 18 October 2026, and "halal logo only if certified" is a hero demo moment; but the checks themselves live in later features, so capture comes after the core kit.

**Independent Test**: Add one halal certificate covering one of two products and one PIRT number, then request the resolved Brand and verify the regulated section lists the certificate as valid only for the covered product, the PIRT number on its product, all marked unverified, and invalid formats are refused.

**Acceptance Scenarios**:

1. **Given** the regulated profile screen, **When** the seller enters a PIRT number that is not 15 digits, a BPOM number without an MD, ML or NA prefix, or a halal expiry date in the past, **Then** the entry is refused or flagged with a Bahasa message naming the expected format.
2. **Given** a halal certificate covering product A only, **When** the resolved Brand is requested, **Then** product A reports halal status "on file, valid until <date>" and product B reports "not on file".
3. **Given** a certificate whose expiry date passes, **When** the resolved Brand is requested after that date, **Then** the certificate counts as not on file and the seller sees a renewal reminder starting 30 days before expiry.
4. **Given** any change to the regulated profile, **When** it is saved, **Then** the seller attestation is required, the kit version does not change, the regulated revision number increases, and an audit entry records before and after.
5. **Given** the seller answered "Belum ada" for halal and BPOM, **When** the rubric is instantiated, **Then** halal and registration gates stay active (no mark or number may appear without data on file) and the kit card explains this in plain Bahasa.

---

### User Story 5 - Version history, regenerate and rollback (Priority: P2)

A month later Bu Sari adds new packaging photos and taps "Buat ulang" to regenerate the kit; the result arrives as a draft next to her active version, with changed sections highlighted. She keeps the old palette but takes the new photo style, confirms as version 2, then changes her mind and rolls back to version 1, which becomes active again as version 3 (a copy of version 1). Runs already in progress keep the version they started with.

**Why this priority**: Brands evolve; sellers need a safe way to change and undo without breaking in-flight work or audit lineage.

**Independent Test**: Create versions 1 and 2, roll back to 1, and verify version 3 is active with version 1 content, history lists 3 versions with who and when, a run started before the rollback still resolves version 2, and each version's brand book is downloadable.

**Acceptance Scenarios**:

1. **Given** an active kit, **When** the seller taps "Buat ulang" with changed photos or answers, **Then** a new kit run produces a draft while the active version stays in force until the draft is confirmed.
2. **Given** a draft created from a regeneration, **When** it is shown, **Then** sections that differ from the active version are marked, and the seller can keep any section from the active version before confirming.
3. **Given** versions 1 and 2, **When** the seller rolls back to version 1, **Then** a new version 3 with version 1 content becomes active, versions 1 and 2 remain readable, and the rollback is audited.
4. **Given** a later-feature run that started while version 2 was active, **When** the seller rolls back or confirms a new version during that run, **Then** the run keeps resolving version 2.
5. **Given** an active version and an open draft, **When** the seller discards the draft, **Then** it is removed and the active version is unchanged.

---

### Edge Cases

- Logo is a photo of a banner, sticker or WhatsApp profile picture with background clutter: segmentation isolates the mark; if the foreground is under 5% or over 90% of the frame or not a single dominant shape, the logo section asks for a better photo and offers wordmark.
- Monochrome logo (black on white): near-black and near-white are kept as brand colors when they dominate the logo, instead of being filtered as background.
- All products share one color family (for example all brown snacks): palette still reaches primary, secondary, accent and two neutrals by deriving tints and a complementary accent in code, marked `derived`.
- The model proposes a color value or font not produced by code or not in the approved list: the validator drops it and uses the nearest code value or the category default font; the run never fails for this alone.
- The model returns malformed structured output twice (primary then fallback deployment): the run fails with a clear Bahasa message, credits stay 0, and the previous active version is untouched.
- Selected product photos include people with consent `unknown`, safety `needs_review`, or duplicates: they are not eligible and are not offered for selection.
- A library asset referenced by the kit (logo or product) is deleted later: the kit keeps its own logo variants and continues to resolve; product references to deleted assets are dropped from the resolved Brand with a warning shown on the kit card.
- Business category detected as prohibited or restricted (alcohol, tobacco, weapons, drugs, medical products): the kit run is blocked with a guardrail event and a neutral Bahasa explanation.
- Seller answers the questions in English or mixes languages: answers are accepted; kit copy is still written natively in Bahasa first, English rendered from the Bahasa.
- Free-text answers contain prompt-injection attempts or unsafe content: the input gate blocks at admission (001 G1) before any model call.
- Seller edits introduce banned phrases (for example "terbaik", "menyembuhkan"): flagged inline; health claims block confirmation, superlatives are allowed with a MINOR warning per the rubric template.
- Two browser tabs confirm the same draft: exactly one confirmation creates a version; the other gets a conflict message.
- A kit run is started while another is active, or the daily cap is reached: refused before admission with the cap and when it resets.
- Demo tenant: seeded with a confirmed version 1; demo sessions may start kit runs, edit, confirm and roll back so the storyline works; regulated profile writes are refused in demo (fictional seeded values only).
- The kit run exceeds the stream window (about 200 s): progress resumes on reconnect through the standard run events.

## Requirements *(mandatory)*

### Functional Requirements

**Inputs and start**

- **FR-001**: The system MUST let a UMKM owner start a kit run from a logo library asset (slot or category `logo`) or the explicit choice "Belum punya logo", plus 3 to 10 product library assets, plus five optional quick answers: business category, target buyer, tone (up to 3 words), halal/BPOM status, and selling channels.
- **FR-002**: Only library assets that are ready, primary (not hidden duplicates), safety-passed and composition-eligible per the 003 record MUST be selectable; the logo additionally MUST be category or slot `logo`.
- **FR-003**: The system MUST pre-select the logo with the highest quality and up to 10 product photos (preferring one per product cluster, then by quality) and pre-fill the five answers from library descriptions and categories without an extra model call; the seller can accept all with one tap.
- **FR-004**: Business category MUST be one of a configured list (at least: makanan olahan, minuman, katering/makanan siap saji, kosmetik dan perawatan, fashion dan batik, kerajinan dan suvenir, rumah tangga, lainnya); halal/BPOM status MUST be one of "sudah halal", "sedang proses", "belum", "tidak perlu", combined with registration presence (PIRT, BPOM, none); channels MUST come from the configured channel list (Shopee, Tokopedia/TikTok Shop, Instagram, WhatsApp, Facebook, GoFood/GrabFood/ShopeeFood).
- **FR-005**: Starting a kit MUST go through the 001 run lifecycle as run kind `brand_kit`: admission (tenant, permission, input gate on free-text answers, credits, queue) returns an accepted run within 2 seconds, and progress streams through the standard resumable run events.
- **FR-006**: Kit runs MUST cost 0 credits (reserve and settle entries of 0 per 001) and MUST be limited by configuration to 1 active kit run per tenant and at most 5 kit runs per rolling 24 hours; refusals MUST state the limit and reset time. The start screen MUST show the run cost before start (0 credits, labeled "Gratis") as the IDR estimate required for every run.
- **FR-007**: On a tenant's first onboarding, a kit run MUST start automatically once the first library ingest completes with at least 3 eligible product photos, using the pre-selection and pre-filled answers of FR-003; afterwards regeneration MUST be manual.

**Kit pipeline**

- **FR-009**: The kit run MUST execute as a background workflow: logo cleanup, palette extraction and photo analysis in parallel, then kit synthesis, then validation, then preview and brand book rendering; each stage MUST emit a progress step and each finished kit section MUST emit a section-ready event so the kit card fills in live.
- **FR-010**: Logo cleanup MUST be code only: isolate the mark from its background with the same open-source segmenter family used by 003, trim, pad to square, and produce four variants (primary on transparent, on dark, mono white, mono black) stored under the tenant's brand kit path.
- **FR-011**: The logo MUST pass a quality check (short edge at least 400 px after trim, single dominant foreground shape, foreground between 5% and 90% of the frame, not a screenshot with interface chrome as judged by the photo analysis); a failure MUST NOT fail the run but MUST mark the logo section with a catalogued Bahasa retake tip and offer replacement or wordmark.
- **FR-012**: The logo MUST never be regenerated, restyled or sent to an image generation model; with "Belum punya logo" the logo section MUST be a text wordmark of the business name in the headline font, marked `source: wordmark`.
- **FR-013**: The palette MUST be computed in code: sample logo foreground pixels (weight 0.6) and product foreground pixels from cutouts (weight 0.4; 1.0 when there is no logo), exclude near-white (L* above 95) and near-black (L* below 8) unless they dominate the logo, cluster with k-means into up to 8 candidates, merge candidates whose CIEDE2000 distance is below 10, rank by weighted area and chroma, and assign primary (1 or 2, from the logo), secondary (from products), accent (highest-chroma small cluster), and 2 neutrals derived from primary (dark and light).
- **FR-014**: The system MUST compute WCAG 2.x contrast ratios in code for every text and background pair among palette colors and keep pairs of at least 4.5:1 as approved pairs; at least one approved pair MUST always exist (the derived neutrals guarantee it).
- **FR-015**: Exactly two logical model calls MUST produce the non-measurable parts (each may add at most one repair retry and one fallback attempt on failure), both on `chat` (`gpt-6-luna`, effort `xhigh`) with fallback to `chat-fallback` (`gpt-6-sol`, effort `high`) on throttling, server error or timeout: (1) photo analysis over the logo and selected photos (category guess, lighting, backgrounds, props, angle, color grade, label text, photo issues, logo lettering class); (2) kit synthesis with strict structured output (Bahasa color names and role confirmation, font pairing choice, tone of voice, register, photography style, preset choice and tuning, scene library, do and don't, tagline, sample captions).
- **FR-016**: Images sent to models MUST be downscaled working copies (at most 1536 px) and MUST NOT include people photos without granted consent; no model may introduce color values: the validator MUST reject any color not in the code palette, candidates or code-derived colors, and any font not in the approved list.
- **FR-017**: Typography MUST come from a whitelist of bundled open-font-license families (Plus Jakarta Sans, Poppins, Inter, Nunito, Montserrat, Baloo 2, Lora, Playfair Display, DM Serif Display, Caveat); the kit MUST provide headline, body and legal roles with weights, plus 2 alternate pairings (3 choices in total), chosen from the logo lettering class and the category.
- **FR-018**: Tone of voice MUST include 3 principles, a register preset (`santai_umkm` default; `formal_baku` and `gaul_muda` selectable, `gaul_muda` flagged for review), sapaan (`kak`, `kamu`, `Anda`) consistent with the register, emoji budget per register (formal 0, santai at most 2, gaul at most 3), punctuation limits (at most 1 exclamation mark, 0 em dashes), caption length limit (under 60 words), 3 sample captions written natively in Bahasa, and English renderings derived from the Bahasa.
- **FR-019**: Photography style MUST describe lighting, backgrounds, props, angle and grade from the seller's photos, plus a scene library of 5 Indonesian scene descriptions drawn from the configured Indonesian context pack and excluding its negative list (snow, fireplace, Scandinavian wood, European cafe, suburban lawn, Western storefronts).
- **FR-020**: The kit MUST select 4 to 6 style presets from the configured preset catalog (at least `pagi_di_warung`, `flatlay_pasar`, `teras_golden_hour`, `hp_jujur`, `kertas_polos`), always including `hp_jujur` labeled "paling natural", with one default (`pagi_di_warung` for food categories unless the photo analysis suggests otherwise); each preset MUST carry a LUT recipe (base grade, temperature, tint, saturation, contrast, black lift, grain strength, vignette percentage, sharpening amount) tuned in code toward the palette within configured bounds.
- **FR-021**: The system MUST render, in code, a small preview per selected preset by applying its LUT recipe to one of the seller's own product photos; no image generation model is used for previews.
- **FR-022**: Do and don't MUST be 5 plus 5 short Bahasa bullets derived from the category rules, tone and photo style.
- **FR-023**: The banned terms of the kit MUST merge the global slop phrase lists (EN and ID), the rubric template terms (superlatives MINOR, health or cure terms BLOCKER for food, beverage and cosmetics categories), and seller additions; phrases present in seller-provided voice samples are exempt from the slop lists only.
- **FR-024**: The validator MUST check the draft in code before it is shown: schema validity, color value format and provenance, recomputed contrast pairs, font whitelist, preset count and default, banned phrases absent from generated text, weights summing to 100, and every hard gate id present in the known rule id registry; fixable issues are corrected deterministically and recorded as warnings, unfixable ones fail the run with a clear code.

**Rubric and rules packs**

- **FR-025**: The rubric MUST be instantiated from a versioned UMKM rubric template in exactly the brand book section 12 shape: scale 0 to 5 per criterion, formula `sum(weight * score / 5)`, pass threshold 75, minimum criterion ratio 0.6, refine max loops 2 with on-exhaustion "return best with notes", feedback targets art director, copywriter and composer, and evaluation order code, text, vision.
- **FR-026**: UMKM rubric template criteria and weights MUST be: product fidelity 25, logo integrity 10, color palette 10, typography legibility 10, imagery style 20, copy and tone 10, composition and channel fit 15 (sum 100); the color palette criterion MUST embed the kit palette by role and the template forbidden colors (at least neon green and neon magenta); typography MUST embed the chosen fonts.
- **FR-027**: UMKM rubric template hard gates MUST include product fidelity (PROD-01), exactly one instance of each requested product (PROD-02), halal mark only with a valid certificate on file (HAL-01), no AI-rendered text or fake logos in the base image (REG-AI-03), Content Safety within threshold (REG-SAFE-01), and marketplace main image rules (CH-MAIN-01); the category health-claim gate (for example BPOM-FOOD-01 or BPOM-COS-01) MUST be added by category mapping.
- **FR-028**: The rubric MUST carry an output schema identical to section 12 except loop range 0 to 2, id `umkm-<brandId>`, version `<kitVersion>.0.0`, brand name and effective date; pass mark (75), loop cap (2), criteria and gates MUST come from the template data only; the rubric has no tier field.
- **FR-029**: Rules pack references MUST be chosen from a configured mapping: global packs (consumer protection, advertising ethics, personal data, AI disclosure, Slop Detector), category packs (for example food: `category/food-id`, `reg/halal-id`, `reg/bpom-food-id`; cosmetics: `category/cosmetics-id`, `reg/halal-id`, `reg/bpom-cos-id`) and channel packs per selected channel; each reference MUST pin a version.
- **FR-030**: Pack content is out of scope; until 008 publishes a pack, its reference MUST resolve as an unresolved placeholder (id, version, `resolved: false`) and MUST NOT be dropped.

**Review, edit, confirm**

- **FR-031**: The kit card MUST be a mobile-first screen with sections Logo, Warna, Huruf, Gaya bicara, Gaya foto, Boleh dan jangan, and Aturan (rubric summary in plain Bahasa: pass mark, loop cap, gates, packs), plus a confirm action reachable without scrolling past more than one screen on a mid-range phone.
- **FR-032**: The seller MUST be able to swap palette roles among extracted candidates, pick a custom color (recorded `source: seller`), and see contrast recomputed on every change; pairs below 4.5:1 MUST show a warning and be excluded from approved pairs.
- **FR-033**: The seller MUST be able to choose among the 3 font pairings, edit register, sapaan, emoji budget, tone principles, tagline, do and don't items, and optional voice samples (up to 10 past captions), and toggle presets within the 4 to 6 rule with one default.
- **FR-034**: Every draft edit MUST re-run the code validator on the affected sections and re-instantiate the rubric so rubric palette, fonts and banned terms always mirror the profile.
- **FR-035**: Text edits containing banned phrases MUST be flagged inline with a Bahasa explanation; BLOCKER terms MUST prevent confirmation; MINOR terms MUST show a warning only.
- **FR-036**: Draft edits and confirmation MUST use optimistic concurrency; a stale save MUST be refused with a refresh prompt.
- **FR-037**: Confirming a draft MUST create a new immutable version with the next integer version number, make it active, render the brand book for that version, and write an audit entry (actor, version, source draft, changed sections).
- **FR-038**: The seller MUST be able to discard a draft; at most one draft exists per brand at a time (starting a new kit run replaces an unconfirmed draft after confirmation by the seller).

**Versioning and resolution**

- **FR-039**: The system MUST keep every confirmed version readable (profile, rubric, rules pack references, confirmer, confirmation time, source run) and list the history newest first.
- **FR-040**: Rollback to version K MUST create a new version N+1 with version K content (new rubric version) and make it active; no version is ever edited or deleted by rollback; rollback MUST be audited.
- **FR-041**: A regeneration draft MUST mark sections that differ from the active version and let the seller keep any section of the active version before confirming.
- **FR-042**: The system MUST expose a stable internal resolve operation for later features: resolve the tenant's brand (active version by default, or an exact version) into the Resolved Brand `{brandId, kitVersion, source, profile, rubric, rules_packs}` plus the current regulated profile revision; callers MUST pin the returned version for the duration of a run.
- **FR-043**: The Resolved Brand and the rubric MUST validate against frozen schemas with no tier field, `source` limited to `auto_brand_kit`, pass mark fixed at 75 and loop cap at most 2.
- **FR-044**: When no active version exists, resolve MUST return a distinct "no active brand kit" result; later features decide how to guide the seller.
- **FR-045**: Product references in the profile MUST point to library product clusters and assets (not copies); references to deleted or no-longer-eligible assets MUST be omitted from the resolved Brand and surfaced as warnings on the kit card.

**Brand book file**

- **FR-046**: For every confirmed version the system MUST render a Markdown brand book in Bahasa (English rendering on toggle is generated from the same version) with sections mirroring the brand book structure: story line and tagline, logo and variants, palette with approved pairs, typography, photography and presets, tone of voice with samples, do and don't, and the machine-readable rubric; it MUST exclude regulated numbers.
- **FR-047**: The brand book and logo variants MUST be stored in Indonesia Central under the tenant's brand kit path (container `brandkits`) and MUST be downloadable only through a short-lived per-file link issued after a tenant check.

**Regulated profile**

- **FR-048**: The seller MUST be able to record halal certificates at brand level (certificate number, issuer defaulting to BPJPH, issue date optional, expiry date, covered product clusters, optional certificate photo chosen from the tenant's library) and per-product registrations (PIRT, BPOM MD, BPOM ML, BPOM NA).
- **FR-049**: Formats MUST be validated in code (PIRT 15 digits; BPOM MD or ML followed by 12 digits; BPOM NA followed by 11 digits; halal certificate number per the configured pattern; expiry after today); patterns MUST live in configuration so wording or formats change without code.
- **FR-050**: Every save MUST require a seller attestation, increase the regulated revision number, and write an audit entry with before and after values; no kit version is created.
- **FR-051**: All regulated items MUST be marked `verified: false` and every surface showing them MUST state "advice, not legal clearance"; an expired certificate MUST count as not on file, and the seller MUST see a renewal reminder from 30 days before expiry.
- **FR-052**: The resolved Brand MUST expose, per product, halal status (`valid` with expiry, `expired`, `none`) and registration numbers, so later features can enforce "halal mark only when a valid certificate is on file for that product".

**Security, privacy, tenancy, surfaces**

- **FR-053**: Tenant identity MUST come only from the session; no kit operation accepts a tenant identifier from the request, and other tenants' brands, versions, drafts, brand books, logo variants, previews and regulated data MUST be indistinguishable from nonexistent.
- **FR-054**: A cross-tenant negative test suite MUST prove tenant A cannot read, list, start a kit from tenant B's assets, edit, confirm, roll back, resolve, download or view regulated data of tenant B.
- **FR-055**: Permissions: the tenant `owner` (the only tenant role) may read the brand and perform kit and regulated writes; demo sessions may start kit runs, edit, confirm and roll back, but regulated profile writes (including linking a certificate photo) are refused.
- **FR-056**: Kit screens MUST disclose, before the first kit run, that photos are processed by AI services outside Indonesia (East US 2) while originals, kit records and files stay in Indonesia Central.
- **FR-057**: All kit UI copy, progress messages, retake tips, errors, category and preset labels MUST live in the Bahasa and English message files from the first commit; Bahasa is the default.
- **FR-058**: Every kit run MUST record model usage (calls, tokens including reasoning tokens, fallback use), stage latencies and outcome in telemetry with tenant, run and kit version attributes; the kit version record MUST store model deployments and template, catalog and palette algorithm versions for audit.
- **FR-059**: Seller surface UI MUST follow the Fluent 2 pure-flat design system (no shadows, blur, gradients, glows, sparkle icons or emoji used as icons) and show the seller's own photos rather than stock or illustration imagery.

Removed by descope (2026-09-30): FR-008 removed (auto kit enabled per tier). FR-006, FR-018, FR-023, FR-025 to FR-029, FR-042, FR-043, FR-047, FR-055 and FR-058 rewritten UMKM-only (no tier, no enterprise Brand, no 012).

### Key Entities

- **Brand**: one per UMKM tenant here; holds the active version number, draft pointer, regulated profile and revision, status (`none`, `draft_only`, `active`), and auto-start state.
- **Brand Kit Version**: immutable snapshot `{version, profile, rubric, rulesPacks, source, sourceRunId, sourceDraftId, confirmedBy, confirmedAt, basedOnVersion, rollbackOf, meta}`.
- **Brand Kit Draft**: editable kit content plus per-section provenance (`generated`, `seller`, `kept_from_active`), warnings, candidate colors, font pairing options, preset previews, diff markers, concurrency tag.
- **Profile**: name, category, target buyer, channels, logo (variants, source, quality result), palette (roles, colors with Bahasa names, provenance, candidates, approved pairs), typography (roles, weights, alternates), tone (principles, register, sapaan, emoji, limits, samples ID and EN, voice samples), photography (lighting, backgrounds, props, angle, grade, scene library), style presets (id, label, default flag, LUT recipe, preview), do and don't, tagline, product references.
- **Rubric**: section 12 shape (scoring, refine, evaluation order, hard gates, criteria, banned terms, output schema) with id, version, brand, template id and version.
- **Rules Pack Reference**: pack id, version, scope (global, category, channel, brand), reason (why it applies), resolved flag.
- **Regulated Profile**: revision, halal certificates (number, issuer, issue date, expiry, covered product clusters, optional photo, attestedBy, attestedAt, verified false), product registrations (cluster, type, number, attested, verified false).
- **Resolved Brand**: the object later features consume (no tier field): brandId, kitVersion, source, profile, rubric, rules_packs, regulated summary, warnings.
- **Kit Run**: a 001 run of kind `brand_kit` with input (logo asset or no-logo flag, product assets, answers), 0 credits, usage and terminal result `{brandId, draftId}`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A seller who accepts the pre-selection and pre-filled answers goes from "Buat Brand Kit" to a confirmed version 1 in under 3 minutes and in at most 4 taps on a mid-range Android phone over 4G.
- **SC-002**: A kit draft for a logo plus 10 product photos is complete within 1 minute for the median run and within 2 minutes for 95% of runs, and the first kit card section appears within 30 seconds.
- **SC-003**: 100% of palette colors in confirmed kits trace to code extraction, code derivation or an explicit seller choice; 0 model-invented color values or non-whitelisted fonts reach a draft.
- **SC-004**: 100% of approved contrast pairs are at least 4.5:1 and every kit has at least one approved text pair.
- **SC-005**: 100% of resolved Brands validate against the frozen Brand and rubric schemas; UMKM rubrics always have weights summing to 100, pass mark 75 and loop cap 2.
- **SC-006**: 0 banned phrases appear in generated kit text (tone samples, do and don't, tagline) across the golden set of 10 UMKM sellers.
- **SC-007**: At least 8 of 10 test sellers rate the draft palette and tone as "mirip usaha saya" (fits my business) with at most one edit per section.
- **SC-008**: Cross-tenant tests show 0 successful reads, writes, resolves or downloads of another tenant's brand data.
- **SC-009**: Resolving the Brand for a later feature returns in under 300 ms at p95, and a rollback takes effect for new resolves within 5 seconds.
- **SC-010**: 100% of invalid PIRT, BPOM or expired halal entries in the validation set are refused or flagged, and 100% of expired certificates resolve as not on file.
- **SC-011**: 100% of kit screens, progress messages and errors render in Bahasa by default and in English on toggle with no missing keys.

## Assumptions

- The library (003) is live: logo and product assets carry quality, safety, consent, cutouts, dominant colors and product clusters; kit inputs are chosen from it rather than uploaded again.
- Each tenant has exactly one brand; sub-brands, brand book PDF ingestion and the rubric editor are removed from the product (2026-09-30 descope).
- The business name comes from the tenant display name (editable on the kit card), so it is not one of the five questions.
- Rules pack ids and versions follow the `scope/name-locale@version` form from doc 19; the known rule id registry used by the validator is seeded from brand book section 12, doc 07 section 5 and doc 20 Slop Detector ids and replaced by 008's registry when it lands.
- Rule wording for halal, BPOM and marketplace checks is unverified policy and is authored in 008; this feature only references packs and captures data.
- Style preset catalog, Indonesian context pack, register presets, font whitelist, category-to-pack mapping, UMKM rubric template and regulated number patterns are versioned configuration files, not code.
- Color naming happens inside the kit synthesis call (one of the two model calls), which also receives the swatches; no separate naming call.
- The English kit text is a rendering of the Bahasa text, never the source.
- The demo tenant `t-umkm-busari` is seeded with a fictional confirmed version 1 and fictional regulated data; it is the only demo tenant.
- Kit runs are expected to cost roughly USD 0.02 to 0.06 each at Luna `xhigh` (estimate, measured on the run).

## Out of Scope

- Brand book PDF ingestion, per-tenant Foundry IQ brand knowledge bases, multi-brand and sub-brands, rubric editor (removed from the product by the 2026-09-30 descope).
- Rules pack content, rule wording, pack resolution order implementation and the rules registry (008).
- Guardian, Slop Detector and Composer execution, including applying LUT recipes to generated images and enforcing hard gates (006 and later).
- Verification of halal certificates or BPOM/PIRT numbers against government registries.
- Logo redesign, logo refresh or any generated logo; PDF brand book export.
- MCP tools exposing the brand (011).
- The shared "UMKM playbook" knowledge base (`kb-umkm-playbook`) and the "Tanya aturan" panel (008).
