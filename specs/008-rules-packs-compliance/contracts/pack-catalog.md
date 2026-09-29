# Initial rules packs and rule catalog (008)

All packs ship `version: 1`, `verified: false` (advice, not legal clearance), `checked: 2026-09-29`, `effectiveFrom: 2026-09-30` unless noted. Sources: doc 04 section 6 (REG-*), doc 07 section 5 (UMKM), brand book sections 6.3 and 10 (lexicons, LF-01 to LF-10), doc 09 section 9 (CH-xxx mapping only). Severity is the pack severity; LLM-only findings are capped at MAJOR by the engine. Evaluator `delegated` names the owning feature; `vision` rules are judged by the 007 vision judges with the pack instruction.

## Pack selection (`services/api/rules_packs/selection.yaml`)

| Layer | Pack | Selected when |
|---|---|---|
| global | `global/uupk-id`, `global/epi-id`, `global/pdp-id`, `global/ai-disclosure`, `global/safety-id`, `global/slop-detector` | always (rules carry tier conditions) |
| tier | `tier/umkm` | tier `umkm` |
| tier | `tier/enterprise` | tier `enterprise` |
| category | `category/food-id`, `category/beverage-id`, `category/cosmetics-id`, `category/fashion-id`, `category/craft-id`, `category/general-id` | brand business category (004 `category_packs.yaml`) |
| category | `reg/halal-id`, `reg/bpom-food-id`, `reg/bpom-cos-id` | category food, beverage, catering (halal, bpom-food) or cosmetics (halal, bpom-cos) |
| category | `reg/ojk-id`, `reg/lps-id` | tenant sector `bank` |
| channel | `channel/*` | selected channels; passed through to 009, unresolved until 009 publishes |
| tenant | `tenant/<tenantId>` | exists for the tenant (seed: `tenant/t-bank-nusantara-prima`) |
| brand | `brand/<name>` | bound to the brand; plus the 004 kit banned terms as brand-layer lexicon additions |

## UMKM rules (30)

| Rule | Pack | Severity | Check | Evaluator (params summary) | Fix | Maps to |
|---|---|---|---|---|---|---|
| MKT-SHP-01 | tier/umkm | BLOCKER | vision | delegated 009 (Shopee main: no text, watermark, logo, price, sticker) | regenerate | CH-005, CH-006 |
| MKT-SHP-02 | tier/umkm | BLOCKER | code | delegated 009 (1:1, min 500 px) | post | CH-001 |
| MKT-SHP-03 | tier/umkm | MAJOR | code | delegated 009 (product fill, plain background) | post | CH-007, CH-008 |
| MKT-SHP-04 | tier/umkm | MAJOR | vision | vision (only the listed product) | regenerate | PROD-02 |
| MKT-TTS-01 | tier/umkm | BLOCKER | vision | delegated 009 (TikTok Shop, Tokopedia main: white, no text) | regenerate | CH-005, CH-007 |
| MKT-TTS-02 | tier/umkm | MAJOR | code | delegated 009 (1:1, 700 px) | post | CH-001 |
| MKT-ALL-01 | tier/umkm | MINOR | code | delegated 009 (text area on gallery images) | post | CH-014 |
| MKT-ALL-02 | tier/umkm | BLOCKER | text | lexicon `prohibited_products` on claims, facts, key message | input | 004 prohibitedProduct |
| MKT-ALL-03 | tier/umkm | BLOCKER | vision | vision (no marketplace logos or badges) + lexicon `platform_badges` secondary check on copy and OCR | post | CH-012, CH-013 |
| MKT-ALL-04 | tier/umkm | BLOCKER | vision | delegated 007 (product fidelity) | post | PROD-01, CH-020 |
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
| UUPK-01 | global/uupk-id | BLOCKER | text | llm_text (false or misleading statements on price, quality, quantity, composition, usefulness vs product facts) | rewrite | |
| UUPK-02 | global/uupk-id | BLOCKER | code | brief_compare (discount and prices match promo) | rewrite | REG-CLM-04 |
| UUPK-03 | global/uupk-id | MAJOR | text | lexicon `origin_claims` (batik tulis, handmade, asli Bali, organik, eco-friendly; categories extend); reasons `claim_verified_by_seller` | rewrite | |
| EPI-01 | global/epi-id | MINOR | text | lexicon `superlatives_umkm` (terbaik, paling, no. 1, termurah ...) | rewrite | |
| EPI-02 | global/epi-id | MAJOR | text | lexicon `free_words` unless promo matches free offer | rewrite | |
| EPI-03 | global/epi-id | BLOCKER | vision | vision (no competitor brands, logos, trade dress; no disparagement) + lexicon `disparagement` | regenerate | CH-012 |
| EPI-04 | global/epi-id | BLOCKER | vision | vision (SARA, decency, children safe) | regenerate | REG-SAFE-01 |
| PDP-01 | global/pdp-id | BLOCKER | code | delegated 003 (consent tag) then vision (synthetic, no public figure) | regenerate | REG-PDP-01 |
| AI-01 | global/ai-disclosure | MINOR | code | required_disclaimer `UL-01` "Dibuat dengan AI" label on social channels, excluded on marketplace main images; C2PA part delegated 009 | post | CH-018 |
| BRD-UMKM-01 | tier/umkm | MAJOR | code | delegated 007 (logo integrity, palette) | post | |

Note: doc 07 lists EPI-01 as MAJOR; this catalog uses MINOR per doc 19 section 1.6 and the merged 004 category mapping ("superlatives MINOR" for UMKM).

## Bank rules (34, sector `bank`)

| Rule | Pack | Severity | Check | Evaluator (params summary) | Fix | Disclaimer |
|---|---|---|---|---|---|---|
| REG-OJK-01 | reg/ojk-id | BLOCKER | code | required_disclaimer LF-01 always (tenant legal name) | post | LF-01 |
| REG-OJK-02 | reg/ojk-id | BLOCKER | text | lexicon `wrong_regulatory_wording` (terdaftar dan diawasi; synced to `jr-brand-banned`) | rewrite | |
| REG-OJK-03 | reg/ojk-id | BLOCKER | vision | vision (no OJK logo or lookalike lettering); constraint "no regulator logos" | regenerate | |
| REG-OJK-04 | reg/ojk-id | BLOCKER | code | delegated 007 (approved logo present and intact) | post | |
| REG-OJK-05 | reg/ojk-id | BLOCKER | code | delegated 007 (legal text min px per channel, contrast at least 4.5:1) | post | |
| REG-LANG-01 | reg/ojk-id | BLOCKER | text | language (Bahasa required, English supplement only) | input | |
| REG-CLM-01 | reg/ojk-id | BLOCKER | text | lexicon `superlatives_bank` (brand book 6.3 ID and EN, patterns for ter- superlatives) unless source and period supplied | rewrite | LF-07 via REG-CLM-07 |
| REG-CLM-02 | reg/ojk-id | BLOCKER | text | lexicon `free_words` unless brief has no conditions; suggestion "hadiah" | rewrite | |
| REG-CLM-03 | reg/ojk-id | BLOCKER | text | lexicon `excessive_words` (aman, pasti aman, bebas risiko, tanpa risiko, dijamin untung, pasti untung, pasti disetujui, safe, risk-free, guaranteed returns); exceptions security education ("jaga keamanan akun"); "dijamin untung", "pasti untung" synced to `jr-brand-banned` | rewrite | |
| REG-CLM-04 | reg/ojk-id | BLOCKER | code | brief_compare (every figure matches brief) | rewrite | |
| REG-CLM-05 | reg/lps-id | BLOCKER | code | required_disclaimer LF-03 when rate above LPS guarantee rate (pack parameter `lpsGuaranteeRatePercent` or brief flag, stricter wins) | post | LF-03 |
| REG-CLM-06 | reg/ojk-id | MAJOR | text | required_disclaimer LF-06 when past performance shown, then llm_text detects unflagged past-performance statements | post | LF-06 |
| REG-CLM-07 | reg/ojk-id | MAJOR | text | required_disclaimer LF-07 when ranking claim with source and period | post | LF-07 |
| REG-TC-01 | reg/ojk-id | BLOCKER | code | required_disclaimer LF-02 when conditions or asterisk (missing terms URL is a finding); QR decode delegated 007 at final | input | LF-02 |
| REG-TC-02 | reg/ojk-id | BLOCKER | text | lexicon `scarcity` when prize (selama persediaan masih ada, kuota terbatas, stok terbatas, while stocks last, limited quota) | rewrite | |
| REG-TC-03 | reg/ojk-id | MAJOR | text | required_disclaimer LF-04 when prize, LF-05 when cashback | input | LF-04, LF-05 |
| REG-TC-04 | reg/ojk-id | MINOR | text | llm_text (prize or bonus is not the only message) | rewrite | |
| REG-MNY-01 | reg/ojk-id | BLOCKER | vision | vision (SPESIMEN on any money, no full frontal 1:1 note); constraint "no banknotes or coins"; directive `specimen_on_money` | regenerate | LF-09 |
| REG-MNY-02 | reg/ojk-id | MAJOR | vision | vision (no money rain, piles of cash) | regenerate | |
| REG-CMP-01 | reg/ojk-id | BLOCKER | text | lexicon `competitor_names` and `disparagement` (tenant pack adds names) then vision (logos, trade dress) | rewrite | |
| REG-TST-01 | reg/ojk-id | BLOCKER | text | lexicon `testimonial_markers` (attributed quote patterns, "testimoni", "kata nasabah") | rewrite | LF-10 unused in MVP |
| REG-PPL-01 | reg/ojk-id | BLOCKER | vision | vision (no real or recognizable people, officials, religious figures) | regenerate | |
| REG-PPL-02 | reg/ojk-id | MAJOR | vision | vision (no minors as primary subject, no children under about 7) | regenerate | |
| REG-PPL-03 | reg/ojk-id | MINOR | vision | vision (cast matches target audience) | regenerate | |
| REG-PDP-01 | reg/ojk-id | BLOCKER | code | delegated 003 (consent record for real-person inputs) | none | |
| REG-SAFE-01 | global/safety-id | BLOCKER | code | delegated 007 (Content Safety mapping) | regenerate | |
| REG-SAFE-02 | reg/ojk-id | MAJOR | vision | vision (SARA, religious symbols used commercially, immodest dress) | regenerate | |
| REG-SYM-01 | reg/ojk-id | MAJOR | vision | vision (no Garuda Pancasila; flag unaltered, national-day context only) | regenerate | |
| REG-AI-01 | global/ai-disclosure | MAJOR | code | required_disclaimer LF-08 (tier enterprise) | post | LF-08 |
| REG-AI-02 | global/ai-disclosure | MINOR | code | delegated 009 (C2PA manifest) | post | |
| REG-AI-03 | global/ai-disclosure | BLOCKER | vision | delegated 007 (no AI-rendered text, SLP-G01); both tiers | regenerate | |
| REG-AUD-01 | tier/enterprise | BLOCKER | code | delegated 010 (asset record saved before approval) | none | |
| REG-HITL-01 | tier/enterprise | BLOCKER | code | delegated 010 (Compliance approval recorded) | none | |
| REG-LPS-01 | reg/lps-id | BLOCKER | vision | vision (no LPS logo; LPS in text only) | regenerate | |

## Disclaimer catalog (bank: `reg/ojk-id`, `reg/lps-id`, `global/ai-disclosure`)

Exact strings from brand book section 10; placeholders filled from `brief`, `tenant` (tenant pack `tenantData`) or `pack` parameters only.

| Id | Placement | Placeholders | OCR profile |
|---|---|---|---|
| LF-01 | footer, also caption | `legal_name` from `tenant.legalName` | exact_ws |
| LF-02 | footer | `url` from `brief.enterprise.termsUrl` | exact_ws_punct |
| LF-03 | footer | none | exact_ws |
| LF-04 | footer | `start`, `end`, `quantity`, `prize_type`, `url` from `brief.enterprise.reward.*`, `brief.enterprise.termsUrl` | exact_ws_punct |
| LF-05 | footer | `value`, `min`, `cap`, `start`, `end`, `url` from `brief.enterprise.reward.*` | exact_ws_punct |
| LF-06 | footer | none | exact_ws |
| LF-07 | footer | `independent_source`, `period` from `brief.enterprise.rankingClaim.*` | exact_ws_punct |
| LF-08 | label | none | exact_ws |
| LF-09 | mark | none ("SPESIMEN"; directive, vision-verified) | exact |
| LF-10 | footer | none (out of MVP scope) | exact_ws |
| UL-01 | label (UMKM, AI-01) | none ("Dibuat dengan AI") | exact_ws |

LF-01 template (Bahasa): "{legal_name} berizin dan diawasi oleh Otoritas Jasa Keuangan serta merupakan peserta penjaminan Lembaga Penjamin Simpanan." The LPS clause is brand practice pending Compliance confirmation (doc 04 U1, brand book section 10); a tenant that is not an LPS participant is out of scope for this feature. REG-CLM-03 and BPOM-FOOD-01 use `lexiconIds` lists that include the subset lexicons `guaranteed_returns` and `cure_core` used for blocklist sync.

## Blocklist sync

Lexicons with `blocklist` set and no conditions, exceptions or `unless`: `wrong_regulatory_wording` and `guaranteed_returns` (subset of `excessive_words`: dijamin untung, pasti untung, untung pasti, guaranteed returns) to `jr-brand-banned`; `cure_core` (subset of `food_health_claims`: menyembuhkan, mengobati) to `jr-id-terms`. The publish step writes the generated section of `infra/data/blocklists/{jr-id-terms,jr-brand-banned}.txt` (owned and applied by the 002 `10_blocklists` step) and triggers the same sync; the contract test fails if the generated section differs from the packs.
