# Contracts: 003 Smart Asset Library

Frozen before implementation (constitution XIII). Implementation copies them into the repo-level `contracts/` directory checked by CI on every pull request without Azure.

| File | Repo location | CI check |
|---|---|---|
| [library-asset.v1.schema.json](library-asset.v1.schema.json) | `contracts/library/library-asset.v1.schema.json` | examples validate; flat-schema lint (no `anyOf`, `oneOf`, `allOf`); pydantic model round-trip (`tests/contract/test_library_asset_schema.py`) |
| [verbalization.v1.schema.json](verbalization.v1.schema.json) | `contracts/library/verbalization.v1.schema.json` | flat lint; enum parity with the category list and tip catalog |
| [run-event.library.patch.json](run-event.library.patch.json) + [examples/](examples) | merged into `contracts/events/run-event.v1.schema.json`, examples into `contracts/events/examples/` | 001 event schema test validates the new examples |
| [openapi.library.yaml](openapi.library.yaml) | surface of `contracts/openapi/api.snapshot.json` | 001 snapshot diff |
| [assets-idx.library-fields.json](assets-idx.library-fields.json) | merged into `infra/data/search/assets-idx.json` | field contract test (`tests/contract/test_index_fields.py`): names, types, dims, forbidden fields absent |
| [retake-tips.md](retake-tips.md) | `services/api/config/library.yaml` + `messages/*.json` | i18n parity for `library.tip.*` |
| [error-codes.md](error-codes.md) | `services/api/app/core/errors.py` + `messages/*.json` | i18n parity for `errors.*` |

Rules (inherited from 001): no tenant ids in request bodies, queries or events; paths are api paths behind the web tier; the only new BFF Route Handler is the file `PUT` (streamed upload with progress). Everything else is called from Server Actions. Internal service function for later features: `LibraryService.find_similar(ctx, *, asset_id: str | None, text: str | None, categories: list[str] | None, composition_eligible: bool, limit: int = 12) -> list[LibraryAssetSummary]` (stable signature; 011 wraps it as `find_similar_assets`).
