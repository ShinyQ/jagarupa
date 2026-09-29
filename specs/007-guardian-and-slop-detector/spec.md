# Feature Specification: Brand Guardian and Slop Detector

**Feature Branch**: `007-guardian-and-slop-detector`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Brand Guardian and Slop Detector. Two stages: in-loop Guardian on the base (composited) image and final gate on the composed asset (final gate reuses the same engine with composed-asset checks; typeset text verified by OCR diff). Check order code > text > vision: deterministic code checks (palette CIEDE2000 vs kit, saturation, OCR gibberish/stray text via Azure Vision Read, product fidelity pHash/SSIM/delta E/embedding cosine vs original cutout, sameness, composition/negative space, anatomy heuristics), text checks (claims, banned phrases, required disclaimers via rules engine interface from 008), vision first pass with chat=gpt-6-luna xhigh returning structured JSON (brand book section 12 shape, 0 to 100, findings with rule id, bbox evidence, severity, fix hint, fix: post|regenerate), final verdict with vision-judge=gpt-6-sol high when borderline (UMKM, within 8 points) or always (enterprise). Slop Detector as separate gate (pass 75, refine band 60 to 74, hard gates base-image text, product fidelity, anatomy), slop score. Content Safety verdict mapping (0 pass, 2 needs_review, 4+ BLOCKER). Verdict aggregation, fix-in-post routing to Composer without consuming a loop, fix hints to Art Director, best-candidate with flagged violations. UI: red-pen annotations on image (bbox), friendly Bahasa explanations for UMKM, fidelity before/after slider, rule-by-rule report for enterprise. Thresholds as data (calibration YAML), calibration procedure on day 1, GuardianVerdict + slop_findings contract frozen. Out of scope: rules pack content (008), Composer rendering (009)."

## Overview

The Brand Guardian is the explainable judge that decides whether a campaign candidate is on brand, real, safe and not "AI slop". It plugs into the two gate hooks frozen by feature 006 (the in-loop Guardian gate on the composited base image and the final gate on the composed asset) and returns the frozen Guardian verdict v1 contract, extended additively here with the Slop Detector fields. It checks every candidate cheapest first: deterministic code checks, then text checks, then a vision first pass on `chat` (`gpt-6-luna`, effort `xhigh`), and only when needed a final verdict on `vision-judge` (`gpt-6-sol`, effort `high`). The Slop Detector is a separate gate with its own score, pass mark and three hard gates. Findings carry rule ids, evidence regions and fix routes so that cheap issues are fixed in post by the Composer without spending a loop, and real problems go back to the Art Director with precise hints. Sellers see red-pen marks and plain Bahasa explanations; enterprise reviewers see a rule-by-rule report.

Depends on: feature 001 (tenancy from the session, roles, run lifecycle, event envelope v1 and resumable SSE, usage ledger, audit entries, tenant-scoped storage paths and short-lived per-file read links, i18n, seller PWA and console shells, demo policy), feature 002 (`chat`, `vision-judge`, `chat-fallback` deployments in `ai-jr-eus2-*`, Vision resource `ai-jr-eus-*` in East US for Read OCR and multimodal embeddings, Content Safety endpoint, app settings `GUARDIAN_FIRST_PASS_DEPLOYMENT`, `JUDGE_ESCALATION_MODE`, `JUDGE_BORDERLINE_MARGIN`, `JUDGE_REASONING_EFFORT`, `CHAT_REASONING_EFFORT`, `AZURE_VISION_ENDPOINT`, `AZURE_CONTENT_SAFETY_ENDPOINT`), feature 003 (LibraryAsset v1: cutouts, perceptual hash, image embedding, text read from product labels), feature 004 (resolved Brand `{profile, rubric, rules_packs}`, rubric v1 in brand book section 12 shape, palette, style presets with grade recipes, register presets, banned terms), feature 005 (generation records with engine, safety result and provenance; mandatory image Content Safety for engines without a verified built-in filter) and feature 006 (Guardian gate hook and final gate hook, Guardian verdict v1, candidate and composite records, shot spec v1, loop edge with per-tier cap, `fix: post` routing, best-candidate selection, `guardian.finding` and `guardian.verdict` events, copy-stage checks, rules hook and Composer hook interfaces).

Sources of truth: `docs/research/technical/20-anti-ai-slop.md` section 3 (Slop Detector rubric, checks, hard gates, fix routing, banned phrases, notes on code checks) and sections 4 and 5 (evaluation, UI guidance), `docs/research/assets/brand-book-spec.md` section 12 (rubric shape, 8 criteria, 22 hard gates, pass 80, output schema), `docs/research/technical/19-auto-brand-kit-and-umkm-flow.md` sections 1.6 and 2.5 (UMKM rubric, PROD-01 and PROD-02, fidelity thresholds), `13-guardrails-and-safety.md` (G4 to G7, Content Safety image analysis, brand guardrails in code, handling blocks), `22-model-selection.md` (two-stage Guardian, `JUDGE_ESCALATION_MODE`, `JUDGE_BORDERLINE_MARGIN` 8, effort ceilings, costs), `16-eval-and-observability.md` (judge agreement, independent judge, telemetry), `21-region-placement.md` (Read OCR and embeddings in East US), `docs/architecture/overall-flow.md` diagram 4, `docs/research/99-synthesis.md` (C6, C12, C13, C14, C16, L7, L8, L9, L14), `docs/deployment/00-conventions.md`, constitution v1.0.0.

### Terms

- **Stage**: `in_loop` (the refined, composited base image before copy and composition) or `final` (each composed channel asset after the Composer). Both stages use the same Guardian engine with stage-specific checks.
- **Check**: one deterministic code, text or vision test with a stable id (for example `SLP-C07`), method, stages it applies to, threshold, severity, fix route and target agent, defined as data.
- **Hard gate**: a rule that fails the candidate regardless of score (for example `SLP-G01` text in base image, `PROD-01` product fidelity, `REG-SAFE-01` content safety). Each gate names the checks that decide it.
- **Brand score**: the brand rubric score, `sum(weight * score / 5)` over applicable criteria, 0 to 100 (brand book section 12).
- **Slop score**: the Slop Detector score on the same formula over the slop criteria, 0 to 100 (higher is less sloppy); separate gate: at least 75 passes, 60 to 74 refine, below 60 fail.
- **First pass**: the vision judgment on `chat` (`gpt-6-luna`, effort `xhigh`) that runs on every evaluation not stopped by a code hard gate.
- **Final judge**: the vision judgment on `vision-judge` (`gpt-6-sol`, effort `high`), run when the escalation policy requires it.
- **Borderline**: a first-pass result whose brand score or slop score lies within `JUDGE_BORDERLINE_MARGIN` (8 points) of its pass mark, or that fails a vision-decided hard gate.
- **Fix route**: `post` (deterministic Composer fix, never consumes a loop), `regenerate` (back to the Art Director, consumes a loop), `rewrite` (Copywriter), `none` (flag only, human review).
- **Calibration file**: the versioned thresholds for every code check and the judge margin, with per-image-engine overrides and a status (`uncalibrated` or `calibrated`).
- **Guardian report**: the stored, reviewable record of every verdict of a run: scores per criterion, hard gate results, findings with evidence, judges used and versions of rubric, packs and calibration.

## Clarifications

### Session 2026-09-30

- Q: How are rubric criteria and checks that cannot be judged on the base image (copy, legal text, typography, logo, channel fit) handled at the in-loop stage? → A: Every criterion and check declares the stages it applies to as data; the in-loop brand and slop scores are computed over the criteria applicable to the base image with their weights renormalized to 100, and the full rubric is scored at the final gate on the composed asset; pass marks, minimum criterion ratio and the Slop gate apply identically at both stages (assumed, pending user review).
- Q: What happens when the final gate on a composed asset finds only issues that are fixable in post? → A: At most one re-compose cycle per run: when the final gate returns no regenerate-worthy or unfixable failure and at least one `post` finding, the engine calls the Composer hook once more with those fixes and re-runs the final gate; the image is never regenerated at the final stage and no loop is consumed; if the second final gate still does not pass, the result is returned with its findings flagged and outcome `needs_review` (assumed, pending user review).
- Q: Who runs image Content Safety analysis on candidates and composed assets? → A: The Guardian maps the safety results it receives (the 005 generation safety result for base images, the 009 composed-asset analysis for final assets) and runs image Content Safety analysis itself only when a required result is missing (a candidate from an engine without a verified built-in filter, or any composed asset), failing closed if the analysis is unavailable (assumed, pending user review).
- Q: What does the Guardian return when a vision judge cannot produce a valid judgment? → A: One repair retry on invalid structured output, then one retry on `chat-fallback` (`gpt-6-sol`, effort `high`) for deployment errors or a 60-second timeout; if the vision stage still has no valid judgment the Guardian returns `refine` (never `pass`) with the code and text findings plus INFO finding `GRD-JUDGE-01` (fix `none`), judge `code_only` (or `first_pass` when only the final judge failed), so no loop is consumed and the run ends `needs_review` (assumed, pending user review).
- Q: At what scope are calibrated thresholds set and who may change them? → A: One platform calibration file versioned in the repository with optional per-image-engine overrides applied by the engine that served the candidate; tenants and brands cannot change calibrated thresholds (they own only rubric pass marks, weights, criteria and gates through 004 and 012); while the file status is `uncalibrated`, non-hard-gate code checks report at most MINOR and hard gates keep their initial values (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - In-loop Guardian judges the base image cheapest first and returns an explainable verdict (Priority: P1)

Bu Sari's picked candidate (her real "Keripik Pedas Level 5" jar composited into a warung scene) reaches the Guardian gate. Code checks run first in seconds: the palette is compared with her Brand Kit colors, saturation and grade are measured, Read OCR looks for any text the image model drew, the product crop is compared with her original cutout (perceptual hash, structure, color drift, embedding), the image is compared with her last outputs for sameness, and the reserved headline zone is checked for clutter. Text checks run on any text present. Then the vision first pass scores the vision criteria of her rubric and the Slop Detector, cites rule ids with outlined regions and returns fix hints. The Guardian aggregates everything into one verdict in the frozen contract: score, slop score, hard gate results, findings with severity, fix route and target agent.

**Why this priority**: Without a real verdict the 006 loop cannot loop, every run ends `needs_review`, and the product promise "rules enforced, real product" is empty (constitution V).

**Independent Test**: Register the Guardian with the 006 engine on `dev`, run one UMKM campaign for the demo tenant, and verify the in-loop verdict validates against the extended Guardian verdict v1, lists code, text and vision phases in order with their timings, cites only rule ids defined in the resolved rubric, Slop Detector or packs, and the run routes on it.

**Acceptance Scenarios**:

1. **Given** a composited base image with no issues, **When** the Guardian evaluates it in-loop, **Then** code checks, text checks and the vision first pass run in that order, the brand score is at least the rubric pass mark, every applicable criterion reaches the minimum ratio, the slop score is at least 75, no hard gate fails, and the verdict is `pass` with judge `first_pass` (UMKM, not borderline).
2. **Given** a base image where the model drew pseudo-letters on a signboard, **When** code checks run, **Then** Read OCR finds words with confidence at least 0.5 and length at least 2 outside the product label region, check `SLP-C07` fails as a BLOCKER with the word boxes as regions, hard gates `SLP-G01` and `REG-AI-03` fail, the vision stages are skipped, and the verdict is `fail` with fix `regenerate`, target `art_director` and a fix hint naming the region.
3. **Given** a base image whose product crop drifted in color (mean CIEDE2000 above 4) but kept its shape, **When** fidelity checks run, **Then** `SLP-C09` fails, hard gates `SLP-G02` and `PROD-01` fail with fix `post` and target `composer` (re-paste the original cutout with color match), text and vision stages still run so the verdict is complete, and the engine forwards the fix to the Composer without consuming a loop.
4. **Given** a vision first pass that returns a finding with a rule id not present in the rubric, Slop Detector or resolved packs, **When** the Guardian aggregates, **Then** the unknown finding is dropped and recorded as a judge warning, never shown to users.
5. **Given** a regenerated candidate in loop 1, **When** the Guardian evaluates it, **Then** the verdict records the loop number and the previous verdict id, and findings that the previous verdict raised and that now pass are listed as resolved in the report.

---

### User Story 2 - Slop Detector gates "AI look" separately and fixes cheap issues in post (Priority: P1)

Alongside the brand rubric, the Slop Detector scores texture realism, color and grade, light and physics, composition and variety, local authenticity, product and artifacts, and (at the final gate) copy voice. Its three hard gates are text in the base image, product fidelity and anatomy errors. Findings such as candy saturation, teal-orange grading or a missing noise floor are marked `fix: post` and go to the Composer as deterministic fixes (brand grade, saturation pull-back, grain) without using one of the tier's loops; waxy skin, a Western kitchen, a floating product or a cluttered headline zone go back to the Art Director with a concrete hint.

**Why this priority**: Anti-slop by construction is a constitution principle (VII) and a core differentiator; fix-in-post is the main cost and latency lever (doc 20 technique 28).

**Independent Test**: Evaluate a calibration image set on `dev` (real phone photos and raw generated images with known tells); verify each image gets a slop score and slop findings with check ids, that post-only issues produce a verdict routed to the Composer without a loop, and that seeded anatomy errors fail `SLP-G03`.

**Acceptance Scenarios**:

1. **Given** a base image with saturation clipping above the calibrated limit and no other issue, **When** the Slop Detector runs, **Then** `SLP-C02` is reported as MAJOR with fix `post`, the slop score reflects it, and because every non-passing reason is post-fixable the verdict carries only post findings, which 006 queues for the Composer without consuming a loop.
2. **Given** a base image showing a hand with six fingers, **When** the vision stage runs, **Then** `SLP-V02` is a BLOCKER with the hand region, hard gate `SLP-G03` fails, the result is borderline by definition, and the final judge confirms or clears it before the verdict is returned.
3. **Given** a slop score of 64 and a brand score above the pass mark, **When** the verdict is aggregated, **Then** the verdict is `refine`, and the regenerate findings that lowered the slop score are sent to the Art Director with the shot spec fields they target.
4. **Given** a slop score of 55, **When** the verdict is aggregated, **Then** the verdict is `fail` regardless of the brand score.
5. **Given** a candidate whose image embedding is at least 0.92 cosine similar to one of the brand's last 30 outputs and whose perceptual hash distance is at most 10, **When** the sameness check runs, **Then** `SLP-C08` is reported MINOR with fix `regenerate` and a hint to switch composition or preset.

---

### User Story 3 - Two-stage judging with borderline escalation (UMKM) and always-on final verdict (enterprise) (Priority: P1)

Every evaluation that is not stopped by a code hard gate gets a vision first pass on Luna at `xhigh`. For UMKM tenants the Sol `high` final judge runs only when the first pass is borderline (within 8 points of the brand pass mark or of the slop pass mark, or a vision-decided hard gate fails). For enterprise tenants the final judge runs whenever the first pass would end the loop (pass, post-only, or last allowed loop) and at the final gate. The final judge decides the vision criteria; code results are never overridden by a model.

**Why this priority**: The two-stage design is mandatory to keep the UMKM run near USD 0.14 while giving the bank tier its stronger verdict (doc 22, constitution IX).

**Independent Test**: Run the Guardian on 10 prepared base images on `dev` with a UMKM and an enterprise profile; verify that for UMKM the final judge ran exactly on the borderline cases and for enterprise on every loop-ending evaluation, that each verdict records both judgments and the model deployments and efforts used, and that no call used Astra, `max` effort or Sol above `high`.

**Acceptance Scenarios**:

1. **Given** a UMKM candidate with a first-pass brand score of 82 against pass 75 and slop score 88, **When** escalation is evaluated, **Then** it is not borderline, the final judge does not run, and the verdict has judge `first_pass`.
2. **Given** a UMKM candidate with a first-pass brand score of 70 against pass 75, **When** escalation is evaluated, **Then** it is borderline, the final judge runs on `vision-judge`, its vision criterion scores replace the first-pass ones, and the verdict has judge `final` and `borderline: true`.
3. **Given** an enterprise candidate whose first pass passes, **When** escalation is evaluated, **Then** the final judge runs even though the result is not borderline.
4. **Given** an enterprise candidate whose first pass clearly fails with regenerate findings and loops remaining, **When** escalation is evaluated, **Then** the final judge is not called (the candidate is regenerated anyway), keeping the enterprise cost to about one final judgment per run plus the final gate.
5. **Given** the final judge disagrees with the first pass on pass or fail, **When** the verdict is stored, **Then** both judgments are kept for agreement statistics and the final judge's result decides.
6. **Given** the first pass returns invalid structured output twice and the fallback also fails, **When** the Guardian aggregates, **Then** the verdict is `refine` with judge `code_only`, the code and text findings, and INFO finding `GRD-JUDGE-01`; it is never `pass`.

---

### User Story 4 - Final gate on composed assets verifies typeset text and safety (Priority: P2)

After the Composer (009) typesets the headline, price, disclaimers, logo and halal mark onto each channel asset, the final gate re-uses the same engine with composed-asset checks: Read OCR on each asset is diffed against the approved copy and the exact required disclaimer strings; grade, saturation, noise floor and halo checks run after post-processing; product fidelity is re-verified structurally; the full rubric (legal and claims, logo integrity, typography and contrast, channel fit) is scored; and the composed asset's Content Safety result is mapped. Post-fixable issues get one re-compose cycle.

**Why this priority**: The composed asset is what the seller exports; OCR diff is the proof that exact text was typeset correctly (constitution VI). It depends on the Composer (009) for real assets, so it follows the in-loop stage.

**Independent Test**: With a composed asset input (Composer output or a prepared composed asset plus layout record), run the final gate on `dev`; verify OCR tokens outside the approved copy are flagged, a missing required disclaimer fails its gate, a Content Safety severity of 2 yields `needs_review`, and a post-only verdict triggers exactly one re-compose and a second final gate.

**Acceptance Scenarios**:

1. **Given** a composed Instagram asset whose OCR tokens all match the approved headline, price and footer (fuzzy ratio at least 0.85 per token run), **When** the final gate runs, **Then** `SLP-C07` passes for the composed variant and no stray-text finding is raised.
2. **Given** a composed bank asset where the OJK footer line is cut off at the bottom, **When** OCR diff runs, **Then** the required disclaimer string supplied by the rules hook is not found exactly, the corresponding hard gate (for example `REG-OJK-01`) fails as a BLOCKER with the footer box as region, fix `post` and target `composer`.
3. **Given** a composed asset whose Content Safety worst severity is 2, **When** the verdict is aggregated, **Then** finding `REG-SAFE-01` is MAJOR with fix `none` and a `needsReview` flag, the verdict cannot be `pass`, and the run outcome is `needs_review`.
4. **Given** a composed asset with Content Safety severity 4 or above, **When** the verdict is aggregated, **Then** `REG-SAFE-01` is a BLOCKER, the verdict is `fail`, and the asset is never offered for export.
5. **Given** a final gate that returns only post findings, **When** the engine handles it, **Then** the Composer hook is called once more with those fixes, the final gate re-runs, and a second post-only or failing result ends the run with findings flagged and outcome `needs_review` without a third compose.
6. **Given** no composed assets (Composer not installed), **When** the final gate hook runs, **Then** it returns `not_evaluated` as frozen by 006 and never `pass`.

---

### User Story 5 - Seller sees red-pen marks, plain Bahasa reasons and a fidelity before/after slider (Priority: P2)

On her phone Bu Sari opens the result. Each finding appears as a red-pen outline on the image with a short numbered note in casual Bahasa ("Ada tulisan aneh di papan belakang, kami buat ulang fotonya", "Warna toples sedikit bergeser, sudah kami rapikan"), grouped as "Sudah dirapikan otomatis", "Perlu dibuat ulang" and "Perlu kamu cek". A "Cek produk" slider compares her original product photo with the product in the result so she can see it is really her jar. No rule ids, scores or model names are shown by default; a "Detail" toggle reveals them.

**Why this priority**: Explainability is what makes the Guardian trustworthy for sellers (doc 20 section 5, synthesis L8); it depends on verdicts existing.

**Independent Test**: Open a finished UMKM run with findings on a mid-range Android phone; verify every finding with a region is drawn on the image, every explanation comes from Bahasa message files, the slider shows the original cutout and the result crop at the same size, and the view works in English after the toggle.

**Acceptance Scenarios**:

1. **Given** a verdict with three findings with regions, **When** the result opens, **Then** three numbered red-pen outlines appear at the right positions on the image at any screen size, and tapping a note highlights its outline.
2. **Given** a finding without a region (for example a sameness finding), **When** the result opens, **Then** it is listed without an outline.
3. **Given** a candidate with a product, **When** the seller opens "Cek produk", **Then** the original cutout crop and the candidate crop are shown in a before/after slider with the plain-language fidelity result ("Produk sama dengan foto aslimu" or the reason it differs).
4. **Given** the English toggle, **When** the result renders, **Then** every explanation, group title and slider label appears in English from the message files.
5. **Given** a BLOCKER finding on the returned best candidate, **When** the result opens, **Then** the finding is shown prominently as "Perlu kamu cek" and cannot be dismissed in this view.

---

### User Story 6 - Enterprise reviewers read a rule-by-rule Guardian report (Priority: P2)

A Marketing or Compliance member at Bank Nusantara Prima opens the run on the desktop console and sees the Guardian report: for each candidate and stage, the brand score with every criterion (score 0 to 5, weight, weighted points, minimum met), the slop score with its criteria, all hard gates with pass, fail, delegated or not evaluated, every finding with rule id, severity, method, evidence (region, OCR quote or metric), fix route, target and status (open, fixed in post, resolved in a later loop), the judges and deployments used, and the rubric, pack and calibration versions. The report is the input for their approval (010).

**Why this priority**: Compliance review for regulated brands needs rule-level evidence (brand book section 12, constitution X), but it builds on the verdicts of US1 to US4.

**Independent Test**: Sign in as an enterprise Compliance member on `dev`, open a run with at least one loop, and verify the report lists every verdict of the run in order with all criteria and gates, and that a member of another tenant gets not found.

**Acceptance Scenarios**:

1. **Given** a run with an in-loop fail, a loop, an in-loop pass and a final gate, **When** the report opens, **Then** four verdicts are listed in order with stage, loop, judge, scores and routes.
2. **Given** a hard gate that is a process gate (for example human approval before publish), **When** the report renders, **Then** it is shown as "delegated" to the owning feature, not as passed.
3. **Given** a finding with an evidence image (OCR crop, fidelity pair), **When** the reviewer opens it, **Then** the evidence loads through a short-lived per-file read link after an ownership check.
4. **Given** the enterprise console, **When** the reviewer switches a finding list filter (severity, method, gate), **Then** the list updates without reloading the run.

---

### User Story 7 - Thresholds are data and are calibrated on day 1 (Priority: P3)

An operator runs the calibration procedure on `dev`: about 30 consented real UMKM phone photos and about 30 raw generated images for slop checks, about 20 original-versus-composite pairs for fidelity, and about 30 hand-labeled images for hard gates. The procedure computes every code metric, proposes each threshold at the best separation point, measures first-pass versus final-judge agreement to confirm the borderline margin, reports agreement with human labels, and writes a proposed calibration file for review. Once committed, the Guardian uses the new thresholds with no code change and records the calibration version on every verdict.

**Why this priority**: All thresholds are initial guesses (doc 20, doc 19 section 2.5); calibration makes the gates trustworthy but the Guardian must work with defaults first.

**Independent Test**: Run the calibration procedure on the labeled set on `dev`, commit the proposed file, run one campaign, and verify the verdict records the new calibration version and thresholds, and that the calibration report shows agreement per hard gate.

**Acceptance Scenarios**:

1. **Given** the labeled set, **When** calibration runs, **Then** a report lists per check the metric distributions of real and generated images, the proposed threshold, the resulting false pass and false fail rates, and a proposed calibration file with status `calibrated` and a new version.
2. **Given** the calibration file is `uncalibrated`, **When** any non-hard-gate code check fails, **Then** its finding severity is at most MINOR and the report shows "ambang belum dikalibrasi".
3. **Given** a per-engine override for FLUX in the calibration file, **When** a FLUX candidate is evaluated, **Then** the FLUX thresholds apply and the verdict records the engine used for threshold selection.
4. **Given** hand labels for hard gates, **When** calibration runs, **Then** Cohen's kappa between Guardian and human labels is reported per hard gate, and gates below 0.6 are marked in the report.

---

### Edge Cases

- Read OCR (East US) unavailable or times out: retry once; if still unavailable, `SLP-C07` is not decided in code, the vision judge is asked explicitly for visible text, finding `GRD-OCR-01` (INFO) is added, the verdict cannot be `pass` when the gate is a hard gate for the tier, and the run ends `needs_review` if no later evaluation succeeds.
- Multimodal embeddings unavailable: sameness and fidelity fall back to perceptual hash, structure and color metrics only; the report marks the embedding metrics as missing.
- Candidate without a product (enterprise scene-only brief): fidelity checks and `SLP-G02` / `PROD-01` / `PROD-02` are `not_applicable`, and their criteria weights are renormalized away.
- No people visible: anatomy checks (`SLP-V02`, `SLP-C04` skin proxy) are `not_applicable`; the code people detector only decides whether the vision anatomy check is asked, never passes or fails anatomy itself.
- Product label legitimately contains text: OCR words inside the product region placed by composite-back are excluded from `SLP-C07` and compared against the library label text for fidelity instead.
- Brand with fewer than 3 prior outputs: sameness compares with what exists; with none, `SLP-C08` is `not_applicable`.
- The resolved rubric contains a hard gate with no registered evaluator for its method (for example a pack not yet published by 008): the gate is reported `not_evaluated`, INFO finding `GRD-GATE-01` is added, and the verdict cannot be `pass`.
- Process gates (asset record saved before approval, human approval before publish, consent records for people photos) are reported `delegated` to the owning features and do not block the Guardian verdict.
- Vision judge returns a region outside the image or with zero area: the region is clamped to the image or dropped; the finding stays.
- Vision judge hallucinates a finding for a check that code already decided (for example claims stray text where OCR found none): code wins for code-decided checks; the disagreement is recorded as a judge warning for calibration.
- Content Safety result missing for a candidate from an engine without a verified built-in filter: the Guardian runs image analysis before any other check; unavailable means fail closed with `IMAGE_SAFETY_UNAVAILABLE` semantics (no verdict other than `fail`).
- Candidate image larger than the vision input limit: a downscaled copy (at most 1536 px long edge) is sent to OCR, embeddings and vision; code checks use the full working image.
- Run cancelled during a Guardian evaluation: in-flight calls finish or are abandoned, no verdict event is emitted after `run.cancelled`, and completed model usage is still recorded.
- The same candidate evaluated twice (for example after a restart): the stored verdict for that candidate, stage and attempt is returned instead of re-running models.
- Copy not yet written at the in-loop stage: text checks use only text visible in the image (normally none) and the copy voice criterion is not applicable in-loop.
- Demo sessions: may view verdicts and reports; nothing in this feature is a demo mutation.

## Requirements *(mandatory)*

### Functional Requirements

**Hook implementation and contract**

- **FR-001**: The system MUST implement the 006 Guardian gate hook (stage `in_loop`) and final gate hook (stage `final`) with one Guardian engine and register them at api startup, replacing the `not_evaluated` defaults.
- **FR-002**: Every verdict MUST validate against the Guardian verdict v1 contract frozen by 006, extended additively (all new fields optional) with: `verdictId`, `stage`, `loop`, `attempt`, `channelId`, `rawScore`, `criteria` (per criterion id, rubric `brand` or `slop`, raw score 0 to 5, weight, weighted points, minimum met, applicability), `hardGates` (gate id, result `pass`, `fail`, `not_applicable`, `not_evaluated`, `delegated`, deciding check ids), `slop` (score, band `pass`, `refine`, `fail`), `safety` (worst severity, categories, source), `judges` (first pass and final judge deployment, model version, effort, status, latency), `phases` (code, text, vision first pass, final judge with status and duration), `calibration` (version, status, engine used for thresholds), `previousVerdictId`, `resolvedRuleIds`, and per finding `gate` (`brand`, `slop`, `safety`, `channel`), `method` (`code`, `text`, `vision`), `checkId`, `criterionId`, `needsReview`, `status` (`open`, `fixed_in_post`, `resolved`).
- **FR-003**: Slop Detector findings (the "slop findings") MUST be findings in the same list with `gate: slop`, check ids `SLP-*`, and the same rule id, severity, evidence, fix route and target agent fields as brand findings; no separate list shape is introduced.
- **FR-004**: `score` MUST be the gated brand score used for best-candidate ranking by 006: equal to `rawScore` unless a hard gate failed with a route other than `post`, in which case `score` is 0 and `rawScore` keeps the weighted value.
- **FR-005**: The `guardian.finding` and `guardian.verdict` events MUST stay valid against the 006 event types, extended additively with optional `gate`, `method`, `status`, `needsReview` and `channelId` on findings, `hardGateFailures` (gate ids), `calibrationStatus`, `channelId`, `attempt` and `escalated` on verdicts, optional `phase` on `agent.step`, and the route values `composer_recompose` and `finish`; events MUST carry i18n message keys and parameters, never model free text, fix hints, prompts or URLs.
- **FR-006**: Findings MUST use only rule ids defined in the resolved rubric, the Slop Detector definition, the resolved rules packs or the Guardian's own catalog (`GRD-*`); unknown ids returned by a model MUST be dropped and recorded as judge warnings.

**Check order and short-circuit**

- **FR-007**: Each evaluation MUST run phases in the order code, text, vision first pass, final judge, and record each phase's status and duration.
- **FR-008**: When a code check fails a hard gate whose fix route is `regenerate` (for example `SLP-G01` stray text), the Guardian MUST skip the text and vision phases and return `fail` with the code findings; when a failed hard gate is `post`-fixable (for example `PROD-01`), the remaining phases MUST still run so the verdict is complete.
- **FR-009**: Code-decided check results MUST NOT be overridden by any model; a vision finding that contradicts a code-decided check MUST be dropped and recorded as a judge warning.

**Code checks (deterministic)**

- **FR-010**: Palette: the Guardian MUST measure, on non-photo areas at the final stage and on the whole image in-loop, the share of pixels within CIEDE2000 12 of the nearest rubric palette color and the area of each forbidden color within its configured delta E, and report `BRD-PAL-01` (palette share below the rubric minimum) and `BRD-PAL-02` (forbidden color above its maximum area) with fix `post` when a grade correction can fix it, else `regenerate`.
- **FR-011**: Color and grade: the Guardian MUST compute colorfulness (Hasler and Suesstrunk) relative to the brand's approved references with an absolute warning band (`SLP-C01`), saturation clipping share (`SLP-C02`), teal-orange split (`SLP-C03`), local contrast and halo overshoot (`SLP-C05`) and noise floor (`SLP-C06`), each with fix `post`.
- **FR-012**: Stray text: in-loop, the Guardian MUST run Read OCR (Azure Vision Image Analysis 4.0, East US) on the base image and fail `SLP-C07` for any word with confidence at least 0.5 and length at least 2 outside the product region placed by composite-back; at the final stage it MUST diff OCR tokens of each composed asset against the approved copy and required disclaimer strings and fail for any token run outside them (fuzzy ratio below 0.85), excluding the product label region.
- **FR-013**: Product fidelity: for each product placed by composite-back the Guardian MUST compare the product crop with the original cutout from the library using perceptual hash distance (at most 8 of 64), structural similarity on the masked region (at least 0.90 composited, 0.80 model-rendered), mean CIEDE2000 over product pixels (at most 4 in-loop), image embedding cosine (at least 0.85, calibrate), and label OCR fuzzy match against the library label text (at least 0.9), and report `SLP-C09` deciding `SLP-G02` and `PROD-01` (fix `post`, target `composer`, hint re-paste with color match and shadow).
- **FR-014**: At the final stage, fidelity MUST be re-verified structurally (perceptual hash and structure); color drift MUST be judged against the original after applying the preset's grade recipe, within the calibrated tolerance.
- **FR-015**: Sameness: the Guardian MUST compare the candidate with the brand's last 30 stored outputs (image embedding cosine below 0.92 and perceptual hash distance above 10 pass) and report `SLP-C08` MINOR with fix `regenerate`; after every verdict that ends a loop, the candidate's fingerprint MUST be stored for that brand, keeping the last 30.
- **FR-016**: Composition and negative space: the Guardian MUST compute subject centroid distance from center and the brand's recent centered share (`SLP-C10`), and edge density and luminance deviation inside the shot spec's reserved negative-space zone (`SLP-C11`, MAJOR, fix `regenerate`, hint to calm the zone).
- **FR-017**: Composite grounding: for re-pasted products the Guardian MUST check contact shadow presence and object-to-scene color offset (`SLP-C12`, fix `post`).
- **FR-018**: Anatomy heuristics: the Guardian MUST run a local person, face and hand presence detector (no identification, no face embeddings) to decide whether anatomy and skin checks apply, compute the skin texture proxy (`SLP-C04`, only as a trigger for the vision realism check), and pass face and hand crops to the vision judge as extra evidence; code alone MUST never pass or fail anatomy.
- **FR-019**: Every code check MUST read its thresholds, severity, fix route, target agent and applicable stages from the Slop Detector definition, the rubric and the calibration file; no threshold may be hard-coded.
- **FR-020**: Code checks MUST complete within 3 seconds p95 on the api's 1 vCPU for a 1088x1920 image, excluding the OCR and embedding service calls.

**Text checks**

- **FR-021**: Text checks MUST run through the 006 rules hook (implemented by 008): claims and banned phrase findings and the exact required disclaimer strings for the brief, brand and channels; the Guardian MUST NOT contain rule wording itself.
- **FR-022**: At the final stage, the Guardian MUST reuse the copy-stage findings recorded by 006 for the same copy version (no duplicate findings for the same rule and copy) and add Slop copy checks `SLP-T05` specificity, `SLP-T06` register consistency, `SLP-T07` translationese judgment (on `chat`, in the vision call when possible) and `SLP-T08` variant repetition, each with fix `rewrite` and target `copywriter`.
- **FR-023**: Required disclaimers MUST be verified on the composed asset by the OCR diff: each exact string supplied by the rules hook must be present after normalization (case, whitespace and punctuation spacing) within the calibrated OCR tolerance; absence fails the rule id attached to that disclaimer as a BLOCKER with fix `post` and target `composer`.
- **FR-024**: In-loop, text checks MUST evaluate only text visible in the image (normally none, because base images are text-free); the copy voice criterion MUST be not applicable in-loop.

**Vision first pass and final judge**

- **FR-025**: The first pass MUST call the deployment named by `GUARDIAN_FIRST_PASS_DEPLOYMENT` (`chat`, `gpt-6-luna`) at effort `xhigh` with a strict structured output: per applicable vision criterion a score 0 to 5 with a short note, and findings with rule id (from the supplied catalog only), severity, normalized region, evidence summary, fix route (only among the routes the rule allows), and fix hint; brand and slop vision checks MUST be judged in one call per stage.
- **FR-026**: The vision prompt MUST include the rubric criteria and scoring guides, the applicable hard gate and check texts, the code metrics summary and OCR boxes, the shot spec and (for fidelity) the original cutout; it MUST NOT include the logo as an image to regenerate, user free text beyond the structured brief, or other tenants' data; images MUST be downscaled to at most 1536 px long edge.
- **FR-027**: The final judge MUST call `vision-judge` (`gpt-6-sol`) at `JUDGE_REASONING_EFFORT` (`high`, the ceiling) with the same structured output and a distinct instruction; it MUST NOT see the first-pass scores; its vision criterion scores and vision findings MUST replace the first-pass ones for the verdict, and both judgments MUST be stored.
- **FR-028**: Escalation MUST follow the tier profile value `judgeEscalation` resolved from `JUDGE_ESCALATION_MODE`: `borderline` runs the final judge only when the first-pass brand score or slop score is within `JUDGE_BORDERLINE_MARGIN` (8) of its pass mark or a vision-decided hard gate fails; `always` runs it whenever the first-pass outcome would end the loop (pass, post-only verdict, or the last allowed loop) and on every final-gate evaluation that is not short-circuited by a code hard gate; the engine MUST NOT branch on tier.
- **FR-029**: Invalid structured output MUST get one repair retry; deployment errors, throttling after the 005-style backoff, or a 60-second timeout MUST retry once on `chat-fallback` (`gpt-6-sol`, `high`); if no valid judgment results, the Guardian MUST return `refine` with finding `GRD-JUDGE-01` (INFO, fix `none`) and never `pass`.
- **FR-030**: The api MUST refuse to start if any Guardian deployment is configured with `max` effort, Sol above `high`, or an Astra model.
- **FR-031**: Model usage of every Guardian call (deployment, effort, input, output and reasoning tokens, cost) MUST be recorded in the usage ledger for the run.

**Verdict aggregation**

- **FR-032**: Brand score and slop score MUST each be `sum(weight * score / 5)` over the criteria applicable at the stage, with weights renormalized to 100 over applicable criteria; each applicable criterion MUST reach `min_criterion_ratio` of its maximum.
- **FR-033**: Code criteria scores MUST be derived from their checks by a data-defined mapping (all checks pass 5, one failure of the lowest severity 3, any MAJOR 2, any BLOCKER 0, unless the criterion defines its own mapping).
- **FR-034**: The verdict MUST be `pass` only when no hard gate fails or is `not_evaluated` (excluding `delegated`), no BLOCKER finding is open, the brand score is at least the rubric pass mark with every applicable criterion at its minimum, the slop score is at least 75, and no finding has `needsReview`.
- **FR-035**: The verdict MUST be `fail` when any hard gate fails with a route other than `post`, a BLOCKER finding with route `regenerate` or `none` is open, or the slop score is below 60; otherwise a non-passing evaluation MUST be `refine`.
- **FR-036**: A verdict MAY carry `post` findings with any verdict value; the engine MUST forward all `post` findings to the Composer for every route that reaches the Copywriter, and `post` findings MUST never consume a loop.
- **FR-037**: A `refine` verdict whose open findings have no `regenerate` route (only `post`, `rewrite` or `none`) MUST NOT consume a loop; the run proceeds and ends `needs_review` unless the final gate later passes.
- **FR-038**: Findings routed `regenerate` MUST carry the shot spec fields they target (for example `composition`, `negativeSpace`, `people`, `lighting`) so the 006 validator can confirm the Art Director changed them.
- **FR-039**: When loops run out, the Guardian verdicts MUST allow 006 to return the best candidate (highest `score`, earliest on ties) with every open finding flagged; the Guardian MUST never report `pass` for a candidate it did not pass.

**Content Safety mapping**

- **FR-040**: The Guardian MUST map the worst Content Safety image severity for the evaluated image to `REG-SAFE-01`: 0 no finding; 2 a MAJOR finding with fix `none` and `needsReview: true` (verdict cannot be `pass`); 4 or above a BLOCKER finding, verdict `fail`.
- **FR-041**: In-loop, the Guardian MUST use the 005 generation safety result; for candidates from an engine without a verified built-in filter and no recorded result it MUST run image Content Safety analysis first; Azure OpenAI engine candidates rely on their built-in filter.
- **FR-042**: At the final stage, the Guardian MUST use the composed-asset safety result supplied with the Composer output, or run image Content Safety analysis (JPEG copy within service limits) when none is supplied; unavailability MUST fail closed (verdict `fail`, finding `REG-SAFE-01` with evidence code `IMAGE_SAFETY_UNAVAILABLE`) after one retry.

**Final gate**

- **FR-043**: The final gate MUST evaluate each composed channel asset separately and return one verdict per asset; the run-level final verdict MUST be the worst of the asset verdicts.
- **FR-044**: The final gate MUST consume the composed-asset input contract frozen here (asset reference, channel id, size, approved copy strings, required disclaimer strings with rule ids, layout boxes by role, logo box, product placement, grade recipe applied, safety result) that the Composer (009) supplies.
- **FR-045**: The final gate MUST score the full rubric (including legal and claims, logo integrity, typography and legibility, composition and channel fit, copy and tone) and the full Slop Detector (including copy voice), evaluating code gates from the layout record (for example legal text minimum size and contrast at least 4.5:1, numbers matching the brief via OCR) and channel checks through the rules hook.
- **FR-046**: When the final gate has at least one open `post` finding, no open finding routed `regenerate` and no open BLOCKER routed `none`, the engine MUST call the Composer hook once more with those fixes and re-run the final gate (route `composer_recompose`); at most one re-compose per run; no image regeneration at the final stage.

**Hard gates as data**

- **FR-047**: Hard gates MUST be the union of the resolved rubric's hard gates, the Slop Detector gates `SLP-G01` to `SLP-G03`, and `REG-SAFE-01`; a gate evaluator catalog (data) MUST map each gate id to its evaluator: a code check, the rules hook, the vision judge, or `delegated` to another feature (for example `REG-AUD-01`, `REG-HITL-01`, `REG-PDP-01`).
- **FR-048**: A gate with no available evaluator for its stage MUST be reported `not_evaluated` with finding `GRD-GATE-01` and MUST prevent a `pass`.
- **FR-049**: Gates and checks MUST declare applicable stages and conditions (product present, people present, channel type) as data; not applicable gates MUST be reported `not_applicable`.

**Evidence and storage**

- **FR-050**: Every verdict MUST be stored per candidate, stage and attempt with both judgments, all findings, metrics and versions, tenant-scoped and keyed by tenant first; a repeated evaluation of the same candidate, stage and attempt MUST return the stored verdict.
- **FR-051**: Evidence images (OCR region crops, fidelity original and candidate crops at the same size, annotated overview) MUST be stored under the run's tenant-scoped storage path and referenced by relative path; the web MUST load them through short-lived per-file read links after an ownership check.
- **FR-052**: Verdicts, findings and evidence MUST stay in Indonesia Central at rest; pixels sent to East US (OCR, embeddings) and East US 2 (vision judges, Content Safety) MUST be transient and are covered by the 001 consent disclosure.

**Seller UI (UMKM, mobile-first)**

- **FR-053**: The seller result view MUST draw each finding with a region as a numbered red-pen outline on the image (scaled to any viewport), list findings grouped as fixed automatically (`post`, applied), made again (`regenerate`, resolved in a later loop) and to check (open or `needsReview`), and link each note to its outline.
- **FR-054**: Each finding MUST show a friendly explanation from i18n message files per rule id and audience (casual Bahasa for sellers, formal for the console), with parameters; model free text and fix hints MUST never be shown raw.
- **FR-055**: The seller view MUST offer a before/after slider comparing the original cutout crop with the result product crop, with the plain-language fidelity outcome.
- **FR-056**: Rule ids, scores, judges and versions MUST be hidden by default on the seller view and available behind a "Detail" toggle.
- **FR-057**: BLOCKER findings on a returned candidate MUST remain visible and MUST NOT be dismissible in this feature.
- **FR-075**: Red-pen notes, finding lists and the fidelity slider MUST be operable by keyboard and screen reader (each outline has an accessible name with its number and explanation; the slider exposes its value), severity MUST be conveyed by icon shape and text in addition to color, and numeric parameters (percent, delta E, scores) MUST be formatted per locale.
- **FR-076**: Evidence crops MUST be stored as JPEG or PNG of at most 200 KB each (overview at most 400 KB) and loaded lazily; the seller view MUST show a clear state while the report loads, when no verdict exists yet (`GUARDIAN_REPORT_UNAVAILABLE`), and when evidence links fail.

**Enterprise report (console, desktop-first)**

- **FR-058**: The console MUST show a rule-by-rule Guardian report per run: every verdict in order with stage, loop, judge, verdict and route; per criterion raw score, weight, weighted points and minimum met for brand and slop; every hard gate with its result; every finding with rule id, severity, method, gate, evidence, fix route, target, status; judges with deployment, model version and effort; rubric, pack and calibration versions.
- **FR-059**: The report MUST support filtering findings by severity, method, gate and status, and MUST open evidence through per-file read links.
- **FR-060**: The report MUST be readable by every role that may view runs in the tenant (UMKM owner; enterprise marketing, designer, compliance, admin) and by demo sessions; it MUST return not found for runs of other tenants.
- **FR-061**: The report MUST be fetched through a Server Action backed by an api operation; no new BFF Route Handler.

**Calibration**

- **FR-062**: All code thresholds, the borderline margin default and the Slop gate marks MUST live in a versioned calibration file with a status (`uncalibrated` or `calibrated`), per-check values and optional per-image-engine overrides; changing a threshold MUST NOT require a code change.
- **FR-063**: While the calibration status is `uncalibrated`, non-hard-gate code checks MUST report at most MINOR; hard gates keep their initial thresholds; the report MUST show the status.
- **FR-064**: An operator calibration procedure MUST, from a labeled set (about 30 consented real UMKM phone photos, about 30 raw generated images, about 20 fidelity pairs, about 30 hand-labeled hard-gate images), compute every code metric, propose thresholds at the best separation point, report false pass and false fail rates, first-pass versus final-judge agreement across score bands (to confirm the margin), and Cohen's kappa per hard gate versus human labels, and write a proposed calibration file for human review.
- **FR-065**: Every verdict MUST record the calibration version and status and the engine whose overrides were applied.
- **FR-066**: Calibration images MUST be consented, contain no customer data, and be stored outside tenant data in Indonesia Central.

**Slop Detector definition**

- **FR-067**: The Slop Detector definition (id `slop-detector`, version, scoring, pass 75, refine band 60 to 74, `min_criterion_ratio` 0.6, criteria and weights texture realism 20, color and grade 15, light and physics 15, composition and variety 15, local authenticity 15, product and artifacts 10, copy voice 10, the `SLP-C*`, `SLP-T*`, `SLP-V*` checks and the three gates) MUST be versioned data loaded through a provider interface so the 008 pack loader can serve it as `global/slop-detector`.
- **FR-068**: `SLP-V07` (within-batch sameness) MUST be not applicable to Guardian evaluations because the Guardian sees only the picked candidate; the seller's pick of 1 of N is the batch variety control.

**Observability and audit**

- **FR-069**: Every evaluation MUST emit OTel spans (`jr.guardian.evaluate`, child spans per phase and per external call) with `jagarupa.*` attributes: tenant, tier, run, candidate, stage, loop, engine, verdict, score, slop score, judge, borderline, escalated, hard gate failures, calibration version, cost and latency; no image bytes, prompts or copy text in telemetry.
- **FR-070**: The run's audit record MUST include every verdict's findings with rule ids, gates, judges and deployments, rubric, pack and calibration versions (feeding the 006 audit record).
- **FR-071**: The system MUST emit metrics for the brand health dashboard: slop score and brand score per loop, first-pass pass rate, escalation rate, first-pass versus final agreement, top rule ids, post-fix versus regenerate share, product fidelity pass rate, per engine and tier.

**Tenancy and contracts**

- **FR-072**: All Guardian data MUST be tenant-scoped with the tenant taken only from the session context passed by 006; the sameness history MUST only compare within the same tenant and brand; a cross-tenant negative test MUST cover report read, evidence links and sameness history.
- **FR-073**: The extended verdict schema, composed-asset input, vision judgment structured output, calibration file, Slop Detector definition, gate evaluator catalog, report response, event additions and error codes MUST be frozen as flat JSON Schemas (no `anyOf`, `oneOf`, `allOf`) and checked by contract tests on every pull request without Azure.
- **FR-074**: All seller and console copy for this feature MUST live in `messages/{id,en}.json` from the first commit, with an i18n parity check requiring a seller and a console message for every rule id in the Slop Detector definition and the Guardian catalog.

### Key Entities

- **Guardian verdict**: the extended v1 verdict per candidate, stage and attempt: verdict, score and raw score, slop score and band, criteria scores, hard gate results, findings, safety mapping, judges, phases, calibration, previous verdict link, resolved rule ids.
- **Finding**: rule id, check id, gate, method, criterion, severity, fix route, target agent, message key and parameters, region, evidence summary and evidence reference, fix hint (internal), shot spec fields, needs review, status, verified flag.
- **Vision judgment**: one structured output from the first pass or final judge with deployment, model version, effort, criterion scores, findings, validity, repair count, latency and usage.
- **Check definition**: id, method, stages, conditions, metric, threshold reference, severity, fix route, target agent, fix hint key, gate links.
- **Gate evaluator catalog entry**: gate id, evaluator kind (`code`, `rules_hook`, `vision`, `delegated`), deciding check ids, stages, owner feature for delegated gates.
- **Slop Detector definition**: versioned rubric extension with scoring, criteria, checks, gates, banned phrase references.
- **Calibration file**: version, status, per-check thresholds, judge margin default, per-engine overrides, provenance (labeled set id, date, operator).
- **Calibration report**: metric distributions, proposed thresholds, error rates, kappa per gate, first-pass versus final agreement.
- **Output fingerprint**: per brand, the last 30 output perceptual hashes and image embeddings with candidate references (tenant-scoped).
- **Composed asset input**: what the final gate consumes from the Composer: asset reference, channel, size, approved copy strings, required disclaimers with rule ids, layout boxes, logo box, product placement, grade recipe, safety result.
- **Guardian report**: per run, the ordered verdicts with evidence links for the seller view and the console report.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of verdicts produced on `dev` validate against the extended contract, and 0 verdicts are `pass` while a hard gate fails, is not evaluated, or a BLOCKER is open.
- **SC-002**: On the day-1 labeled set, stray text in base images (`SLP-G01`) and warped or recolored products (`SLP-G02`) are caught in at least 95% of seeded cases, with at most 10% false fails on genuine composites and real photos.
- **SC-003**: Cohen's kappa between Guardian and human labels is at least 0.6 on each Slop hard gate, and in-loop pass or fail agrees with the independent judge on at least 80% of golden-set runs.
- **SC-004**: 0 loops are consumed by findings whose only fix route is `post`, and at least half of all non-passing findings on the golden set are resolved in post.
- **SC-005**: Average Guardian model cost per UMKM run is at most about USD 0.025 (first pass plus borderline escalation), and per enterprise run at most about USD 0.10, as recorded in the usage ledger.
- **SC-006**: An in-loop evaluation returns within 30 seconds at p50 and 60 seconds at p95 for UMKM (90 seconds at p95 when the final judge runs); code checks alone complete in under 3 seconds at p95.
- **SC-007**: In a hallway test with 5 sellers, at least 4 can say in their own words what was wrong and what the app fixed from the result view alone, without seeing rule ids.
- **SC-008**: Enterprise reviewers can find the evidence for any finding in the report in under 30 seconds.
- **SC-009**: 0 cross-tenant reads of reports, evidence or sameness history in the negative test suite.
- **SC-010**: Every threshold change after calibration takes effect without a code change, and 100% of verdicts record the calibration version.

## Assumptions

- The 006 engine, hooks, contracts and events are merged; this feature registers implementations and adds optional fields and one route value, never changing existing fields.
- The 006 finished edge treats a `refine` verdict without `regenerate` findings as ending the loop without consuming one; 006 forwards `post` findings on every route to the Copywriter (FR-036, FR-037 make this explicit).
- The re-compose cycle at the final stage is added as one additive conditional edge in the 006 workflow (final gate to Composer hook, then final gate), guarded to at most one cycle.
- Rules pack content (claims, banned phrases beyond the Slop lists, disclaimers, channel CH-xxx checks) comes from the 006 rules hook, implemented by 008; until 008 is merged the default hook (seed lists, no disclaimers) is used and enterprise legal gates without evaluators report `not_evaluated`.
- Composer rendering is 009; until it is merged the final gate returns `not_evaluated` (006 default behavior), and the final gate is developed against composed assets that satisfy the composed-asset input contract.
- The Slop Detector definition is authored in this feature from doc 20 section 3 and served through a provider interface; 008 later publishes the same content as pack `global/slop-detector`.
- Rule ids for Slop checks and gates (`SLP-*`), Guardian internal findings (`GRD-*`) and palette findings (`BRD-PAL-*`) are owned here; product and regulatory ids (`PROD-*`, `REG-*`, `HAL-*`, `CH-*`) come from rubrics and packs.
- Copy-stage checks `SLP-T01` to `SLP-T04` (banned phrases, em dash, emoji, exclamation) are already reported by 006 copy checks; this feature adds `SLP-T05` to `SLP-T08`.
- Image embeddings use Azure Vision multimodal embeddings 4.0 in East US (C16); OCR uses Read 4.0 in East US; both retire 2028-09-25, which is beyond the hackathon and pilot.
- Local person, face and hand presence detection runs in the api container on CPU (for example OpenCV YuNet for faces and a lightweight hand detector); it never identifies people.
- Constitution V and doc 22 describe the Sol verdict as the "final verdict": in `always` mode it runs on every evaluation whose outcome ends the loop (pass, post-only, none-only, last loop) and on every final-gate evaluation; an intermediate in-loop rejection that sends the candidate back for regeneration is not a final verdict, which matches the doc 22 cost model of about one Sol call per enterprise run plus the final gate.
- Tier values used here (`judgeEscalation`, pass marks, loop caps) come from the resolved profile and rubric; `JUDGE_ESCALATION_MODE` defaults are `umkm=borderline`, `enterprise=always`.
- Evidence and verdict retention follows the run's candidate retention from 006; the output fingerprint history is kept for the last 30 outputs per brand.
- The independent eval judge endpoint and golden-set dashboards belong to the eval and observability work; this feature supplies verdict data, metrics and the calibration procedure.

## Out of Scope

- Rules pack content, claim lexicons, disclaimer texts, channel packs and pack resolution (008).
- Composer rendering, grade, grain, LUT, crops, typesetting and composed-asset production (009); this feature only consumes composed assets and requests fixes.
- Human approval, waivers or overrides of findings, export and sharing (010).
- MCP tools (011) and enterprise brand book ingestion and rubric authoring (012).
- The independent evaluation endpoint, blind A/B/C study and brand health dashboard UI (eval and observability work); this feature emits their data.
- Custom Content Safety categories for competitor logos (preview; the vision judge covers the risk).
- Changing tier loop caps, pass marks or escalation modes per tenant beyond the resolved profile and rubric.
