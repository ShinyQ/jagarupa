# AI Integration

Last updated: 2026-09-30 (feature 005 image engine layer)

> The inherited template chat runtime was removed by feature 001. Text model calls exist in 003 (verbalizer) and 004 (kit synthesis); Agent Framework campaign workflows arrive with feature 006. This page covers the image engine layer from feature 005 (`specs/005-image-engine-providers`).

## Image engine layer (`services/api/app/images/`)

`ImageService` is the only entry point for image generation. Later features (006 campaign engine, 009 composer) build a `RenderPlan` for admission and an `ImageOp` per operation, then call `render()`. No feature calls a provider adapter directly.

```python
# admission (RunService does this for kinds with produces_images = True)
block, image_credits = images.admit(ctx, requested_engine, allow_fallback, render_plan)
# execution
result = await images.render(ctx, RenderRun(run_id, emit, cancelled, image=run.image,
                                             reserved_image_credits=...), ImageOp(...))
# result: generation_id, engine_id, working_ref, raw_ref, safety, provenance (image-provenance.v1),
#         capabilities, dropped_references, fallback_from, credits, cost_usd
```

| Concern | Where | Rule |
| --- | --- | --- |
| Engines | `config/image_engines.yaml` | 002 ids `gpt-image-2` (Standar, default), `gpt-image-2.5-flare` (Cepat), `flux-2-pro` (Gaya alternatif), `mai-image-2.6-flash` (Eksperimental, preview), optional `flux-1-kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`. Model-name aliases from 002 app settings (`FLUX.2-pro`) are normalized. |
| Offering | `catalog.py` | `IMAGE_MODELS_ALLOWED_UMKM` (`*` = every enabled engine) x preview gate x parity not hidden; availability from `IMAGE_MODELS_ENABLED` and `IMAGE_RATE_LIMITS_RPM` (0 = `no_quota`). Unknown ids fail at startup. |
| Adapters | `providers/aoai.py`, `bfl.py`, `mai.py` | Keyless (Entra token for `https://cognitiveservices.azure.com/.default`); endpoints and deployments from `IMAGE_ENDPOINTS` and `IMAGE_DEPLOYMENTS` (JSON maps). BFL and MAI request details live in `requestStyle` so the day-0 spike only edits YAML. |
| Safety | `providers/safe.py`, `safety.py`, `app/guardrails/image_safety.py` | The registry wraps every adapter in `SafeProvider`. Engines with `builtinFilter` `no` or `unverified` (FLUX, MAI) get a prompt screen (blocklists `jr-id-terms`, `jr-brand-banned`) and Content Safety on every partial and final image before storage. Severity 0 pass, 2 `needs_review`, 4+ discard. One safer retry per run, then `guardrail.blocked` G4. Fail closed. |
| Quality | `platform.yaml images` | Draft `low`, refine and final `medium`, never `high` (`IMAGE_QUALITY_CEILING`). |
| Sizing | `sizing.py` | `multiple_of_16` (channel `gen_request` first), `fixed`, `pixel_budget`; exact-target working copy by center crop or LANCZOS scale; upscale above 15% flagged `soft`. |
| Pacing | `limiter.py` | Per engine: token bucket plus 60 s start log, concurrency 2, weighted-fair waiters across tenants, `status.waiting_quota {resource: engineId}`, 429 pause with retry hint, lowered pace after 3 throttles in 2 min. |
| Fallback | `fallback.py` | Only with `IMAGE_AUTO_FALLBACK` and the run's consent; next engine along `IMAGE_MODEL_FALLBACK_ORDER` that is allowed, selectable, capable and fits the remaining reservation; sticky; `image.engine_switched`. Otherwise wait up to 180 s, then `IMAGE_QUOTA_EXHAUSTED` with refund. |
| Cost | `pricing.py`, `config/image_pricing.yaml` | IDR estimate from the typical plan (expected refines 0.5), credits from the maximum plan (iteration cap 2), credits per quality x engine multiplier; parity prices override seeds. |
| Records | `repository.py`, `usage.py`, `storage.py`, `provenance.py` | `image_generation` docs in `runs`, `image_usage` in `usage_ledger`, raw and fitted images in `raw-generations/<tenant>/runs/<run>/`, C2PA presence probe, IPTC `trainedAlgorithmicMedia` XMP on working copies. |
| Telemetry | `telemetry.py` | `jr.image.generate|edit|wait|store` spans with whitelisted `image.*`, `gen_ai.usage.*`, `jagarupa.*` attributes; prompts, base64 and signed URLs are redacted. |

Run kind `image_probe` ("Coba mesin") renders one draft from a fixed scene (`config/image_probe_scenes.yaml`) through the full path. The operator parity harness is `scripts/engine_parity.py`; the burst check is `scripts/engine_burst.py`.
