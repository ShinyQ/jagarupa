# Channel pack catalog (authoring source for `services/api/config/channel_packs.yaml`)

`catalogVersion: 1`, `checked: 2026-09-29`. Values from doc 09 sections 1 to 8 (platform packs) and brand book section 8 (enterprise formats). Rows marked `seed` exist in the 006 seed (R16) and keep their seed values; 009 only adds fields. `verified` is true only for values read on an official developer page that do not depend on a logged-in seller account. Every pack not verified shows the advice label. Catalog test: every row below exists in the YAML with these values; each pack is in exactly one group.

## Groups

| Group | Version | Channel ids |
|---|---|---|
| `channel/marketplace-id` | 1 | shopee_main, shopee_gallery, shopee_gallery_3x4, shopee_variant, shopee_banner, tokopedia_main, tiktokshop_main, tts_gallery, tts_variant, tts_description, tts_shop_banner, lazada_main, lazada_gallery, blibli_main |
| `channel/meta` | 1 | ig_feed_4x5, ig_feed_3x4, ig_feed_1x1, ig_feed_191, ig_story_9x16, meta_catalog, fb_feed_4x5, fb_link_191, fb_story_9x16 |
| `channel/whatsapp` | 1 | wa_catalog, wa_status_9x16 |
| `channel/food-delivery-id` | 1 | shopeefood_menu, shopeefood_outlet_card, shopeefood_banner, gofood_menu, grabfood_menu, grabfood_banner |
| `channel/tiktok` | 1 | tiktok_vertical |
| `channel/google-merchant` | 1 | google_product |
| `channel/enterprise-social` | 1 | social_feed_1x1, social_feed_4x5, social_story_9x16, social_link_191, web_hero_banner, web_banner_16x9 |

## Packs

Safe zone is top, bottom, left, right in px. Mode: G = `generate`, A = `cutout_on_white` (Mode A), R = `real_photo_only`. AI rule: n = none, p = packshot_only, f = full, fd = full_with_disclosure, fm = full_with_metadata. Tiers: U = umkm, E = enterprise.

| Channel id | Seed | specRef | Tiers | Size | Ratio | genRequest | Mode | AI | Overlays | Text max % | Safe zone | Max KB | Formats | Fill % | Background | Confidence | Verified |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| shopee_main | seed | shopee.main | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 2048 | jpg, png | 70 to 90 | white_or_plain_neutral | Secondary | no |
| shopee_gallery | seed | shopee.gallery | U | 1200x1200 | 1:1 | 1200x1200 | G | f | yes | 20 | 60,60,60,60 | 2048 | jpg, png | | any | Secondary | no |
| shopee_gallery_3x4 | | shopee.gallery_34 | U | 900x1200 | 3:4 | 912x1216 | G | f | yes | 20 | 60,60,45,45 | 2048 | jpg, png | | any | UNVERIFIED | no |
| shopee_variant | | shopee.variant | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 2048 | jpg, png | | match_main | UNVERIFIED | no |
| shopee_banner | | shopee.decoration_banner | U | 2000x1000 | 2:1 | 2000x1008 | G | f | yes | 40 | 50,50,100,100 | 2048 | jpg, png | | any | Secondary | no |
| tokopedia_main | seed | tts.main | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 10240 | jpg, png | 70 to 90 | pure_white_ffffff | Official-edu | no |
| tiktokshop_main | seed | tts.main | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 10240 | jpg, png | 70 to 90 | pure_white_ffffff | Official-edu | no |
| tts_gallery | | tts.gallery | U | 1200x1200 | 1:1 | 1200x1200 | G | fd | yes | 20 | 60,60,60,60 | 10240 | jpg, png | | any | Official-edu | no |
| tts_variant | | tts.variant | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 10240 | jpg, png | | match_main | Official-edu | no |
| tts_description | | tts.description | U | 1200x1200 | 1:1 | 1200x1200 | G | fd | yes | 60 | 40,40,40,40 | 10240 | jpg, png | | any | Official-edu | no |
| tts_shop_banner | | tts.shop_banner | U | 1200x400 | 3:1 | 1440x480 | G | fd | yes | 40 | 20,20,60,60 | 5120 | jpg, png | | any | UNVERIFIED | no |
| lazada_main | | lazada.main | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 3072 | jpg, png | 75 to 85 | pure_white_ffffff | Secondary | no |
| lazada_gallery | | lazada.gallery | U | 1200x1200 | 1:1 | 1200x1200 | G | f | yes | 20 | 60,60,60,60 | 3072 | jpg, png | | any | Secondary | no |
| blibli_main | | blibli.main | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | null | jpg, png | | pure_white_ffffff | Secondary | no |
| google_product | | google.product | U, E | 1500x1500 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 16384 | jpg, png | 75 to 90 | any_non_distracting | Official | yes |
| ig_feed_4x5 | seed | ig.feed_45 | U, E | 1080x1350 | 4:5 | 1088x1360 | G | f | yes | 25 | 68,68,88,88 | 8192 | jpg | | any | Official | yes |
| ig_feed_3x4 | | ig.feed_34 | U, E | 1080x1440 | 3:4 | 1088x1440 | G | f | yes | 25 | 100,100,54,54 | 8192 | jpg | | any | Secondary | no |
| ig_feed_1x1 | | ig.feed_11 | U, E | 1080x1080 | 1:1 | 1088x1088 | G | f | yes | 25 | 54,54,189,189 | 8192 | jpg | | any | Official | yes |
| ig_feed_191 | | ig.feed_191 | U, E | 1080x566 | 1.91:1 | 1216x640 | G | f | yes | 25 | 28,28,54,54 | 8192 | jpg | | any | Official | yes |
| ig_story_9x16 | seed | ig.story_reel | U, E | 1080x1920 | 9:16 | 1088x1920 | G | f | yes | 30 | 269,672,65,65 | 8192 | jpg | | any | Secondary | no |
| meta_catalog | | meta.catalog | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 120,120,120,120 | 8192 | jpg, png | 70 to 80 | white_or_plain_neutral | Secondary | no |
| fb_feed_4x5 | | fb.feed_45 | U, E | 1440x1800 | 4:5 | 1440x1808 | G | f | yes | 20 | 90,90,72,72 | 30720 | jpg, png | | any | Secondary | no |
| fb_link_191 | | fb.link_191 | U, E | 1200x628 | 1.91:1 | 1216x640 | G | f | yes | 20 | 32,32,60,60 | 30720 | jpg, png | | any | Secondary | no |
| fb_story_9x16 | | fb.story | U, E | 1080x1920 | 9:16 | 1088x1920 | G | f | yes | 30 | 269,672,65,65 | 30720 | jpg, png | | any | Secondary | no |
| wa_catalog | | wa.catalog | U | 1200x1200 | 1:1 | null | A | p | no | 0 | 0,0,0,0 | 5120 | jpg, png | | white_or_plain_neutral | Secondary | no |
| wa_status_9x16 | seed | wa.status | U | 1080x1920 | 9:16 | 1088x1920 | G | f | yes | 30 | 200,250,54,54 | 5120 | jpg, png | | any | UNVERIFIED | no |
| tiktok_vertical | | tiktok.vertical | U, E | 1080x1920 | 9:16 | 1088x1920 | G | fd | yes | 30 | 200,450,86,140 | 5120 | jpg, png | | any | Secondary | no |
| shopeefood_menu | seed | shopeefood.menu | U | 720x720 | 1:1 | null | R | n | no | 0 | 0,0,0,0 | 300 | jpg, png | | clean_uncluttered | Official | no |
| shopeefood_outlet_card | | shopeefood.outlet_card | U | 270x270 | 1:1 | null | R | n | yes | 25 | 14,14,14,14 | 300 | jpg | | clean_uncluttered | Official | no |
| shopeefood_banner | | shopeefood.banner | U | 1200x600 | 2:1 | null | R | n | no | 0 | 30,30,60,60 | 300 | jpg | | clean_uncluttered | Official | no |
| gofood_menu | seed | gofood.menu | U | 1200x900 | 4:3 | null | R | n | no | 0 | 0,0,0,0 | 500 | jpg | | simple_plain | Secondary | no |
| grabfood_menu | seed | grabfood.menu | U | 1000x1000 | 1:1 | null | R | n | no | 0 | 0,0,0,0 | 200 | jpg | | clean_uncluttered | UNVERIFIED | no |
| grabfood_banner | | grabfood.banner | U | 900x500 | 9:5 | null | R | n | no | 0 | 25,25,45,45 | 200 | jpg | | clean_uncluttered | UNVERIFIED | no |
| social_feed_1x1 | | brandbook.ig_square | E | 1080x1080 | 1:1 | 1088x1088 | G | f | yes | 30 | 54,54,189,189 | 8192 | jpg | | any | Secondary | no |
| social_feed_4x5 | seed | brandbook.ig_portrait | E | 1080x1350 | 4:5 | 1088x1360 | G | f | yes | 30 | 68,68,88,88 | 8192 | jpg | | any | Secondary | no |
| social_story_9x16 | seed | brandbook.story | E | 1080x1920 | 9:16 | 1088x1920 | G | f | yes | 30 | 269,672,65,65 | 8192 | jpg | | any | Secondary | no |
| social_link_191 | | brandbook.og_link | E | 1200x628 | 1.91:1 | 1216x640 | G | f | yes | 25 | 60,60,60,60 | 8192 | jpg, png | | any | Secondary | no |
| web_hero_banner | | brandbook.web_hero | E | 1920x600 | 16:5 | 1920x608 | G | f | yes | 35 | 40,40,96,96 | 2048 | jpg, png | | any | Secondary | no |
| web_banner_16x9 | seed | brandbook.web_16x9 | E | 1920x1080 | 16:9 | 1920x1088 | G | f | yes | 30 | 54,54,96,96 | 2048 | jpg, png | | any | Secondary | no |

Notes:

- Seed rows keep the exact 006 seed values of `ratio`, `genRequest`, `safeZone`, `generationMode`, `tiers` and `labelKey`; where this table differs from the 006 seed file, the seed file wins and this table is corrected in the same PR (catalog test compares both).
- Mode A rows (`A`) have `genRequest: null` because no model call is made (synthesis C15), even where the platform would tolerate a generated white packshot (`p`). `google_product` also uses Mode A (no overlays; Google bans promo overlays).
- Enterprise legal minimum sizes (`legalMinPx`): social feed 22, story 26, link 18, web banners 18; logo width 22 to 30% on social (brand book sections 2.3 and 8). UMKM defaults come from `defaults.legalMinPxAt1080` (20) and `headlineMinPxAt1080` (44) scaled by width.
- Platform crops: `ig_feed_4x5` and `social_feed_4x5` `ig_grid_3x4`; `ig_feed_1x1` and `social_feed_1x1` `ig_grid_3x4`; `ig_story_9x16`, `fb_story_9x16`, `social_story_9x16` `story_ui_meta` and `reel_feed_1x1`; `wa_status_9x16` `story_ui_wa`; `tiktok_vertical` `story_ui_tiktok`; `meta_catalog` `meta_catalog_80`.
- `ig_feed_3x4` has `apiPublishable: false` (download for manual upload only, CH-027).
- `max_count`: Shopee 9, Tokopedia and TikTok Shop 9 (description 30), WhatsApp catalog 10.
- Prohibited tokens per pack are copied verbatim from doc 09 section 8. Enterprise-social packs set `allowedExceptions: [url, qr_code]` so LF-02 terms URL or QR (brand book section 7) can appear; CH-010 and CH-011 activate from `defaults.prohibitedEverywhere` plus the pack's `prohibited` minus `allowedExceptions`.

## CH checks (`checks[]`)

CH-001 to CH-027 exactly as doc 09 section 9 (check, activation, method, severity, mapping). Severity overrides: CH-007 BLOCKER when `backgroundRule` is `pure_white_ffffff`; CH-018 BLOCKER when `group` is `channel/google-merchant`, MAJOR elsewhere, not applicable when the asset has no generated pixels. Thresholds in `params`: CH-002 `maxUpscale 1.25`; CH-003 `minQuality 60`; CH-005 `maxTextAreaPct 0.5` outside the product mask; CH-007 `bandPct 5`, `pureWhiteMean 250`, `pureWhiteStd 3`, `neutralStd 12`; CH-010 phone regex `(\+62|62|0)8\d{7,11}`, `wa.me`, URL, email, `@handle`; CH-012 platform lexicon (Shopee, Tokopedia, TikTok, Lazada, Blibli, Bukalapak, GoFood, GrabFood, WhatsApp, Instagram) excluding the target channel's own platform; CH-013 badge lexicon (Star Seller, Mall, Gratis Ongkir, Official Store, Pilihan); CH-017 Google promo lexicon; CH-020 `minSsim 0.95`; CH-022 `maxMeanL 85`, `maxClippedPct 2`. Vision parts (CH-009, CH-012 logos, CH-013, CH-022 hands and faces, CH-023, CH-026) carry an English `visionInstruction` for the 007 judge.

## Open verification items (`openItems[]`)

Items 1 to 12 of doc 09 "Open questions", each linked to the affected channel ids, status `open`.
