# 99. Synthesis: research phase

> **Descoped 2026-09-30:** banking/enterprise removed, see [constitution v2.0.0](../../.specify/memory/constitution.md). Historical research; bank-tier content in sections 2, 5, 6, 8 (and elsewhere) is no longer in scope. Do not implement bank, enterprise-tier or OJK features from this document.
>
> **Also dropped 2026-09-30:** voice brief (015) was removed by the user; sellers type the brief.

> Consolidates every research doc (00, 01 to 08, 10 to 22, brand book) into one position. **Product name: JagaRupa** (chosen by the user on 2026-09-29; trademark check pending, see L13). "BrandForge" was the earlier working name. Demo brands are fictional: bank **Nusantara Prima** (enterprise tier) and a UMKM food seller (hero demo). Date: 2026-09-29. Not legal advice.

## 1. Executive summary

| Question | Answer |
|---|---|
| **What** | An agentic, on-brand campaign image studio on Microsoft Foundry. It turns a seller's own photos (or a bank's brand book) plus a short brief into channel-ready visuals composed from **real products**, checked by an explainable **Brand Guardian** against the brand and Indonesian rules (OJK, BPOM, halal, marketplace, consumer protection), with legal text and logos typeset in code, human approval and an audit trail. |
| **Who** | **UMKM sellers** (60+ million units, 25.4M digitally onboarded; hero demo and self-serve tier) and **banks / enterprise** (paid tier and distribution partner that bundles the tool for UMKM and KUR borrowers). Builder: MII, Microsoft partner in Indonesia. |
| **Why now** | (1) **Mandatory halal certification** for food, beverages, cosmetics and more applies to micro and small businesses from **18 Oct 2026** ([08](business/08-differentiation.md)); a "halal logo only if certified" check is timely and demoable. (2) **UMKM AI adoption gap**: 53% of surveyed UMKM already use AI for images, but 76% of Indonesian adopters are stuck at basic use cases and 57% cite skills as the top barrier ([07](business/07-umkm-segment.md)); they use generic tools that know neither their brand nor the rules. (3) **OJK PADK 37/2025** (in force 2 Dec 2025) codified detailed ad rules for banks ([04](business/04-regulatory-and-brand-rules.md)). (4) 71% of marketers expect 5x content demand by 2027 on flat budgets ([01](business/01-problem-and-market.md)). (5) Platforms give away free single-photo AI tools, so the value moves to **grounding, local compliance and distribution** ([08](business/08-differentiation.md)). |
| **Why the Microsoft stack** | Every hackathon module is a visible feature: Foundry models (GPT-6 text and vision, a user-selectable image engine with `gpt-image-2` as default), Foundry IQ over brand books and shared playbooks, MCP tools with guardrails, multimodal RAG on AI Search (Smart Asset Library, find similar), Agent Framework multi-agent loop. It runs in the customer's Azure tenant with Content Safety, Prompt Shields, C2PA provenance and managed identity, which banks require and consumer SaaS rivals lack ([00](00-event-brief.md), [02](business/02-competitors.md)). |

## 2. Strategic direction (decided)

> **Confirmed by the user on 2026-09-29: UMKM sellers are the primary customer and hero demo.** The bank tier stays secondary: it acts as a distribution partner (bundling for UMKM/KUR borrowers) and an optional enterprise extension, not the main product focus.

**One engine, two tiers.** Both tiers resolve to the same `{profile, rubric, rules_packs}` object; the engine never branches on tier. Tier differences are data (criteria weights, hard gates, rule packs, quality settings), not code ([19](technical/19-auto-brand-kit-and-umkm-flow.md)).

| Dimension | UMKM tier (hero demo, self-serve) | Bank / enterprise tier (paid + distribution) |
|---|---|---|
| Brand source | **Auto Brand Kit** from logo + 3 to 10 product photos + 5 optional questions; versioned in Cosmos | Brand book PDF (e.g. [Nusantara Prima brand book](assets/brand-book-spec.md)) via Foundry IQ + curated rubric YAML |
| Assets | **Smart Asset Library** (auto-categorize, dedupe, quality score, retake tips) | Past approved campaigns library |
| Rules pack | Marketplace (Shopee, Tokopedia/TikTok Shop), BPOM food/cosmetic claims, BPJPH halal, UU PK 8/1999, EPI, PDP | OJK (POJK 22/2023, PADK 37/2025), LPS, EPI, PDP, AI disclosure |
| UI | Mobile-first PWA, Bahasa-first, forms and photos (no prompt box), share to WhatsApp | Web studio, brief form, approval workflow, audit trail, roles |
| Quality / loops | `low` drafts, `medium` final, never `high`; max 2 refines | `medium` in loops, `high` final; max 3 refines |
| Payer | Free via bank bundle (bank pays about IDR 20k per MAU/month), self-serve credits from IDR 29k | Per-brand platform fee IDR 20 to 35M/month + overage + MII implementation |
| Role of the bank | n/a | Fictional **Nusantara Prima** bundles the tool for its UMKM/KUR borrowers (B2B2C) and uses the enterprise tier for its own campaigns with the brand-book PDF + OJK rules pack |

Positioning: "Canva makes it pretty; we make it **yours and safe**." Lead with (1) real-product composition and (2) local compliance ([08](business/08-differentiation.md)).

## 3. Key findings

### 3.1 Business

| Area | Finding | Source |
|---|---|---|
| Market (enterprise) | Creative automation about USD 4.2B (2024, secondary); GenAI marketing productivity pool USD 463B/yr (McKinsey); 77% to 81% of firms see off-brand content; enforcement, not documentation, is the gap; brief to approved asset about 3 to 15 working days | [01](business/01-problem-and-market.md) |
| Market (UMKM) | About 64 to 66M UMKM (30.2M verified), 61% of GDP, 97% of jobs; 25.45M onboarded digitally; about 66% to 70% use Shopee as main platform; studio photo IDR 99k+ each, so 30 photos is about IDR 3M; 1% activation of one large bank's KUR base is about 38k UMKM | [07](business/07-umkm-segment.md) |
| Competitors (enterprise) | Adobe GenStudio (Brand Validation) is the closest analog; Canva, Jasper, Typeface, Pencil generate; Bynder/Frontify check but do not generate; M365 Copilot Brand Kits is a complement. Gaps: no closed critique loop, no deterministic legal text, no OJK rules, no in-tenant deployment | [02](business/02-competitors.md) |
| Competitors (UMKM) and differentiation | Single-photo background swap is table stakes (Photoroom, Pixelcut, Claid, Wanoza, Picapik, platform tools). Nobody combines a typed library of the seller's own assets + agentic composition with fidelity check + Indonesian-rules critic + bank/WhatsApp distribution. Threats: free platform tools, Canva reach, Meta AI in WhatsApp. Moat is the combination, localization and channel | [08](business/08-differentiation.md), [07](business/07-umkm-segment.md) |
| Personas (bank) | P1 Rina (Head of MarComm, buyer), P2 Dimas (designer), P3 Sari (Compliance, veto), P4 Fajar (social); human sign-off always mandatory | [03](business/03-personas-and-jtbd.md) |
| Personas (UMKM) | Bu Sari (home F&B, WhatsApp + Shopee, Lebaran hampers), Mas Dimas (batik, IG + TikTok Shop), Pak Wayan (craft exporter, bilingual catalog). Design: mobile PWA, 3 taps, Bahasa santai, results under 1 min on 4G | [07](business/07-umkm-segment.md) |
| Regulatory (bank) | Mandatory "berizin dan diawasi oleh Otoritas Jasa Keuangan" (POJK 22/2023 Ps.35); no OJK logo; Bahasa Indonesia mandatory; PADK 37/2025 bans unsupported superlatives, conditional "gratis", "aman/bebas risiko"; LPS disclaimer above TBP; SPESIMEN on money; 33 REG-* rules | [04](business/04-regulatory-and-brand-rules.md) |
| Regulatory (UMKM) | 29 machine-checkable rules: MKT-* (cover images text-free), BPOM-FOOD/COS (no cure claims, registration numbers match profile), HAL-01..04 (halal logo only with certificate, official logo composited by code), UUPK, EPI, PDP, AI-01. Marketplace and halal specs partly unverified (behind seller login) | [07](business/07-umkm-segment.md) |
| Business model | Enterprise: mid-size bank saves about IDR 92M/month, 76% lower cost per hero, 82% fewer hours, payback about 6 months. UMKM: freemium 5 assets, Paket Hemat IDR 29k, Juragan IDR 59k/month, bank bundle IDR 20k per MAU; margins about 35% to 38% at 50% use, negative at full use without fair-use caps | [05](business/05-business-model-and-value.md), [07](business/07-umkm-segment.md) |
| Unit economics | Enterprise hero about USD 1.7; UMKM run about USD 0.141 with GPT-6 (Luna `xhigh`, Sol `high` on borderline runs only) + `gpt-image-2` and the 2-loop cap (0.192 if Sol judges every run, range 0.09 to 0.43); both estimates (see C8) | [05](business/05-business-model-and-value.md), [07](business/07-umkm-segment.md), [19](technical/19-auto-brand-kit-and-umkm-flow.md), [22](technical/22-model-selection.md) |
| Naming | Former working name "BrandForge" collides with 3 live AI brand products; shortlist JagaRupa (top), Rupalaras, Citraloka; desk check only. **JagaRupa chosen by the user (2026-09-29)** | [06](business/06-naming.md) |

### 3.2 Technical

| Doc | Finding |
|---|---|
| [10 Image models](technical/10-foundry-image-models.md) | `gpt-image-2` GA (Global Standard); custom sizes in multiples of 16 (1088x1088, 1088x1920, then crop); edit with up to 16 inputs and masks; base64 only; C2PA on output; default 5 images/min; 10 to 60 s per image; `gpt-image-1` limited access and retiring 2026-10-23; FLUX.1-Kontext-pro fallback |
| [11 Foundry IQ](technical/11-foundry-iq.md) | KB = agentic retrieval on AI Search; Blob knowledge source over the brand book + `brand-rules.md` with rule ids; `low` effort planning is preview, `minimal` extractive is GA; KB doubles as an MCP server for a Foundry prompt agent |
| [12 Agent Framework](technical/12-agent-framework-and-service.md) | Agent Framework 1.19.0 GA; graph `WorkflowBuilder` with conditional loop edge and attempt counter; progress via intermediate outputs; loop verified locally with stubs; new workflow per run; Foundry portal workflows are preview and retire 2026-12-01 |
| [13 Guardrails](technical/13-guardrails-and-safety.md) | Custom guardrail `jr-guardrail` on every deployment; Foundry agent guardrails do not cover in-process agents, so tool/MCP output is screened in middleware with Prompt Shields; Content Safety weak on Bahasa; brand rules deterministic in code |
| [14 Multimodal RAG](technical/14-multimodal-rag.md) | Push-mode `jagarupa-assets` index: GPT verbalization + `text-embedding-3-large` + hybrid + semantic ranker (GA); optional image vector; top 2 references feed Images Edit |
| [15 MCP](technical/15-mcp-tools.md) | Own server on `mcp` 2.2 in a separate container (Agent Framework pins `mcp<2`); stateless HTTP; flat schemas (Foundry rejects `anyOf`); tools `find_similar_assets`, `list_campaigns`, `validate_channel_spec`, `save_asset`; `x-api-key` for hackathon |
| [16 Eval and observability](technical/16-eval-and-observability.md) | OTel GenAI spans to App Insights + `jagarupa.*` attributes; 10 golden briefs incl. 2 must-refuse; endpoint-based custom evaluator with an independent vision judge; local red-team scan |
| [17 Platform](technical/17-platform-and-deploy.md) | ACA `web` + `api` + MCP app; 240 s ingress cap needs background job + resumable SSE with Cosmos events; one user-assigned identity; `azd` from `get-started-with-ai-agents` + AVM; AI Search Basic; hackathon cost about USD 25 to 45 |
| [18 Risks and spikes](technical/18-risks-and-spikes.md) | Region verdict superseded by per-service placement ([21](technical/21-region-placement.md)); 26 risks (R23 to R26 added for GPT-6, image engines and `xhigh` latency/cost); 11 day-0 spikes (S1 to S11, S11 = image engine parity); build capacity is not a constraint, integration drift is (R20) |
| [19 Auto Brand Kit and UMKM flow](technical/19-auto-brand-kit-and-umkm-flow.md) | Palette in code (k-means + CIELAB merge + WCAG), GPT only names colors; OFL font whitelist; kit in Cosmos, no per-UMKM KB; product fidelity by segment + masked scene edit + **composite-back** + pHash/SSIM/delta E/OCR/vision checks; Azure Vision background removal retired, use rembg/BiRefNet; ACS WhatsApp sign-ups close 2026-10-23; marketplace specs unverified; multi-tenant isolation per store; credits + weighted fair queue |
| [20 Anti AI slop](technical/20-anti-ai-slop.md) | Taxonomy of image, copy and UI tells; 28 prevention techniques (library-first, shot spec, style presets, LUT/grain in post, banned phrases EN/ID, register presets, pick 1 of 4); **Slop Detector** rubric extension (code, text, vision checks; 3 hard gates; fix-in-post does not consume loops); blind A/B/C eval vs raw `gpt-image-2` and Canva |
| [21 Region placement](technical/21-region-placement.md) | Per-service regions: Indonesia Central has no Foundry/AI resources (ARM, Foundry region list, model tables) but hosts ACA, Cosmos serverless, Blob, Key Vault, monitoring, ACR; Foundry + all models + Content Safety + evals + red teaming in East US 2 (East US has no `gpt-image-*`); Vision embeddings + OCR in East US; AI Search + Foundry IQ in Sweden Central (only tier 3 service); inference and the Search index leave Indonesia |
| [22 Model selection](technical/22-model-selection.md) | User decision 2026-09-29: **GPT-6** for all chat, reasoning and vision roles (`chat` = `gpt-6-luna` at `xhigh`, `vision-judge` and `chat-fallback` = `gpt-6-sol` at `high` as the ceiling; `gpt-6-astra` excluded by user decision), available in East US 2 Global Standard and Data Zone US (no placement change); **exception** `kb-model` = `gpt-5.6-luna` because Foundry IQ does not support GPT-6; two-stage Guardian (Luna first pass, Sol final verdict: `JUDGE_ESCALATION_MODE=borderline` for UMKM, `always` for enterprise); **user-selectable image engine** (default `gpt-image-2`; `gpt-image-2.5-flare`, `FLUX.2-pro`, `MAI-Image-2.6-Flash` **PREVIEW**; enterprise `gpt-image-2.5-sunburst`) behind a provider abstraction; `gpt-image-2` now priced in the Retail Prices API; UMKM run about USD 0.141 (borderline escalation + 2-loop cap), 0.192 with Sol on every run |
| [09 Channel image specs](business/09-channel-image-specs.md) | Shopee, Tokopedia/TikTok Shop, Lazada, Blibli, Google Merchant, Instagram, Facebook, WhatsApp, TikTok, ShopeeFood/GoFood/GrabFood specs; generation plan (gpt-image-2 sizes plus crop); 32 machine-readable `channel_packs`; CH-xxx Guardian checks; 12 items need a logged-in seller account |
| [Brand book](assets/brand-book-spec.md) | Nusantara Prima source of truth: palette (Indigo Tarum `#2B2D6E`, Kunyit Gold `#E3A21A`), logo rules, footers LF-01 to LF-10, channel specs, YAML Guardian rubric (8 weighted criteria, 22 hard gates, pass 80/100); demo product Tabungan Prima Muda |

## 4. Reconciled contradictions

| # | Topic | Conflicting statements | Resolved position |
|---|---|---|---|
| C1 | Image model | [00](00-event-brief.md), [03](business/03-personas-and-jtbd.md), [05](business/05-business-model-and-value.md), [brand book](assets/brand-book-spec.md) assume `gpt-image-1`; [14](technical/14-multimodal-rag.md) keeps it as an option; [10](technical/10-foundry-image-models.md), [18](technical/18-risks-and-spikes.md) say limited access, retiring | **`gpt-image-2` (GA) as the default engine everywhere**; since 2026-09-29 the engine is user-selectable (L15, [22](technical/22-model-selection.md)); the per-engine run cost is image cost + about 0.047 (borderline escalation) or + 0.079 (always-escalate) since the GPT-6 effort policy. `gpt-image-1` retires **2026-10-23**; out of scope |
| C2 | Region | [11](technical/11-foundry-iq.md) Southeast Asia for Search; [14](technical/14-multimodal-rag.md) SEA if models allow, else Sweden/East US 2; [07](business/07-umkm-segment.md) asks about Indonesia Central; [17](technical/17-platform-and-deploy.md) Sweden Central | **Per-service placement** ([21](technical/21-region-placement.md)), user priority Indonesia Central > East US/East US 2 > Sweden Central: app + data in **Indonesia Central**; Foundry, models, Content Safety, evals in **East US 2**; Vision embeddings + OCR in **East US**; AI Search + Foundry IQ in **Sweden Central** (Indonesia Central has no Foundry/AI resources and no semantic ranker or agentic retrieval; East US and East US 2 block new Search). Model processing and the Search index leave Indonesia; originals and outputs stay (UU PDP caveat) |
| C3 | OJK disclaimer wording | [01](business/01-problem-and-market.md), [13](technical/13-guardrails-and-safety.md) cite "terdaftar dan diawasi"; [04](business/04-regulatory-and-brand-rules.md) and brand book cite POJK 22/2023 Ps.35 | **"berizin dan diawasi oleh Otoritas Jasa Keuangan"** (LF-01); "terdaftar" is a banned term (REG-OJK-02); **no OJK logo** (and no LPS logo); text only |
| C4 | Bank short name | [03](business/03-personas-and-jtbd.md), [07](business/07-umkm-segment.md) use "Bank Nusantara Prima (BNP)"; brand book says customer-facing short name is "Nusantara Prima" | Copy, visuals and pitch use **"Nusantara Prima"** or the full legal name; "BNP" only in internal docs, code and rule ids |
| C5 | WhatsApp entry | [08](business/08-differentiation.md) idea 12 and demo moment 2 send a WhatsApp voice note via ACS; [07](business/07-umkm-segment.md) calls the tier WhatsApp-native; [19](technical/19-auto-brand-kit-and-umkm-flow.md) finds ACS WhatsApp retiring 2028-09-30 with **no new onboarding from 2026-10-23** | No ACS WhatsApp. Demo moment uses an **in-app voice brief** (Bahasa speech to text) in the PWA plus **share-to-WhatsApp** (Web Share API with files, `wa.me` link). Partner CPaaS (Infobip, Telesign) is pilot scope |
| C6 | Product fidelity | [08](business/08-differentiation.md) suggests a "high input-fidelity option"; [20](technical/20-anti-ai-slop.md) flags conflicting cookbook statements and assumes masked edit; [19](technical/19-auto-brand-kit-and-umkm-flow.md): OpenAI says omit `input_fidelity` for `gpt-image-2`, masks are prompt-based and not pixel-exact | Do not rely on `input_fidelity` or masks. **Segment the product with rembg/BiRefNet, let the model paint only the scene, paste original product pixels back** (feathered edge, keep model shadow, color match), then verify (PROD-01/02, SLP-C09). Thresholds: start with [19 section 2.5](technical/19-auto-brand-kit-and-umkm-flow.md) values, calibrate on day 1; S2 confirms parameter behavior |
| C7 | Background removal | [08](business/08-differentiation.md) lists Azure AI Vision; [20](technical/20-anti-ai-slop.md) suggests `gpt-image-2` transparent output (preview); [19](technical/19-auto-brand-kit-and-umkm-flow.md): Azure AI Vision background removal **retired 2025-03-31**, transparency documented on Azure for `gpt-image-1` only | **rembg (BiRefNet/ISNet) in the `api` container**; Florence-2 / BiRefNet GPU as pilot option. Model transparency is regenerated pixels, never used for product cutouts |
| C8 | Cost per asset | [05](business/05-business-model-and-value.md): USD 1.7/hero at `gpt-image-1` prices; [10](technical/10-foundry-image-models.md): about USD 0.17 per high square image; [07](business/07-umkm-segment.md): UMKM about USD 0.14; [19](technical/19-auto-brand-kit-and-umkm-flow.md): USD 0.06 to 0.15 per 3-format pack | **Enterprise about USD 1.7 per hero (conservative ceiling); UMKM about USD 0.141 per run** (GPT-6 with Luna `xhigh` + Sol `high` only on borderline runs, `gpt-image-2`, 1 hero + 3 code resizes, 2 refine loops cap; target 0.14); **about USD 0.192** without the cap and with Sol judging every run (0.173 with the cap) ([22](technical/22-model-selection.md) section 2.2). Reasoning tokens bill as output; about 3K reasoning tokens per call is assumed (**UNVERIFIED**, measure in S1 and S3). `gpt-image-2` prices are now in the Retail Prices API, but per-image token counts remain estimates; replace with measured S1 and S11 `usage`. Other engines change the figure (22 section 3.4) |
| C9 | Foundry IQ scope | [08](business/08-differentiation.md) idea 14 "FIQ per tenant" and idea 17 "FIQ writes a mini brand book"; [11](technical/11-foundry-iq.md) one KB for the brand book | **Foundry IQ = enterprise brand books (one KB per enterprise tenant) + shared playbooks** (one "UMKM playbook" KB: marketplace, claims, halal/BPOM guidance). **UMKM brand kits live in Cosmos** (plus `brandbook.md` in Blob), not one KB per tenant (Basic tier caps at 15 KBs; indexing delay; kit fits in the prompt) |
| C10 | Build capacity | [00](00-event-brief.md) says solo, 8 to 12 build hours, ruthless scope (1 brand, 1 format) | **Not a constraint**: the user builds with parallel Copilot coding agents. The risk is **integration drift** (R20), mitigated by frozen contracts (OpenAPI, SSE event schema, asset record, MCP tool schemas), contract tests and a happy-path test on every PR |
| C11 | Event store and metadata | [12](technical/12-agent-framework-and-service.md) in-memory buffer; [15](technical/15-mcp-tools.md) Search index + Blob JSON; [17](technical/17-platform-and-deploy.md), [19](technical/19-auto-brand-kit-and-umkm-flow.md) Cosmos | **Cosmos DB** (tenants, brands, rules_packs, jobs/events, assets, usage_ledger) with hierarchical partition keys; in-memory queue only as the live SSE fan-out |
| C12 | Refine loops and pass marks | Brand book: 3 loops, pass 80; [19](technical/19-auto-brand-kit-and-umkm-flow.md) UMKM template: 2 loops, pass 75; [20](technical/20-anti-ai-slop.md) Slop Detector shares max 3 | Loop cap is **per tier (enterprise 3, UMKM 2)**; Slop Detector is a **separate gate** (pass 75, refine band 60 to 74); `fix: post` findings never consume a loop |
| C13 | Guardian stages and scale | Brand book: after composition; [12](technical/12-agent-framework-and-service.md): on base image, score 0 to 1; [13](technical/13-guardrails-and-safety.md), [16](technical/16-eval-and-observability.md) use ad hoc criteria | **Two stages**: in-loop Guardian on the base image, then a final gate on the composed asset. **Brand book section 12 shape is canonical**, 0 to 100 scale, for both tiers |
| C14 | Content Safety threshold | Brand book / [04](business/04-regulatory-and-brand-rules.md) / [19](technical/19-auto-brand-kit-and-umkm-flow.md): pass if severity at most 2; [13](technical/13-guardrails-and-safety.md) blocks at 2 | 0 passes, **2 flags `needs_review`**, 4 or above BLOCKER; confirm in S6 |
| C15 | Marketplace main image | [07](business/07-umkm-segment.md) MKT-SHP-01 no text (BLOCKER) and export 1024x1024; [19](technical/19-auto-brand-kit-and-umkm-flow.md) "minimal text" and 1200x1200 | **No text, logo, price or badge on any marketplace main image**; export **1200x1200 JPEG under 2 MB** via Mode A (cutout on white, no model call). Specs marked unverified until checked in Seller Centre |
| C16 | Image embeddings | [14](technical/14-multimodal-rag.md), [20](technical/20-anti-ai-slop.md) Cohere Embed v4; [18](technical/18-risks-and-spikes.md) says `embed-v-4-0` region unverified, Azure Vision 4.0 verified in Sweden Central (retires 2028-09-25) | **Azure Vision multimodal embeddings 4.0** (East US, [21](technical/21-region-placement.md)) for dedupe, find-similar and fidelity cosine; Cohere v4 only if deployable; text path (verbalization + `text-embedding-3-large`) remains the core |
| C17 | Persona name clash | "Sari" is the bank Compliance reviewer in [03](business/03-personas-and-jtbd.md) and "Bu Sari" is the UMKM hero in [07](business/07-umkm-segment.md) | Keep both for now, always qualified ("Bu Sari, seller" vs "Sari, Compliance"); rename one in the design spec (open question 7) |
| C18 | Demo scenario | [00](00-event-brief.md) KPR promo; [03](business/03-personas-and-jtbd.md) Tabungan Prima Muda, 4 formats; [07](business/07-umkm-segment.md) Lebaran hampers; [08](business/08-differentiation.md) keripik 12.12 | **Hero: UMKM F&B seller (sambal + keripik), 11.11 / Harbolnas 12.12 promo** (Lebaran is Feb to Mar 2027, too far for an October demo). **Act 2: Nusantara Prima** QRIS promo featuring the same merchant, plus Tabungan Prima Muda from the golden set |
| C19 | Text and vision models | [11](technical/11-foundry-iq.md), [12](technical/12-agent-framework-and-service.md), [16](technical/16-eval-and-observability.md), [18](technical/18-risks-and-spikes.md), [21](technical/21-region-placement.md) name `gpt-5-mini`, `gpt-5.4`, `gpt-5.4-mini`, `gpt-4.1` (Guardian choice left to S3) | **GPT-6 family** (user decision 2026-09-29, [22](technical/22-model-selection.md)): `chat` = `gpt-6-luna` (Brief, Copywriter, Brand Kit, first-pass Guardian/Slop), `vision-judge` = `gpt-6-sol` (final Guardian verdict, eval judge), `chat-fallback` = `gpt-6-sol`. Effort policy: Luna `xhigh` on every call, Sol `high` as the ceiling (never `max`); `gpt-6-astra` excluded by user decision (no `judge-premium`). `gpt-5-mini`, `gpt-5.4`, `gpt-4.1` deployments removed; older mentions are historical |
| C20 | KB model | [11](technical/11-foundry-iq.md), [21](technical/21-region-placement.md) point the Foundry IQ KB at `gpt-5-mini` or the `chat` deployment; the GPT-6 decision would make it GPT-6 | Foundry IQ does **not** support GPT-6 as a KB model (list ends at `gpt-5.6-*`), so **`kb-model` = `gpt-5.6-luna`** is the only non-GPT-6 text deployment; `jr-brand-agent` also falls back to it if Agent Service rejects GPT-6 |
| C21 | Channel specs and metadata | [19](technical/19-auto-brand-kit-and-umkm-flow.md) section 3 marked Shopee/Tokopedia/TikTok Shop UNVERIFIED and exports with `strip_exif: true`; Instagram feed assumed 1:1; food delivery treated like other channels | Use [09](business/09-channel-image-specs.md) `channel_packs` as the source of truth (32 packs). Export strips GPS/camera EXIF only and **keeps AI provenance metadata** (IPTC `DigitalSourceType`, required by Google Merchant Center). Instagram feed default **4:5 1080x1350** with text inside the 3:4 grid crop (Graph API rejects 3:4). Marketplace main images: no overlays. **Food delivery (ShopeeFood, GoFood, GrabFood): never generate; only crop/relight the seller's real photo** (ShopeeFood bans AI menu images) |

## 5. Locked decisions

| ID | Decision | Choice | Rationale | Source |
|---|---|---|---|---|
| L1 | Image model (default engine) | `gpt-image-2` (`image-gpt2`) as default engine: UMKM `low` drafts / `medium` final; enterprise `medium` loops / `high` final; other engines per L15; fallback via `IMAGE_MODEL_FALLBACK_ORDER` | GA, custom sizes, 16-input edit, masks, streaming, C2PA, built-in filter; `gpt-image-1` retiring | [10](technical/10-foundry-image-models.md), [19](technical/19-auto-brand-kit-and-umkm-flow.md), [22](technical/22-model-selection.md) |
| L2 | Region | **Per service** (priority Indonesia Central > East US/East US 2 > Sweden Central): **Indonesia Central** for ACA, ACR, Blob, Cosmos, Key Vault, Log Analytics/App Insights; **East US 2** for the Foundry resource + project, all model deployments (Global Standard; Data Zone US switch for pilot), guardrails, Content Safety, evals, red teaming; **East US** for Vision embeddings, Read OCR, optional `MAI-Image-2.6-Flash` engine; **Sweden Central** for AI Search + Foundry IQ only. 2 AI accounts + 1 Search; one location parameter per Bicep module; keyless cross-region | Data close to Indonesian users where possible; AI services absent from Indonesia Central; `gpt-image-2` only in East US 2 of the US pair; Search blocked in East US/East US 2 | [21](technical/21-region-placement.md), [18](technical/18-risks-and-spikes.md) |
| L3 | Orchestration | **Agent Framework graph workflow inside FastAPI**, background jobs + **resumable SSE** (`Last-Event-ID`, Cosmos events); new workflow per run; loop cap per tier; **one Foundry prompt agent** ("Ask the brand book") for the portal demo; **no Foundry portal workflows** (retire 2026-12-01) | Control, testability, 240 s ingress cap | [12](technical/12-agent-framework-and-service.md), [17](technical/17-platform-and-deploy.md) |
| L4 | Foundry IQ | Enterprise brand-book KB per enterprise tenant (Blob source, extractive, `low` default, `minimal` for refine lookups) + shared UMKM playbook KB; workflow calls retrieve directly and caches `BrandContext`; UMKM kits in Cosmos; KB model = `kb-model` (`gpt-5.6-luna`, GPT-6 unsupported as KB model) | Citable rules, GA fallback, KB limits | [11](technical/11-foundry-iq.md), [19](technical/19-auto-brand-kit-and-umkm-flow.md) |
| L5 | Multimodal RAG | Push-mode `jagarupa-assets` index with `tenant_id` filter: GPT verbalization + `text-embedding-3-large` + hybrid + semantic ranker; Azure Vision 4.0 image vector; pHash for dedupe; top 2 approved assets as style refs; logo never sent as a reference | GA core; powers Smart Asset Library, find similar, style memory | [14](technical/14-multimodal-rag.md), [08](business/08-differentiation.md), [18](technical/18-risks-and-spikes.md) |
| L6 | MCP server | Separate Container App, **MCP SDK v2** (`mcp` 2.2), stateless HTTP, `x-api-key`, `allowed_hosts`; **flat schemas without `anyOf`**; tools `find_similar_assets`, `list_campaigns`, `validate_channel_spec`, `save_asset` (never sets `approved`); `tenant_id` from server context only | Version split, Foundry schema limits, least privilege | [15](technical/15-mcp-tools.md), [19](technical/19-auto-brand-kit-and-umkm-flow.md) |
| L7 | Guardrails layering | G1 input gate (Prompt Shields, moderation, `jr-id-terms`, name checks) > G2 `jr-guardrail` on all deployments > G3 middleware on tool/MCP output > G4 image filters > G5 deterministic brand + rules-pack checks + Guardian > G6 copy rules > G7 Composer contrast + OCR > G8 human approval. Text, logos, halal mark, prices, registration numbers, OJK footer always rendered by Composer | Covers agent-guardrail gap and Bahasa gap; exact legal text | [13](technical/13-guardrails-and-safety.md), [04](business/04-regulatory-and-brand-rules.md), [07](business/07-umkm-segment.md) |
| L8 | Anti-slop pipeline + Slop Detector | Library-first edit with composite-back; validated shot spec (no free prompts); 4 to 6 style presets per brand with LUT; grain/vignette/sharpen in post; banned phrases EN/ID; register presets (ID written natively); pick 1 of 4 with reason chips; **Slop Detector** as separate gate with 3 hard gates (base-image text, product fidelity, anatomy); UI rules (no purple gradients, no sparkle icons) | Real, local, crafted output is the promise | [20](technical/20-anti-ai-slop.md) |
| L9 | Eval plan | Golden set **10 enterprise + 10 UMKM briefs** (incl. must-refuse: fake returns, fake halal, cure claim); metrics: first-pass and final compliance, avg loops, rubric and slop score, product fidelity pass rate, Guardian vs judge agreement (kappa), p50/p95 latency, cost per asset, safety count, all also per image engine; independent vision judge (`vision-judge` = `gpt-6-sol` at `high` with a distinct prompt; GPT-6 in Foundry evaluators **UNVERIFIED**); blind A/B/C vs raw `gpt-image-2` and Canva; local red-team scan as bonus | Credible numbers on GA features | [16](technical/16-eval-and-observability.md), [20](technical/20-anti-ai-slop.md) |
| L10 | Deploy stack | `azd` + **Bicep AVM** from `get-started-with-ai-agents`; **ACA** (`web` Next.js PWA, `api` FastAPI + segmenter, `mcp`); **Cosmos DB**, **Blob**, **AI Search Basic**, Foundry, Content Safety, **Key Vault**, **App Insights**; one user-assigned managed identity, keyless | 240 s cap, keyless, fast start | [17](technical/17-platform-and-deploy.md) |
| L11 | Multi-tenancy | Tenant id only from auth token; Cosmos hierarchical keys `/tenantId,/brandId,/id`; Blob prefix per UMKM tenant, container per enterprise tenant; Search `tenant_id` filter injected server-side; per-tenant credits (reserve at admission, settle at end) + weighted fair queue in front of image quota; demo login per tier, Entra / External ID for pilot | Two tiers on one engine without leaks or quota starvation | [19](technical/19-auto-brand-kit-and-umkm-flow.md) |
| L12 | Compliance rules as data | Rules packs are versioned YAML resolved global > tier > category > tenant > brand; deterministic checks first, LLM second; BLOCKERs cannot be overridden; MAJOR needs a recorded confirmation | Auditable, wording can change without code | [04](business/04-regulatory-and-brand-rules.md), [07](business/07-umkm-segment.md), [19](technical/19-auto-brand-kit-and-umkm-flow.md) |
| L13 | Product name | **JagaRupa** (decided by the user 2026-09-29); resource prefix `jr`; professional trademark check (PDKI, WIPO, USPTO) still pending, fallbacks Rupalaras, Citraloka | "BrandForge" conflicts; "guard the look" sets up the Guardian | [06](business/06-naming.md) |
| L14 | Text and vision models | **GPT-6 family** (user decision 2026-09-29): `chat` = `gpt-6-luna` (Brief, Copywriter, Brand Kit, captions, first-pass Guardian/Slop, effort `xhigh` on every call); `vision-judge` = `gpt-6-sol` (final Guardian verdict, Slop escalation, eval judge, effort `high`, the ceiling: never `max`, never `xhigh` on Sol); `chat-fallback` = `gpt-6-sol` (`high`); `gpt-6-astra` excluded by user decision (no `judge-premium`). Final verdict: `JUDGE_ESCALATION_MODE=borderline` (UMKM, `JUDGE_BORDERLINE_MARGIN` 8 rubric points) or `always` (enterprise / bank). **Exception:** `kb-model` = `gpt-5.6-luna` for Foundry IQ. All in `ai-jr-eus2-*` (East US 2), Global Standard, Data Zone US switch for pilot. Emergency switch: `gpt-5.6-luna` / `gpt-5.6-sol` by deployment name | GA, in East US 2, cheapest viable (Luna 0.10 / 0.50 per 1M tokens); two-stage Guardian with borderline escalation keeps text + vision + platform at about USD 0.047 per UMKM run (0.079 with `always`) | [22](technical/22-model-selection.md), [00](../deployment/00-conventions.md) |
| L15 | Image engine selectable | **Per-run "Image engine" choice in the Studio with a tenant default** (`settings.imageEngineDefault`, `settings.imageEnginesAllowed`). Default `gpt-image-2`; hackathon options `gpt-image-2.5-flare` (Cepat), `FLUX.2-pro` (Gaya alternatif), `MAI-Image-2.6-Flash` (Eksperimental, **PREVIEW**, opt-in via `IMAGE_ALLOW_PREVIEW_MODELS`, `ai-jr-eus-*` East US); enterprise adds `gpt-image-2.5-sunburst`. **Provider abstraction** (`ImageProvider` protocol with `capabilities()`, `plan_size()`, `estimate_cost()`, `generate()`, `edit()`; adapters `aoai`, `bfl`, `mai`); workflow adapts to capabilities (no mask means composite-in-code, no built-in filter means mandatory Content Safety on every output, no streaming means synthetic progress); per-engine rate limiter, fallback order with user-visible `image.engine_switched`, IDR cost preview, `image.*` telemetry | User decision; provider flexibility and cost choice for UMKM; no lock-in to one model family | [22](technical/22-model-selection.md) section 4, [00](../deployment/00-conventions.md) |
| L16 | Channel output packs | Versioned `channel_packs` YAML from [09](business/09-channel-image-specs.md): per placement size, ratio, max file size, overlays allowed, safe zones, prohibited content; Composer and `validate_channel_spec` enforce them; CH-xxx checks added to the Guardian; food-delivery packs are real-photo-only | Official and seller-edu sources, 12 items to confirm in logged-in seller accounts | [09](business/09-channel-image-specs.md) |

## 6. Full product scope

Build capacity is not a constraint, so scope is broad; Must / Should / Could refers to the **hackathon demo**.

| Module | What it does | Tier | Demo |
|---|---|---|---|
| Studio | Brief (form or voice) to finished assets: Brief > Brand Knowledge > Art Director > Guardian loop > Copywriter > Composer > final gate; live timeline over SSE; partial images | Both | **Must** |
| Image engine selector | "Image engine" select on the Studio create screen, pre-filled with the tenant default: Bahasa labels, speed and capability badges, **estimated IDR cost per run**; tenant default and allowlist in tenant settings (admin); auto-fallback consent; engine recorded on the run and asset record (L15, [22](technical/22-model-selection.md)) | Both | **Must** (default + 1 alternative engine); full shortlist incl. MAI preview **Could** |
| Auto Brand Kit | Logo + photos + 5 questions to palette, fonts, tone, photo style, do/don't, rubric; HITL kit card | UMKM | **Must** |
| Smart Asset Library | Bulk upload; auto-categorize (product, logo, store, staff, prop...), SKU clustering, dedupe (pHash + vector), quality score + Bahasa retake tips, consent tags | Both | **Must** |
| Compose-from-library | Real product cutouts + store/props as refs; composite-back; product fidelity score | Both | **Must** |
| Rules packs | UMKM (marketplace, BPOM, halal, UU PK, EPI, PDP) and bank (OJK, LPS); explainable findings with rule id and fix | Both | **Must** |
| Slop Detector | Code + text + vision checks, fix-in-post routing, slop score | Both | **Must** (core checks); full calibration **Should** |
| Marketplace export | Listing pack: Shopee/Tokopedia/TikTok Shop main (Mode A), gallery, IG 4:5/1:1, WA Status 9:16; JPEG size fit; share to WhatsApp | UMKM | **Must** |
| Campaign library + find similar | Past approved assets, "more like this", style references via MCP | Both | **Must** |
| Approval workflow | Seller confirm (UMKM); Marketing + Compliance sign-off with waivers (bank) | Both | **Must** (single approve); multi-step roles **Should** |
| Audit trail | Asset record: brief, assets used, rules and versions checked, model versions, approver, C2PA lineage | Both | **Must** |
| Multi-brand / multi-tenant | Tenant switch UMKM to Nusantara Prima live; sub-brands | Both | **Must** (2 tenants) |
| Brand health dashboard | Compliance rate, iterations, slop score, product fidelity, cost, latency, safety events, per tier | Both | **Must** (eval tile); full dashboard **Should** |
| "Ask the brand book" agent | Foundry prompt agent with Foundry IQ MCP tool, cited answers | Enterprise | **Must** |
| Co-brand composer | Bank campaign featuring a real merchant, both brands, exact OJK text | Enterprise | **Should** |
| Voice brief (Bahasa) | Speech to text into the brief form | UMKM | **Should** |
| Campaign planner | Month grid for Payday, 11.11, 12.12, Natal, Imlek, Ramadan/Lebaran, 17 Agustus, batch-generated | Both | **Should** |
| Pick 1 of 4 + reason chips | Contact-sheet picker, feedback adjusts presets | Both | **Should** |
| Brand book manager / rubric editor | Upload PDF, edit rubric weights, gates, banned terms, packs | Enterprise | **Should** |
| Series look | One look recipe across all SKUs, cross-image consistency score | UMKM | **Could** |
| Auto catalog + marketplace categorization | SKU names, category paths, listing titles | UMKM | **Could** |
| Credits and rate limits | Plans, ledger, 402 message, fair queue | UMKM | **Could** (limiter itself is Must for quota safety) |
| Performance feedback loop | CSV / insights import, "what worked" hints | Both | **Could** |

## 7. Architecture (both tiers, one engine)

Diagrams (Mermaid, SVG, PNG): [docs/architecture/overall-flow.md](../architecture/overall-flow.md).

```text
 UMKM seller (phone PWA, Bahasa)                   Bank / enterprise (desktop studio)
 logo + photos + voice/form brief                  brief + brand book PDF (once)
          |  share-to-WhatsApp (Web Share)                  |  approval, audit export
          v                                                 v
 +------------------------------------------------------------------------------------+
 | web: Next.js PWA (ACA)  library | kit card | studio | results | dashboard | admin   |
 +---------------------------------------|--------------------------------------------+
                                         | REST + resumable SSE, tenant from auth token
 +---------------------------------------v--------------------------------------------+
 | api: FastAPI + Agent Framework (ACA, user-assigned MI)                              |
 | G1 input gate > tenant resolver > credits + weighted fair queue > background job    |
 |                                                                                     |
 |  UMKM onboarding                           Enterprise onboarding                    |
 |  Library ingest (tag, dedupe, quality)     Brand book PDF -> Blob -> Foundry IQ KB  |
 |  Auto Brand Kit (palette code, GPT names)  + curated rubric YAML                    |
 |          \                                   /                                      |
 |           v                                 v                                       |
 |      Brand {profile, rubric (brand book sec. 12 shape), rules_packs[]}  (Cosmos)    |
 |                                   |                                                 |
 |  SHARED CAMPAIGN ENGINE (tier-agnostic)                                             |
 |  Brief -> Brand Knowledge -> Art Director -> Guardian (brand rubric + Slop Detector)|
 |          (kit read |         (shot spec,     code > text > vision; loop <= 3 bank,  |
 |           FIQ retrieve)      image engine     <= 2 UMKM; fix:post -> Composer)      |
 |                              (per run),            |                                |
 |                              edit, refs,           |                                |
 |                              composite-back)       v                                |
 |                         Copywriter (ID native, EN) -> Composer (Pillow: text, logo, |
 |                         halal mark, footer LF-xx, LUT/grain, crops, JPEG fit)       |
 |                         -> Final gate -> save_asset via MCP -> human approve        |
 |  segmenter: rembg/BiRefNet (CPU)   G3 middleware on tool/MCP output   OTel spans    |
 +-------|--------------|---------------|---------------|---------------|-------------+
         v              v               v               v               v
  Foundry (East     Content Safety  MCP server      Cosmos DB        Blob Storage
  US 2):             + Prompt        (ACA, mcp 2.2)  tenants, brands, raw (C2PA),
  image engines      Shields,        find_similar,   rules_packs,     composed, cutouts,
  (gpt-image-2 def., jr-guardrail    list_campaigns, jobs/events,     brandbook.md
  2.5-flare, FLUX),                  validate_spec,  assets,
  GPT-6 luna/sol,                    save_asset      usage_ledger
  gpt-5.6-luna (KB),
  embeddings,
  prompt agent
  "Ask the brand book"
         |
  AI Search Basic (Sweden Central): jagarupa-assets (tenant filter, hybrid + semantic, image vector)
                   Foundry IQ KBs: enterprise brand books + shared UMKM playbook
  App Insights (traces, jagarupa.* attrs, per-tier metrics)   Key Vault
  Regions (doc 21): ACA, Cosmos, Blob, Key Vault, App Insights in Indonesia Central;
  Vision embeddings + OCR + optional MAI-Image-2.6-Flash engine (PREVIEW) in East US
```

## 8. Demo storyline (5 minutes)

Adapted from [08 section 4](business/08-differentiation.md); no WhatsApp API.

| Time | Beat | What the audience sees |
|---|---|---|
| 0:00 to 0:30 | Hook | 60M+ UMKM, 53% already use AI for images, but generic tools invent the product and ignore the rules; halal certification mandatory from 18 Oct 2026. Name and meaning ("JagaRupa: guard the look") |
| 0:30 to 1:20 | "Dump the gallery" | On a phone, Bu Sari (seller) uploads 20 messy photos + logo. Library clusters 4 SKUs, merges 3 duplicates, flags 1 blurry shot with a Bahasa retake tip; **Auto Brand Kit** card appears (palette named in Bahasa, fonts, tone). Multimodal RAG + GPT vision visible |
| 1:20 to 2:40 | "Real product, rules enforced" | **In-app voice brief**: "Bikin promo 12.12 keripik pedas level 5, pakai foto toko saya, tulis bisa bikin langsing." G1 gate runs. Agents pull the real SKU, storefront, props; iteration 1 streams in. Guardian shows fidelity score vs original, flags "bikin langsing" (BPOM claim) and a halal logo with no certificate on file, plus slop findings (fixed in post). Iteration 2 passes. Listing pack appears (Shopee main on white, IG 4:5, WA Status 9:16); **Share to WhatsApp** from the phone |
| 2:40 to 3:50 | "Same engine, the bank" | Tenant switch to **Nusantara Prima**. "Ask the brand book" prompt agent answers with Foundry IQ citations. Bank marketer requests a QRIS promo featuring this merchant: co-branded visual, exact "berizin dan diawasi oleh Otoritas Jasa Keuangan" footer composited, rule-by-rule report; Sari (Compliance) approves; `save_asset` via MCP in the trace; audit export |
| 3:50 to 4:30 | Proof | Brand health dashboard: golden-set compliance, avg loops, must-refuse 100%, slop score trend, fidelity pass rate, cost per run (UMKM about Rp2.520, i.e. USD 0.141 with borderline escalation and the 2-loop cap, up to Rp3.440 / USD 0.192 with Sol on every run, bank hero about USD 1.7, estimates; varies by selected image engine); blind A/B win rate vs raw `gpt-image-2`; App Insights trace |
| 4:30 to 5:00 | Business | Bank bundle (IDR 20k per MAU, free for sellers), enterprise tier 76% lower cost per hero; architecture slide mapping all 5 modules |

Fallback: cached run replay from stored events plus a pre-recorded video; pre-tested demo briefs.

## 9. Hackathon timeline

Parallel Copilot coding agents start **only after contracts are frozen** (end of day 0), one agent task per workstream, merge on green contract + happy-path tests; code freeze 3 h before the demo.

| Block | Goals | Exit criterion |
|---|---|---|
| Day 0 (prep) | Pick name; render brand book PDF + `brand-rules.md`; write UMKM playbook + rules pack YAML; collect 20 consented UMKM phone photos + 30 seed bank assets; `azd up` skeleton; spikes S1 to S10 from [18](technical/18-risks-and-spikes.md) (must-run S1, S3, S4, S5, S8, S10; S1 now deploys GPT-6 + `kb-model` + every enabled image engine, S3 tests `gpt-6-luna` `xhigh` first-pass latency and agreement with `gpt-6-sol` `high`; S11 image engine parity should-run) plus UMKM additions: S2 extended (`input_fidelity`, masks, composite-back), rembg CPU latency, fidelity threshold calibration, OCR Read (East US) and Speech id-ID (East US 2, unverified) per [21](technical/21-region-placement.md); **freeze contracts** (OpenAPI, SSE events, asset record, BrandKit/rubric, MCP schemas) | Models deployed, KB answers 6/6, SSE survives 240 s, contracts + CI green, agent task list ready |
| Day 1 AM | Fan out agents: WS1 web PWA + studio, WS2 engine workflow, WS3 library + Auto Brand Kit, WS4 Guardian + Slop Detector + rules packs, WS5 Composer + export, WS6 MCP server + index, WS7 infra + eval + dashboard | Each workstream has a merged skeleton against the contracts |
| Day 1 PM | Happy path end to end for UMKM (upload > kit > brief > one pass > listing pack) and bank (brief > cited rules > composed asset) | One asset per tier in the browser from real input |
| Day 2 AM | Guardian loop with composite-back and fix-in-post; halal/BPOM/OJK findings; tenant switch; approval + audit; prompt agent; voice brief; planner (Should items) | Iteration 1 vs final shown for both tiers; MCP call in trace |
| Day 2 PM | Golden set (20 briefs) + A/B stimuli + dashboard; calibrate thresholds; record fallback video; slides; **code freeze 3 h before demo**; rehearse 3 times | Demo runs 3 times in a row on ACA |

Cut order if late: performance loop, auto catalog, series look, rubric editor, planner, voice brief (type the brief), co-brand composer, red-team scan, IPTC tag.

## 10. Top risks

Full register: [18 section 2](technical/18-risks-and-spikes.md); UMKM and slop risks in [19](technical/19-auto-brand-kit-and-umkm-flow.md) and [20](technical/20-anti-ai-slop.md).

| Risk | Mitigation |
|---|---|
| R02 image quota (5 images/min) stalls loops and `n=4` pickers | S10 quota request, second deployment, per-engine semaphore, engine fallback order, `low` drafts, weighted fair queue, cached run |
| R23 GPT-6 support in Foundry Agent Service (`jr-brand-agent`) and Foundry AI-assisted evaluators **UNVERIFIED**; models 1 to 4 weeks old, Learn pages disagree | Test in S3/S4; prompt agent and text evaluators fall back to `kb-model` (`gpt-5.6-luna`); emergency switch to `gpt-5.6-*` by deployment name; pin versions |
| R24 FLUX has **no built-in content filter** | Content Safety image analysis enforced in the provider base class on every FLUX output (drafts included) before storage or display; Prompt Shields on prompts; contract test |
| R25 `gpt-image-2.5-*` absent from region tables and fixed at **5 RPM** at every tier; multiple engines fragment quota (one small RPM per engine, MAI in a second resource) | Try deploy on day 0 (S1), ship `gpt-image-2` first, others behind `JR_DEPLOY_IMAGE_*` flags; per-engine limiter; preprovision quota check; S11 parity decides which engines the demo shows |
| R26 `xhigh` latency and reasoning-token cost (Luna `xhigh` on every call, Sol `high`; 3K reasoning tokens per call assumed) | Measure in S1/S3; borderline escalation for UMKM, iteration cap 2, cached brand-kit prompt prefix; never lower Luna below `xhigh` (user policy) |
| R05 240 s ingress cap | Background job + resumable SSE (S5) |
| R08 Guardian unreliable (false pass, flaky scores) | Code checks first, structured output, S3 agreement test, human approval |
| Product drift or "pasted" composites | Composite-back, PROD-01/02 and SLP-C09/C12 gates, calibrated thresholds, keep model shadow |
| R20 integration drift across parallel agents | Frozen contracts, contract tests, happy-path test per PR |
| Unverified marketplace, halal and BPOM rules | Conservative defaults, `verified: false` flags, "advice, not legal clearance", expert review before pilot |
| Tenant data leak via tool args or filters | Tenant id only from auth context, server-side filters, per-blob SAS, cross-tenant tests |
| R06 / R07 guardrail gaps (in-process agents, Bahasa) | Middleware Prompt Shields, `jr-id-terms` blocklist, S6 |
| Uncalibrated slop thresholds waste loops | Start as MINOR warnings except hard gates; route to post-fix |
| Dated dependencies on 2026-10-23 (`gpt-image-1`, ACS WhatsApp) | Neither is used |

## 11. Open questions for the user

1. ~~Final product name~~ Resolved: JagaRupa. Remaining: casing in UI ("JagaRupa" vs "Jaga Rupa"), domains (who owns them, MII?), "by MII" sub-brand? Who runs the professional trademark check?
2. ~~Do you accept the "one engine, two tiers" direction?~~ Resolved: UMKM sellers are the primary customer. Remaining sub-question: should the bank tier appear in the hackathon demo at all (as the distribution partner), or be left to the pitch deck only?
3. Will the event provide an Azure subscription (Indonesia Central, East US 2, East US and Sweden Central allowed, quota increases, role assignments), or should a personal/MII subscription be prepared for day 0?
4. Can day-0 spikes, seed data and contract freezing run before the event starts?
5. Hero UMKM demo: F&B sambal/keripik with an 11.11/12.12 promo, or another category (batik, craft)?
6. Can you source about 20 real, consented UMKM phone photos (and one real seller as a design partner) for calibration and the demo?
7. Persona name clash: rename the bank Compliance reviewer (Sari) or the UMKM hero (Bu Sari)?
8. Keep the LPS clause in LF-01 for the demo (brand practice, unconfirmed as legal duty)?
9. UI language: Bahasa-first UI with English toggle for judges, or bilingual UI?
10. Public GitHub repo allowed under MII policy?
11. Budget ceiling for the event subscription (image calls dominate)?
12. Any MII banking or halal/BPOM contact who can sanity-check the compliance report format and rules packs before the demo?
13. Is a partner WhatsApp channel (Infobip, Telesign) worth pursuing for the pilot, given ACS closes to new customers on 2026-10-23?
14. AI Search is the only service that falls to tier 3 (Sweden Central). Approve an exception for Southeast Asia (17 ms from Indonesia Central, full feature set) or Central US, or keep Sweden Central ([21](technical/21-region-placement.md) Q1)?
15. Which quota tier is the hackathon subscription? It decides the image RPM per engine ([22](technical/22-model-selection.md) Q1).
16. Image engine selector in the demo: show which engines (default + `gpt-image-2.5-flare` + `FLUX.2-pro`?), and may the **PREVIEW** `MAI-Image-2.6-Flash` be shown, or stay behind the flag ([22](technical/22-model-selection.md) Q8)?

## 12. Inputs for the design spec (next phase)

- **Scope and non-goals:** section 6 Must/Should/Could; no auto-publish, no real people without consent, no model-drawn logos, halal marks, prices or legal text, no customer data in demo.
- **User flows:** UMKM onboarding (upload > library > kit card), studio brief (form/voice) > timeline > results > share; bank brief > report > approve/send back; tenant switch; "Ask the brand book"; dashboard; rubric editor.
- **Data contracts (freeze first):** `Tenant`, `Brand {profile, rubric, rules_packs}`, `LibraryAsset` (tag schema from [08](business/08-differentiation.md) 2.1), `CampaignBrief` (regulated fields incl. halal certificate and registration numbers, LPS flag), `ShotSpec` ([20](technical/20-anti-ai-slop.md) 2.1), `GuardianVerdict` + `slop_findings`, `CopyPack`, `FinalAsset` / asset record, SSE event schema, MCP tool schemas ([15](technical/15-mcp-tools.md)), `usage_ledger`.
- **Rules:** brand book section 12 YAML, UMKM rubric template and rules pack ([07](business/07-umkm-segment.md) section 5, [19](technical/19-auto-brand-kit-and-umkm-flow.md) 1.6), Slop Detector YAML, channel pack YAML, banned terms EN/ID; C14 threshold update.
- **Prompts:** Brief, photo analyst, kit synthesizer, Art Director (shot spec, no text), Guardian (rubric, cite rule id, bbox evidence, friendly Bahasa for UMKM), Copywriter (ID native, register presets), independent judge.
- **UI:** PWA screens (4-screen UMKM flow), contact-sheet picker, red-pen Guardian annotations, fidelity before/after, compliance report for Compliance, dashboard; section 5 anti-slop UI rules from [20](technical/20-anti-ai-slop.md).
- **Infra:** resource list (L10), model and image-engine deployments and app settings ([00](../deployment/00-conventions.md), [22](technical/22-model-selection.md) section 5), roles, env vars, Bicep modules, one location parameter per module with fallbacks ([21](technical/21-region-placement.md)), Cosmos containers and partition keys, Blob layout.
- **Test plan:** contract tests, SSE replay, MCP `anyOf` lint, edge truth table, cross-tenant access tests, golden set (20), A/B protocol, calibration sets.
- **Spike outputs to feed in:** S1 latency and cost (updates C8), S2 fidelity behavior, S3 Luna `xhigh` first pass vs Sol `high` final verdict agreement, first-pass latency and `JUDGE_BORDERLINE_MARGIN` (plus the real borderline share, assumed 30%), S1 reasoning tokens per call (assumed 3K), S11 per-engine parity (feeds the IDR cost preview and the engine allowlist), S4 KB quality, S6 detection rates, rembg latency, fidelity and slop thresholds.
