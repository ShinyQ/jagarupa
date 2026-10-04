# Research: Brand Guardian and Slop Detector

Phase 0 decisions for [plan.md](plan.md). Format per decision: Decision, Rationale, Alternatives.

## R1. One engine, two hooks, stage applicability as data

- **Decision**: A single `GuardianEngine` serves the 006 `GuardianGate` (`in_loop`) and `FinalGate` (`final`). Each criterion, check and gate carries `stages` and `conditions` (`product_present`, `people_present`, `copy_present`, `layout_present`, `channel_kind`) in `slop_detector.yaml`, `guardian_gates.yaml` and a stage map for rubric criteria (brand criteria ids from the UMKM rubric in the section 12 shape: `logo_integrity`, `typography_legibility`, `copy_and_tone`, `composition_channel_fit` final-only for their layout parts; `color_palette`, `imagery_style`, `product_fidelity` both stages). Scores renormalize weights over applicable criteria.
- **Rationale**: Clarification Q1; synthesis C13 (two stages, section 12 shape); one engine avoids two code paths.
- **Alternatives**: separate engines per stage (duplicate logic); full rubric in-loop with N/A as 5 (inflates scores).

## R2. Criterion stage map for rubric criteria

- **Decision**: Brand rubric criteria are mapped to stages by id in `guardian_gates.yaml` (`criteriaStages`): unknown criterion ids default to `final` only, and a rubric with no in-loop-applicable criterion yields brand score `null` in-loop (verdict decided by gates and slop). Criteria with mixed checks (for example `composition_channel_fit`: negative space in-loop, exact size and safe zones final) are scored in-loop on their in-loop checks only.
- **Rationale**: Rubrics come from 004 with free criterion ids (brand-level overrides may add criteria); defaulting to final never inflates in-loop scores.
- **Alternatives**: require rubrics to carry stage fields (would change the frozen 004 rubric schema).

## R3. Code check implementations

- **Decision**: Pillow and NumPy for pixel work; scikit-image `rgb2lab` and `deltaE_ciede2000` for palette and color drift; SSIM via `skimage.metrics.structural_similarity` on masked grayscale crops; `imagehash.phash` 64-bit; Canny and Laplacian from OpenCV headless; Hasler and Suesstrunk colorfulness in NumPy; Immerkaer noise sigma on flat regions; teal-orange by LAB hue shares; halo by local contrast energy with a 25 px Gaussian and edge overshoot rings. Palette measured by k-means-free nearest-palette assignment on a 256 px downscale (deterministic, fast).
- **Rationale**: Deterministic, CPU-cheap, already in or close to the 003 and 006 dependency set; doc 20 section 3 metrics.
- **Alternatives**: `colour-science` (heavy); Foundry code evaluators (no network, 2 min limit, doc 16).

## R4. OCR: Read 4.0 in East US, product-region exclusion

- **Decision**: `ImageAnalysis 4.0` `features=read` via REST on `ai-jr-eus-*` with managed identity (`Cognitive Services User`), downscaled JPEG at most 1536 px; words with confidence at least 0.5 and length at least 2 count; words whose polygon center lies inside the composite-back product region (from the 006 composite record) are excluded from `SLP-C07` and used for label fidelity instead. Final stage: token runs are aligned to approved strings with `rapidfuzz` partial ratio; unmatched runs at ratio below 0.85 fail; required disclaimers must match after normalization (case, whitespace, punctuation spacing) with ratio at least 0.97 per line and all words present.
- **Rationale**: Doc 20 (Read on base image so Composer text does not interfere), doc 21 (Read only in East US), constitution VI.
- **Alternatives**: vision GPT transcription (less deterministic; used only as fallback when Read is down, flagged `GRD-OCR-01`); Document Intelligence Read (document-style inputs).

## R5. Fidelity metrics and embedding source

- **Decision**: Product crop from the composite record bbox and alpha; original from the 003 cutout at the same size on neutral grey. Metrics: pHash distance (at most 8), SSIM masked (at least 0.90 composited, 0.80 model-rendered), mean CIEDE2000 over product pixels (at most 4 in-loop; final stage after applying the preset grade recipe to the original, tolerance from calibration), Vision multimodal embedding cosine (at least 0.85 initial, calibrate; doc 19 suggests 0.9), label OCR fuzzy ratio against the library label text or the cutout's own Read result (at least 0.9). A check fails when any metric with a threshold fails; missing embeddings are reported as missing, not failed.
- **Rationale**: Doc 19 section 2.5 and doc 20 SLP-C09; C16 selects Azure Vision embeddings.
- **Alternatives**: Cohere Embed v4 (region unverified); embedding only (misses color drift).
- **Update 2026-10-04 (same tight box everywhere)**: SLP-C09 failed on every dev candidate (delta E about 18, SSIM about 0.22) because the check trimmed the cutout's transparent border and stretched it over the composite box, while 006 pasted the untrimmed cutout into that box, so the two crops did not line up. Now the 006 references step trims the cutout once (006 research R6), the gate's cutout loader and `mask_from_cutout` trim it the same way (alpha above 8, the `_trim_alpha` threshold), and the crop rounds the box to the pixels the composite wrote. A box cut by the frame edge (006 may paste over a product the engine drew at an edge; Composer crops clip boxes to the canvas) is restored from the cutout aspect (`product_rect`) and only the visible part of the cutout is compared; the box handed to findings stays clipped to 0..1. No tolerance change: with alignment and the 006 core fix, the 22 dev candidates re-composited from their raw generations score delta E median 0.6 (max 2.2) and SSIM median 0.98 (min 0.97), and a genuinely recolored product still fails (test).
- **Update 2026-10-04 (label match is order-free)**: a live candidate with delta E 0.6 and SSIM 0.98 still failed SLP-C09 on `label`: OCR dropped the "5" of "Level 5" (the stray-text minimum length of 2) and read the label lines in another order than the stored `ocrText` (`Bu Sari; Keripik Pedas; Level 5`). The label comparison now keeps one-character words (`label_words(min_length=1)`), splits the stored text on `;`, `,`, `/` and newlines, and uses `token_sort_ratio` (threshold unchanged at 0.9); a different label still fails. The final gate also normalizes OCR per line before joining, so a line ending in a full stop no longer glues onto the AI label's first word.
- **Update 2026-10-04 (grade saturation is a delta)**: the final stage applied `gradeRecipe.saturation` as a multiplier, but the composed-asset-input contract (and the 009 handoff) send it as a delta in -1..1 (factor minus 1), so a -0.05 recipe greyed the reference and every graded composed asset failed SLP-C09 (delta E about 22). The check now uses `1 + saturation`; the live wa_status_9x16 asset that failed scores delta E 1.2 and SSIM 0.97.

## R6. Sameness history

- **Decision**: `output_fingerprints` doc per brand in `jr/brands` with the last 30 outputs (pHash, 1024 d embedding, centroid, centered flag), appended when a run returns its final candidate; the in-loop check compares the candidate with that list; within-batch sameness (`SLP-V07`) not applicable (pick 1 of N is the variety control).
- **Rationale**: Doc 20 technique 20 and SLP-C08; Cosmos document size stays small (30 x 1024 floats about 250 KB; stored as base64 float16 to stay under 100 KB).
- **Alternatives**: query AI Search for similar approved assets (only approved assets are indexed, cross-region latency).

## R7. People, face and hand presence

- **Decision**: OpenCV YuNet face detector (ONNX, about 300 KB) and a small palm detector (ONNX) in the api image, run on a 640 px downscale; they only set `people_present`, supply crops for the vision judge and the skin proxy; no identities or embeddings.
- **Rationale**: FR-018; doc 20 status table (no Azure Face access needed).
- **Alternatives**: vision judge alone (no crops, tokens on every image); Azure Face (access approval, identification not needed).

## R8. Vision call design

- **Decision**: One combined structured-output call per stage via `FoundryChatClient` with `response_format` set to the flat `vision-judgment.v1` schema (strict, all properties required, nullable via empty strings or arrays, no combinators). Inputs: candidate image (1536 px), for fidelity the original cutout and candidate crop, face and hand crops, OCR boxes, code metrics summary, criteria with scoring guides, checks and gates with allowed rule ids and allowed fix routes per rule, the shot spec, language `id` for evidence summaries. The final judge gets the same inputs without first-pass scores and a distinct instruction ("independent final reviewer"). Rubric prompts are cached as a stable prefix per brand to reduce input cost.
- **Rationale**: Doc 22 cost model (combined calls keep UMKM near USD 0.141), structured outputs supported on GPT-6; independence reduces anchoring (doc 16 judge bias).
- **Alternatives**: separate brand and slop calls (double cost); letting the final judge see first-pass scores (anchoring).

## R9. Escalation policy

- **Decision**: Fixed borderline policy (constitution V); no escalation mode setting, profile value or tier is read. Escalate when `abs(brand - brandPass) <= margin` or `abs(slop - 75) <= margin` or a vision-decided hard gate failed (for example `SLP-G03`, `PROD-02`, `REG-AI-03` via vision), at both stages. Margin from `JUDGE_BORDERLINE_MARGIN` (8), overridable in the calibration file after measurement.
- **Rationale**: Doc 22 section 2.1 (Sol on about 30% of UMKM runs); overall-flow diagram 4; constitution v2.0.0 removed the always-on enterprise mode.
- **Alternatives**: Sol on every loop-ending evaluation (removed with the enterprise tier: cost without benefit for UMKM).

## R10. Verdict aggregation and gated score

- **Decision**: See data-model "Aggregation rules". `score` (for 006 ranking) is 0 when a hard gate fails with a non-post route, else `rawScore`; brand `rawScore` null in-loop when no criterion applies (then `score` = slop score for ranking). Criteria code scores map from check outcomes (5, 3, 2, 0). Uncalibrated caps apply before aggregation.
- **Rationale**: FR-004, FR-032 to FR-037; 006 FR-046 ranks by `score`.
- **Alternatives**: combined brand plus slop score (changes 006 semantics).

## R11. Content Safety

- **Decision**: In-loop: read the 005 generation record safety result for the candidate's generation; if the engine's `builtInFilter` is not `yes` and no result exists, call `image:analyze` (2024-09-01, FourSeverityLevels) on a JPEG copy at most 4 MB before other checks. Final: use `safety` from the composed-asset input or analyze; one retry; failure maps to `fail` with `REG-SAFE-01` BLOCKER and evidence code `IMAGE_SAFETY_UNAVAILABLE`.
- **Rationale**: Clarification Q3; C14; 005 FR-043 to FR-047.
- **Alternatives**: always analyze (duplicate cost for FLUX outputs already analyzed).

## R12. Final gate and re-compose edge

- **Decision**: The 006 workflow gets one conditional edge `final_gate -> composer` when the final verdict route is `composer_recompose` and `recomposeCount == 0`; the Composer hook receives the post findings; the final gate re-runs; otherwise `final_gate -> save`. Run-level final verdict is the worst asset verdict (fail > refine > pass).
- **Rationale**: Clarification Q2; keeps steps visible on the timeline.
- **Alternatives**: re-compose inside the hook (hidden step, cross-feature import).

## R13. Gate evaluator catalog

- **Decision**: `guardian_gates.yaml` maps gate ids to `{evaluator: code|rules_hook|vision|delegated, checks: [...], stages, owner}`; seeded for UMKM template gates (`PROD-01`, `PROD-02`, `HAL-01`, `REG-SAFE-01`, `REG-AI-03`, `CH-MAIN-01`), category gates (for example `BPOM-FOOD-01`) and Slop gates; process gates owned elsewhere are `delegated` (consent tags to 003, seller approval to 010). No bank brand book gates. Gates absent from the catalog but present in a rubric use their `method` field: `vision` present means vision; otherwise `not_evaluated` with `GRD-GATE-01`.
- **Rationale**: FR-047 to FR-049; rules as data; honest `not_evaluated` instead of silent pass.
- **Alternatives**: hard-coded gate dispatch.

## R14. Calibration procedure

- **Decision**: `scripts/calibrate_guardian.py --set <manifest.json>` reads a labeled manifest (image path, class `real` or `generated`, fidelity pair ids, hard-gate labels, engine), runs every code metric, runs first pass and final judge on the hard-gate set, computes for each threshold the Youden J best cut (or the doc default if separation is poor), false pass and false fail rates, Cohen's kappa per hard gate, and first-pass versus final agreement per 2-point score band to propose the borderline margin; writes `calibration-report.json` and `guardian_calibration.proposed.yaml` under `platform/calibration/<date>/`. A human reviews and commits the YAML (status `calibrated`, new version). Budget: about 90 images, about 60 vision calls.
- **Rationale**: Doc 20 section 3 (calibrate on day 1 with about 30 plus 30), doc 19 (about 20 pairs), doc 16 (kappa, agreement), synthesis S3 spike.
- **Alternatives**: online auto-tuning (unsafe, not auditable).

## R15. Messages and friendly explanations

- **Decision**: `guardian_messages.yaml` maps each rule id to a `guardian.rules.<ruleId>.seller` key plus params (for example `{deltaE}`, `{region}`); rules from 008 packs bring their own message keys through the rules hook; seller groups `fixed`, `remade`, `check`. Parity test requires both languages for every Guardian-owned rule id.
- **Rationale**: FR-054, constitution XII; 006 contract forbids showing fix hints raw.
- **Alternatives**: model-written explanations (not reviewable, translationese risk).

## R16. Report API

- **Decision**: `GET /api/v1/runs/{runId}/guardian` returns `guardian-report.v1` (verdicts in order with findings, criteria, gates, judges, versions, evidence refs); `GET /api/v1/runs/{runId}/guardian/evidence-link?verdictId=&ref=` returns a 15-minute read link after verifying the ref belongs to that verdict. Both via Server Actions; demo allowed (reads).
- **Rationale**: FR-056, FR-060, FR-061 (FR-058 and FR-059 removed by descope); mirrors 006 candidate link pattern.
- **Alternatives**: embed the report in 006 run detail (bloats every poll).

## R17. Telemetry and metrics

- **Decision**: Spans `jr.guardian.evaluate` with children `jr.guardian.code`, `jr.guardian.ocr`, `jr.guardian.embed`, `jr.guardian.text`, `jr.guardian.vision.first`, `jr.guardian.vision.final`; attributes `jagarupa.tenant`, `jagarupa.run`, `jagarupa.stage`, `jagarupa.loop`, `jagarupa.engine`, `jagarupa.verdict`, `jagarupa.score`, `jagarupa.slop_score`, `jagarupa.judge`, `jagarupa.borderline`, `jagarupa.escalated`, `jagarupa.hard_gates`, `jagarupa.calibration`, `jagarupa.cost_usd`; custom metrics `jr_guardian_slop_score`, `jr_guardian_first_pass_pass`, `jr_guardian_escalations`, `jr_guardian_agreement`, `jr_guardian_rule_hits` (dimension rule id, route), `jr_guardian_fidelity_pass`.
- **Rationale**: Constitution X, doc 16 section 6, doc 20 section 4 dashboard.
- **Alternatives**: logs only (no dashboard aggregation).
