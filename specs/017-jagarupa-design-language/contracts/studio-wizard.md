# UI Contract: Studio Wizard

Normative for US2. The request contract (CampaignBrief v1 through the `startCampaignRun` Server Action in `lib/actions/campaign/start.actions.ts`) is unchanged; this file only fixes how the existing fields are distributed across steps and how steps are navigated.

## 1. Steps and field ownership (`BRIEF_FIELD_STEP`)

| Step | URL | Label key (`studio.steps.*`) | en / id | Owns (existing form fields and sections) |
|---|---|---|---|---|
| 1 | `?step=1` | `product` | Product / Produk | product (SKU cluster) selection; "Foto baru" upload shortcut |
| 2 | `?step=2` | `promo` | Promo / Promo | goal; occasion; promo type; normal and promo prices; promo period; channels; "Pakai rencana" link |
| 3 | `?step=3` | `style` | Style / Gaya | style preset; "Opsi lain" sheet: details (facts, key message), claims, regulated and halal toggles, display options, style references, languages, image engine; pre-check panel; estimate; Create action |

Every field of the current `FormState` in `components/campaign/brief-form-umkm.tsx` MUST appear in exactly one row; `lib/campaign/brief-steps.ts` exports the mapping and a unit test asserts full coverage.

## 2. Navigation rules

1. Missing or invalid `step` (not 1, 2 or 3) resolves to 1.
2. Lanjut validates the current step's required fields; invalid fields block and are marked; valid moves with `router.push("?step=n+1", { scroll: false })`.
3. Kembali and browser back move to the previous step; state is kept in memory for the whole Studio visit.
4. A requested step `n` with any required field of steps `< n` missing resolves to `firstIncompleteStep(state)`.
5. Prefill (`fromRunId`, `revisionOf`, `styleRef`): initial step = `firstIncompleteStep(state)` or 3 when complete.
6. A client or server error on field `f` moves to `BRIEF_FIELD_STEP[f]`, focuses `f`, and sets the error state on that step in the stepper.
7. Step transitions slide 8 px over 200 ms with `ease-jr`; none under `prefers-reduced-motion`.

## 3. Defaults

- Channels: when no prefill sets channels and the campaign options offer both, preselect Shopee and WA Status.
- Preset: the brand default preset.
- All other defaults unchanged from the current form.

## 4. Create action

Sticky at the bottom of step 3 (48 px on mobile). Disabled exactly when the current form disables submit (estimate missing or stale, BLOCKER findings, unconfirmed MAJOR findings, submission pending). The pre-check verdict and credit estimate render directly above it.

## 5. Parity guarantee

For any `FormState` and prefill, `buildBrief` in `lib/campaign/brief-payload.ts` MUST return a value deep-equal to the pre-refactor `buildBrief`; recorded fixtures live in `lib/campaign/__fixtures__/brief-payloads.json`.
