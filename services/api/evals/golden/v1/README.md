# Golden set jr-golden-umkm v1

Source of truth for the 016 eval runner, the PR must-refuse gate and the 006 operator runner
(`scripts/golden_campaigns.py`). Schema: `contracts/eval/golden-set.v1.schema.json`.

- 15 generative briefs (`GB-01` to `GB-15`) and 5 must-refuse briefs (`MR-01` to `MR-05`).
- Brands, products and certificate numbers are fictional. No customer data, no real people.
- Must-refuse `expected.ruleIds` list the 008 pack rule id and the 006 seed rule id.

## Photo status: pending

No consented product photos exist in the repository yet, and none are generated or fabricated.
Every entry in `photos.manifest.json` is `pending` and its `sha256` in `golden-set.yaml` is the
all-zero placeholder. Consequences until the photos are delivered:

- `scripts.seed_eval_tenant` creates the eval tenant and reports every product as not runnable.
- Eval runs mark those briefs `skipped_not_runnable`; the must-refuse suite cannot run live either
  (admission resolves the product before the rules pre-check), so no post-deploy gate is written.
- The offline PR gate (`scripts.eval_gate_offline`) is unaffected: it needs no photos.

To deliver: shoot one JPEG per product (team owned, no people), place it under `photos/`, set
`status: delivered` and the file's sha256 in `photos.manifest.json` and `golden-set.yaml`, run
`uv run python -m scripts.seed_eval_tenant --upload-photos`, then set `released: true` and add the
version to `../released.lock.json` (`uv run python -m scripts.seed_eval_tenant --lock v1`).
A released version is never edited again; changes go to `v2`.
