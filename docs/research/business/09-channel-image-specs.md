# 09: Channel Image Specs (marketplaces, social, food delivery, Google)

Scope: exact image specs and content rules for every channel a JagaRupa (formerly BrandForge) UMKM seller publishes to, turned into (1) a generation plan for `gpt-image-2` plus Pillow composition, (2) a machine-readable rules pack for the Composer and `validate_channel_spec`, and (3) Brand Guardian channel checks (CH-xxx). Builds on the marketplace rules in [07-umkm-segment.md](07-umkm-segment.md) section 5 and the channel pack in [../technical/19-auto-brand-kit-and-umkm-flow.md](../technical/19-auto-brand-kit-and-umkm-flow.md) section 3; this doc supersedes the numbers there where they differ. Slop rules stay in [../technical/20-anti-ai-slop.md](../technical/20-anti-ai-slop.md).

Research date: **2026-09-29** (all values checked that day). Confidence tags:

- **[Official]** read today on an official policy, help or developer page.
- **[Official-edu]** read today on an official seller education page (guidance, may be phrased as a recommendation).
- **[Secondary]** from agencies, tool vendors or media; the official page exists but is login- or JS-gated, or no official page was found.
- **[UNVERIFIED]** conflicting or single weak source, or our estimate. Must be confirmed in a logged-in Seller Centre before production.

## TL;DR

- **Tokopedia rules = TikTok Shop rules.** Both run on one integrated Seller Center; the official product guide says max 9 images, 1:1, min 600x600 px, max 10 MB [Official-edu, S1]. No QR codes, phone numbers, social accounts or links anywhere in a listing [Official, S2].
- **Shopee is the weakest-sourced big channel**: the Seller Education Hub is JS-gated, so 1:1, min 500x500, max 2 MB, 9 images, white/neutral cover, no watermark/text on cover are [Secondary] (consistent across sources).
- **Google Merchant Center** is the strictest and best documented: no promo text, logos, watermarks, borders; product 75 to 90% of frame; min 500x500 (all products from 2027-01-31), 16 MB, 64 MP; **AI images must keep IPTC `DigitalSourceType` metadata** [Official, S3]. This conflicts with doc 19's `strip_exif: true`; we must strip GPS/personal EXIF only and keep IPTC and C2PA.
- **Instagram API publishing still only accepts 4:5 to 1.91:1** (JPEG, 8 MB, width 320 to 1440) [Official, S4]. The 3:4 (1080x1440) grid format is app-only [Secondary], so our default feed export is **1080x1350**, with key content kept inside the 3:4 grid crop.
- **Food delivery bans AI images**: ShopeeFood menu items "AI-generated images are not allowed", no hands, no wording, 1:1 720x720, max 300 KB [Official, Malaysia page, S6]; GoFood reportedly bans "rekayasa AI" too [Secondary]. Food-delivery packs are **Mode A only** (real photo, crop and exposure fixes, no generation, no overlays).
- **One generation per ratio**: 1200x1200, 1088x1088, 1088x1360, 1088x1440, 1088x1920, 1216x640, 1504x1504, 1200x912, 1216x608, 2000x1008, 1440x480, 1440x1808. All are within `gpt-image-2` limits (edges multiple of 16, 655,360 to 8,294,400 px, aspect up to 3:1, per [doc 10](../technical/10-foundry-image-models.md)).
- **Bukalapak is out of scope**: it stopped physical-goods marketplace sales on 2025-02-09 [Secondary, S29].

---

## 1. Summary table

Legend: px = pixels, "min" = minimum edge accepted, "max" = max file size. Key rule is about the image content. Tags per row apply to the numbers; see sections 2 to 7 for per-value tags and citations.

| Channel | Placement | Ratio | Recommended px | Min px | Max size | Format | Key rule | Confidence |
|---|---|---|---|---|---|---|---|---|
| Shopee | Main (cover) | 1:1 | 1024x1024 (we export 1200x1200) | 500x500 | 2 MB | JPG/PNG | White or plain neutral bg, product about 70% of frame, no text, watermark, logo, sticker, collage | [Secondary] |
| Shopee | Gallery (images 2 to 9) | 1:1 (3:4 option) | 1200x1200 (3:4: 900x1200) | 500x500 | 2 MB | JPG/PNG | Lifestyle and info graphics allowed; no contact info or other platform names | [Secondary]; 3:4 [UNVERIFIED] |
| Shopee | Shop decoration banner | 2:1 (also 16:9, 1:1, free) | 2000x1000 | n/a | 2 MB | JPG/PNG/GIF | Promo text allowed; no contact info | [Secondary] |
| Tokopedia + TikTok Shop | Main + gallery | 1:1 | 1200x1200 | 600x600 (FAQ also says not below 300x300) | 10 MB | JPG/PNG | Max 9 images; main: pure white bg, no text, logo, watermark, border | Size [Official-edu]; bg/text [Secondary] |
| Tokopedia + TikTok Shop | Variant image | 1:1 | 1200x1200 | 600x600 | 10 MB | JPG/PNG | Images only on the first variant dimension | [Official-edu] |
| Tokopedia + TikTok Shop | Description images, size chart | free (we use 1:1 or 3:4) | 1200 wide | n/a | n/a | JPG/PNG | Up to 30 banners/images in description; size chart goes here | [Official-edu] |
| Tokopedia + TikTok Shop | Product video | 1:1, 9:16, 16:9 | 1080x1920 | n/a | 20 MB | video | Out of MVP (images only) | [Official-edu] |
| TikTok Shop | Shop homepage banner | 3:1 | 1200x400 | n/a | 5 MB | JPG/PNG | Shop decoration; no watermarks or other brands | [UNVERIFIED] |
| Lazada | Main + gallery | 1:1 | 1000x1000 (we export 1200x1200) | 330x330 (some say 500x500) | 3 MB | JPG/PNG | Main: pure white bg, no text, watermark, frame, logo | [Secondary] |
| Blibli | Main + gallery | 1:1 | 1000x1000 (we export 1200x1200) | 500x500 | not found | JPG/PNG | White bg required; no watermark, logo, text | [Secondary] |
| Google Merchant Center | `image_link`, `additional_image_link` | any (we use 1:1) | 1500x1500 or more | 500x500 (all products from 2027-01-31) | 16 MB, 64 MP | JPEG, WebP, PNG, GIF, BMP, TIFF | No promo overlays, logos, watermarks, borders, barcodes; product 75 to 90%; keep AI metadata | [Official] |
| Instagram | Feed portrait | 4:5 | 1080x1350 | width 320 | 8 MB (API) | JPEG (API) | Grid crops to 3:4 centre: keep text inside central 1013 px width | API [Official]; grid [Secondary] |
| Instagram | Feed portrait (app upload only) | 3:4 | 1080x1440 | width 320 | 8 MB | JPEG | Not publishable via API (below 4:5) | [Secondary] |
| Instagram | Feed square | 1:1 | 1080x1080 | width 320 | 8 MB | JPEG | Grid crop keeps only central 810 px width | [Official] API; crop [Secondary] |
| Instagram | Feed landscape | 1.91:1 | 1080x566 | width 320 | 8 MB | JPEG | Poor grid fit; avoid for UMKM | [Official] API |
| Instagram | Carousel | same ratio for all cards (4:5 default) | 1080x1350 | width 320 | 8 MB each | JPEG | Up to 10 items in-app (20 reported); first card sets crop | [Secondary] |
| Instagram | Story, Reel cover | 9:16 | 1080x1920 | n/a | 8 MB | JPEG | Keep text out of top 14% (269 px), bottom 35% (672 px), sides 6% (65 px) | Spec [Official]; zones [Secondary] |
| Instagram Shopping, Facebook Shop | Catalog product image | 1:1 | 1024x1024 (we export 1200x1200) | 500x500 | 8 MB | JPG/PNG | Product only; treat like marketplace main | [Secondary] |
| Facebook | Feed image (organic and ads) | 4:5 or 1:1 | 1440x1800 (ads) or 1080x1350 | width 600 | 30 MB | JPG/PNG | Less text performs better; 20% rule retired | [Secondary] |
| Facebook | Link / Marketplace landscape | 1.91:1 | 1200x628 | 600 wide | 30 MB | JPG/PNG | Keep text in central area | [Secondary] |
| WhatsApp Business | Catalog item | 1:1 | 1200x1200 | 500x500 | 5 MB | JPG/PNG | Up to 10 images per item; product-first | [Secondary] |
| WhatsApp | Status / message image | 9:16 (Status) | 1080x1920 | n/a | 5 MB (Cloud API) | JPEG/PNG | Keep text away from top and bottom UI | Size [Official]; zones [UNVERIFIED] |
| TikTok | Organic photo post, ad image | 9:16 | 1080x1920 | 540x960 (video ads) | n/a | JPG/PNG | Avoid top 200, bottom 450 (ads) or 334 (organic), right 140, left 86 px | Min [Official]; zones [Secondary] |
| ShopeeFood | Menu item | 1:1 | 720x720 | 720x720 | 300 KB | JPEG/PNG | Real dish only: **no AI**, no text/watermark, no hands, not cropped | [Official] (MY page; ID assumed same [UNVERIFIED]) |
| ShopeeFood | Outlet card (logo) | 1:1 | 270x270 | 270x270 | 300 KB | JPEG | Must show food; logo/text only if food shown | [Official] (MY) |
| ShopeeFood | Outlet banner | 2:1 | 1200x600 | 1200x600 | 300 KB | JPEG | Landscape; not a shopfront photo | [Official] (MY) |
| GoFood | Menu photo | 4:3 | 1200x900 | not found | 500 KB | JPEG | Real food only, no AI; text/logo smaller than food; no watermark, other platforms, people | [Secondary] |
| GrabFood | Menu item | 1:1 | 1000x1000 | 500x500 (conflicting) | not found (100 to 200 KB reported) | JPG | Real dish, no collage, watermark, promo text | [UNVERIFIED] |
| GrabFood | Store banner | 9:5 (reported) | 900x500 | n/a | not found | JPG | Food-focused | [UNVERIFIED] |

---

## 2. Marketplaces

### 2.1 Shopee Indonesia

Official pages ([Seller Education Hub article 350 "Upload Foto Berkualitas Tinggi"](https://seller.shopee.co.id/edu/article/350), [16726](https://seller.shopee.co.id/edu/article/16726), decoration [798](https://seller.shopee.co.id/edu/article/798) and [6918](https://seller.shopee.co.id/edu/article/6918), shop logo/banner policy [7340](https://seller.shopee.co.id/edu/article/7340), violations [6849](https://seller.shopee.co.id/edu/article/6849)) render only with JS plus a session; direct fetch and the internal help API returned no content today. Values below are [Secondary] unless noted.

| Item | Value | Tag | Source |
|---|---|---|---|
| Ratio | 1:1 for cover; 3:4 accepted for gallery in some markets | 1:1 [Secondary]; 3:4 [UNVERIFIED] for ID | S10, S13, S14 |
| Min / recommended | 500x500 min; 1024x1024 recommended | [Secondary] | S10, S11 (via search summary) |
| Max file, formats | 2 MB; JPG, JPEG, PNG | [Secondary] | S10, S14 |
| Max count | 9 images per product | [Secondary] | S10, S14 |
| Cover background | White or plain neutral, not dark or busy | [Secondary] | S10 |
| Product fill | about 70% of frame (MY guidance: 70 to 90%, at least 10% background) | [Secondary] | S10, S14 |
| Cover overlays | No watermark, logo (other than on the product), added text, stickers, collage, phone/WhatsApp, social or marketplace links | [Secondary] | S10, S12 |
| Overlay cap (MY guidance) | Text, graphics, watermark, props at most 25% of image on non-cover images; no "Best Seller", "Sale", "Free Shipping" on cover | [UNVERIFIED] for ID | S14 |
| Shop decoration banner | Ratios 2:1, 16:9, 1:1 or free; 2:1 ideal 2000x1000; JPG/PNG/GIF up to 2 MB | [Secondary] | S12 |
| Shopee Live cover | 1:1, 1080x1080 suggested | [UNVERIFIED] | S32 |
| Shopee Video / Feed | 9:16, 1080x1920 | [UNVERIFIED] | S32 |

Variant images: attach one 1:1 image per variant option; use the same pack as gallery but no overlays (buyers compare variants side by side) [house rule]. Size chart: Shopee has a size chart feature per category (template or image); we export a 1:1 1200x1200 or 3:4 1200x1600 table image with text allowed [UNVERIFIED size].

### 2.2 Tokopedia and TikTok Shop (integrated Seller Center)

Tokopedia now shares one Seller Center with TikTok Shop. The official guide says products follow one set of product policies; if a category is allowed on only one platform the product goes live only there [Official-edu, S1]. **Apply the TikTok Shop by Tokopedia rules to both.** Older Tokopedia-only numbers (min 300x300, 10 MB, 5 photos) in doc 19 are superseded.

From the official "Menambahkan dan Mengelola Produk" guide (updated 2026) [Official-edu, S1]:

| Item | Value |
|---|---|
| Images per product | max 9 |
| Ratio | 1:1 |
| Min size | 600x600 px (FAQ on the same page: at least 3 images, no duplicates, not below 300x300) |
| Max file | 10 MB |
| Video (optional) | 1:1, 9:16 or 16:9; max 20 MB |
| Description | up to 30 banners or images; size chart image goes in the description |
| Variants | images only on the first variant dimension |
| Built-in editor | Seller Center can remove background, change background colour, adjust ratio |

From the official "Pedoman Daftar Produk" (listing policy) [Official, S2]:

- Images and videos must accurately reflect the product the buyer receives; no misleading price, discount, brand, attributes (3.1.1, 4.5).
- No absolute claims ("NO.1", "terbaik", "pertama", "satu-satunya") unless verifiable (3.1.2).
- No comparisons with other products or other e-commerce sites; no before/after images for acne, slimming, weight-loss claims (3.1.3).
- **No alternative ordering info**: links, phone numbers, social media accounts, email or **QR codes**, and no CTA to leave the platform (3.9).
- No brand logos without permission; no images of other people for commercial use without written permission (3.8).
- All images must use a language supported in the target country (4.10), so Bahasa Indonesia (or English) only.

Secondary-only for the main image: pure white #FFFFFF background, front view, no text, logo, watermark, border or promo banner, colour (no B/W) [Secondary, S15, S16]. Partner API main image: 300x300 to 4000x4000, JPG/PNG/WEBP/HEIC/BMP, 10 MB, aspect 3:4 to 4:3 auto-converted to 1:1 [Secondary, S17]. AI-generated scenes/models reportedly need an "AI-generated" disclosure label since mid-2026; light edits (colour, background removal) do not [UNVERIFIED, S18]. Shop homepage banner 1200x400 [UNVERIFIED, S15].

### 2.3 Lazada Indonesia

Seller Center and Lazada University pages need login. [Secondary, S19]: main image 1:1, min 330x330 (some 2026 sources say 500x500), recommended 1000x1000, max 5000x5000, max 3 MB, JPG preferred, pure white background on main, no watermark, text, frame, logo on main; product about 80% of canvas; lifestyle and info graphics from image 2. Max count not confirmed (8 commonly cited) [UNVERIFIED].

### 2.4 Blibli

No public official spec found. [Secondary, S20]: white plain background required, 1:1, min 500x500, recommended 800 to 1000 px, no watermark, logo or text, product centred. File size limit not found [UNVERIFIED].

### 2.5 Bukalapak

Stopped physical-goods marketplace sales (no new products from 2025-02-01, closed 2025-02-09), now virtual products only [Secondary, S29]. Not a target channel.

---

## 3. Instagram

| Item | Value | Tag | Source |
|---|---|---|---|
| API image publish | JPEG only, max 8 MB, aspect 4:5 to 1.91:1, width 320 to 1440 (scaled), sRGB | [Official] | S4 |
| API story image | JPEG, max 8 MB, 9:16 recommended, sRGB | [Official] | S4 |
| Reel cover | JPEG, max 8 MB, 9:16; if shared to feed, centre 1:1 crop is used as cover | [Official] | S4 |
| Feed display widths | stored up to 1080 px wide in app; min 320 | [Secondary] | S30 |
| Profile grid | Rectangular tiles since January 2025 (announced by Adam Mosseri); tiles are 3:4 | [Secondary] | S21 |
| 3:4 upload (1080x1440) | Accepted in app for posts and carousels, fills the grid tile | [Secondary] | S21, S30 |
| Grid crop of 4:5 | centre 3:4 crop, visible about 1013x1350 of 1080x1350 | [Secondary] | S21 |
| Grid crop of 1:1 | centre 3:4 crop, visible 810x1080 of 1080x1080 (our calculation) | [Secondary] | S21 |
| Stories/Reels safe zone (Meta ads guidance) | top 14% (269 px), bottom 35% (672 px), sides 6% (65 px) of 1080x1920 | [Secondary] (official page [S9] is JS-gated) | S22 |
| Stories safe zone (organic, older guidance) | about 250 px top and bottom | [Secondary] | S22 |
| Carousel | all cards take the first card's ratio; up to 10 (20 reported in 2024 to 2025) | [UNVERIFIED] | S30 |
| Instagram Shopping catalog | uses Meta catalog specs (section 4.1) | [Secondary] | S25 |

Decision: publish via API needs 4:5 or wider, so the default feed output is 1080x1350; 1080x1440 is offered only as "download for manual upload". Text and logo stay inside the 3:4 grid crop (central 1013 px) so the profile grid never cuts them.

---

## 4. Facebook, WhatsApp, TikTok

### 4.1 Meta catalog (Facebook Shop, Instagram Shopping, WhatsApp catalog via Commerce Manager)

The official page "Spesifikasi Gambar Produk untuk Katalog" exists ([S8](https://www.facebook.com/business/help/686259348512056)) but renders only with JS. [Secondary, S25]: min 500x500, recommended 1024x1024 (1:1), max 8 MB, JPG/PNG (GIF/WebP reported), keep product inside central 80% because ads and shops crop; avoid text overlays. We treat catalog images like a marketplace main image: no overlays.

### 4.2 Facebook feed, Marketplace

- Feed image ads: 4:5 1440x1800 recommended (1:1 1440x1440 alternative), min 600 px wide, max 30 MB, JPG/PNG [Secondary, S24]. The old "20% text" rejection rule was retired by Meta in 2020 to 2021; images with less text still perform better [Secondary].
- Link/landscape 1.91:1 1200x628 [Secondary, S24; same size used in doc 10].
- Marketplace listings: no separate image spec found; photos are shown square-cropped in browse [UNVERIFIED]. Use the 1:1 1200x1200 gallery image; Marketplace forbids contact info in listings per Commerce Policies [UNVERIFIED wording].

### 4.3 WhatsApp

- Cloud API media: images JPEG or PNG, max 5 MB, 8-bit RGB/RGBA [Official, verified in doc 19 on 2026-09-29, S5].
- Business app catalog: min 500x500, 1:1 best, JPG/PNG, max 5 MB, up to 10 images per item, up to 500 items [Secondary, S26]. The official FAQ link cited by secondaries now returns "Konten Tidak Ditemukan" [checked 2026-09-29].
- Status: 9:16 1080x1920 [Secondary]. No official safe zone; we keep text out of top 200 px (name, time, progress bar) and bottom 250 px (reply bar) [UNVERIFIED, house estimate].

### 4.4 TikTok organic and ads

- In-feed ad video: vertical 9:16 at least 540x960, horizontal at least 960x540, square at least 640x640; safe zone depends on caption length and format and is published as downloadable overlay files (standard LTR, with/without anchor) [Official, S7]. Profile image 98x98, under 50 KB, key element inside central 66x66 [Official, S7].
- Pixel safe zones on 1080x1920 (from TikTok overlay files as summarised by tools): avoid top 200 px, bottom 334 px (organic) to 450 px (ads with CTA/product card), right 140 px (action buttons), left 86 px; centre about 850x1386 is always clear [Secondary, S23].
- TikTok Shop LIVE cover: 9:16 1080x1920 reported [UNVERIFIED].

---

## 5. Food delivery (F&B UMKM)

### 5.1 ShopeeFood

Read today on the official ShopeeFood Menu & Content Guidelines (Malaysia help centre) [Official, S6]. The Indonesian page is JS-gated; we assume the same regional rules [UNVERIFIED for ID].

| Placement | Spec | Content rules |
|---|---|---|
| Menu item | 1 image per dish; 1:1 **720x720**; max **300 KB**; JPEG/JPG/PNG; file name matches dish name | Must match menu name; sharp; **no graphics, illustrations or drawings; "AI-generated images are not allowed"**; not over-bright; full dish not cropped; no watermark or other wording; no third-party logos; no prohibited items; **no human model or hands** |
| Outlet card | 1:1 **270x270**; max 300 KB; JPEG | Must show food (1 to 3 best sellers); brand logo/text allowed only if food shown; no phone number, social handle, watermark; no shopfront; not only a discount |
| Outlet banner | 2:1 **1200x600**, landscape; max 300 KB; JPEG | Popular items; must not be the shop/restaurant photo |

### 5.2 GoFood (GoBiz)

Official help pages ("Ketentuan foto di GoFood Merchant", "Cara isi dan upload menu restoran di GoBiz Dashboard", S28) are JS-gated. [Secondary]: menu photo 4:3 landscape (for example 1200x900), JPEG, max 500 KB; real photo of the item, not illustration, cartoon or AI-generated; no watermark, other platform symbols, people or hands; any text, logo or promo must be smaller than the food; simple background. Some sources say 1:1 for logo [Secondary]. Ratio conflict (4:3 vs 1:1 for menu) is [UNVERIFIED].

### 5.3 GrabFood (GrabMerchant)

Official help ([S27](https://help.grab.com/merchant/id-id/900002510983-Cara-Ganti-Foto-Banner-atau-List)) is JS-gated. [UNVERIFIED]: menu item 1:1, min 500x500 (sources range 400 to 1000), JPG, small files (100 to 200 KB reported); real dish, no collage, watermark, promo text; banner reported 9:5 (900x500). Grab ran an AI menu-image pilot that drew public criticism [Secondary, S27]; treat AI dish images as not allowed until confirmed.

**Implication for JagaRupa:** food-delivery packs are **Mode A only**: user's real photo, auto crop, straighten, exposure and white balance; no generated scene, no background replacement, no text or logo (except ShopeeFood outlet card and GoFood with text smaller than food). The Guardian blocks any generated pixels for these packs (CH-019).

---

## 6. Google Merchant Center / Google Shopping

All [Official] from the `image_link` help page, read 2026-09-29 [S3]:

- Size: at least 500x500 (banner on the page: required for **all products from 2027-01-31**); recommended about 1500x1500 or more; max 64 MP; max 16 MB.
- Formats: JPEG, WebP, PNG, GIF, BMP, TIFF; extension must match format.
- Must not contain promotional elements or content covering the product: CTAs ("buy"), service info (warranty, free shipping), price, promotional adjectives ("best", "cheap"), condition/compatibility text ("new", "2-piece"), **any overlay: watermarks, brand names, logos** (unless inherent to the product), barcodes.
- No borders. No placeholder, no scaled-up images or thumbnails.
- Best practice: product fills **75 to 90%** of the image; do not include products not sold together.
- **AI-generated images must carry metadata** indicating AI generation (IPTC `DigitalSourceType` = `TrainedAlgorithmicMedia` or `CompositeSynthetic`); do not remove it.
- Changing an image: use a new URL (recrawl in 24 to 72 h; same URL can take up to 6 weeks).

---

## 7. Generation plan

Constraints for `gpt-image-2` (from [doc 10](../technical/10-foundry-image-models.md)): both edges multiples of 16, long edge up to 3840, aspect up to 3:1, total 655,360 to 8,294,400 px; always pass an explicit size. Plan: generate once per **ratio**, then crop or resize in Pillow, then compose text and logo (never drawn by the model). Crops of 2 to 8 px are centre crops; the Art Director prompt already keeps the subject centred.

| Format id | Final size | gpt-image-2 request | Post-process to final | Used by | Overlays | Text/logo safe zone (px from edge: top, bottom, left, right) |
|---|---|---|---|---|---|---|
| SQ1200 | 1200x1200 | 1200x1200 (native, 1,440,000 px) | none | Shopee, Tokopedia/TikTok Shop, Lazada, Blibli, Meta catalog, WA catalog | **Main: none.** Gallery: yes, up to 20% area | gallery: 60, 60, 60, 60 (5%) [house] |
| SQ1500 | 1500x1500 | 1504x1504 | crop 2 px each side | Google Merchant Center | **none** | n/a |
| SQ1080 | 1080x1080 | 1088x1088 | crop 4 px each side | IG/FB square feed | yes | 54, 54, 189, 189 (3:4 grid crop 135 px + 5%) |
| P45 | 1080x1350 | 1088x1360 | crop 4 px left/right, 5 px top/bottom | IG feed (default), IG carousel, FB feed | yes | 68, 68, 88, 88 (grid crop 34 px + 5%) |
| P45-AD | 1440x1800 | 1440x1808 | crop 4 px top/bottom | FB/IG feed ads | yes | 90, 90, 115, 115 (5% + grid crop) |
| P34 | 1080x1440 | 1088x1440 | crop 4 px left/right | IG feed manual upload only (not API) | yes | 100, 100, 54, 54 (4:5 feed crop 45 px + 5%) |
| V916 | 1080x1920 | 1088x1920 | crop 4 px left/right | IG Story/Reel cover, FB Story, WA Status, TikTok photo, TikTok Shop LIVE cover | yes | Meta: 269, 672, 65, 65. TikTok: 200, 450, 86, 140. WA Status: 200, 250, 54, 54. Use the union (269, 672, 86, 140) when one file serves all. |
| L191 | 1200x628 and 1080x566 | 1216x640 | resize to 1200x632, crop 2 px top/bottom (or resize to 1080x568, crop 1 px) | FB link, Marketplace landscape, IG landscape | yes | 32, 32, 60, 60 (5%) |
| L43 | 1200x900 | 1200x912 | crop 6 px top/bottom | GoFood menu | **Mode A only, no generation** | text smaller than food (GoFood) |
| SQ720 | 720x720 | no generation | resize real photo | ShopeeFood menu item | **none, no AI** | n/a |
| SQ270 | 270x270 | no generation | resize real photo | ShopeeFood outlet card | logo/text only if food visible | 14, 14, 14, 14 |
| B21 | 1200x600 | 1216x608 (739,328 px) | resize to 1200x600 | ShopeeFood outlet banner (real photo only), Shopee decoration small | Shopee decoration: yes; ShopeeFood: real photo, no AI | 30, 30, 60, 60 |
| B21-XL | 2000x1000 | 2000x1008 | crop 4 px top/bottom | Shopee shop decoration banner | yes | 50, 50, 100, 100 (5%) |
| B31 | 1200x400 | 1440x480 (691,200 px, 3:1) | resize to 1200x400 | TikTok Shop homepage banner | yes | 20, 20, 60, 60 |
| P34-MKT | 900x1200 | 912x1216 | resize to 900x1200 | Shopee 3:4 gallery (fashion) [UNVERIFIED] | gallery rules | 60, 60, 45, 45 |

**Placements where the Composer must skip all text, logo, badge, border and sticker overlays** (`overlays_allowed: false`):

1. Marketplace main/cover: Shopee, Tokopedia/TikTok Shop, Lazada, Blibli.
2. Marketplace variant images (house rule, consistent comparison).
3. Google Merchant Center main and additional images.
4. Meta catalog (Facebook Shop, Instagram Shopping) and WhatsApp catalog item images.
5. Food delivery menu items (ShopeeFood, GoFood, GrabFood). GoFood allows text smaller than the food but we still skip overlays.

**Placements where generation is not allowed** (`ai_generation_allowed: none`, Mode A only): ShopeeFood menu item, outlet card and banner; GoFood menu; GrabFood menu and banner. Marketplace main images also default to Mode A (doc 19), but a generated clean white-background packshot with the real product re-pasted is allowed for Shopee, Tokopedia/TikTok Shop, Lazada, Blibli.

**Export defaults**: sRGB, JPEG, quality binary search from 90 down to 60 to fit `min(max_file_kb, 1900)` (Shopee's 2 MB is the tightest common cap; food delivery 300 KB and 500 KB are tighter and have their own caps). **Strip GPS and camera EXIF, but keep IPTC `DigitalSourceType` and C2PA** on any generated or composited image (Google requires it; this replaces `strip_exif: true` in doc 19 section 3).

---

## 8. Rules pack (YAML)

Style follows the `pack/version/slots` pack in doc 19 and the rule tables in doc 07. `max_file_kb: null` means no limit found; the export default still caps at 1900 KB. `text_max_area_pct` is measured as OCR text-box union over image area; logos count as overlays, not text.

```yaml
pack: channel/id-umkm
version: 2
checked: 2026-09-29
supersedes: [channel/marketplace-id@1]   # doc 19 section 3
defaults:
  color_space: sRGB
  export_format: jpeg
  export_target_kb: 1900
  jpeg_quality_search: [90, 60]
  keep_metadata: [iptc_digital_source_type, c2pa]
  strip_metadata: [gps, camera_exif, owner_name]
  prohibited_everywhere: [contact_phone, whatsapp_number, email, url, qr_code, social_handle, other_platform_logo, other_platform_name, fake_platform_badge]
confidence_levels: [Official, Official-edu, Secondary, UNVERIFIED]

channel_packs:
  - {id: shopee.main, channel: shopee, placement: main_cover, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 2048, formats: [jpg, png], background_rule: white_or_plain_neutral, product_fill_pct: [70, 90], overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, logo_overlay, sticker, border, collage, promo_badge, contact_info, qr_code, other_platform_logo], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, max_count: 9, source: "S10,S11,S14", confidence: Secondary, checked: 2026-09-29}
  - {id: shopee.gallery, channel: shopee, placement: gallery, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 2048, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 20, safe_zone_px: {top: 60, bottom: 60, left: 60, right: 60}, prohibited: [contact_info, qr_code, url, other_platform_logo, other_platform_name, fake_platform_badge], ai_generation_allowed: full, gen_request: [1200, 1200], post: none, max_count: 9, source: "S10,S14; 20% is house rule MKT-ALL-01", confidence: Secondary, checked: 2026-09-29}
  - {id: shopee.gallery_34, channel: shopee, placement: gallery_portrait, width: 900, height: 1200, ratio: "3:4", min_width: 500, max_file_kb: 2048, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 20, safe_zone_px: {top: 60, bottom: 60, left: 45, right: 45}, prohibited: [contact_info, qr_code, url, other_platform_logo, fake_platform_badge], ai_generation_allowed: full, gen_request: [912, 1216], post: "resize 900x1200", source: "S13,S14", confidence: UNVERIFIED, checked: 2026-09-29}
  - {id: shopee.variant, channel: shopee, placement: variant, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 2048, formats: [jpg, png], background_rule: match_main, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, logo_overlay, contact_info, qr_code], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, source: "house rule", confidence: UNVERIFIED, checked: 2026-09-29}
  - {id: shopee.decoration_banner, channel: shopee, placement: shop_decoration_banner, width: 2000, height: 1000, ratio: "2:1", min_width: null, max_file_kb: 2048, formats: [jpg, png, gif], background_rule: any, overlays_allowed: true, text_max_area_pct: 40, safe_zone_px: {top: 50, bottom: 50, left: 100, right: 100}, prohibited: [contact_info, qr_code, url, other_platform_logo, fake_platform_badge], ai_generation_allowed: full, gen_request: [2000, 1008], post: "crop 4px top/bottom", source: "S12", confidence: Secondary, checked: 2026-09-29}
  - {id: tts.main, channel: tokopedia_tiktok_shop, placement: main_cover, width: 1200, height: 1200, ratio: "1:1", min_width: 600, max_file_kb: 10240, formats: [jpg, png], background_rule: pure_white_ffffff, product_fill_pct: [70, 90], overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, logo_overlay, border, promo_banner, collage, grayscale, contact_info, qr_code, url, social_handle, before_after, other_platform_name], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, max_count: 9, source: "S1 (size, count), S2 (content), S15/S16 (white bg, no text)", confidence: Official-edu, checked: 2026-09-29}
  - {id: tts.gallery, channel: tokopedia_tiktok_shop, placement: gallery, width: 1200, height: 1200, ratio: "1:1", min_width: 600, max_file_kb: 10240, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 20, safe_zone_px: {top: 60, bottom: 60, left: 60, right: 60}, prohibited: [contact_info, qr_code, url, social_handle, before_after, platform_comparison, absolute_claim_unverified, other_platform_name], ai_generation_allowed: full_with_disclosure, gen_request: [1200, 1200], post: none, max_count: 9, source: "S1, S2; disclosure S18", confidence: Official-edu, checked: 2026-09-29}
  - {id: tts.variant, channel: tokopedia_tiktok_shop, placement: variant, width: 1200, height: 1200, ratio: "1:1", min_width: 600, max_file_kb: 10240, formats: [jpg, png], background_rule: match_main, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, contact_info, qr_code], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, note: "images only on first variant dimension", source: "S1", confidence: Official-edu, checked: 2026-09-29}
  - {id: tts.description, channel: tokopedia_tiktok_shop, placement: description_image_or_size_chart, width: 1200, height: 1200, ratio: "1:1", min_width: 600, max_file_kb: 10240, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 60, safe_zone_px: {top: 40, bottom: 40, left: 40, right: 40}, prohibited: [contact_info, qr_code, url, social_handle, platform_comparison], ai_generation_allowed: full_with_disclosure, gen_request: [1200, 1200], post: none, max_count: 30, source: "S1, S2", confidence: Official-edu, checked: 2026-09-29}
  - {id: tts.shop_banner, channel: tokopedia_tiktok_shop, placement: shop_homepage_banner, width: 1200, height: 400, ratio: "3:1", min_width: null, max_file_kb: 5120, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 40, safe_zone_px: {top: 20, bottom: 20, left: 60, right: 60}, prohibited: [contact_info, qr_code, url, other_platform_logo, watermark], ai_generation_allowed: full_with_disclosure, gen_request: [1440, 480], post: "resize 1200x400", source: "S15", confidence: UNVERIFIED, checked: 2026-09-29}
  - {id: lazada.main, channel: lazada, placement: main_cover, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 3072, formats: [jpg, png], background_rule: pure_white_ffffff, product_fill_pct: [75, 85], overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, frame, logo_overlay, contact_info, qr_code], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, source: "S19 (min 330 or 500; we enforce 500)", confidence: Secondary, checked: 2026-09-29}
  - {id: lazada.gallery, channel: lazada, placement: gallery, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 3072, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 20, safe_zone_px: {top: 60, bottom: 60, left: 60, right: 60}, prohibited: [contact_info, qr_code, url, other_platform_logo], ai_generation_allowed: full, gen_request: [1200, 1200], post: none, source: "S19", confidence: Secondary, checked: 2026-09-29}
  - {id: blibli.main, channel: blibli, placement: main_cover, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: null, formats: [jpg, png], background_rule: pure_white_ffffff, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, logo_overlay, contact_info, qr_code], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, source: "S20", confidence: Secondary, checked: 2026-09-29}
  - {id: google.product, channel: google_merchant_center, placement: image_link_and_additional, width: 1500, height: 1500, ratio: "1:1", min_width: 500, max_file_kb: 16384, max_megapixels: 64, formats: [jpg, webp, png, gif, bmp, tiff], background_rule: any_non_distracting, product_fill_pct: [75, 90], overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [cta_text, price, free_shipping, warranty_text, promo_adjective, condition_text, watermark, brand_name_overlay, logo_overlay, barcode, border, placeholder, upscaled, unrelated_products], required_metadata: [iptc_digital_source_type], ai_generation_allowed: full_with_metadata, gen_request: [1504, 1504], post: "crop 2px each side", source: "S3", confidence: Official, checked: 2026-09-29}
  - {id: ig.feed_45, channel: instagram, placement: feed_portrait, width: 1080, height: 1350, ratio: "4:5", min_width: 320, max_file_kb: 8192, formats: [jpg], background_rule: any, overlays_allowed: true, text_max_area_pct: 25, safe_zone_px: {top: 68, bottom: 68, left: 88, right: 88}, prohibited: [other_platform_logo], ai_generation_allowed: full, gen_request: [1088, 1360], post: "crop 4px left/right, 5px top/bottom", source: "S4 (API), S21 (grid crop)", confidence: Official, checked: 2026-09-29}
  - {id: ig.feed_34, channel: instagram, placement: feed_portrait_app_only, width: 1080, height: 1440, ratio: "3:4", min_width: 320, max_file_kb: 8192, formats: [jpg], background_rule: any, overlays_allowed: true, text_max_area_pct: 25, safe_zone_px: {top: 100, bottom: 100, left: 54, right: 54}, prohibited: [other_platform_logo], api_publishable: false, ai_generation_allowed: full, gen_request: [1088, 1440], post: "crop 4px left/right", source: "S21, S30", confidence: Secondary, checked: 2026-09-29}
  - {id: ig.feed_11, channel: instagram, placement: feed_square, width: 1080, height: 1080, ratio: "1:1", min_width: 320, max_file_kb: 8192, formats: [jpg], background_rule: any, overlays_allowed: true, text_max_area_pct: 25, safe_zone_px: {top: 54, bottom: 54, left: 189, right: 189}, prohibited: [other_platform_logo], ai_generation_allowed: full, gen_request: [1088, 1088], post: "crop 4px each side", source: "S4, S21", confidence: Official, checked: 2026-09-29}
  - {id: ig.feed_191, channel: instagram, placement: feed_landscape, width: 1080, height: 566, ratio: "1.91:1", min_width: 320, max_file_kb: 8192, formats: [jpg], background_rule: any, overlays_allowed: true, text_max_area_pct: 25, safe_zone_px: {top: 28, bottom: 28, left: 54, right: 54}, prohibited: [other_platform_logo], ai_generation_allowed: full, gen_request: [1216, 640], post: "resize 1080x568, crop 1px top/bottom", source: "S4", confidence: Official, checked: 2026-09-29}
  - {id: ig.story_reel, channel: instagram, placement: story_or_reel_cover, width: 1080, height: 1920, ratio: "9:16", min_width: 320, max_file_kb: 8192, formats: [jpg], background_rule: any, overlays_allowed: true, text_max_area_pct: 30, safe_zone_px: {top: 269, bottom: 672, left: 65, right: 65}, prohibited: [other_platform_logo], ai_generation_allowed: full, gen_request: [1088, 1920], post: "crop 4px left/right", source: "S4 (spec), S22 (zones)", confidence: Secondary, checked: 2026-09-29}
  - {id: meta.catalog, channel: meta_catalog, placement: fb_shop_ig_shopping_product, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 8192, formats: [jpg, png], background_rule: white_or_plain_neutral, product_fill_pct: [70, 80], overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 120, bottom: 120, left: 120, right: 120}, prohibited: [text, watermark, logo_overlay, contact_info, qr_code], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, source: "S8 (gated), S25", confidence: Secondary, checked: 2026-09-29}
  - {id: fb.feed_45, channel: facebook, placement: feed_image, width: 1440, height: 1800, ratio: "4:5", min_width: 600, max_file_kb: 30720, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 20, safe_zone_px: {top: 90, bottom: 90, left: 72, right: 72}, prohibited: [other_platform_logo], ai_generation_allowed: full, gen_request: [1440, 1808], post: "crop 4px top/bottom", source: "S24", confidence: Secondary, checked: 2026-09-29}
  - {id: fb.link_191, channel: facebook, placement: link_or_marketplace_landscape, width: 1200, height: 628, ratio: "1.91:1", min_width: 600, max_file_kb: 30720, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 20, safe_zone_px: {top: 32, bottom: 32, left: 60, right: 60}, prohibited: [contact_info, other_platform_logo], ai_generation_allowed: full, gen_request: [1216, 640], post: "resize 1200x632, crop 2px top/bottom", source: "S24", confidence: Secondary, checked: 2026-09-29}
  - {id: fb.story, channel: facebook, placement: story, width: 1080, height: 1920, ratio: "9:16", min_width: 600, max_file_kb: 30720, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 30, safe_zone_px: {top: 269, bottom: 672, left: 65, right: 65}, prohibited: [other_platform_logo], ai_generation_allowed: full, gen_request: [1088, 1920], post: "crop 4px left/right", source: "S22", confidence: Secondary, checked: 2026-09-29}
  - {id: wa.catalog, channel: whatsapp_business, placement: catalog_item, width: 1200, height: 1200, ratio: "1:1", min_width: 500, max_file_kb: 5120, formats: [jpg, png], background_rule: white_or_plain_neutral, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [text, watermark, qr_code], ai_generation_allowed: packshot_only, gen_request: [1200, 1200], post: none, max_count: 10, source: "S26 (app), S5 (API 5 MB)", confidence: Secondary, checked: 2026-09-29}
  - {id: wa.status, channel: whatsapp, placement: status, width: 1080, height: 1920, ratio: "9:16", min_width: null, max_file_kb: 5120, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 30, safe_zone_px: {top: 200, bottom: 250, left: 54, right: 54}, prohibited: [], ai_generation_allowed: full, gen_request: [1088, 1920], post: "crop 4px left/right", source: "S5 (size); zones house estimate", confidence: UNVERIFIED, checked: 2026-09-29}
  - {id: tiktok.vertical, channel: tiktok, placement: organic_photo_or_ad_image_or_live_cover, width: 1080, height: 1920, ratio: "9:16", min_width: 540, max_file_kb: 5120, formats: [jpg, png], background_rule: any, overlays_allowed: true, text_max_area_pct: 30, safe_zone_px: {top: 200, bottom: 450, left: 86, right: 140}, prohibited: [contact_info, qr_code, other_platform_logo], ai_generation_allowed: full_with_disclosure, gen_request: [1088, 1920], post: "crop 4px left/right", source: "S7 (min, overlay files), S23 (px zones)", confidence: Secondary, checked: 2026-09-29}
  - {id: shopeefood.menu, channel: shopeefood, placement: menu_item, width: 720, height: 720, ratio: "1:1", min_width: 720, max_file_kb: 300, formats: [jpg, png], background_rule: clean_uncluttered, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [ai_generated, illustration, text, watermark, third_party_logo, human_hands, human_model, cropped_dish, overexposed, prohibited_items], ai_generation_allowed: none, gen_request: null, post: "real photo: crop, exposure, resize", source: "S6 (Malaysia page)", confidence: Official, checked: 2026-09-29}
  - {id: shopeefood.outlet_card, channel: shopeefood, placement: outlet_card, width: 270, height: 270, ratio: "1:1", min_width: 270, max_file_kb: 300, formats: [jpg], background_rule: clean_uncluttered, overlays_allowed: true, text_max_area_pct: 25, safe_zone_px: {top: 14, bottom: 14, left: 14, right: 14}, prohibited: [no_food_shown, phone_number, social_handle, watermark, shopfront, discount_only, human_faces], ai_generation_allowed: none, gen_request: null, post: "real photo + brand logo composite", source: "S6", confidence: Official, checked: 2026-09-29}
  - {id: shopeefood.banner, channel: shopeefood, placement: outlet_banner, width: 1200, height: 600, ratio: "2:1", min_width: 1200, max_file_kb: 300, formats: [jpg], background_rule: clean_uncluttered, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 30, bottom: 30, left: 60, right: 60}, prohibited: [shopfront, ai_generated, watermark, phone_number], ai_generation_allowed: none, gen_request: null, post: "real photo crop/resize", source: "S6", confidence: Official, checked: 2026-09-29}
  - {id: gofood.menu, channel: gofood, placement: menu_item, width: 1200, height: 900, ratio: "4:3", min_width: null, max_file_kb: 500, formats: [jpg], background_rule: simple_plain, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [ai_generated, illustration, watermark, other_platform_logo, human_elements, prohibited_items], ai_generation_allowed: none, gen_request: null, post: "real photo crop to 4:3, resize", source: "S28", confidence: Secondary, checked: 2026-09-29}
  - {id: grabfood.menu, channel: grabfood, placement: menu_item, width: 1000, height: 1000, ratio: "1:1", min_width: 500, max_file_kb: 200, formats: [jpg], background_rule: clean_uncluttered, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 0, bottom: 0, left: 0, right: 0}, prohibited: [ai_generated, collage, watermark, promo_text, logo_overlay], ai_generation_allowed: none, gen_request: null, post: "real photo crop, resize", source: "S27", confidence: UNVERIFIED, checked: 2026-09-29}
  - {id: grabfood.banner, channel: grabfood, placement: store_banner, width: 900, height: 500, ratio: "9:5", min_width: 900, max_file_kb: 200, formats: [jpg], background_rule: clean_uncluttered, overlays_allowed: false, text_max_area_pct: 0, safe_zone_px: {top: 25, bottom: 25, left: 45, right: 45}, prohibited: [ai_generated, watermark, promo_text], ai_generation_allowed: none, gen_request: null, post: "real photo crop, resize", source: "S27", confidence: UNVERIFIED, checked: 2026-09-29}
```

`ai_generation_allowed` enum: `none` (Mode A real photo only), `packshot_only` (generated plain background with the real product cutout re-pasted, no scene), `full`, `full_with_disclosure` (TikTok Shop AI label), `full_with_metadata` (Google IPTC). `gen_request: null` means no model call.

Validated with `python3 -c "import yaml; yaml.safe_load(...)"` on 2026-09-29: parses, 32 packs, all ids unique, all required fields present, every `gen_request` has both edges divisible by 16 and 655,360 to 8,294,400 px.

---

## 9. Brand Guardian channel checks

Check method: **code** = deterministic (Pillow, OpenCV, OCR boxes, QR decoder, metadata); **vision** = multimodal judge on the rendered image (first pass `chat` model, escalation per doc 20). Severity as in doc 04/07: **BLOCKER** auto-fail, **MAJOR** fail unless user confirms with a reason, **MINOR** score deduction. Rules activate from the pack's fields, so one rule serves many channels.

| Rule ID | Check | Activated when | Method | Severity | Maps to |
|---|---|---|---|---|---|
| CH-001 | Output size equals pack `width` x `height` exactly | always | code | BLOCKER | MKT-SHP-02 |
| CH-002 | Short edge at least `min_width`; source photo not upscaled more than 1.25x (Google: "don't scale up") | always | code | MAJOR | |
| CH-003 | File size at most `min(max_file_kb, export_target_kb)` after quality search; quality not below 60 | always | code | BLOCKER | |
| CH-004 | Format in `formats`; extension matches content; sRGB | always | code | BLOCKER | |
| CH-005 | No text on image: OCR text area at most 0.5% (allows text printed on the product label, checked against product cutout mask) | `overlays_allowed: false` | code (OCR boxes outside product mask) + vision | BLOCKER | MKT-SHP-01, MKT-TTS-01 |
| CH-006 | No logo, watermark, sticker, badge, border or frame added by us: Composer layer log must be empty; edge-stripe detector finds no uniform border | `overlays_allowed: false` | code (layer log, edge variance) + vision | BLOCKER | MKT-ALL-03 |
| CH-007 | Background rule: `pure_white_ffffff` = border band 5% mean at least 250 on all channels and std at most 3; `white_or_plain_neutral` = low saturation, std at most 12 | `background_rule` set | code | MAJOR (BLOCKER for `pure_white_ffffff`) | MKT-SHP-03 |
| CH-008 | Product fill within `product_fill_pct` (segmentation bbox area / image area) | `product_fill_pct` set | code | MAJOR | MKT-SHP-03 |
| CH-009 | No collage or multi-panel layout on main images | main, catalog, menu | vision | BLOCKER | |
| CH-010 | No contact info: OCR regex for phone (`(\+62|62|0)8\d{7,11}`), `wa.me`, URLs, emails, `@handle` | always | code (OCR + regex) | BLOCKER | TTS 3.9 |
| CH-011 | No QR or barcode (Google bans barcodes; TikTok Shop bans QR) | always | code (OpenCV QR + pyzbar) | BLOCKER | |
| CH-012 | No other platform names or logos (Shopee, Tokopedia, TikTok, Lazada, Blibli, Bukalapak, GoFood, GrabFood, WhatsApp, Instagram) unless the target channel itself | always | code (OCR lexicon) + vision (logo) | BLOCKER | MKT-ALL-03 |
| CH-013 | No fake platform badges ("Star Seller", "Mall", "Gratis Ongkir", "Official Store", "Pilihan") | always | vision + OCR lexicon | BLOCKER | MKT-ALL-03 |
| CH-014 | Text area at most `text_max_area_pct` | `overlays_allowed: true` | code (OCR box union) | MAJOR | MKT-ALL-01 |
| CH-015 | All overlay layers (text, logo, CTA) inside `safe_zone_px` | `overlays_allowed: true` | code (layer bboxes vs zone) | MAJOR | |
| CH-016 | Key elements survive platform crops: IG grid 3:4 centre crop, Reel-to-feed 1:1 crop, Meta catalog 80% centre | Instagram, Meta packs | code (simulate crops, compare saliency and layer bboxes) | MINOR | |
| CH-017 | Google: no promo lexicon in image (beli, diskon, promo, gratis ongkir, harga, Rp, terbaik, termurah, baru, garansi, best, sale, free shipping) | `google.*` | code (OCR lexicon) | BLOCKER | |
| CH-018 | AI provenance present: IPTC `DigitalSourceType` (`trainedAlgorithmicMedia` or `compositeSynthetic`) and C2PA manifest kept after export | any generated pixels; required for `google.*` | code (exiftool read-back) | BLOCKER for Google, MAJOR elsewhere | AI-01 |
| CH-019 | Generation forbidden: asset lineage shows no model-generated pixels (only crop, resize, exposure, white balance) | `ai_generation_allowed: none` | code (lineage record) | BLOCKER | |
| CH-020 | Packshot-only: generated area limited to background; product pixels equal the real cutout (SSIM at least 0.95 inside mask) and no props or scene objects | `ai_generation_allowed: packshot_only` | code (mask SSIM) + vision | BLOCKER | MKT-ALL-04 |
| CH-021 | TikTok Shop disclosure: images with generated scenes or models carry the platform AI label or the listing flag is set | `full_with_disclosure` | code (flag) | MAJOR (policy [UNVERIFIED]) | AI-01 |
| CH-022 | Food menu: no hands, faces or people; full dish visible (not cropped at edges); not over-exposed (mean L below 85, clipped highlights below 2%) | food-delivery packs | vision + code (histogram) | MAJOR | |
| CH-023 | No before/after or comparison panels (cosmetics, slimming, medical) | TikTok Shop, all marketplaces | vision | BLOCKER | TTS 3.1.3, BPOM-COS-01 |
| CH-024 | Text language is Bahasa Indonesia or English | overlays present | code (langid on OCR) | MINOR | TTS 4.10 |
| CH-025 | Listing image count at most `max_count`; at least 3 for Tokopedia/TikTok Shop (recommendation); no duplicate images (perceptual hash) | listing export | code | MINOR | |
| CH-026 | Variant image matches variant attribute (colour name vs dominant product colour, delta E) | variant packs | code + vision | MAJOR | MKT-ALL-04 |
| CH-027 | API publishability: IG feed ratio within 4:5 to 1.91:1, width 320 to 1440, JPEG | `ig.*` when publishing via API | code | BLOCKER (auto-switch `ig.feed_34` to `ig.feed_45`) | |

Friendly UMKM messages, for example CH-010: "Nomor WA di foto tidak boleh untuk Tokopedia/TikTok Shop. Kami hapus ya, pembeli bisa chat lewat aplikasi."

---

## Decisions and open questions

**Decisions**

1. **Master sizes**: marketplaces and catalogs use **1200x1200** (native multiple of 16, no crop, fits every marketplace min and 2 MB cap); Google uses 1500x1500; social uses 1080-wide. Doc 19's 1200x1200 JPEG export stays.
2. **Tokopedia = TikTok Shop** pack (`tts.*`), min 600 px, max 10 MB, 9 images [Official-edu]. Doc 19 and doc 07 MKT-TTS-02 (700 px) are superseded by 600 px min with 1200 px output.
3. **Instagram feed default 1080x1350 (4:5)**, text inside the 3:4 grid crop; 1080x1440 only for manual upload because the Graph API rejects ratios taller than 4:5.
4. **One vertical master (1088x1920)** serves IG/FB Story, Reel cover, WA Status and TikTok; the Composer places text inside the union safe zone (top 269, bottom 672, left 86, right 140) unless the user picks one channel.
5. **Food delivery = Mode A only**, no generated pixels (CH-019). This is a product-positioning point: JagaRupa improves the seller's real food photo and does not fake dishes.
6. **Keep AI metadata**: export strips GPS/camera EXIF but keeps IPTC `DigitalSourceType` and C2PA (Google requirement). Doc 19's `strip_exif: true` should be read as "strip personal EXIF only".
7. **No overlays** on all main, variant, catalog, Google and menu images (Composer reads `overlays_allowed: false` and skips the text/logo stage).
8. Bukalapak dropped (no physical goods since 2025-02-09).

**Open questions (need a logged-in seller account or merchant app)**

| # | What to verify | Where | Current value |
|---|---|---|---|
| 1 | Shopee cover rules, min px, 2 MB cap, 9 images, 3:4 support for ID, overlay cap | Shopee Seller Centre > Produk > Tambah Produk (upload tooltip) and Edu articles 350, 16726 | [Secondary] |
| 2 | Shopee shop decoration sizes and 2 MB cap | Seller Centre > Toko > Dekorasi Toko | [Secondary] |
| 3 | TikTok Shop main image pure white requirement and "no text" wording; AI disclosure label rule and how to set it | Seller Center "?" tooltip on image upload; Pusat Edukasi | [Secondary]/[UNVERIFIED] |
| 4 | TikTok Shop homepage banner size, LIVE cover size | Seller Center > Dekorasi Toko, LIVE Manager | [UNVERIFIED] |
| 5 | Lazada and Blibli min size, max file, max count | Lazada Seller Center, Blibli Seller Center upload forms | [Secondary] |
| 6 | Meta catalog image spec text (page is JS-gated) and Stories/Reels safe-zone percentages | Meta Business Help 686259348512056, 980593475366490 (logged-in browser) | [Secondary] |
| 7 | WhatsApp Business app catalog limits (500x500, 5 MB, 10 images) | WhatsApp Business app, Commerce Manager | [Secondary] |
| 8 | ShopeeFood Indonesia equals the Malaysia rules (720x720, 300 KB, no AI) | Shopee Partner app (ID) | [UNVERIFIED for ID] |
| 9 | GoFood menu ratio (4:3 vs 1:1), 500 KB, AI ban | GoBiz app, GoFood Merchant help (JS-gated) | [Secondary] |
| 10 | GrabFood menu and banner sizes, file cap, AI policy | GrabMerchant app/portal | [UNVERIFIED] |
| 11 | Does replacing the background of a real food photo count as "AI-generated" for ShopeeFood/GoFood? | Ask platform merchant support | open |
| 12 | Does Shopee or Tokopedia/TikTok Shop detect and penalise AI-generated gallery images without disclosure? | Seller Centre policy pages | open |

---

## Sources

All accessed 2026-09-29.

- **S1** [Official-edu] TikTok Shop by Tokopedia, "Menambahkan dan Mengelola Produk": https://seller-id.tokopedia.com/university/essay?knowledge_id=7753818834470658&lang=id-ID
- **S2** [Official] TikTok Shop by Tokopedia, "Pedoman Daftar Produk": https://seller-id.tokopedia.com/university/essay?knowledge_id=7753801411036930&lang=id-ID
- **S3** [Official] Google Merchant Center Help, "Image link [image_link]": https://support.google.com/merchants/answer/6324350?hl=en
- **S4** [Official] Meta for Developers, Instagram Platform "IG User Media" (image, story, reel cover specs): https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media
- **S5** [Official] WhatsApp Cloud API media reference (as verified in doc 19): https://developers.facebook.com/docs/whatsapp/cloud-api/reference/media
- **S6** [Official, Malaysia] ShopeeFood Merchant, "Menu and Content Guidelines": https://help.shopee.com.my/portal/1/article/78707-[ShopeeFood-Merchant]-What-are-ShopeeFood's-Menu-and-Content-Guidelines
- **S7** [Official] TikTok Ads Manager help, "In-Feed Ads" specs and safe-zone files: https://ads.tiktok.com/help/article/tiktok-auction-in-feed-ads
- **S8** [Official, JS-gated, title only] Meta Business Help "Spesifikasi Gambar Produk untuk Katalog": https://www.facebook.com/business/help/686259348512056
- **S9** [Official, JS-gated, title only] Meta Business Help "Tentang overlay teks dan zona aman untuk iklan di Cerita dan Reels": https://www.facebook.com/business/help/980593475366490
- **S10** [Secondary] Komunitas MEA, Shopee photo size: https://www.komunitasmea.web.id/ukuran-foto-produk-shopee/
- **S11** [Official-edu, JS-gated] Shopee Seller Education Hub articles 350 and 16726: https://seller.shopee.co.id/edu/article/350 , https://seller.shopee.co.id/edu/article/16726 ; violations 6849: https://seller.shopee.co.id/edu/article/6849
- **S12** [Official-edu, JS-gated; values via secondary summaries] Shopee decoration articles 798, 6918, logo/banner policy 7340: https://seller.shopee.co.id/edu/article/798 , https://seller.shopee.co.id/edu/article/6918 , https://seller.shopee.co.id/edu/article/7340
- **S13** [Secondary] Kulshot, Shopee image size 2026: https://kulshot.com/en/resources/shopee-image-size/
- **S14** [Secondary] Fernpix, Shopee image size requirements 2026: https://fernpix.com/guides/shopee-product-photo-size-requirements
- **S15** [Secondary] LighterImage, TikTok Shop image optimization: https://lighterimage.com/guides/tiktok-shop-image-optimization.html
- **S16** [Secondary] Phoxel, TikTok Shop product image requirements 2026: https://phoxel.app/tiktok-shop-product-photos/
- **S17** [Official, login] TikTok Shop Partner Center upload product image: https://partner.tiktokshop.com/docv2/page/upload-product-image ; [Secondary] Frontpiece: https://www.frontpiece.ai/guides/tiktok-shop-image-requirements
- **S18** [Secondary] soona, TikTok Shop image requirements 2026 (AI rules): https://soona.co/blog/tiktok-shop-image-requirements
- **S19** [Secondary] Kulshot, Lazada image size: https://kulshot.com/en/resources/lazada-image-size/ ; Pixel-prep Lazada 2026: https://www.pixel-prep.com/blog/lazada-product-image-requirements-2026
- **S20** [Secondary] Ginee, upload produk Blibli: https://ginee.com/id/insights/cara-upload-produk-blibli/
- **S21** [Secondary] Engadget on rectangular grid (Jan 2025): https://www.engadget.com/social-media/instagram-swoops-in-with-3-minute-reels-and-rectangular-profile-grids-as-the-tiktok-ban-gets-real-201316339.html ; iGridMaker grid 2025: https://igridmaker.com/blog/instagram-grid-size-2025
- **S22** [Secondary] Meta safe zones: https://www.1clickreport.com/blog/meta-ads-creative-safe-zones-2026-guide , https://www.solidlabs.com/social-safe-zones , https://www.socialtoolshed.com/instagram/safe-zone
- **S23** [Secondary] TikTok safe zones: https://tikadsuite.com/blog/tiktok-ad-safe-zones/ , https://adchecklab.com/articles/tiktok-safe-zone-dimensions-2026
- **S24** [Secondary] AdNabu, Facebook ad specs 2026: https://blog.adnabu.com/facebook-ads/facebook-ad-specs/
- **S25** [Secondary] Meta catalog specs: https://lighterimage.com/guides/facebook-catalog-image-optimization.html , https://adsuploader.com/blog/meta-catalog-ads-specs
- **S26** [Secondary] WhatsApp catalog image size: https://www.sizemarker.com/blog/whatsapp-business-catalog-image-size ; WhatsApp FAQ 786009897965479 returned "Konten Tidak Ditemukan"
- **S27** [Official, JS-gated] Grab Help "Ganti foto banner/list": https://help.grab.com/merchant/id-id/900002510983-Cara-Ganti-Foto-Banner-atau-List ; [Secondary] https://foodphoto.ai/delivery-photo-specs/grabfood/ ; Goodyfeed on GrabFood AI pilot: https://goodyfeed.com/grabfood-ai-image-pilot/
- **S28** [Official, JS-gated] GoFood Merchant "Ketentuan foto": https://gofoodmerchant.co.id/bantuan/article/Ketentuan-ganti-foto-menu-di-GoBiz , "Cara isi dan upload menu": https://gofoodmerchant.co.id/bantuan/article/Cara-isi-dan-upload-menu-restoran-di-GoBiz-Dashboard ; [Secondary] Glarity summary: https://askai.glarity.app/id/search/Ukuran-foto-profil-restoran-di-GoFood-berapa
- **S29** [Secondary] Bukalapak closure: https://tekno.kompas.com/read/2025/01/08/08310077/akhir-marketplace-bukalapak-tutup-jualan-fisik-dan-fokus-produk-virtual , https://www.tempo.co/ekonomi/bukalapak-tutup-layanan-jual-beli-produk-fisik-di-marketplace-pembeli-masih-bisa-transaksi-hingga-9-februari-2025-1191264
- **S30** [Secondary] Media Cheat Sheet, Instagram: https://mediacheatsheet.com/platform/instagram/
- **S31** [Internal] gpt-image-2 size limits: [../technical/10-foundry-image-models.md](../technical/10-foundry-image-models.md), [../technical/22-model-selection.md](../technical/22-model-selection.md)
- **S32** [Secondary] SwiftHub, Shopee video template dimensions: https://swifthub.net/en/ecom-en/shopee-video-template-dimension-guide/
