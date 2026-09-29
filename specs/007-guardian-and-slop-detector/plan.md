# Implementation Plan: Brand Guardian and Slop Detector

**Branch**: `007-guardian-and-slop-detector` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/007-guardian-and-slop-detector/spec.md`

## Summary

Implement the Brand Guardian and Slop Detector as a new `guardian` slice in the api that registers real implementations of the two 006 hooks (`GuardianGate` for stage `in_loop`, `FinalGate` for stage `final`). One `GuardianEngine.evaluate(ctx, subject, stage)` runs data-driven phases in constitution order: (1) code checks in Pillow, NumPy, scikit-image, `imagehash` and OpenCV (palette CIEDE2000 shares and forbidden areas, colorfulness, saturation clipping, teal-orange split, halo, noise floor, Read OCR 4.0 in East US for stray text or OCR diff, product fidelity against the 003 cutout with pHash, SSIM, CIEDE2000, Vision multimodal embedding cosine and label OCR, sameness against the brand's last 30 outputs, center and negative-space clutter, composite grounding, person, face and hand presence and skin proxy as triggers); (2) text checks through the 006 `RulesHook` (008) plus Slop copy checks `SLP-T05` to `SLP-T08` at the final stage; (3) one vision first-pass call on `chat` (`gpt-6-luna`, `xhigh`) with a strict flat structured output covering applicable brand and slop vision criteria; (4) a final judge on `vision-judge` (`gpt-6-sol`, `high`) per the tier profile's `judgeEscalation` (`borderline` margin 8, or `always` on loop-ending evaluations). Aggregation renormalizes weights over stage-applicable criteria, applies hard gates from the rubric, the Slop Detector and `REG-SAFE-01` through a gate evaluator catalog, maps Content Safety (0 pass, 2 `needsReview`, 4+ BLOCKER), and emits the frozen Guardian verdict v1 with additive fields. Thresholds live in `guardian_calibration.yaml` (versioned, per-engine overrides, `uncalibrated` caps non-gate checks at MINOR); an operator script calibrates on a labeled set on day 1 and reports kappa and first-pass versus final agreement. Verdicts, judgments and evidence crops are stored tenant-scoped; the web adds a seller red-pen result overlay with Bahasa explanations and a fidelity before/after slider, and a console rule-by-rule report, both via Server Actions. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: Api (new): `scikit-image` (SSIM, `deltaE_ciede2000`, `rgb2lab`), `opencv-python-headless` (Canny, Laplacian, YuNet face detector, resize utilities); existing from 003 to 006: `imagehash`, `numpy`, Pillow, `rapidfuzz` (OCR fuzzy ratios), `httpx` (Vision Read 4.0 and multimodal embeddings REST with Entra token), `azure-ai-contentsafety`, `agent-framework-core` and `agent-framework-foundry` (pinned by 006; `FoundryChatClient` with structured output and reasoning effort), `onnxruntime` (from 003, runs a small palm detector), `pydantic` v2, `pyyaml`, `azure-cosmos`, `azure-storage-blob`, `azure-monitor-opentelemetry`, FastAPI. Web: existing `next-intl`, Radix/shadcn primitives (`Slider`, `ToggleGroup`, `Tabs`, `Tooltip`), `components/ui/*`, `components/data/*`, the 006 `finding-overlay` component upgraded to the red-pen overlay; no new web dependency.

**Storage**: Cosmos `jr/runs` (HPK `/tenantId,/id`): new doc type `guardian_verdict` (per candidate or composed asset, stage and attempt, with both judgments, metrics and findings; id `gv-<runId>-<subjectId>-<stage>-<attempt>`); the report is a projection computed on read (no extra doc). Cosmos `jr/brands` (HPK `/tenantId,/id`): new doc `output_fingerprints` per brand (ring of 30 entries: candidate ref, pHash, embedding 1024 d, centroid, created), etag-guarded. Blob via the 001 path helper: evidence under `assets/<tenantId>/runs/<runId>/guardian/<verdictId>/` (enterprise `ent-<tenantId>/assets/runs/...`): `ocr-<n>.jpg`, `fidelity-orig.png`, `fidelity-cand.png`, `overview.jpg`. Calibration set and reports under the non-tenant prefix `platform/calibration/` of the `assets` container (consented fictional images only). Configuration YAML in `services/api/config/`: `slop_detector.yaml` (definition with stage applicability), `guardian_calibration.yaml` (thresholds), `guardian_gates.yaml` (gate evaluator catalog), `guardian_messages.yaml` (rule id to message key map). `usage_ledger` and `audit` from 001.

**Testing**: PR (no Azure): pytest contract tests (verdict v1 extension against the 006 base plus examples, vision judgment schema strictness and no combinators, composed-asset input, calibration, Slop definition, gate catalog, report response, event additions merged into the envelope, OpenAPI snapshot, flat lint), aggregation truth table (hard gates, BLOCKER, slop bands, brand pass, minimum ratio, `needsReview`, post-only, uncalibrated caps; exactly one verdict value), escalation truth table (profile modes, margins, vision gate failures, loop position), code check fixtures on small synthetic images (palette share, forbidden color area, saturation clipping, fidelity identical versus recolored versus warped crops, negative-space clutter), no-tier-branch lint on `app/guardian/`, i18n parity for every rule id message, cross-tenant suite (report, evidence links, fingerprints). Real Azure (`dev`): `tests/live/test_guardian_live.py` (OCR, embeddings, first pass and final judge on 3 fixed images, manual dispatch) and the 006 Playwright happy path unchanged in quota (1 run; now asserting a real verdict and the result overlay).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` (East US 2: `chat`, `vision-judge`, `chat-fallback`, Content Safety); Vision `ai-jr-eus-*` (East US: Read 4.0, multimodal embeddings 4.0). Mid-range Android Chrome and iOS Safari (seller PWA), desktop Chromium and Edge (console).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: code phase under 3 s p95 on 1 vCPU for 1088x1920 (excluding OCR and embeddings); OCR and embedding calls in parallel, under 2.5 s p95 together; in-loop evaluation p50 30 s and p95 60 s (UMKM, first pass only), p95 90 s with the final judge; final gate per composed asset p95 60 s with assets of one run evaluated at concurrency 2; report read under 1 s p95.

**Constraints**: browser never calls FastAPI, Foundry, Vision or Blob except per-blob 15-minute read links; tenant only from the `TenantContext` passed by 006; Luna always `xhigh`, Sol at most `high`, no Astra; images to models at most 1536 px long edge; no model free text shown to users; no thresholds in code; single api replica (CPU shared with composite-back and rembg: code checks run in a bounded pool of `GUARDIAN_CODE_WORKERS` = 2); no mock mode; quota-safe CI.

**Scale/Scope**: hackathon: 2 demo tenants plus pilot testers; per run 1 to 4 in-loop evaluations and 1 to 3 composed assets (plus at most 1 re-compose); 7 user stories, 76 FRs; Slop checks: 12 code, 8 text (4 added here), 10 vision (V07 not applicable); 3 Slop gates; brand gates from rubrics (UMKM 6 plus category, enterprise 22); screens: seller result overlay and fidelity slider, console Guardian report tab; 2 api operations (report, evidence link); event additions (fields and one route value); 1 operator script.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Report and evidence links are Server Actions in `lib/actions/guardian/` via `internalFetch`; live findings reuse the existing runs SSE proxy; no new Route Handler. The Guardian runs only inside the 006 background job in the api with managed identity for Foundry, Vision, Content Safety, Cosmos and Blob. Evidence images reach the browser only through per-blob 15-minute read links after an ownership check (same justified interpretation as 003 to 006). | Pass (justified interpretation) |
| II | Tenancy From the Token | No tenant id in requests, events or responses; the `TenantContext` from 006 is passed into every check and repository call; `guardian_verdict` and `output_fingerprints` docs keyed `/tenantId` first; sameness history is read only for the context's tenant and brand; report and evidence operations verify run ownership (404 otherwise). Cross-tenant negative tests cover report, evidence link and fingerprint isolation. Guardian usage is charged to the run's credits reservation (006). | Pass |
| III | Rules as Data, Code Before Models | Slop Detector definition, calibration thresholds, gate evaluator catalog, stage applicability and message keys are versioned YAML; rubric and packs come resolved from 004 and 008; tier behavior (escalation mode, pass marks, loop caps) comes from the resolved profile and rubric, with a lint test forbidding tier comparisons in `app/guardian/`. BLOCKER findings are never overridable; no override path exists in this feature. Code checks run before any model call and code results are never overridden by a model. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Fidelity compares the product region placed by 006 composite-back against the original 003 cutout (pHash, SSIM, CIEDE2000, embedding cosine, label OCR) and routes failures to a Composer re-paste (`post`), never to masks or `input_fidelity`; the final gate re-verifies structurally after grading. | Pass |
| V | Brand Guardian Order: Code, Then Text, Then Vision | Phases run code > text > vision first pass (`chat`, Luna `xhigh`) > final judge (`vision-judge`, Sol `high`) only when borderline (UMKM, margin 8) or always on loop-ending evaluations (enterprise). Output follows the section 12 shape on 0 to 100 with rule ids, evidence and fix hints; the Slop Detector is a separate gate (pass 75, refine 60 to 74). Two stages via the two hooks; `post` findings never consume a loop; exhaustion handled by 006 with the best candidate flagged. Content Safety mapped 0 pass, 2 `needs_review`, 4+ BLOCKER; missing results for unverified-filter engines or composed assets are analyzed here. Human approval remains 010. | Pass |
| VI | Exact Text Is Typeset, Never Generated | `SLP-G01` and `REG-AI-03` fail any OCR text in base images; at the final stage OCR diff proves typeset text equals approved copy and exact disclaimer strings; the logo is never sent to an image model (the vision judge sees composed assets for verification only). | Pass |
| VII | Anti AI-Slop by Construction | Implements the doc 20 Slop Detector with fix-in-post routing; UI uses red-pen annotations, Fluent 2 pure flat, no sparkle icons, gradients or "AI is thinking" shimmer; explanations are native Bahasa message files. | Pass |
| VIII | Channel Packs Are the Output Contract | Channel checks (CH-xxx) are evaluated through the rules hook against channel packs (008) at the final gate; the composed-asset input carries the channel id and layout boxes for safe-zone and legibility gates. | Pass |
| IX | Model and Cost Ceilings | Only `chat` (Luna `xhigh`), `vision-judge` and `chat-fallback` (Sol `high`); startup guard refuses `max`, Sol above `high` and Astra; one combined vision call per stage; borderline escalation for UMKM; every call recorded in `usage_ledger`; targets about USD 0.025 per UMKM run and 0.10 per enterprise run for judging. | Pass |
| X | Observability and Auditability | `jr.guardian.*` spans with `jagarupa.*` attributes (no pixels, prompts or copy); metrics for the brand health dashboard; audit entries with findings, gates, judges, rubric, pack and calibration versions; judge agreement and kappa from calibration. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity only; no new secrets. Pixels to East US (OCR, embeddings) and East US 2 (vision, Content Safety) are transient and already disclosed by the 001 consent text; verdicts and evidence stay in Indonesia Central. No face identification or face embeddings (presence detection only). Calibration images consented, no customer data. Demo sessions read only. | Pass |
| XII | Bahasa First, i18n From Day One | Every rule explanation, group title, slider label, report label and error in `messages/{id,en}.json` with seller casual and console formal variants; parity check per rule id. Seller overlay mobile-first; report desktop-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Verdict extension, vision judgment, composed-asset input, calibration, Slop definition, gate catalog, report, event additions, OpenAPI fragment and error codes frozen in Phase 1 (flat); PR contract, aggregation, escalation, check fixture, lint, i18n and cross-tenant tests without Azure; live tests only on `dev`; no mock mode. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, messages, prompts and code checked by `scripts/check-no-em-dash.sh`; copy checks also flag em dashes in copy (006 `SLP-T02`). | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; the justified interpretation (I, read links), the additive 006 workflow edge and the two small detectors are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/007-guardian-and-slop-detector/
├── plan.md              # This file
├── research.md          # Phase 0 decisions
├── data-model.md        # Entities, config, aggregation and escalation rules
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md)
├── checklists/          # requirements, guardian-rules-safety-tenancy, guardian-ux-i18n
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/studio/runs/[id]/page.tsx                 # result view gains red-pen overlay + "Cek produk" slider
└── (console)/console/studio/runs/[id]/guardian/page.tsx   # rule-by-rule Guardian report tab

components/guardian/                              # red-pen-overlay, finding-note, finding-groups,
                                                  # fidelity-slider, criteria-table, gates-table,
                                                  # findings-table (filters), judge-badge, calibration-badge,
                                                  # evidence-viewer
lib/
├── actions/guardian/                             # getGuardianReport(runId), getEvidenceLink(runId, verdictId, ref)
└── types/guardian.ts                             # generated from contracts
messages/{id,en}.json                             # guardian.* (groups, slider, report, rules.<ruleId>.{seller,console})

contracts/
├── campaign/guardian-verdict.v1.schema.json      # + additive 007 fields (patch applied)
├── guardian/{vision-judgment.v1,composed-asset-input.v1,guardian-report.v1,guardian-calibration.v1,
│             slop-detector.v1,guardian-gates.v1}.schema.json
├── guardian/examples/*.json
├── events/run-event.v1.schema.json               # + 007 optional fields and route value
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/guardian.py                        # report, evidence link (thin)
│   ├── guardian/
│   │   ├── engine.py                             # GuardianEngine.evaluate: phases, short-circuit, idempotency
│   │   ├── hooks_impl.py                         # GuardianGateImpl, FinalGateImpl; hooks.register at startup
│   │   ├── models.py                             # pydantic: VerdictExt, Finding, CriterionScore, GateResult,
│   │   │                                         # VisionJudgment, ComposedAssetInput, CalibrationFile, SlopDefinition
│   │   ├── definition.py                         # SlopDefinitionProvider (file now, 008 pack later), gate catalog
│   │   ├── calibration.py                        # load, per-engine overrides, uncalibrated caps
│   │   ├── applicability.py                      # stage and condition filters, weight renormalization
│   │   ├── checks/code/{palette,color_grade,ocr,fidelity,sameness,composition,grounding,people,skin,layout}.py
│   │   ├── checks/text/{rules_bridge,slop_text}.py
│   │   ├── vision/{judge,prompts,schema,escalation}.py
│   │   ├── aggregate.py                          # scores, gates, verdict, routes, gated score
│   │   ├── safety.py                             # Content Safety mapping, analysis when missing (fail closed)
│   │   ├── clients/{vision_read,vision_embed}.py # East US REST with managed identity, retries, downscale
│   │   ├── evidence.py                           # crops, annotated overview, blob writes
│   │   ├── repository.py                         # guardian_verdict, output_fingerprints
│   │   ├── report.py                             # report projection, message keys, read links
│   │   └── telemetry.py                          # jr.guardian.* spans and metrics
│   ├── campaign/workflow.py                      # additive: final_gate -> composer re-compose edge (max 1)
│   └── core/errors.py                            # + guardian error codes
├── config/{slop_detector,guardian_calibration,guardian_gates,guardian_messages}.yaml
├── models/{yunet_face.onnx,palm_detector.onnx}   # small CPU presence detectors, versioned
├── scripts/calibrate_guardian.py                 # operator calibration procedure and report
└── tests/{contract,guardian,tenancy}/ + tests/live/test_guardian_live.py
```

**Structure Decision**: Follow the 001 to 006 vertical slices: a `guardian` slice in the api (thin routes in `api/v1/guardian.py`, logic in `app/guardian`, one module per check family), registered through the 006 hook registry and never imported by the workflow directly. The only 006 change is one additive conditional edge (final gate to Composer re-compose, guarded to one cycle) plus acceptance of the additive verdict and event fields. Server Actions in `lib/actions/guardian`, UI in `components/guardian`, pages under both surfaces. No Bicep change: 002 provisions `ai-jr-eus-*` (Vision), Content Safety and the model deployments; app settings `GUARDIAN_FIRST_PASS_DEPLOYMENT`, `JUDGE_ESCALATION_MODE`, `JUDGE_BORDERLINE_MARGIN`, `JUDGE_REASONING_EFFORT`, `AZURE_VISION_ENDPOINT` exist; new settings `GUARDIAN_CALIBRATION_FILE` and `GUARDIAN_CODE_WORKERS` are added to `ca-jr-api` configuration in the same PR.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| I (interpretation): the browser loads evidence crops through per-blob, read-only, 15-minute links issued by the api | Constitution II prescribes short-lived per-blob SAS; 001 built the helper; the fidelity slider needs two images per product at full resolution | Proxying bytes through the BFF doubles egress on 4G and loads the single api replica; no list, write or delete access reaches the browser |
| Additive edge in the 006 workflow (final gate to Composer, once) | Spec clarification: post-only findings at the final gate get one re-compose cycle (FR-046) | Implementing re-compose inside the FinalGate hook would make 007 call the 009 Composer directly and hide a step from the timeline; unlimited cycles risk cost and latency |
| Two small ONNX detectors in the api image (faces, hands) | FR-018 needs presence detection to scope anatomy checks and crop evidence without identifying people | Azure Face requires access approval and identification is not needed; asking the vision judge alone costs tokens on images without people and gives no crops |
