# Demo starter library: Bu Sari (`t-umkm-busari`)

Seeded by `uv run python -m scripts.seed_demo_library` through the normal ingest path
(batch declare, file upload, `library_ingest` run with `reason: seed`).

Rules (constitution XI, FR-055):

- Only fictional, consented photos. No real customers, no real staff faces without a signed release.
- About 20 phone photos plus a logo: 4 products (with 2 near-duplicate shots), one deliberately
  blurry shot, packaging, store front, one staff photo with consent preset `granted`.
- List every file in `manifest.json` as `{"file": "sambal-1.jpg", "slot": "photo", "consent": null}`.
- Keep each file under 10 MB and at most 2048 px on the long edge.
