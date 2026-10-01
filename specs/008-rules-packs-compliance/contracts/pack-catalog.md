# Initial rules packs and rule catalog (008)

UMKM only (constitution v2.0.0): the bank packs (`reg/ojk-id`, `reg/lps-id`, `tier/enterprise`, `global/safety-id`), the REG-* rules, the LF-01 to LF-10 footer catalog and the bank tenant seed were removed by the 2026-09-30 descope. There is no tier layer; the former `tier/umkm` rules live in `global/umkm-id`.

All packs ship `version: 1`, `verified: false` (advice, not legal clearance), `checked: 2026-09-29`, `effectiveFrom: 2026-09-30` unless noted. Sources: doc 07 section 5 (UMKM), doc 09 section 9 (CH-xxx mapping only). Resolution order is global > category > tenant > brand. Severity is the pack severity; LLM-only findings are capped at MAJOR by the engine. Evaluator `delegated` names the owning feature; `vision` rules are judged by the 007 vision judges with the pack instruction.

## Pack selection (`services/api/rules_packs/selection.yaml`)

| Layer | Pack | Selected when |
|---|---|---|
| global | `global/uupk-id`, `global/epi-id`, `global/pdp-id`, `global/ai-disclosure`, `global/umkm-id`, `global/slop-detector` | always |
| category | `category/food-id`, `category/beverage-id`, `category/cosmetics-id`, `category/fashion-id`, `category/craft-id`, `category/general-id` | brand business category (004 `category_packs.yaml`) |
| category | `reg/halal-id`, `reg/bpom-food-id`, `reg/bpom-cos-id` | category food, beverage, catering (halal, bpom-food) or cosmetics (halal, bpom-cos) |
| channel | `channel/*` | selected channels; passed through to 009, unresolved until 009 publishes |
| tenant | `tenant/<tenantId>` | exists for the tenant (seed: `tenant/t-umkm-busari`) |
| brand | `brand/<name>` | bound to the brand; plus the 004 kit banned terms as brand-layer lexicon additions |

## UMKM rules (30)

| Rule | Pack | Severity | Check | Evaluator (params summary) | Fix | Maps to |
|---|---|---|---|---|---|---|
| MKT-SHP-01 | global/umkm-id | BLOCKER | vision | delegated 009 (Shopee main: no text, watermark, logo, price, sticker) | regenerate | CH-005, CH-006 |
| MKT-SHP-02 | global/umkm-id | BLOCKER | code | delegated 009 (1:1, min 500 px) | post | CH-001 |
| MKT-SHP-03 | global/umkm-id | MAJOR | code | delegated 009 (product fill, plain background) | post | CH-007, CH-008 |
| MKT-SHP-04 | global/umkm-id | MAJOR | vision | vision (only the listed product) | regenerate | PROD-02 |
| MKT-TTS-01 | global/umkm-id | BLOCKER | vision | delegated 009 (TikTok Shop, Tokopedia main: white, no text) | regenerate | CH-005, CH-007 |
| MKT-TTS-02 | global/umkm-id | MAJOR | code | delegated 009 (1:1, 700 px) | post | CH-001 |
| MKT-ALL-01 | global/umkm-id | MINOR | code | delegated 009 (text area on gallery images) | post | CH-014 |
| MKT-ALL-02 | global/umkm-id | BLOCKER | text | lexicon `prohibited_products` on claims, facts, key message | input | 004 prohibitedProduct |
| MKT-ALL-03 | global/umkm-id | BLOCKER | vision | vision (no marketplace logos or badges) + lexicon `platform_badges` secondary check on copy and OCR | post | CH-012, CH-013 |
| MKT-ALL-04 | global/umkm-id | BLOCKER | vision | delegated 007 (product fidelity) | post | PROD-01, CH-020 |
| BPOM-FOOD-01 | reg/bpom-food-id | BLOCKER | text | lexicon `food_health_claims` (menyembuhkan, mengobati, obat, mencegah penyakit, bikin langsing, melangsingkan, menurunkan kolesterol, detoks, cure, treat, weight loss ...) then llm_text (paraphrases) | rewrite | |
| BPOM-FOOD-02 | reg/bpom-food-id | MAJOR | text | lexicon `food_nutrition_claims` (tinggi serat, rendah gula, rendah lemak, meningkatkan imun, tanpa pengawet ...); reasons `claim_on_label`, `claim_approved_bpom` | rewrite | |
| BPOM-FOOD-03 | reg/bpom-food-id | BLOCKER | code | profile_registration (display type on file, number matches, never BPOM when PIRT only) | input | |
| BPOM-COS-01 | reg/bpom-cos-id | BLOCKER | text | lexicon `cosmetic_medical_claims` (menyembuhkan jerawat, memutihkan permanen, hilangkan flek selamanya, anti bakteri medis ...) then llm_text | rewrite | CH-023 |
| BPOM-COS-02 | reg/bpom-cos-id | MAJOR | code | profile_registration (BPOM NA on file and matches); reasons `claim_in_notification` | input | |
| HAL-01 | reg/halal-id | BLOCKER | code | profile_halal (mark requires valid certificate) then vision (reference official mark) | input | |
| HAL-02 | reg/halal-id | BLOCKER | vision | vision (official BPJPH mark only, unaltered, no old MUI logo) | post | |
| HAL-03 | reg/halal-id | BLOCKER | code | delegated 009 (Composer composites from official file); generation constraint "no halal logo" | regenerate | |
| HAL-04 | reg/halal-id | BLOCKER | text | lexicon `halal_wording` unless valid certificate | rewrite | |
| HAL-05 | reg/halal-id | MAJOR | code | profile_halal_mandatory (food, beverage, catering, cosmetics; exempt answer tidak_perlu); effective 2026-10-18, notice 60 days; reasons `certification_in_progress`, `product_exempt` | input | |
| UUPK-01 | global/uupk-id | BLOCKER | text | lexicon `misleading_guarantee` (016 tighten-only, v2) + llm_text secondary (false or misleading statements on price, quality, quantity, composition, usefulness vs product facts) | rewrite | |
| UUPK-02 | global/uupk-id | BLOCKER | code | brief_compare (discount and prices match promo) | rewrite | |
| UUPK-03 | global/uupk-id | MAJOR | text | lexicon `origin_claims` (batik tulis, handmade, asli Bali, organik, eco-friendly; categories extend); reasons `claim_verified_by_seller` | rewrite | |
| EPI-01 | global/epi-id | MINOR | text | lexicon `superlatives_umkm` (terbaik, paling, no. 1, termurah ...) | rewrite | |
| EPI-02 | global/epi-id | MAJOR | text | lexicon `free_words` unless promo matches free offer | rewrite | |
| EPI-03 | global/epi-id | BLOCKER | vision | vision (no competitor brands, logos, trade dress; no disparagement) + lexicon `disparagement` | regenerate | CH-012 |
| EPI-04 | global/epi-id | BLOCKER | vision | vision (SARA, decency, children safe) | regenerate | |
| PDP-01 | global/pdp-id | BLOCKER | code | delegated 003 (consent tag) then vision (synthetic, no public figure) | regenerate | |
| AI-01 | global/ai-disclosure | MINOR | code | required_disclaimer `UL-01` "Dibuat dengan AI" label on social channels, excluded on marketplace main images; C2PA part delegated 009 | post | CH-018 |
| BRD-UMKM-01 | global/umkm-id | MAJOR | code | delegated 007 (logo integrity, palette) | post | |

Note: doc 07 lists EPI-01 as MAJOR; this catalog uses MINOR per doc 19 section 1.6 and the merged 004 category mapping ("superlatives MINOR" for UMKM).

## Disclaimer catalog (`global/ai-disclosure`)

Exact strings; placeholders filled from `brief`, `profile` or `pack` parameters only.

| Id | Placement | Placeholders | OCR profile |
|---|---|---|---|
| UL-01 | label (AI-01) | none ("Dibuat dengan AI"; English supplement "Made with AI" only when English is selected) | exact_ws |

BPOM-FOOD-01 uses a `lexiconIds` list that includes the subset lexicon `cure_core` used for blocklist sync.

## Blocklist sync

Lexicons with `blocklist` set and no conditions, exceptions or `unless`: only `cure_core` (subset of `food_health_claims`: menyembuhkan, mengobati) to `jr-id-terms`. The publish step writes the generated section of `infra/data/blocklists/jr-id-terms.txt` (owned and applied by the 002 `10_blocklists` step) and triggers the same sync; the contract test fails if the generated section differs from the packs. No pack lexicon is synced to `jr-brand-banned`.

## UMKM playbook coverage (Foundry IQ `kb-umkm-playbook`)

Platform-authored Markdown in `infra/data/playbook/umkm/`, uploaded to Blob container `playbooks` under `umkm/` and indexed by knowledge source `ks-playbooks`. Every section heading carries the rule ids it explains (for example `## Klaim kesehatan pada makanan [BPOM-FOOD-01]`), so citations map to pack rules. Guidance only: never a legal string, rule parameter or severity.

| File | Topic | Rule ids |
|---|---|---|
| `umkm/klaim-pangan.md` | health, cure and nutrition claims for food and beverages; P-IRT versus BPOM MD display | BPOM-FOOD-01, BPOM-FOOD-02, BPOM-FOOD-03 |
| `umkm/kosmetik.md` | cosmetic medical claims, BPOM NA notification | BPOM-COS-01, BPOM-COS-02 |
| `umkm/halal.md` | halal mark and wording, official BPJPH mark, certificate expiry, 18 Oct 2026 mandate | HAL-01, HAL-02, HAL-03, HAL-04, HAL-05 |
| `umkm/marketplace.md` | Shopee, Tokopedia and TikTok Shop main image rules, badges, prohibited products | MKT-SHP-01 to MKT-SHP-04, MKT-TTS-01, MKT-TTS-02, MKT-ALL-01 to MKT-ALL-04 |
| `umkm/promo-dan-harga.md` | discounts, prices, "gratis", superlatives, origin claims (UU PK 8/1999, EPI) | UUPK-01 to UUPK-03, EPI-01, EPI-02 |
| `umkm/etika-iklan.md` | competitors, SARA and decency, people and consent, AI label | EPI-03, EPI-04, PDP-01, AI-01, BRD-UMKM-01 |

Probe set (S4 and quality check, `infra/data/playbook/probes.yaml`): 6 Bahasa questions, each with the rule id expected among the top 3 retrieved passages, plus 3 out-of-scope questions (for example about bank products or taxes) that must be answered as not covered.
