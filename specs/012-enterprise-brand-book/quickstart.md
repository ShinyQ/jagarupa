# Quickstart: Enterprise Brand Book, Foundry IQ and Rubric Editor

Validation guide for 012 against the real `dev` environment (no mock mode). Contracts: [contracts/](contracts/). Data: [data-model.md](data-model.md). Decisions: [research.md](research.md).

## Prerequisites

- `dev` provisioned by 002 with 001 to 011 merged; operator signed in with `az login` holding the 002 operator roles (Search Service Contributor, Search Index Data Contributor, Foundry Project Manager, role assignment rights on the storage account).
- Spike S4 executed (cross-region `kb-model` from Search, KB MCP connection reachable from the project); outcome recorded in `docs/research/technical/18-risks-and-spikes.md`.
- Local: `bun install`, `cd services/api && uv sync`.

## A. PR checks (no Azure)

```bash
cd services/api
uv run pytest tests/contract/test_brandbook_contracts.py tests/contract/test_openapi_snapshot.py \
  tests/brandbook tests/tenancy/test_brandbook_tenancy.py -q
cd ../.. && bun run lint && bun run typecheck && bun run test:contracts
```

Expected: all 012 schemas and examples validate and are flat; the OpenAPI snapshot contains the 22 paths; the seed rubric equals brand book section 12; lock and loosening tables pass; `brand-rules.md` grammar tests pass; the cross-tenant suite reports 0 leaks (US4, SC-006); i18n parity passes.

## B. Provision knowledge for the bank demo tenant (US8, FR-002, FR-058)

```bash
azd hooks run postprovision   # or: uv run python infra/hooks/postprovision.d/60_enterprise_knowledge.py --tenant t-bank-nusantara-prima
uv run python -m scripts.seed_enterprise_brandbook --tenant t-bank-nusantara-prima
```

Expected: registry `kr-t-bank-nusantara-prima` is `ready` with `ks-brandbooks`, `kb-brand`, `jr-kb-brand-mcp`, `jr-brand-agent` and `agentModel` recorded; the Search identity holds Blob Data Reader on `ent-t-bank-nusantara-prima` only; activation run ends `active` with probe 6/6 (SC-001). Rerun both commands: no changes (SC-010).

## C. Brand book manager (US1)

1. Sign in to the console as the bank demo Admin, open "Brand Book": active version 1, status `ready`, "Kualitas basis pengetahuan 6/6".
2. Upload `infra/data/brandbooks/nusantara-prima/nusantara-prima.brand-book.pdf` and `brand-rules.md` as version 2; accept the residency disclosure; validation reaches `ready_to_activate`.
3. Activate; follow `brandbook.activate.*` steps and `brandbook.index_progress` events; version 2 becomes `active`, version 1 `superseded` (SC-002 timing).
4. Upload `tests/fixtures/brandbook/encrypted.pdf` and `brand-rules.duplicate-id.md`: both rejected with `BRANDBOOK_FILE_INVALID` and `BRANDBOOK_RULES_INVALID`.
5. Click "Indeks ulang" twice: the second within 10 minutes returns `BRANDBOOK_REINDEX_TOO_SOON`.
6. Sign in as Marketing: the page is read-only.

## D. Brand Knowledge in a run (US2)

Start one enterprise campaign run from the Studio (Tabungan Prima Muda, Instagram feed). This is the quota-safe single image run of the session. Check the timeline and run documents:

- `brand_knowledge.context` event with `status: ok`, `citations >= 5`, `brandBookVersion: 2`, `mode: enterprise_kb`.
- `bctx-<runId>` holds passages with `ruleIds` such as `BRD-LOGO-02` and `BRD-COL-01`; no passage source outside the v2 files.
- On refine loops only `brand_knowledge.lookup` events (effort `minimal`, at most 3 per loop).
- Composed footers equal the 008 LF strings (SC-009).
- Run `uv run python -m scripts.brand_knowledge_check --tenant t-bank-nusantara-prima --brief tests/fixtures/brandbook/brief.prima-muda.json` (Brand Knowledge hook only, no image call) twice within 24 hours: the second prints status `reused`.

## E. "Tanya brand book" (US3)

In the console panel ask the 6 probe questions from [examples/knowledge-registry.nusantara-prima.json](contracts/examples/knowledge-registry.nusantara-prima.json) plus the 3 out-of-scope questions in `services/api/tests/fixtures/brandbook/out_of_scope.json`.

Expected: first text within 8 s at the median; at least 5 of 6 cite the expected rule id; out-of-scope answers say the brand book does not cover them; the footer shows the model (`chat` or `kb-model`). Then run the live check:

```bash
uv run python -m scripts.brandbook_live_check --tenant t-bank-nusantara-prima
```

It repeats the probes, forces one direct-mode answer (operator-only header), verifies no Ask text is stored (Cosmos and App Insights custom dimensions scan, SC-011) and sweeps the registry (each knowledge source container and folder, each agent's KB tool target).

## F. Rubric editor (US5)

1. Admin: open "Rubrik Guardian", set `logo_integrity` 20 and `imagery_style` 10, add gate `BRD-LOGO-03` (vision), add banned term "bunga super", enable an optional pack; save; classification `tightening`; submit: published as a new version.
2. Try weight 45, pass 75, removing `REG-OJK-01`: each refused with the codes in [error-codes.md](contracts/error-codes.md).
3. Lower pass from 85 to 82: submit goes to `awaiting_approval`; the same Admin cannot approve (`BRAND_SELF_APPROVAL`); sign in as the Sari demo persona (Compliance) and approve.
4. Open the diff between the last two versions; roll back one version; confirm audit entries in the 010 audit view.

## G. Sub-brand and co-brand (US6, US7)

1. Create "Prima Muda" (seeded in B, or create `prima-muda-2` for the check); set `sapaan: kamu`, accent `hijau_pandan`; try lowering pass below the parent: `SUBBRAND_TIGHTEN_ONLY`.
2. `GET /api/v1/brands/{subBrandId}/versions/1` through the console detail view: overlay only; the Studio brief lists the sub-brand.
3. Co-brand: set partner mark 90%: `COBRAND_RANGE`; set 50%: tightening, published.

## H. Cross-tenant live check (US4)

`uv run pytest -m live tests/tenancy/test_brandbook_tenancy_live.py` with the bank demo tenant, the UMKM demo tenant and the test enterprise tenant `t-bank-uji` (provisioned by `--tenant t-bank-uji`): 0 leaks, UMKM refused with `TIER_NOT_ALLOWED`.
