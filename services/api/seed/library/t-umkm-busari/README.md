# Demo starter library: Bu Sari (`t-umkm-busari`)

Seeded by `uv run python -m scripts.seed_demo_library` through the normal ingest path
(batch declare, file upload, `library_ingest` run with `reason: seed`).

Rules (constitution XI, FR-055):

- Only fictional, consented photos. No real customers, no real staff faces without a signed release.
- About 20 phone photos plus a logo: 4 products (with 2 near-duplicate shots), one deliberately
  blurry shot, packaging, store front, one staff photo with consent preset `granted`.
- List every file in `manifest.json` as `{"file": "sambal-1.jpg", "slot": "photo", "consent": null}`.
- Keep each file under 10 MB and at most 2048 px on the long edge.

How the files are made (all fictional, generated on dev):

- `shotlist.yaml` lists the 22 photos (id, file, kind, category hint, consent, size, prompt, reference).
- `uv run python -m scripts.generate_demo_photos` renders them on `gpt-image-2`: heroes first, then
  every variant as an edit with its hero as reference so packaging and labels match. Each output goes
  through the Content Safety image check and is saved as a stripped JPEG (quality 88, long edge 1536).
  Options: `--only id1,id2`, `--skip-existing`, `--dry-run`, `--repost`, `--sheet-only`, `--review-dir`.
- `uv run python -m scripts.make_demo_logo` typesets `logo.png` (Baloo 2, no model call).
- Both scripts rewrite `manifest.json`.
