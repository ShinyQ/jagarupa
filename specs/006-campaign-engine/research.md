# Research: Campaign Engine and Studio

Phase 0 decisions for [plan.md](plan.md). Every Technical Context unknown is resolved here. Sources: docs 12, 13, 17, 19, 20, 22, 07, 03, overall-flow diagrams 3 and 5, specs 001 to 005.

## R1. Workflow shape and loop

- **Decision**: One Agent Framework `WorkflowBuilder` graph per run (`agent-framework-core==1.19.0`), custom executors (not prebuilt orchestrations), `start_executor=brief`, `max_iterations=40` as a runaway guard, `output_from=[save]`, `intermediate_output_from="all_other"`. Loop edges from `guardian`: `needs_refine(msg)` (verdict has a `regenerate` finding and `msg.loop < msg.cap`) to `art_director`; `finished(msg)` (the logical negation) to `copywriter`. The loop counter and cap travel in the message.
- **Rationale**: Doc 12 verified pattern; fixed shape with one bounded loop; instance reuse raises on concurrent runs; edge conditions receive only the message.
- **Alternatives**: `SequentialBuilder` (no loop), Magentic or group chat (hard to cap, less deterministic), Foundry portal workflows (preview, retiring 2026-12-01).

## R2. Pick 1 of N inside the workflow

- **Decision**: A `pick` executor awaits an in-process `PickGate` (per run `asyncio.Future` with a 10-minute expiry) registered in the run registry; `POST /api/v1/runs/{runId}/pick` resolves it. While waiting the run releases its image concurrency slot and emits `pick.requested`; on resume it re-acquires through the 001 fair queue. Expiry picks the brand-default-preset candidate.
- **Rationale**: Single api replica (001, 002); restart recovery already fails runs; simplest reliable pause.
- **Alternatives**: `request_info` + `CosmosCheckpointStorage` (heavier, new resume path), ending the run and starting a second run for refine (double admission and credits, harder lineage).

## R3. Quota-aware N

- **Decision**: `plan.choose_n(profile.n_default, engine_caps, limiter_snapshot, credits_available)`: N = 4 if the engine's pacer can serve N drafts within the 3-minute draft deadline (`rpm * 3 >= N + 1`) and the reservation for N drafts plus the max plan fits available credits; else 2; else 1. The chosen N and reason are recorded on the run and in the estimate shown before start (the Studio recomputes on engine change).
- **Rationale**: Doc 20 risk "5 img/min vs n=4 pickers"; doc 19 lever "n=1 when constrained".
- **Alternatives**: Fixed N = 4 (stalls on quota), `n=4` in one API call (not supported by all engines; one request per candidate keeps per-candidate presets).

## R4. Render plan and masters

- **Decision**: One generation master per distinct generation ratio among selected generative channels, preferring a single 9:16 master (1088x1920) when any story channel is selected, else 4:5, else 1:1, with the product placed in the central safe zone so the Composer (009) derives other ratios by crop. Drafts N at `profile.draft_quality`, one final refine at `profile.final_quality`, refines up to the cap at final quality. The plan feeds `ImageService.estimate` for credits and IDR.
- **Rationale**: Doc 19 section 5.2 "one master, many crops"; 005 prices and executes plans.
- **Alternatives**: One generation per channel (3x cost), generating at export sizes (not multiple of 16 for some engines).

## R5. Image path by capability

- **Decision**: Mode B (doc 19 2.3) when `edit` and `mask`: canvas with the cutout at the planned box on neutral grey, mask protecting the product (2 px dilation), references 2..k. Mode C when `edit` without `mask`: references only (cutout first). Generate-only engines: scene prompt with reserved zones, product placed in code. Always composite-back afterwards. Refine loops reuse the same path with the new shot spec; the final refine uses the picked draft as first reference.
- **Rationale**: Doc 22 section 4.3 capability adaptation; constitution IV.
- **Alternatives**: Prefer the model's own product rendering when fidelity passes (doc 19 note) rejected by constitution IV.
- **Update 2026-10-04 (mask not honored)**: dev runs on `gpt-image-2` (22 candidates, 5 runs) showed the `edit_mask` path wired and used, but the engine repaints the whole frame and draws its own copy of the product (usually at the requested scale, often moved), so pasting at the planned box gave two products (PROD-02, MKT-SHP-04). The prompt now names the product mode: `masked` tells the engine the masked product area is reserved for the real product photo, to leave it untouched and draw no other copy, jar, bottle, pouch, box or package; `empty` (generate-only) asks for an empty spot; `reference` (edit with refs) asks for the product exactly once; style references get "light, palette, surfaces and grain only, do not copy any product". The final refine protects the picked draft's real composite box, not the planned one. Mask adherence stays unverified, so composite-back always runs the product search below (doc 20 technique 2 option b as the safety net); no extra image call.

## R6. Composite-back algorithm

- **Decision**: Pillow + NumPy: resize cutout to placement scale; alpha feather by Gaussian blur of the alpha (sigma to give 1 to 2 px ramp) with the inner eroded core kept at full opacity; keep the model's pixels under the product outside the eroded core so the contact shadow survives; for generate-only scenes add a code contact shadow (blurred ellipse 30 to 50% opacity along the shot spec light direction); Reinhard LAB mean and std transfer applied only to a 6 px edge ring, capped at a delta E of 6 to avoid recoloring the product. Record all parameters.
- **Rationale**: Doc 19 section 2.3, doc 20 technique 16; product core pixels must equal the original (test).
- **Alternatives**: Poisson blending (alters product pixels), full-product color transfer (violates fidelity).
- **Update 2026-10-04 (real product replaces the engine's product)**: (1) The cutout is trimmed to its alpha bbox (alpha above 8) once when references load, so the composite box is the tight product box that the Guardian (007 R5) and the Composer re-paste also use; the 003 cutouts carry a wide transparent border, and pasting the untrimmed cutout made the product smaller and offset inside its box. (2) The core counts alpha at or above 250 as opaque: rembg masks top out at 254, so the core was empty and the edge color match recolored the whole product (mean delta E about 4.4 even when aligned). (3) `place_product` searches the raw generation for the product: masked `TM_CCOEFF_NORMED` of the blurred cutout in Lab at 256 px, 14 scales from 45% to 180% of the planned height, width stretch 0.88 to 1.12, accept at 0.75; below that, parts of the cutout (four 60% corners and the center, for cutouts that also hold a prop) at 0.86. When found, the real cutout is pasted over the painted product at the cutout's own aspect (3% larger, grown from the product's base point, allowed to leave the frame at an edge), and the painted silhouette plus the paste area is inpainted (OpenCV Telea at 384 px) first, so no part of the engine's product shows; otherwise the planned box is used. The record adds `placementSource` (`planned` or `detected`), `detectScore` and `erasedPx`. Calibration on the 22 dev raws: right locations 0.83 to 0.96 (parts 0.89 to 0.98), wrong ones at most 0.65 (parts 0.73); about 0.3 to 0.9 s per candidate. Offline on the same raws: SLP-C09 0 of 22 pass (delta E median 18.4, SSIM 0.22) before, 22 of 22 (delta E median 0.6, SSIM 0.98) after; 19 of 22 show one product, the 3 rempeyek ones keep the engine's bag next to the pasted one because that cutout also holds a tray and loose crackers (003 segmentation leak, not found by the search; the vision PROD-02 check still flags it).

## R7. Shot spec validation and prompt rendering

- **Decision**: Pydantic model `ShotSpec` (contract `shot-spec.v1`) with enums for preset ids (from brand), camera angle vocab, lens set, time of day, negative space zones; validator checks context pack membership (settings, props, light from `context_pack_id.yaml`), negative list regex (snow, fireplace, maple, Scandinavian, European cafe, suburban lawn, Western storefront), person-name heuristics from the structured brief risks, text-request regex (sign, label text, lettering, caption), and that loop specs changed targeted fields. Prompt rendered by a fixed template (doc 20 2.1 order) plus the constant constraint suffix; the prompt hash is stored.
- **Rationale**: Constitution VII; doc 20 techniques 4, 5, 7, 11.
- **Alternatives**: Model writes the final prompt (free text reaches the engine).

## R8. G1 input gate implementation

- **Decision**: Replace the 001 default gate: concatenate free-text fields with field markers; call Content Safety `text:shieldPrompt` (user prompt) and `text:analyze` with blocklists `jr-id-terms` and `jr-brand-banned` (`haltOnBlocklistHit`), severity policy 0 pass, 2 or more block for input; a name check from a curated public-figure and competitor list (YAML) plus capitalized-name heuristics flagged to the rules hook; timeout 3 s, fail closed. Reason codes: `prompt_attack`, `harm_<category>`, `blocklist_<list>`, `real_person`, `competitor`. The rules pre-check hook (008) runs in the kind admission checks for claims, before G1 (see FR-008 order), so a known BLOCKER claim is refused with its rule id before any Content Safety call.
- **Rationale**: Doc 13 section 2 and 4; Bahasa not trained for harm models, so blocklists matter.
- **Alternatives**: LLM classifier for G1 (slower, costlier, not deterministic).

## R9. G3 middleware

- **Decision**: Agent Framework function middleware on every tool the agents can call (`library_lookup`, `brand_context`, `find_similar`), plus a direct wrapper for non-tool data injected into prompts (library verbalizations, brand-book passages): pydantic validation to typed JSON, then `text:shieldPrompt` with `documents` (max 5 docs, 10K chars total, chunked), then `<documents>` delimiters in the chat middleware. On `attackDetected`: drop payload, return `TOOL_OUTPUT_BLOCKED`, emit non-terminal `guardrail.blocked` (stage `G3`, reason `indirect_attack_dropped`), audit safety event.
- **Rationale**: Doc 13: agent-level tool-response guardrails do not apply to in-process agents.
- **Alternatives**: Move agents to Foundry Agent Service (preview controls, region and latency cost).

## R10. Agents, models and fallback

- **Decision**: `FoundryChatClient(project_endpoint, model=deployment, credential=DefaultAzureCredential())` for `chat` and `chat-fallback`; `default_options={"response_format": Model, "reasoning": {"effort": ...}}` with effort from settings (`CHAT_REASONING_EFFORT=xhigh`, `FALLBACK_REASONING_EFFORT=high`); startup guard rejects Sol effort above `high`, any `max`, any Astra deployment. Fallback on 429, 5xx or timeout (60 s per call) once to `chat-fallback`; invalid structured output gets one repair turn with the validation error. `degraded=true` recorded when fallback served.
- **Rationale**: Doc 22 section 2.1, 00 conventions.
- **Alternatives**: Foundry prompt agents per role (extra round trips, harder to test).

## R11. Copywriter checks

- **Decision**: Copy produced as `CopyPack` structured output per language with placeholder tokens `{harga}`, `{harga_promo}`, `{periode}`, `{no_registrasi}` only where brief data exists. Code checks: banned phrases (seed list from doc 20 section 3 EN and ID in `banned_phrases_copy.yaml`, replaced by the 008 pack when installed, plus brand `bannedTerms`), em dash U+2014 and en dash used as a dash, exclamation count, word count by the campaign profile limit, emoji count by register budget, at least 2 brief facts present (normalized substring match), sapaan consistency. One rewrite with the violations; then flagged. English derived from final Bahasa in a second call only when requested.
- **Rationale**: Doc 20 techniques 21 to 25; 004 register presets.
- **Alternatives**: LLM self-check only (non-deterministic).
- **Update 2026-10-04 (no platform names on the image)**: the headline and CTA are printed on every selected channel, and CH-012 (009 channel packs) blocks platform names a channel does not own, so a CTA "cek produknya di Shopee" made `wa_status_9x16` unexportable. The copywriter payload now carries `imageForbiddenNames` (the CH-012 lexicon minus names owned by every selected channel's platform, read from the channel catalog), and the code checks add `platform_name_on_image:<name>` for headline or CTA hits, which triggers the existing single rewrite. The caption may still name the platform.

## R12. Event mapping and envelope additions

- **Decision**: Executors `yield_output(Progress(...))` typed `WorkflowContext[Out, CampaignProgress]`; the run job maps each progress item to one frozen event type, appends via the 001 event writer (monotonic `seq`, Cosmos persist then fan-out). Eight additive types (see contracts). The terminal event reuses `run.succeeded` / `run.failed` / `run.cancelled` with `result` validated by `campaign-result.v1`. A stub-executor test asserts at least one event per node.
- **Rationale**: Doc 12 "silent progress loss" risk; 001 additive rule.
- **Alternatives**: Generic `run.progress` only (UI cannot render candidates, findings, loops without parsing params).

## R13. Replay

- **Decision**: Pin copies the source run's events (types, data, relative ms offsets) and result into one or more `campaign_replay` docs (chunked at 200 events per doc) in `runs` without TTL; candidate blobs referenced by the replay are retained (a `pinned` marker prevents 010 or lifecycle cleanup). A `campaign_replay` run kind re-emits the sequence with offsets scaled so total duration is at most 90 s, `run.accepted.kind = campaign_replay`, 0 credits, no hooks or model calls.
- **Rationale**: Synthesis section 8 fallback; events TTL 7 days.
- **Alternatives**: Video only (no live feel), re-reading expired events (impossible).

## R14. Reason chips and preset weights

- **Decision**: Per brand `preset_preference` doc: weights per preset initialized equal with the default preset boosted 1.5x; each chip applies a bounded multiplicative update (`ini_bagus` x1.15 on its preset, `terlalu_ai`, `warna_norak`, `kurang_lokal`, `terlalu_ramai` x0.9; `produknya_beda` and `teks_tidak_natural` do not change weights and are logged for 007 calibration); renormalize with a 10% floor. Rotation: default preset first, then weighted sampling without replacement.
- **Rationale**: Doc 20 technique 27 "simple bandit"; clarification Q5.
- **Alternatives**: Thompson sampling (overkill for a handful of signals per brand).

## R15. Timeline UI and reconnect

- **Decision**: Reuse `use-run-events.ts` (EventSource, Last-Event-ID, dedupe by `seq`); a renderer registry keyed by event type; seller layout is a single vertical timeline with a sticky step header and the contact sheet as a full-width strip; on desktop widths the same seller page is two-pane (timeline left, candidate and findings right). Findings with `region` draw outlined boxes with short notes (red-pen metaphor, solid 2px outline, no glow). After reload the hook replays from `seq` 0; on `410` the page loads the stored result summary.
- **Rationale**: Doc 20 section 5, doc 17 SSE, 001 hook.
- **Alternatives**: AG-UI protocol (extra dependency, custom progress UI simpler).

## R16. Channel packs seed

- **Decision**: Seed `config/channel_packs.yaml` with only the fields 006 needs (`channelId`, `labelKey`, `ratio`, `genRequest`, `safeZone`, `generationMode`, `version`) for: `shopee_main`, `shopee_gallery`, `tokopedia_main`, `tiktokshop_main`, `ig_feed_4x5`, `ig_story_9x16`, `wa_status_9x16`, `shopeefood_menu`, `gofood_menu`, `grabfood_menu`, values from doc 09; 009 extends the same file and schema additively.
- **Rationale**: Principle VIII; 009 not yet specified; avoid a second catalog.
- **Alternatives**: Hard-coded channels (violates III and VIII).

## R17. Golden set runner

- **Decision**: Operator script `scripts/golden_campaigns.py` runs the 20 UMKM golden briefs (must-refuse included) against `dev` submitting the pick for the first candidate itself, writes a JSON report (refused, outcome, loops, cost, latency, copy check results) for the brand health dashboard; not part of CI.
- **Rationale**: Constitution X quality bar; quota-safe.
- **Alternatives**: CI golden runs (quota and cost on every PR).
