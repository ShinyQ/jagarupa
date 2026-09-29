# Contracts: 005 Image Engine Providers

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. `image-provenance.v1` and `ImageService` signatures are consumed by 006, 009 and 012: changes are additive within v1.

| File | Repo location | CI check |
|---|---|---|
| [image-capabilities.v1.schema.json](image-capabilities.v1.schema.json) + [examples/capabilities.*.json](examples) | `contracts/images/` | every adapter in the registry: `capabilities().model_dump()` validates; examples validate; flat lint |
| [image-generation.v1.schema.json](image-generation.v1.schema.json) + [examples/image-generation.flux.json](examples/image-generation.flux.json) | `contracts/images/` | repository round-trip validates; flat lint |
| [image-provenance.v1.schema.json](image-provenance.v1.schema.json) | `contracts/images/` | provenance of every generation fixture validates |
| [engine-parity-report.v1.schema.json](engine-parity-report.v1.schema.json) + [examples/engine-parity-report.json](examples/engine-parity-report.json) | `contracts/images/` | example and `config/image_parity.yaml` source report validate |
| [run-event.images.patch.json](run-event.images.patch.json) + [examples/image.*.json](examples) | merged into `contracts/events/run-event.v1.schema.json` and `contracts/events/examples/` | 001 event schema test |
| [openapi.images.yaml](openapi.images.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Rules (inherited from 001): no tenant ids in request bodies, queries, paths, events or responses; paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only; probe progress through the existing runs SSE route). No MCP tool in this feature.

Internal service functions (stable signatures for later features):

- `ImageService.resolve_engine(ctx, requested: str | None, allow_fallback: bool | None) -> EngineChoice` (admission; raises `ENGINE_NOT_ALLOWED` / `ENGINE_UNAVAILABLE`).
- `ImageService.estimate(ctx, plan: RenderPlan, engine_id: str | None = None) -> list[CostEstimate]`.
- `ImageService.render(ctx, run, op: ImageOp, emit) -> ImageResult` (planning, quality, pacing, retries, fallback, safety, storage, usage, events, telemetry).
- `ImageService.capabilities(engine_id) -> ImageCapabilities`.
- `images.sizing.plan(caps, target, gen_request=None) -> SizePlan` and `images.sizing.fit(image, plan) -> Image`.
