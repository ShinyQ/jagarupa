# Contracts: 004 Auto Brand Kit

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure. `rubric.v1` and `resolved-brand.v1` are shared with 012 (enterprise brand books) and consumed by 006, 008 and 011: changes are additive within v1.

| File | Repo location | CI check |
|---|---|---|
| [brand-kit-version.v1.schema.json](brand-kit-version.v1.schema.json) | `contracts/brand/brand-kit-version.v1.schema.json` | example validates; pydantic round-trip; flat lint (no `anyOf`, `oneOf`, `allOf`) |
| [rubric.v1.schema.json](rubric.v1.schema.json) | `contracts/brand/rubric.v1.schema.json` | UMKM instance and enterprise fixture validate; weights sum 100 test; flat lint |
| [resolved-brand.v1.schema.json](resolved-brand.v1.schema.json) | `contracts/brand/resolved-brand.v1.schema.json` | example validates; `BrandService.resolve` output validates in the api contract test |
| [photo-analysis.v1.schema.json](photo-analysis.v1.schema.json), [kit-synthesis.v1.schema.json](kit-synthesis.v1.schema.json) | `contracts/brand/` | strict structured-output compatibility (every property required or nullable, `additionalProperties: false`); enum parity with `config/brand/*.yaml`; flat lint |
| [run-event.brandkit.patch.json](run-event.brandkit.patch.json) + [examples/brandkit.section_ready.json](examples/brandkit.section_ready.json) | merged into `contracts/events/run-event.v1.schema.json` and `contracts/events/examples/` | 001 event schema test |
| [openapi.brand.yaml](openapi.brand.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |
| [catalogs.md](catalogs.md) | `services/api/config/brand/*.yaml` + `messages/*.json` | enum parity with schemas; i18n parity for `brand.*` labels |

Rules (inherited from 001): no tenant ids in request bodies, queries, paths, events or responses; paths are api paths behind the web tier; no new BFF Route Handler (Server Actions only; kit progress through the existing runs SSE route). No MCP tool in this feature (011 will wrap resolve).

Internal service functions (stable signatures for later features):

- `BrandService.resolve(ctx: TenantContext, *, version: int | None = None) -> ResolvedBrand | None` (None means `BRAND_KIT_NONE`).
- `BrandService.product_regulated(ctx, sku_cluster_id: str) -> ProductRegulated` (halal status and registrations for one product).
- `color.ciede2000(lab1, lab2) -> float`, `color.wcag_contrast(hex1, hex2) -> float`, `lut.apply(image, recipe) -> Image` in `services/api/app/brand/` (shared with the Guardian and Composer in 006).
