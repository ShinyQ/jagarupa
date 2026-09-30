# Contracts: 012 Enterprise Brand Book, Foundry IQ and Rubric Editor

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` tree checked by CI on every pull request without Azure. Everything is flat (no `anyOf`, `oneOf`, `allOf`) and carries no tenant ids in api responses.

| File | Repo location | CI check |
|---|---|---|
| [openapi.brandbook.yaml](openapi.brandbook.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff; flat lint |
| [ask-request.v1.schema.json](ask-request.v1.schema.json), [ask-event.v1.schema.json](ask-event.v1.schema.json), [examples/ask-events.example.json](examples/ask-events.example.json) | `contracts/brandbook/` | examples validate; every SSE event emitted by the api test harness validates; BFF route file exists and uses `responseMode: "stream"` |
| [knowledge-registry.v1.schema.json](knowledge-registry.v1.schema.json), [examples/knowledge-registry.nusantara-prima.json](examples/knowledge-registry.nusantara-prima.json) | `contracts/brandbook/` | example validates; name patterns match 00-conventions; provisioning output validates |
| [brand-book-version.v1.schema.json](brand-book-version.v1.schema.json) | `contracts/brandbook/` | pydantic round-trip |
| [enterprise-profile.v1.schema.json](enterprise-profile.v1.schema.json), [enterprise-brand-version.v1.schema.json](enterprise-brand-version.v1.schema.json), [enterprise-brand-draft.v1.schema.json](enterprise-brand-draft.v1.schema.json), [sub-brand-overlay.v1.schema.json](sub-brand-overlay.v1.schema.json) | `contracts/brand/` | seed profile, version and overlay validate; resolved Nusantara Prima brand validates `resolved-brand.v1`; seeded rubric equals brand book section 12 plus `tier`, `template`, `source` fields; 004 contract test dispatches `brand_kit_version` docs on `source` |
| [brand-context.v1.schema.json](brand-context.v1.schema.json) | `contracts/campaign/` | 006 BrandContext test with an enterprise fixture |
| [rubric.v1.patch.json](rubric.v1.patch.json) | merged into `contracts/brand/rubric.v1.schema.json` | 004 examples still validate; enterprise fixture sets `source` everywhere |
| [run-event.brandbook.patch.json](run-event.brandbook.patch.json) | merged into `contracts/events/run-event.v1.schema.json` and `examples/` | 001 event schema test |
| [guardian-gate-catalog.patch.json](guardian-gate-catalog.patch.json) | merged into `services/api/config/guardian_gates.yaml` | 007 catalog test resolves `BRD-*` gates; exact ids win over patterns |
| [brand-rules-md.md](brand-rules-md.md) | parser `services/api/app/brandbook/rules_md.py` | grammar tests on the seed file and invalid fixtures |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Documentation-only patch: `contracts/brand/brand-kit-version.v1.schema.json` `source` description gains "brand_book_pdf documents are validated by enterprise-brand-version.v1".

Internal service functions (stable signatures):

- `KnowledgeRegistry.get(ctx) -> Registry` (raises `KNOWLEDGE_NOT_READY` for callers that need `ready`).
- `BrandBookRetrieval.retrieve(ctx, query: str, effort: Literal["low","minimal"], *, pinned_version: int | None) -> RetrievalResult` (passages with citations, dropped count, fallback).
- `EnterpriseBrandKnowledge.resolve(ctx, sku_cluster_id, brief) -> BrandContext` and `.refine_lookup(ctx, run_id, criterion_id, loop) -> list[Passage]` (006 hook).
- `UmkmPlaybookKnowledge.resolve(ctx, brief) -> BrandContext` (006 hook for UMKM, playbook passages only).
- `BrandService.resolve(ctx, *, brand_id: str | None = None, version: int | None = None) -> ResolvedBrand` (004 signature extended with optional `brand_id`; merges sub-brand overlays).
- `BrandEditor.{create_draft, save_draft, submit, approve, reject, rollback, diff}` in `services/api/app/brandbook/editor/`.
