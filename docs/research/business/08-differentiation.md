# 08: Differentiation (what makes us different)

Scope: the crowded AI creative market (global product-photo tools, ad platforms, Indonesian marketplace tools, local startups) and where JagaRupa can win with "one engine, two tiers": UMKM hero demo, banks/enterprise as paid tier and distribution partner. Builds on [02-competitors.md](02-competitors.md) (enterprise view). The UMKM segment deep dive lives in 07-umkm-segment.md (separate doc).

Legend: **Y** = full, **P** = partial, **N** = not found, **?** = claimed only by secondary/aggregator sources, unverified. Research date 2026-09-29.

## TL;DR

- Nearly every competitor does "upload one product photo, get a new background". That is table stakes, not a differentiator.
- Nobody we found combines: (1) a **typed library of the seller's own raw assets** (products, logo, store, staff, props), (2) **agentic composition from that library** with a product-fidelity check, (3) a **critic loop grounded in Indonesian rules** (BPOM claims, halal label, OJK), and (4) **distribution through banks and WhatsApp**.
- Timing hook: mandatory halal certification for food, beverages, cosmetics and more applies to micro/small businesses from **18 Oct 2026**, three weeks from today ([Kemenag](https://kemenag.go.id/nasional/produk-makanan-hingga-kosmetik-wajib-bersertifikat-halal-pada-oktober-2026-n5dJj), [MUI](https://mui.or.id/baca/berita/per-18-oktober-2026-bpom-syaratkan-sertifikat-halal-untuk-penerbitan-izin-edar-pangan)). A "halal label only if certified" check is a timely, local, demoable feature.
- Biggest threats: platforms giving it away free (Shopee, TikTok Shop/Tokopedia, Meta, Amazon, Google) and Canva's reach. We win on **grounding in the seller's real assets + local compliance + bank channel**, not on raw image quality.

## 1. Competitor feature scan

### 1.1 Snapshots (UMKM/commerce side; enterprise side is in 02)

| Competitor | What it does (relevant) | Notes |
|---|---|---|
| Canva (Brand Kit, Magic Studio, Magic Switch) | Brand Kit (logos, colors, fonts), instant brand kit from a website URL, Magic Design/Write/Media, Magic Switch resize + translate across formats | Brand kit from URL is reported by secondary sources ([makezu](https://www.makezu.io/canva-expands-magic-studio-with-instant-brand-kits/), [Canva Brand Kit](https://www.canva.com/pro/brand-kit/)). Huge ID user base. Library = uploads folder, not a typed product catalog. |
| CapCut / Pippit (ByteDance) | Product photo to stylized images and video ads, AI avatars, product link to video, TikTok Shop/Shopify integration | [CapCut](https://www.capcut.com/resource/create-ai-video-ads-from-product-images), [ecommerceguide](https://ecommerceguide.com/apps/capcut-commerce/), [TikTok Symphony](https://ads.tiktok.com/business/en/blog/tiktok-symphony-ai-creative-suite). Video-first. |
| Photoroom | Background removal, AI scenes, batch (50 in web app), brand kits, marketplace export presets (Amazon, eBay, Shopify) | [Photoroom vs Pixelcut](https://www.photoroom.com/blog/photoroom-vs-pixelcut). Auto categorization/tagging claimed by an AI search summary only: **unverified**. Shopee/Tokopedia presets not found. |
| Pixelcut | Background removal, AI scenes, templates, light batch | [knowara](https://knowara.com/ai-tools/image/pixelcut-vs-photoroom/) (secondary). |
| Claid.ai | API-first catalog enhancement, upscaling, AI backgrounds, bulk pipelines | [stork.ai](https://www.stork.ai/compare/claid-ai-vs-photoroom) (secondary). |
| Pebblely, Mokker, Booth.ai | Fast themed backgrounds and batch scene swaps | [tasarim.ai comparison](https://tasarim.ai/en/compare/mokker-ai-vs-flair-ai-vs-pebblely) (secondary). |
| Flair.ai | Art-directed canvas: drag product, props, and scene elements, then AI renders | Closest to "compose", but manual and single-product ([tasarim.ai](https://tasarim.ai/en/compare/mokker-ai-vs-flair-ai-vs-pebblely)). |
| Adobe Express / Firefly / GenStudio | Brand kits across Express/Firefly/GenStudio, AI asset tagging, Brand Intelligence learning from approvals, Firefly custom models, Brand Validation scores | [Adobe Brand Intelligence (2026-04)](https://news.adobe.com/news/2026/04/adobe-introduces-brand-intelligence), [Firefly custom models](https://business.adobe.com/products/firefly-business/custom-models.html), [Brand Validation](https://experienceleague.adobe.com/en/docs/genstudio-for-performance-marketing/user-guide/guidelines/brand-validation). Enterprise priced, not UMKM. |
| Microsoft Designer / M365 Copilot Brand Kits | Brand kit extracted from a guidelines PDF, governed by Entra groups | [Microsoft Support](https://support.microsoft.com/en-us/microsoft-365-copilot/create-and-manage-official-brand-kits-in-the-microsoft-365-copilot-app). First-party; we are a complement. |
| Meta (Advantage+ creative, Business Agent) | Background generation, image expansion, text variations, performance-optimized selection; Meta Business Agent for WhatsApp Business launched in Indonesia Aug 2026 (customer service + sales, not creative studio) | [Jon Loomer](https://www.jonloomer.com/qvt/generative-ai-features-for-ads/), [Kompas 2026-08-11](https://tekno.kompas.com/read/2026/08/11/15125137/meta-business-agent-resmi-di-indonesia-karyawan-ai-yang-bisa-kerja-24-jam). Strongest performance loop, but only inside Meta ads. |
| TikTok Shop + Tokopedia Seller Center | Integrated seller center; AI fashion video maker, AI dubbing, voucher/campaign help | [Tokopedia integration](https://www.tokopedia.com/integrasi-seller), [Rumahweb blog](https://blog.rumahweb.com/tiktok-shop-tambah-fitur-ai-untuk-seller-indonesia/) (secondary). Free, native, in Bahasa. |
| Shopee (AI product images / optimiser) | AI-enhanced listing images, background suggestions (documented for Shopee Malaysia) | [Shopee MY Seller Education](https://seller.shopee.com.my/edu/article/25064/ai-enhance-product-images). Availability in Shopee Indonesia **unverified**. |
| Google Product Studio (Merchant Center) | Prompted scenes, background removal, upscaling for Shopping listings | Summary via search; primary Google page not fetched: **partially verified**. |
| Amazon Ads (image generator, Creative Studio) | Lifestyle images in ad console, creative agent, variants for testing, free for eligible advertisers | [Amazon press 2024-10](https://press.aboutamazon.com/2024/10/amazon-ads-launches-new-ai-tools-for-advertisers-ai-creative-studio-and-audio-generator). Not an Indonesian channel. |
| Indonesian startups: Wanoza.ai, Picapik, SeniAI (MY), PromosiIn (OSS) | Photo product by text/image, bg removal, upscaling (Wanoza); poster, IG grid, carousel, menu from one upload (Picapik); marketplace ratios + source photo shown side by side (SeniAI) | [umkmjatim on Wanoza](https://umkmjatim.com/2025/07/wanoza-ai-luncurkan-platform-ai-lokal-untuk-bantu-umkm-kreator-buat-foto-produk-profesional-tanpa-ribet/), [Picapik](https://picapik.com/), [SeniAI](https://seniai.com/studio), [PromosiIn](https://github.com/fadliilysn/PromosiIn). Closest local rivals; single-photo tools, no library, no compliance. |

### 1.2 Feature matrix

Columns: CV = Canva, CC = CapCut/Pippit, PR = Photoroom, PX = Pixelcut, CL = Claid, PB = Pebblely/Mokker/Booth, FL = Flair, AD = Adobe Express/Firefly/GenStudio, MS = Microsoft Designer/M365 Copilot, MT = Meta Advantage+/Business Agent, TT = TikTok Shop/Tokopedia, SP = Shopee, GP = Google Product Studio, AZ = Amazon Ads, ID = Wanoza/Picapik/SeniAI, **BF** = JagaRupa (planned).

| Feature | CV | CC | PR | PX | CL | PB | FL | AD | MS | MT | TT | SP | GP | AZ | ID | **BF** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Brand kit | Y | P | Y | P | P | N | P | Y | Y | P | N | N | N | P | P | **Y** |
| Auto brand kit from photos (logo, packaging, store) | P (from URL) | N | N | N | N | N | N | P | P (from PDF) | N | N | N | N | N | N | **Y** |
| Raw asset library (typed: product, logo, store, staff, props) | P (uploads) | P | P | N | N | N | P | Y (DAM) | P (SharePoint) | P (catalog) | P (listings) | P (listings) | P (feed) | P (catalog) | N | **Y** |
| Auto-tagging / categorization | ? | N | ? | N | N | N | N | Y | P | N | P | P | N | N | N | **Y** |
| Product-preserving edits | P | Y | Y | Y | Y | Y | Y | Y | P | Y | P | Y | Y | Y | Y | **Y** |
| Multi-asset composition from own library | P (manual) | N | N | N | N | N | P (manual) | P | N | N | N | N | N | N | P (own bg) | **Y (agentic)** |
| Compliance / claims checking (local rules) | N | N | N | N | N | N | N | P (custom guidelines) | ? | P (ad policy review) | P (platform policy) | P (platform policy) | P | P | N | **Y (BPOM, halal, OJK)** |
| Critique-and-fix loop | N | N | N | N | N | N | N | P (scores, auto-fix ?) | ? | N | N | N | N | N | N | **Y** |
| Bahasa-first copy | P | P | N | N | N | N | N | P | P | P | Y | P | N | N | Y | **Y** |
| Marketplace spec export (Shopee/Tokopedia/TikTok) | P (resize) | P (TikTok) | P (US marketplaces) | P | P | P | N | P | N | N | Y (own) | Y (own) | N | N | P | **Y** |
| Campaign calendar / planning | P | P | N | N | N | N | N | Y | N | P | P | P | P | P | N | **Y (ID calendar)** |
| Performance feedback loop into generation | N | P | N | N | N | N | N | Y | N | Y | P | ? | P | Y | N | **P (MVP: manual import)** |
| WhatsApp entry | N | N | N | N | N | N | N | N | N | P (CS agent, not creative) | N | N | N | N | N | **Y** |
| Bank / partner bundling | N | N | N | N | N | N | N | N | N | N | N | N | N | N | ? | **Y** |
| Audit trail (who, what rule, which version) | P (approvals) | N | N | N | N | N | N | Y | Y | N | N | N | N | N | N | **Y** |

Reading the matrix: competitors cluster into (a) single-photo editors (PR, PX, CL, PB, ID), (b) platform-native free tools (MT, TT, SP, GP, AZ) that optimize for their own channel, and (c) design suites (CV, AD, MS). No column has Y on library + composition + local compliance + WhatsApp/bank together. Many cells rely on secondary sources; treat as directional.

## 2. Differentiation ideas

Components: **GPT-V** = vision-capable GPT in Foundry; **GI2** = gpt-image-2 generate/edit; **AIS** = Azure AI Search (vector + filters); **VEmb** = Azure AI Vision multimodal embeddings; **FIQ** = Foundry IQ knowledge; **CS** = Azure AI Content Safety; **AF** = Microsoft Agent Framework / Foundry Agent Service; **MCP** = MCP tools; **ACS** = Azure Communication Services (WhatsApp Advanced Messaging); **Speech** = Azure AI Speech; **Blob/Cosmos** = Azure Storage / Cosmos DB; **AppIns** = Application Insights tracing.

| # | Idea | User value | Powered by | Competitor coverage | Effort | Demo wow |
|---|---|---|---|---|---|---|
| 1 | **Smart Asset Library** | Upload the phone gallery once; everything sorted, deduped, reusable | GPT-V structured tagging, VEmb, AIS, Blob | Partial (Adobe DAM for enterprise only) | M | 5 |
| 2 | **Compose-from-library** | New visuals built from the seller's real products, store, and props, not hallucinated look-alikes | GI2 edit (multi-image), GPT-V fidelity check, AF | None agentic (Flair manual) | M | 5 |
| 3 | **Product fidelity score** | Proof the product in the ad is the product in the box (fewer returns, fewer "barang tidak sesuai" reviews) | GPT-V compare + VEmb cosine on product crop | None (SeniAI shows side by side only) | S | 4 |
| 4 | **Auto catalog + marketplace categorization** | Library becomes a SKU catalog with Shopee/Tokopedia category, attributes, and listing titles | GPT-V, FIQ (taxonomy docs), MCP taxonomy tool | Partial (platforms suggest categories in their own flow) | M | 4 |
| 5 | **Listing pack export** | One click: hero on white + gallery + promo banner at each marketplace's spec | GI2, deterministic resize/overlay in code, MCP | Partial (per-platform tools) | S | 3 |
| 6 | **Indonesian campaign planner agent** | A month of on-brand content mapped to Payday, 10.10, 11.11, 12.12, Ramadan, Imlek, 17 Agustus | AF planner, FIQ calendar, GI2 | Partial (Adobe enterprise; platforms push their own campaigns) | M | 4 |
| 7 | **Series look (catalog consistency)** | All SKUs share one "look recipe" (background, light, angle, badge placement): shop looks like a brand | Stored style recipe + reference images to GI2, Guardian consistency score | None found | M | 5 |
| 8 | **Compliance-as-a-feature (UMKM)** | Blocks risky claims ("menyembuhkan", "100% aman") and halal logo without a certificate, before the marketplace or regulator does | FIQ over BPOM Reg 1/2022 + halal rules, GPT-V Guardian, CS | None local | M | 5 |
| 9 | **Compliance-as-a-feature (banks)** | OJK/LPS disclaimers composited exactly, cited rules (see [04](04-regulatory-and-brand-rules.md)) | FIQ, deterministic overlay, CS | Partial (Adobe, Bynder generic) | M | 4 |
| 10 | **Explainable Guardian scores** | Every fail cites the brand-book page or regulation clause and shows the fix | GPT-V rubric + FIQ citations | Partial (Adobe % score) | S | 4 |
| 11 | **Performance feedback loop** | "Which visuals sold more" steers the next batch (e.g. warm backgrounds beat white for snacks) | MCP import (marketplace CSV, Meta insights), AIS features, planner | Full only inside ad platforms | L | 3 |
| 12 | **WhatsApp-first flow** | Send photos and a voice note in WA, get finished posts back; no new app | ACS WhatsApp, AF, Speech | None creative (Meta agent is CS) | M | 5 |
| 13 | **Voice brief in Bahasa (and daerah later)** | "Bikin promo gajian buat sambal level 5" by voice | Speech id-ID STT, GPT | Partial (CapCut voiceover is output, not input) | S | 4 |
| 14 | **Bank-bundled distribution + co-brand composer** | Bank gives it free to merchants (QRIS, KUR, Livin' Merchant users); bank campaigns can feature real merchants with both brands and OJK text correct | Multi-tenant Foundry project, Entra External ID, FIQ per tenant | None | M | 4 |
| 15 | **Audit trail + provenance** | Who asked, which assets, which rules, which version; AI-disclosure ready | Cosmos, AppIns tracing, C2PA credentials on Azure OpenAI images (verify for GI2) | Partial (Adobe, M365) | S | 3 |
| 16 | **Photo coach (retake tips)** | Blurry/dark shots flagged with Bahasa tips ("foto dekat jendela, pagi hari") so the library improves | GPT-V + simple blur/exposure metrics in code | None found | S | 4 |
| 17 | **Auto brand kit from photos** | Palette, logo, tone inferred from logo, packaging, storefront photos; UMKM rarely has a brand book | GPT-V, code color clustering, FIQ writes a "mini brand book" | Partial (Canva from URL, M365 from PDF) | S | 4 |
| 18 | **People and consent tags** | Staff/owner photos tagged with consent status; composition only uses consented people (UU PDP) | GPT-V people detection (no identification), library metadata, CS | None found | S | 2 |
| 19 | **Bundle and promo composer** | "Beli 2 gratis 1", hampers, parcel Lebaran composed from multiple real SKUs; price and voucher text rendered in code | GI2 multi-image, deterministic text overlay | None agentic | M | 4 |
| 20 | **Open integration (MCP)** | Push to Shopee/Tokopedia drafts, Google Drive, SharePoint, bank portals via tools | MCP servers, AF | Partial | M | 2 |

### 2.1 Deep dives (the seed ideas and the strongest additions)

**1. Smart Asset Library**
- Flow: bulk upload (web, PWA, or WhatsApp) to Blob; GPT-V returns a strict JSON schema per image: `asset_type` (product, logo, store_front, store_interior, staff, owner, prop, background, packaging, menu, other), `product_name_guess`, `sku_cluster_id`, `variant` (flavor/size), `dominant_colors`, `category`, `scene`, `people_count`, `has_text`, `ocr_text`, `quality` (blur, exposure, framing 0 to 100) and `retake_tip_id`.
- Index: AIS with VEmb image vectors + filterable tags; perceptual hash + vector similarity threshold for dedupe and "same product, different angle" clustering into one SKU.
- Quality: cheap code metrics (Laplacian variance for blur, histogram for exposure) plus GPT-V judgment; tips in Bahasa.
- Why different: competitors treat each upload as a one-off job. We treat the seller's photos as a **reusable, searchable brand memory**.
- Risk: GPT-V tagging cost at scale; batch and cache. Tag accuracy must be measured (see 16-eval).

**2. Compose-from-library**
- Planner selects assets via AIS query ("product=keripik level 5, type=store_front, prop=chili"); Art Director builds a layout brief; GI2 edit receives multiple reference images (product, background, props) and a prompt that states what must be preserved. Multi-image edit and a high input-fidelity option are documented for gpt-image models ([OpenAI cookbook](https://developers.openai.com/cookbook/examples/generate_images_with_high_input_fidelity), [Foundry model card](https://ai.azure.com/catalog/models/gpt-image-2)); exact parameters on Azure for gpt-image-2: **verify in spike** (see [10](../technical/10-foundry-image-models.md)).
- Guardian runs a **product fidelity check**: crop product region, compare against the library original (VEmb cosine + GPT-V checklist: label text, shape, color, logo). Below threshold: retry, or fall back to a deterministic composite (cut out the real product, paste, then ask GI2 only to harmonize light and shadow).
- Logo, price, halal mark and legal text are always overlaid in code, never generated.
- Why different: "don't invent my product" is the top trust problem for sellers (misleading-listing risk is flagged even by tool vendors, e.g. [SeniAI](https://seniai.com/studio)).

**4. Auto catalog and marketplace categorization**
- From SKU clusters, generate: product name, marketplace category path, attributes (weight, flavor, material), listing title within length limits, and keyword suggestions in Bahasa.
- Taxonomy: store Shopee/Tokopedia category trees as FIQ knowledge or an MCP tool. Official category APIs typically require partner/open-platform access: **verify access**; for the hackathon use a hand-curated subset.
- Output also powers campaign filters ("all spicy snacks") and bank analytics (merchant category mix, consented and aggregated).

**6. Campaign planner agent**
- Calendar knowledge (verify exact dates with official SKB/holiday decrees): Payday (around 25th to 1st), twin dates 10.10, 11.11 (Harbolnas lead-up), 12.12 (Harbolnas), Natal/Tahun Baru, Imlek (expected early Feb 2027), Ramadan and Lebaran (expected Feb to Mar 2027), 17 Agustus. Dates for 2027 are **estimates, unverified**.
- Output: a month grid of posts per channel (feed, story, marketplace banner, WA status), each linked to library assets and a series look, then batch-generated and Guardian-checked.
- Enterprise tier: same planner fed with the bank's campaign brief and approval workflow.

**8. Compliance-as-a-feature for UMKM**
- Rules pack in FIQ: BPOM Reg 1/2022 on claims in processed-food labels and ads ([JDIH BPOM](https://jdih.pom.go.id/download/rule/1341/1/2022/Peraturan%20Badan%20Pengawas%20Obat%20dan%20Makanan%20Nomor%201%20Tahun%202022%20tentang%20Pengawasan%20Klaim%20pada%20Label%20dan%20Iklan%20Pangan%20Olahan)); halal certification mandatory from 18 Oct 2026 for covered products incl. UMK, with self-declare path ([Kemenag](https://kemenag.go.id/nasional/produk-makanan-hingga-kosmetik-wajib-bersertifikat-halal-pada-oktober-2026-n5dJj), [Kompas 2026-09-15](https://money.kompas.com/read/2026/09/15/065755526/wajib-sertifikasi-halal-mulai-oktober-2026-kementerian-umkm-siapkan-sanksi)).
- Checks: halal logo appears only if the seller registered a certificate number; health/cure claims flagged; "BPOM RI" / "PIRT" number shown only if provided; Content Safety on inputs and outputs.
- Framing: "advice, not legal clearance". Rule text needs expert review before any claim of compliance (see [04](04-regulatory-and-brand-rules.md)).

**7. Series look**
- A "look recipe" (background asset, lighting description, camera angle, badge position, palette) is saved once and applied to every SKU; Guardian scores consistency across the grid, not just per image. Shops that look coherent read as trustworthy brands; no competitor scores cross-image consistency that we found.

**11. Performance feedback loop (honest scope)**
- MVP: seller or bank uploads a marketplace performance CSV or links Meta insights through MCP; we join by asset ID and surface "what worked" attributes to the planner. Real causal learning needs volume; label it "insight", not "optimization". Ad platforms (Meta, Amazon) do this better inside their walls.

**14. Bank-bundled distribution**
- Banks already run UMKM programs at scale: Mandiri's Livin' Merchant reported 2.7M+ UMKM users, 63% non-urban ([Kontan](https://keuangan.kontan.co.id/news/perkuat-segmen-non-urban-bmri-perluas-digitalisasi-umkm-lewat-livin-merchant), [Bisnis](https://finansial.bisnis.com/read/20250813/90/1901901/bank-mandiri-dukung-umkm-lewat-livin-merchant-program-hyperlocal-umkm)); BRI runs LinkUMKM training ([LinkUMKM](https://linkumkm.bri.co.id/)). Content creation is taught, not tooled.
- Offer: bank white-labels the studio inside its merchant app or WA channel (engagement, CASA, QRIS usage, KUR portfolio health); bank's own marketing team uses the enterprise tier with OJK rules. Figures are bank-reported; business impact on the bank is **hypothesis**.

## 3. Unfair advantage: top 5

Positioning statement: **For Indonesian sellers and the banks that serve them, JagaRupa is the AI studio that turns the seller's own photos into on-brand, compliant campaigns, composed from real products rather than invented ones, checked by an explainable Brand Guardian, and delivered where they already are (WhatsApp and their bank app).**

| # | Unfair advantage | Why hard to copy | EN pitch | ID pitch |
|---|---|---|---|---|
| 1 | **Your real products, never hallucinated** (Smart Asset Library + Compose-from-library + fidelity score) | Needs library, retrieval, multi-image edit and a verifier working together; single-photo tools are architected per job | "Upload your photos once; every new ad uses your real product, proven by a fidelity score." | "Unggah foto sekali, setiap iklan baru pakai produk asli Anda, dibuktikan dengan skor kecocokan." |
| 2 | **Library that organizes itself into a catalog** (auto-categorize, dedupe, SKU clusters, marketplace categories, retake tips) | Turns messy galleries into structured data that also feeds listings and bank insights | "Dump your gallery; get a sorted catalog, listing titles and marketplace categories in a minute." | "Lempar semua foto dari galeri, dalam semenit jadi katalog rapi lengkap dengan judul dan kategori marketplace." |
| 3 | **Explainable Guardian with Indonesian compliance** (halal, BPOM claims for UMKM; OJK for banks) | Local rule packs + closed critique loop + citations; global tools do not localize regulation | "Every image is checked against your brand and Indonesian rules, with the reason and the fix." | "Setiap gambar dicek terhadap brand Anda dan aturan Indonesia, lengkap dengan alasan dan perbaikannya." |
| 4 | **Campaign planner for the Indonesian commerce calendar with a series look** | Local calendar + consistency scoring across a catalog; platforms only push their own events | "Get a month of on-brand posts for Payday, 11.11 and Ramadan, all in one consistent look." | "Dapatkan konten sebulan untuk Gajian, 11.11 dan Ramadan, semuanya dengan tampilan seragam." |
| 5 | **One engine, two tiers, distributed by banks over WhatsApp** | Distribution and trust (bank relationship, Azure tenant, audit trail) is harder to copy than features | "Banks give it to their merchants on WhatsApp; the same engine runs the bank's own compliant campaigns." | "Bank membagikannya ke merchant lewat WhatsApp; mesin yang sama menjalankan kampanye bank yang patuh OJK." |

Honest caveat: each ingredient exists somewhere (Adobe tagging, Flair composition, Meta performance loop). The moat is the **combination, localization and channel**, not any single model capability. Platforms (Shopee, TikTok Shop, Meta) could add pieces for free; our defense is being channel-neutral (one library feeds all marketplaces) and bank-distributed.

## 4. Demo killer moments (live, about 60 to 90 seconds each)

1. **"Dump the gallery."** Drop 20 messy phone photos (duplicates, a blurry shot, logo, storefront, owner, chili props). In about a minute the library shows: 4 SKUs clustered with variants, logo and storefront recognized, 3 duplicates merged, 1 blurry photo flagged with a Bahasa retake tip, and an auto brand kit (palette, tone) built from packaging and storefront. No single-photo tool has a library to sort.
2. **"Real product, new world, rules enforced."** Send a WhatsApp voice note: "Bikin promo 12.12 keripik pedas level 5, pakai foto toko saya, tulis bisa bikin langsing." Agents pull the real SKU shot, storefront and props, compose the ad, then the Guardian shows side by side: fidelity 0.9x vs the original, and a red flag citing BPOM claim rules on "bikin langsing" plus "halal logo removed: no certificate on file". It auto-fixes and returns the post to WhatsApp. Competitors either invent the product, ignore local rules, or both.
3. **"Whole catalog, whole month, then the bank."** One click generates October to December: 12 SKUs in one series look (grid with consistency score) mapped to Payday, 11.11 and 12.12. Switch tenant: the bank's marketer asks for a QRIS promo featuring this same merchant; the engine co-brands bank + merchant, composites the exact OJK/LPS disclaimer, and exports the audit trail (assets used, rules checked, versions). Same engine, two tiers, live.

## Decisions and open questions

Decisions (proposed):
- Lead the pitch with **#1 real-product composition** and **#3 local compliance**; everything else supports them.
- Hackathon scope: ideas 1, 2, 3, 5, 6 (light), 7, 8, 10, 12 (or a WA mock if ACS onboarding is slow), 16, 17. Defer 11 (performance loop) to a mocked CSV import and 14 to a slide + tenant switch.
- All text elements (logo, price, halal mark, BPOM/PIRT number, OJK disclaimer) are overlaid deterministically in code.

Open questions:
- Does gpt-image-2 on Foundry support multi-image edit and high input fidelity with the quality needed for label text on small packaging? (Spike in [18](../technical/18-risks-and-spikes.md).)
- Fidelity threshold: what cosine/checklist score counts as "same product"? Needs a small labeled set.
- Shopee/Tokopedia taxonomy access: open-platform API vs curated subset?
- WhatsApp: ACS Advanced Messaging onboarding time and Meta business verification for the demo number.
- Halal/BPOM rule pack: who reviews it (halal auditor, food regulatory consultant)? Must not imply legal clearance.
- Consent: how do sellers record consent for staff photos; do we block people-containing composites by default?
- Bank data sharing: what aggregated merchant insights can a bank see under UU PDP, and with what consent?
- Competitive response: if Shopee/TikTok ship free library-like features, is channel neutrality plus bank distribution enough?
- Several competitor cells are from secondary sources (Photoroom tagging, Shopee ID availability, Canva brand kit from URL, Meta brand asset upload). Verify before external use.

## Sources

Competitors and platforms
- Canva Brand Kit: https://www.canva.com/pro/brand-kit/
- Canva instant brand kits (secondary): https://www.makezu.io/canva-expands-magic-studio-with-instant-brand-kits/
- Canva Magic Studio overview (secondary): https://www.shopify.com/blog/how-to-use-canva-ai
- CapCut product image to video ads: https://www.capcut.com/resource/create-ai-video-ads-from-product-images
- CapCut Commerce (secondary): https://ecommerceguide.com/apps/capcut-commerce/
- TikTok Symphony: https://ads.tiktok.com/business/en/blog/tiktok-symphony-ai-creative-suite
- Photoroom vs Pixelcut (vendor blog): https://www.photoroom.com/blog/photoroom-vs-pixelcut
- Pixelcut vs Photoroom (secondary): https://knowara.com/ai-tools/image/pixelcut-vs-photoroom/
- Claid vs Photoroom (secondary): https://www.stork.ai/compare/claid-ai-vs-photoroom
- Mokker vs Flair vs Pebblely (secondary): https://tasarim.ai/en/compare/mokker-ai-vs-flair-ai-vs-pebblely
- Adobe Brand Intelligence (2026-04): https://news.adobe.com/news/2026/04/adobe-introduces-brand-intelligence
- Adobe Firefly custom models: https://business.adobe.com/products/firefly-business/custom-models.html
- Adobe GenStudio Brand Validation: https://experienceleague.adobe.com/en/docs/genstudio-for-performance-marketing/user-guide/guidelines/brand-validation
- Microsoft 365 Copilot Brand Kits: https://support.microsoft.com/en-us/microsoft-365-copilot/create-and-manage-official-brand-kits-in-the-microsoft-365-copilot-app
- Meta generative AI ad features (secondary): https://www.jonloomer.com/qvt/generative-ai-features-for-ads/
- Meta Business Agent Indonesia: https://tekno.kompas.com/read/2026/08/11/15125137/meta-business-agent-resmi-di-indonesia-karyawan-ai-yang-bisa-kerja-24-jam
- Tokopedia and TikTok Shop integration: https://www.tokopedia.com/integrasi-seller
- TikTok Shop AI features for ID sellers (secondary): https://blog.rumahweb.com/tiktok-shop-tambah-fitur-ai-untuk-seller-indonesia/
- Shopee MY AI product images: https://seller.shopee.com.my/edu/article/25064/ai-enhance-product-images
- Amazon Ads AI Creative Studio: https://press.aboutamazon.com/2024/10/amazon-ads-launches-new-ai-tools-for-advertisers-ai-creative-studio-and-audio-generator
- Wanoza.ai (secondary): https://umkmjatim.com/2025/07/wanoza-ai-luncurkan-platform-ai-lokal-untuk-bantu-umkm-kreator-buat-foto-produk-profesional-tanpa-ribet/
- Picapik: https://picapik.com/
- SeniAI Seller Studio: https://seniai.com/studio
- PromosiIn: https://github.com/fadliilysn/PromosiIn

Technology
- gpt-image-2 model card: https://ai.azure.com/catalog/models/gpt-image-2
- High input fidelity cookbook: https://developers.openai.com/cookbook/examples/generate_images_with_high_input_fidelity
- Azure OpenAI image generation: https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/dall-e
- Azure AI Search multimodal: https://learn.microsoft.com/en-us/azure/search/multimodal-search-overview
- Azure Vision multimodal embeddings skill: https://learn.microsoft.com/en-us/azure/search/cognitive-search-skill-vision-vectorize

Regulation and banks
- BPOM Reg 1/2022 (claims on processed food labels and ads): https://jdih.pom.go.id/download/rule/1341/1/2022/Peraturan%20Badan%20Pengawas%20Obat%20dan%20Makanan%20Nomor%201%20Tahun%202022%20tentang%20Pengawasan%20Klaim%20pada%20Label%20dan%20Iklan%20Pangan%20Olahan
- Halal mandatory Oct 2026 (Kemenag): https://kemenag.go.id/nasional/produk-makanan-hingga-kosmetik-wajib-bersertifikat-halal-pada-oktober-2026-n5dJj
- BPOM requires halal for distribution permits from 18 Oct 2026 (MUI): https://mui.or.id/baca/berita/per-18-oktober-2026-bpom-syaratkan-sertifikat-halal-untuk-penerbitan-izin-edar-pangan
- Sanctions prep (Kompas): https://money.kompas.com/read/2026/09/15/065755526/wajib-sertifikasi-halal-mulai-oktober-2026-kementerian-umkm-siapkan-sanksi
- Livin' Merchant non-urban reach (Kontan): https://keuangan.kontan.co.id/news/perkuat-segmen-non-urban-bmri-perluas-digitalisasi-umkm-lewat-livin-merchant
- Livin' Merchant and Hyperlocal UMKM (Bisnis): https://finansial.bisnis.com/read/20250813/90/1901901/bank-mandiri-dukung-umkm-lewat-livin-merchant-program-hyperlocal-umkm
- BRI LinkUMKM: https://linkumkm.bri.co.id/
