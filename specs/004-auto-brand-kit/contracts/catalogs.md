# Catalogs and configuration contracts (004)

Versioned data files read by the api (`services/api/config/brand/*.yaml`). Changing values needs no code change (constitution III). Each file carries `version: <int>`; the version is recorded in `brand_kit_version.meta.catalogVersions`. Labels are i18n keys (`brand.*`), never literal copy.

## Font whitelist (`fonts.yaml`, OFL, bundled)

| Family | Weights | Class | Typical fit |
|---|---|---|---|
| Plus Jakarta Sans | 400, 500, 700, 800 | geometric_sans | modern, general |
| Poppins | 400, 600, 700 | geometric_sans | food, fashion |
| Inter | 400, 600 | humanist_sans | legal role default |
| Nunito | 400, 600, 700 | rounded | food, household, body |
| Montserrat | 400, 600, 700 | geometric_sans | fashion, craft |
| Baloo 2 | 600, 700, 800 | rounded | snacks, playful headlines |
| Lora | 400, 600 | serif | batik, craft body |
| Playfair Display | 600, 700 | serif | premium fashion headlines |
| DM Serif Display | 400 | serif | cosmetics headlines |
| Caveat | 600, 700 | handwritten | accents only, never body or legal |

Rules: `legal` is always Inter 400 or the body family at >= 400; Caveat only as headline alternate; exactly 3 pairings offered.

## Style presets (`style_presets.yaml`)

| Id | Look | Default LUT base | Category fit |
|---|---|---|---|
| `pagi_di_warung` | honest morning warung, 50 mm, 45 degrees, window light | `warm_natural` | food, beverage, katering (default) |
| `flatlay_pasar` | market flat lay, top down, overcast | `neutral_muted` | food, craft |
| `teras_golden_hour` | terrace lifestyle, golden hour backlight | `warm_lifted` | beverage, fashion, household |
| `hp_jujur` | authentic phone photo, minimal grade, visible noise | `minimal` | all (always included, "paling natural") |
| `kertas_polos` | clean catalog on seamless paper in a brand color | `brand_paper` | all |
| `etalase_toko` | shop shelf or display case, eye level, mixed light | `neutral_muted` | cosmetics, household, craft |
| `kain_batik_alas` | product on folded batik or woven cloth, soft daylight | `warm_natural` | fashion_batik, kerajinan |

LUT recipe fields and bounds: see `brand-kit-version.v1.schema.json` `$defs/profile.stylePresets.lut`. The model returns bounded deltas (`kit-synthesis.v1`), code clamps and composes the final recipe.

## Register presets (`registers.yaml`)

| Id | Sapaan | Emoji max | Notes |
|---|---|---|---|
| `santai_umkm` | kak or kamu | 2 | UMKM default; particles "ya", "kok", "nih"; light code mixing |
| `formal_baku` | Anda | 0 | baku; offered to sellers who prefer formal (renamed from `formal_bank` by the 2026-09-30 descope) |
| `gaul_muda` | kamu | 3 | sets `tone.reviewFlag = true` |

All registers: at most 1 exclamation mark, 0 em dashes, caption under 60 words, at least 2 concrete facts per caption (checked later by 006).

## Category mapping (`category_packs.yaml`)

| Category | Extra hard gates | Banned groups | Rules pack refs |
|---|---|---|---|
| `makanan_olahan`, `katering` | `BPOM-FOOD-01` | superlatives MINOR, health BLOCKER | `category/food-id@1`, `reg/halal-id@1`, `reg/bpom-food-id@1` |
| `minuman` | `BPOM-FOOD-01` | superlatives MINOR, health BLOCKER | `category/beverage-id@1`, `reg/halal-id@1`, `reg/bpom-food-id@1` |
| `kosmetik` | `BPOM-COS-01` | superlatives MINOR, cosmetic-medical BLOCKER | `category/cosmetics-id@1`, `reg/halal-id@1`, `reg/bpom-cos-id@1` |
| `fashion_batik` | none | superlatives MINOR, origin claims MAJOR | `category/fashion-id@1` |
| `kerajinan` | none | superlatives MINOR, origin claims MAJOR | `category/craft-id@1` |
| `rumah_tangga`, `lainnya` | none | superlatives MINOR | `category/general-id@1` |

Always: `global/uupk-id@1`, `global/epi-id@1`, `global/pdp-id@1`, `global/ai-disclosure@1`, `global/slop-detector@1` (no tier pack; resolution order global > category > tenant > brand). Channels: `shopee` and `tokopedia_tiktokshop` to `channel/marketplace-id@1`; `instagram` and `facebook` to `channel/meta@1`; `whatsapp` to `channel/whatsapp@1`; `food_delivery` to `channel/food-delivery-id@1`. All refs `resolved: false` until 008 publishes the pack. Prohibited categories (alcohol, tobacco, weapons, drugs, medical) are not in the list; `photo-analysis.prohibitedProduct != none` blocks the run (`guardrail.blocked`, stage G5, reason `category_prohibited`).

## UMKM rubric template (`rubric_templates/umkm-default.v1.yaml`)

Section 12 shape with: pass 75, `min_criterion_ratio` 0.6, `max_loops` 2, `on_exhaustion: return_best_with_notes`, order code, text, vision; weights product_fidelity 25, logo_integrity 10, color_palette 10, typography_legibility 10, imagery_style 20, copy_and_tone 10, composition_channel_fit 15; hard gates `PROD-01`, `PROD-02`, `HAL-01`, `REG-SAFE-01`, `REG-AI-03`, `CH-MAIN-01` plus category gates; forbidden `neon_green #39FF14 dE 20 1%`, `neon_magenta #FF00FF dE 20 1%`; output schema loop `0..2`. Instance example: [examples/brand-kit-version.umkm.json](examples/brand-kit-version.umkm.json).

## Regulated formats (`regulated.yaml`, UNVERIFIED, advice not legal clearance)

| Item | Accepted input | Normalized |
|---|---|---|
| PIRT | `P-IRT No. 213320101234526`, `PIRT 213320101234526`, `213320101234526` | 15 digits |
| BPOM MD / ML | `BPOM RI MD 123456789012`, `ML 123456789012` | prefix + 12 digits |
| BPOM NA | `NA18191200123` | `NA` + 11 digits |
| Halal certificate | SIHALAL style `ID` + 13 to 17 digits; legacy MUI numbers accepted with warning `regulated.legacy_mui` | as entered, uppercased |
| Expiry | date after today | ISO date |

Reminder window 30 days (`expiring`).

## Logo retake tips (`tips.yaml`)

`brandkit.tip.logo_front_light` ("Foto logo dari depan, cahaya terang"), `brandkit.tip.logo_closer`, `brandkit.tip.logo_no_screenshot`, `brandkit.tip.logo_plain_background`.

## Banned phrases (`banned_phrases.yaml`)

Doc 20 section 3 `banned_phrases.en` and `.id` lists verbatim (severity MAJOR, group `slop`), plus the rubric template groups above. Seller voice samples exempt a phrase from the `slop` group only.
