# 10. Unit economics and end-user pricing (UMKM)

> Status: analysis, 2026-10-04. Measured on `dev` (n = 2 real promo runs) plus the repo price
> table (`services/api/config/image_pricing.yaml`, `priceTableVersion: seed-2026-09-29`) and the
> infra estimates in [09 cost and teardown](../../deployment/09-cost-and-teardown.md).
> FX USD 1 = IDR 17,900. Prices are proposals to validate with sellers, not decided.

A "promo" is one Studio run: one generation per chosen aspect ratio (for example Shopee 1:1 and
WhatsApp Status 9:16), Guardian checks with up to 2 fix rounds, Composer typesetting and
captions in Bahasa and English.

## 1. Measured cost per promo (usage ledger, `usage_ledger` container)

| Run | GPT-6 agents | gpt-image-2 low (drafts) | gpt-image-2 medium (finals, fixes) | Total |
|---|---|---|---|---|
| `r-01M3WVGWS74G56GBYKGQDH25ER` | USD 0.387 (16 calls) | USD 0.077 (4) | USD 0.219 (3) | **USD 0.683** |
| `r-01M3X3QGZ02XVA9HQH66Y4EK5P` | USD 0.520 (19 calls) | USD 0.074 (4) | USD 0.219 (3) | **USD 0.813** |

- Average about **USD 0.75 (IDR 13,400)**, about 5x the doc 09 design target (USD 0.141).
- GPT-6 agents (`chat` = `gpt-6-luna` at `xhigh`, `vision-judge` = `gpt-6-sol` at `high`) are 57 to
  64% of the cost.
- Per image, gpt-image-2 measured about USD 0.019 (low) and USD 0.073 (medium) vs USD 0.005 and
  0.053 in the table: the product photo sent as a reference adds image input tokens.
- Both runs used both fix rounds (2 of 2), so they sit near the expensive end.

Text cost by role (both runs, 35 calls, USD 0.907; 80% of output tokens are reasoning tokens):

| Role | Deployment, effort | Calls | Reasoning tokens | USD | Share |
|---|---|---|---|---|---|
| Guardian first pass | `chat`, `xhigh` | 8 | 39,010 | 0.505 | 56% |
| Art Director | `chat`, `xhigh` | 13 | 18,777 | 0.283 | 31% |
| Guardian final verdict | `vision-judge`, `high` | 2 | 3,420 | 0.064 | 7% |
| Copywriter, brief, rules, fallback | `chat` `xhigh`, `chat-fallback` `high` | 12 | 3,449 | 0.054 | 6% |

Text is priced in code at USD 1.25 in / 10 out per 1M tokens (`TOKEN_PRICES_USD`,
`app/campaign/agents.py`), matching the published GPT-5-class Global meters.

## 2. Fixed infrastructure per month

| Setup | USD / month | Source |
|---|---|---|
| Pilot (Container Apps, AI Search Basic, Log Analytics, Cosmos serverless, ACR, Key Vault, evals) | about 210 | 09 section 2.2 without models |
| Production (pilot + Front Door Premium, private endpoints, Defender) | about 550 | 09 + [11](../../deployment/11-security-hardening-for-pilot.md) |

At 10,000 promos per month the production base adds about IDR 985 per promo.

## 3. Price per promo needed (excl. PPN)

Assumptions: platform variable cost USD 0.014 per run, 10% waste (failed or refunded runs,
retries), payment fee 2% of the gross price, PPN 11% added on top, production infra at 10,000
promos per month.

| Cost scenario | Variable cost | Break-even | 50% margin | **60% margin** | 70% margin |
|---|---|---|---|---|---|
| Measured (fix cap hit) | IDR 15,000 | IDR 16,400 | IDR 33,500 | **IDR 42,300** | IDR 57,600 |
| Typical (pass at first try, estimate) | IDR 9,500 | IDR 10,800 | IDR 22,000 | **IDR 27,800** | IDR 37,800 |
| Optimized (target, section 5) | IDR 4,600 | IDR 5,700 | IDR 11,700 | **IDR 14,800** | IDR 20,100 |

Volume matters little: at 1,500 promos per month the production base adds about IDR 6,500 per
promo; at 50,000 it adds about IDR 200. The models drive the price.

## 4. Proposed packages (prices incl. PPN)

Value anchors (section 8): one promo replaces about 2 freelance post designs (IDR 30,000 to
100,000 each) or product photos (IDR 99,000 to 149,000 each); `value_model.yaml` uses IDR 35,000
per asset. Subscription anchors: Canva Pro IDR 95,000 per month, Photoroom Pro about IDR 115,000 to
119,000. Willingness to pay: micro IDR 50,000 to 150,000 per month, small IDR 150,000 to 1,000,000
(average about IDR 300,000), so Hemat targets micro sellers and Usaha and Juragan target small ones.

| Plan | Price / month | Promos | Per promo | Gross margin at 70% quota use: measured / typical / optimized | At 100% use |
|---|---|---|---|---|---|
| Coba (trial) | IDR 0 | 2 once | n/a | acquisition cost about IDR 20,000 to 30,000 per seller | n/a |
| Hemat | IDR 79,000 | 3 | IDR 26,300 | 52% / 68% / 83% | 31% / 55% / 76% |
| **Usaha** | **IDR 199,000** | **10** | **IDR 19,900** | 36% / 58% / 78% | 9% / 40% / 68% |
| Juragan | IDR 449,000 | 25 | IDR 18,000 | 29% / 53% / 75% | -1% / 34% / 65% |
| Extra promo | IDR 25,000 | 1 | IDR 25,000 | | |

Reading: at today's measured cost, a price UMKM sellers accept (IDR 20,000 to 25,000 per promo)
barely covers cost; the packages are healthy from the "typical" cost down.

## 5. Cost levers (biggest first)

| Lever | Expected saving per promo | Note |
|---|---|---|
| Guardian first pass and Art Director at `medium` effort instead of `xhigh` (87% of text cost, about 4,900 reasoning tokens per Guardian call); keep the Sol final verdict at `high` | about USD 0.25 to 0.30 | `xhigh` is a locked decision in 00 (2026-09-29); needs the owner's approval and a golden-set check that pass rates hold |
| Smaller model and prompt caching for captions, brief and rules calls | about USD 0.02 | Low risk |
| Downscale reference photos to 512 px, use cached image input (USD 2 vs 8 per 1M) | about USD 0.06 | Draft and edit input tokens |
| Better first-pass quality (fewer fix rounds) | about 25% of run cost | Both measured runs hit the cap of 2 |
| Generate once per ratio and crop sizes of the same ratio | already in place (FR-027) | Keep channel choices to distinct ratios |

## 6. Credits

Today every run reserves about 5 credits from image operations only (`creditsPerQuality`), while
the GPT-6 agents (about 60% of cost) are not counted, so credits do not track cost. Recommendation:
price credits from the actual IDR cost of each run (cost-based credits with a fixed markup) and
show sellers a simple "promos left" number on top.

## 7. Payment method choice

| Method (Midtrans or Xendit, 2026) | Fee | On IDR 79,000 | On IDR 199,000 |
|---|---|---|---|
| QRIS (any e-wallet or bank app) | 0.7% | IDR 553 | IDR 1,393 |
| GoPay / ShopeePay direct | 2% | IDR 1,580 | IDR 3,980 |
| Virtual account | IDR 4,000 flat | IDR 4,000 (5.1%) | IDR 4,000 (2.0%) |

Default to QRIS and avoid virtual accounts on the cheapest plan. The model above assumes 2% to
stay conservative.

## 8. Assumptions checked online (2026-10-04)

| Assumption | Value used | Source |
|---|---|---|
| FX | IDR 17,900 per USD (JISDOR 2 to 3 Oct 2026: 17,898) | [Bank Indonesia JISDOR](https://www.bi.go.id/en/statistik/informasi-kurs/jisdor/default.aspx) |
| PPN | effective 11% (12% x DPP 11/12 for non-luxury, from 2025) | [PMK 131/2024 (Ortax)](https://www.ortax.org/resmi-pmk-131-2024-atur-ppn-12-persen-hanya-untuk-barang-mewah), [Kontax](https://www.kontax.id/kalkulator/ppn) |
| Payment fees | QRIS 0.7%, e-wallet 2%, VA IDR 4,000 | [Midtrans pricing 2026](https://checkoutflow.co/id-en/best-payment-gateway-ecommerce/midtrans-pricing/), [Xendit pricing](https://www.xendit.co/en-id/pricing/) |
| gpt-image prices | gpt-image-2 seed table (input 8, output 30 per 1M); public Retail Prices API lists only gpt-image-1 (image in 10, out 40 per 1M, eastus2 Global) | [Azure Retail Prices API](https://prices.azure.com/api/retail/prices), repo `image_pricing.yaml` |
| Text model prices | USD 1.25 / 10 per 1M (GPT-5-class Global meters) | Azure Retail Prices API |
| Product photo service | IDR 99,000 to 149,000 per photo; marketplace packs from IDR 19,500 | [Sribu](https://www.sribu.com/id/photography/product-photography), [Lightbox](https://lightboxindonesia.co.id/harga-jasa-foto-produk-terbaru/) |
| Social post design | IDR 30,000 to 100,000 per post | Fastwork and Sribu listings |
| Competitor subscriptions | Canva Pro IDR 95,000 per month; Photoroom Pro about IDR 115,000 to 119,000 | [IDN Times](https://www.idntimes.com/tech/trend/update-harga-langganan-canva-premium-2026-c1c2-01-b222l-2yd6pt) |
| UMKM willingness to pay | micro IDR 50,000 to 150,000 per month; small IDR 150,000 to 1,000,000 | [UKM Indonesia AI survey](https://ukmindonesia.id/baca-deskripsi-posts/laporan-survey-penggunaan-artificial-intelligence-ai-oleh-umkm-pemanfaatan-ai-belum-dioptimalkan-untuk-dongkrak-produktivitas-usaha), [Founderplus](https://founderplus.id/blog/ai-untuk-ukm-indonesia-peluang-2026/) |

Secondary sources (blogs, calculators) are indicative; confirm gateway fees in the merchant
contract and gpt-image-2 prices against the actual Azure invoice.

## 9. Not included

Salaries and support, marketing and acquisition beyond the trial, Azure support plan, corporate
income tax, refunds policy. Re-measure with at least 30 runs per engine before setting final
prices (`jagarupa.cost_usd_est_total`, 08 Q6), and reconcile against Cost Management weekly.
