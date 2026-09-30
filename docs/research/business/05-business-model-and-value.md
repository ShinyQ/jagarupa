# 05. Business Model and Value

> **Descoped 2026-09-30:** banking/enterprise removed, see [constitution v2.0.0](../../../.specify/memory/constitution.md). The bank / enterprise pricing and value model are historical and out of scope. Do not implement bank, enterprise-tier or OJK features from this document.

Project: **JagaRupa** by Mitra Integrasi Informatika (MII), Microsoft partner in Indonesia
Initial market: Indonesian banks and BFSI (OJK-supervised), then other regulated industries

> All figures are **hypotheses for a hackathon business case**. Labor and volume assumptions must be validated in a pilot; Azure costs are rough and will be refined by the technical track.

---

## 1. Value proposition

**For** heads of marketing communication at Indonesian banks **who** must publish more campaign visuals across more channels under strict OJK ad rules, **JagaRupa** is an agentic campaign image studio on Microsoft Foundry **that** turns a brief into on-brand, bilingual (ID/EN), compliance-pre-checked visuals in minutes, with an audit trail. **Unlike** generic AI image tools (fast but off-brand and blind to OJK rules) or agencies (on-brand but slow and costly), JagaRupa **encodes the brand book and the regulator's rules as machine-checkable rubrics** and keeps humans in control of sign-off.

| Pain (from doc 03) | JagaRupa gain | Proof point in demo |
|---|---|---|
| 5 to 15 business-day brief-to-approval cycle | Same-day drafts, compliance review on a pre-checked asset | Timer on screen |
| Repeated compliance defects (gratis, superlatives, missing "berizin dan diawasi" statement, T&C without link) | Brand Guardian blocks them with rule IDs from doc 04 | Guardian report with evidence |
| Legal text and logo errors from manual typesetting | Composer renders exact footer and logo in code | Pixel-perfect footer per format |
| Resizing and bilingual copy grunt work | Channel templates + Copywriter agent | 4 formats, ID + EN, one click |
| No audit trail (POJK 22/2023 Pasal 32 requires documenting marketing information) | MCP save-asset tool stores asset, prompts, model versions, report, approver | Asset record view |
| Fear of AI misuse (deepfakes, real faces, unsafe content) | Azure AI Content Safety, no real people, C2PA provenance from Azure OpenAI | Content Credentials check |

Content demand context: about two thirds of marketers expect content demand to rise 5x or more ([Adobe](https://business.adobe.com/blog/71-percent-of-marketers-say-content-demand-to-increase-5x)); regulated-finance teams report multi-day approval cycles ([Wolf Financial](https://wolf.financial/blog/ad-compliance-review-process-financial-marketing), [Haast](https://haast.io/blog/reduce-marketing-compliance-review-time)).

---

## 2. ROI model

### 2.1 Assumptions

| # | Assumption | Value | Basis |
|---|---|---|---|
| A1 | FX rate | **USD 1 = IDR 17,900** | JISDOR late Sep 2026 about IDR 17,800 to 17,900 ([Bank Indonesia JISDOR](https://www.bi.go.id/id/statistik/informasi-kurs/jisdor/default.aspx)) |
| A2 | Loaded hourly cost, Head/Manager MarComm | IDR 200,000 (USD 11.2) | Assumption (senior bank manager, salary + benefits, 160 h/month) |
| A3 | Loaded hourly cost, Designer | IDR 90,000 (USD 5.0) | Jakarta designer IDR 5 to 12 M/month ([Jobstreet](https://id.jobstreet.com/id/career-advice/role/graphic-designer/salary)), loaded about 1.4x |
| A4 | Loaded hourly cost, Copywriter / Social officer | IDR 80,000 (USD 4.5) | Assumption |
| A5 | Loaded hourly cost, Compliance reviewer | IDR 250,000 (USD 14.0) | Assumption (specialist, scarce) |
| A6 | "Hero asset" | New key visual, one channel format, ID + EN copy, legal footer | Definition |
| A7 | "Variant" | Resize, language or regional adaptation of an approved hero | Definition |
| A8 | Baseline revision rounds | 2 to 3 per hero | Assumption, validate in pilot |
| A9 | Human review remains mandatory with JagaRupa | Yes | OJK AI governance: human oversight |
| A10 | Monthly volume, mid-size bank | 40 heroes + 160 variants | Assumption (about 2 heroes per working day across channels) |

### 2.2 Hours and cost per asset

**Hero asset**

| Role | Baseline hours | Baseline cost (IDR) | JagaRupa hours | JagaRupa cost (IDR) |
|---|---:|---:|---:|---:|
| MarComm (brief, reviews) | 2.5 | 500,000 | 0.75 | 150,000 |
| Designer (concept, revisions, resize, footer) | 8.5 | 765,000 | 1.0 | 90,000 |
| Copywriter / Social (ID + EN copy) | 1.5 | 120,000 | 0.25 | 20,000 |
| Compliance (review rounds) | 1.5 | 375,000 | 0.5 | 125,000 |
| Azure run cost (section 3) | | 0 | | 30,430 (USD 1.7) |
| **Total** | **14.0** | **1,760,000 (USD 98)** | **2.5** | **415,430 (USD 23)** |
| **Saving** | **11.5 h (82%)** | | | **IDR 1,344,570 (USD 75), 76%** |

**Variant**

| Role | Baseline hours | Baseline cost (IDR) | JagaRupa hours | JagaRupa cost (IDR) |
|---|---:|---:|---:|---:|
| MarComm | 0.25 | 50,000 | 0.1 | 20,000 |
| Designer | 1.5 | 135,000 | 0.25 | 22,500 |
| Copywriter / Social | 0.25 | 20,000 | 0 | 0 |
| Compliance | 0.5 | 125,000 | 0.15 | 37,500 |
| Azure run cost | | 0 | | 8,950 (USD 0.5) |
| **Total** | **2.5** | **330,000 (USD 18)** | **0.5** | **88,950 (USD 5)** |
| **Saving** | **2.0 h (80%)** | | | **IDR 241,050 (USD 13), 73%** |

### 2.3 Monthly and annual scenarios

| Scenario | Volume / month | Baseline cost / month | JagaRupa cost / month | Saving / month | Saving / year | Hours freed / month |
|---|---|---:|---:|---:|---:|---:|
| Conservative | 20 heroes + 60 variants | IDR 55.0 M (USD 3,073) | IDR 13.6 M (USD 762) | IDR 41.4 M (USD 2,310) | IDR 496 M (USD 27.7k) | 350 h |
| **Mid (base case)** | **40 heroes + 160 variants** | **IDR 123.2 M (USD 6,883)** | **IDR 30.8 M (USD 1,723)** | **IDR 92.4 M (USD 5,159)** | **IDR 1.11 B (USD 61.9k)** | **780 h (about 4.9 FTE)** |
| Aggressive | 80 heroes + 400 variants | IDR 272.8 M (USD 15,240) | IDR 68.8 M (USD 3,844) | IDR 204.0 M (USD 11,396) | IDR 2.45 B (USD 136.8k) | 1,720 h |

Reading the numbers:
- Most "savings" are **capacity**, not cash: the same team ships more campaigns and more personalization. Hard cash savings come from **reduced agency adaptation fees** and **avoided rework**.
- Not modeled (upside): avoided OJK sanctions (POJK 22/2023 fines up to IDR 15 billion per violation type, [Pasal 32](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023)), faster time-to-market for rate promos, fewer post-publication takedowns.
- Net of a hypothetical platform fee of IDR 25 M/month (section 4), mid-case net benefit is about **IDR 67 M/month (USD 3.8k)**; a one-off implementation of IDR 400 M pays back in about **6 months**.

---

## 3. Azure run cost per asset (rough, to be refined by technical track)

Assumptions: gpt-image-1 high quality, portrait 1024x1536; Azure price assumed at parity with OpenAI list price ([OpenAI gpt-image-1 pricing](https://developers.openai.com/api/docs/models/gpt-image-1)) ❓; GPT-4.1-class model for text/vision agents at about USD 2 per 1M input and USD 8 per 1M output tokens ❓; Content Safety at USD 0.75 per 1,000 images and USD 0.38 per 1,000 text records ([Azure Content Safety pricing](https://azure.microsoft.com/en-us/pricing/details/content-safety/)) ⚠️.

| Component | Driver per hero asset | Est. USD |
|---|---|---:|
| Art Director, image generation | 2 initial candidates + avg 1.5 refine = 3.5 images × USD 0.25 | 0.875 |
| Brief, Brand Knowledge, Copywriter, Brand Guardian (text + vision) | about 25.5k input + 5.5k output tokens (avg 2.5 critiques) | 0.095 |
| Azure AI Content Safety | about 4 images + text | 0.003 |
| Embeddings for multimodal RAG | query + indexing share | 0.005 |
| **Variable subtotal** | | **about 0.98** |
| Fixed platform, amortized | Foundry IQ / Azure AI Search Basic (about USD 75/month ❓), hosting (Container Apps / App Service, about USD 60), storage and DB (about USD 20) ≈ USD 150/month ÷ 200 assets | 0.75 |
| **Total per hero** | | **about USD 1.7 (IDR 30k)** |
| Variant | 0 to 1 outpaint/edit + re-layout + share of fixed | about USD 0.3 to 0.5 |

Levers: use **medium** quality for exploration (USD 0.063 per portrait image) and high only for the final; cap refine loops at 3 (already in design); cache brand retrieval per campaign; batch variants. Azure cost is **under 2%** of baseline labor cost per hero, so model cost is not the economic constraint; quality and compliance are.

Open technical checks: gpt-image-1 regional availability (and whether **Indonesia Central** can host it for data residency), Azure image pricing parity, AI Search tier needed for Foundry IQ.

---

## 4. Pricing hypotheses

| Model | Hypothesis | Pros | Cons | Fit |
|---|---|---|---|---|
| **Per brand (platform)** | IDR 20 to 35 M/month per brand (USD 1.1k to 2.0k), includes 50 heroes + 200 variants | Predictable opex; aligns with brand-level budgets; easy procurement | Multi-brand groups need discounts | **Primary** |
| Per seat | IDR 1.0 to 2.0 M/creator seat/month (USD 56 to 112); reviewers free | Familiar SaaS model | Penalizes adoption; value is per asset, not per user | Add-on for large teams |
| Per approved asset | IDR 50k to 100k per approved hero, IDR 10k to 20k per variant | Pure value alignment; low entry barrier | Revenue volatility; bank procurement prefers fixed | Overage above quota |
| Implementation (MII services) | IDR 250 to 600 M one-off (USD 14k to 34k): brand book ingestion, rubric tuning with Compliance, SSO, DAM/approval integration, deployment in customer tenant | Services revenue for MII; de-risks adoption | Requires delivery capacity | Always |
| Managed service | 15 to 20% of implementation per year: rubric updates when OJK rules change (e.g. PADK 37/2025), model upgrades | Recurring; regulatory updates are a real need | | Recommended |

**Recommended: hybrid.** Platform fee per brand + included quota + per-asset overage + MII implementation. Deploy in the **customer's Azure tenant** (banks prefer it for data governance): Azure consumption is billed to the bank (counts toward its Microsoft commitment ❓), and MII charges software + services. Price cap rule of thumb: platform fee ≤ 25 to 30% of validated monthly savings.

Competitive reference (qualitative, not priced): Adobe GenStudio / Firefly, Canva Enterprise brand kits, Typeface, Jasper, and ad-compliance tools such as Haast. **Differentiators:** Indonesian regulatory rulebook (OJK / PADK / EPI) built in, bilingual ID/EN, deployed on the bank's own Azure with Microsoft Responsible AI stack, local partner support.

---

## 5. Go-to-market via MII

| Step | Motion | Timing |
|---|---|---|
| 1. Hackathon demo | BNP fictional bank; record demo video; publish architecture | Now |
| 2. Design partners | 2 to 3 existing MII banking / BFSI clients; 45-minute discovery with MarComm + Compliance (validate doc 03 baselines) | Month 1 |
| 3. Paid pilot (proof of value) | 6 weeks, 1 brand, 1 marketing team, real brand book, sandbox tenant; success criteria from section 7 | Months 2 to 3 |
| 4. Production | Customer-tenant deployment, SSO (Entra ID), integration with DAM / approval tool | Months 4 to 6 |
| 5. Scale | Microsoft co-sell and Azure Marketplace listing ❓; reference case with OJK-compliance story | Months 6 to 12 |

Target segments (Indonesia BFSI):
- Large national banks (KBMI 3 to 4): many brands and sub-brands, heavy content volume, strongest compliance teams.
- Mid-size and digital banks: high social content volume, small teams, fastest decisions.
- Regional development banks (BPD): regional languages and cultural content, limited agency budgets.
- Sharia banks and units: needs sharia-specific rules (future rulepack).
- Insurers and multifinance: PADK 37/2025 also regulates their ads (incl. PAYDI warnings), so the same engine applies.

Buying center: Head of MarComm (economic buyer), Compliance (veto), IT / Enterprise Architecture and CISO (platform, data residency), Procurement. Lead with MarComm pain, win Compliance with the Guardian report, win IT with "runs in your Azure, Microsoft Responsible AI, C2PA provenance".

---

## 6. Expansion to other regulated industries

| Industry | Regulator / code | Rulepack examples | Priority |
|---|---|---|---|
| Insurance, multifinance, securities | OJK (POJK 22/2023, PADK 37/2025) | PAYDI warning text and 5-second video rule, past-performance disclaimers | High (same regulator) |
| Pharma, supplements, food | BPOM ad rules, EPI | Claim restrictions, mandatory "baca aturan pakai" style warnings ❓ | Medium |
| Telco, e-commerce, fintech payments | Komdigi, Bank Indonesia, EPI | "berizin dan diawasi oleh Bank Indonesia" for payment services (PADK example) | Medium |
| Tobacco, alcohol | Strict ad restrictions | Health warnings, audience limits | Low (reputational) |
| Regional expansion | Malaysia (BNM), Philippines (BSP), Singapore (MAS) | New rulepacks, same engine | Later |

Product principle: **engine is generic, rulepacks and brand books are data**. Each new industry = new YAML rubric + regulatory rule table + brand book PDF.

---

## 7. Pilot KPIs

| KPI | Definition | Baseline source | Pilot target |
|---|---|---|---|
| Lead time | Brief submitted to compliance-approved asset | Last 20 campaigns | -70% or better |
| First-pass compliance rate | % assets approved by Compliance without change requests | Compliance logs | ≥ 80% |
| Guardian false-pass rate (BLOCKER rules) | BLOCKER defects found by humans that Guardian passed | Human double-review during pilot | **0** |
| Guardian false-fail rate | Assets Guardian failed that humans consider compliant | Human double-review | ≤ 15% |
| Human hours per hero / variant | Time tracking | Timesheets or survey | ≤ 3 h / ≤ 0.5 h |
| Draft acceptance | % Art Director outputs accepted with only minor edits | Designer rating | ≥ 60% |
| Brand consistency score | Rubric score by brand team on blind sample (JagaRupa vs historical) | Brand team panel | JagaRupa ≥ historical |
| Avg refine loops | Mean Guardian loops per approved hero | System logs | ≤ 2 |
| Azure cost per hero | Metered cost / approved heroes | Azure Cost Management | ≤ USD 2.5 |
| Safety incidents | Content Safety or policy violations reaching a human reviewer unflagged | Logs | 0 |
| Audit completeness | % approved assets with full record (brief, prompts, report, approver) | MCP store | 100% |
| User satisfaction | SUS or NPS for P1 to P4 | Survey | SUS ≥ 70 |

---

## Sources

- OJK, POJK 22/2023 (sanctions, documentation duty): [pasal.id text](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023), [OJK PDF](https://www.ojk.go.id/id/regulasi/Documents/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan/POJK%2022%20Tahun%202023%20Pelindungan%20Konsumen%20dan%20Masyarakat%20di%20Sektor%20Jasa%20Keuangan.pdf)
- OJK, PADK 37/PADK.08/2025: [OJK page](https://www.ojk.go.id/id/regulasi/Pages/PADK-37-PADK08-2025-Penyediaan-Informasi-dan-Penyampaian-Informasi-untuk-Pemasaran-Produk-dan-Layanan-Jasa-Keuangan.aspx)
- OJK AI governance guide for banks: [Antara](https://www.antaranews.com/berita/4802757/ojk-terbitkan-panduan-tata-kelola-ai-untuk-industri-perbankan)
- OpenAI, gpt-image-1 model and pricing: [OpenAI docs](https://developers.openai.com/api/docs/models/gpt-image-1)
- Microsoft, Content Credentials in Azure OpenAI: [Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/concepts/content-credentials)
- Azure AI Content Safety pricing: [Azure pricing page](https://azure.microsoft.com/en-us/pricing/details/content-safety/)
- Azure AI Search pricing: [Azure pricing page](https://azure.microsoft.com/en-us/pricing/details/search/)
- Bank Indonesia JISDOR: [bi.go.id](https://www.bi.go.id/id/statistik/informasi-kurs/jisdor/default.aspx)
- Designer salaries: [Jobstreet Indonesia](https://id.jobstreet.com/id/career-advice/role/graphic-designer/salary)
- Content demand: [Adobe](https://business.adobe.com/blog/71-percent-of-marketers-say-content-demand-to-increase-5x)
- Review cycle benchmarks: [Wolf Financial](https://wolf.financial/blog/ad-compliance-review-process-financial-marketing), [Haast](https://haast.io/blog/reduce-marketing-compliance-review-time)

---

## Decisions and open questions

**Decisions**
- D1. Base case for pitch: **mid-size bank, 40 heroes + 160 variants per month, about IDR 92 M (USD 5.2k) monthly saving, 76% lower cost per hero, 82% fewer human hours.**
- D2. Pricing to test: **per-brand platform fee (IDR 20 to 35 M/month) + overage per approved asset + MII implementation**.
- D3. Deployment model: customer's Azure tenant; MII provides software + services.
- D4. Beachhead: Indonesian banks via existing MII relationships; insurers and multifinance next (same OJK rulebook).

**Open questions**
- Q1. Real baseline hours, volumes, and agency spend from 2 to 3 design-partner banks.
- Q2. Azure pricing parity for gpt-image-1 and its availability in Indonesia Central or nearby regions (technical track).
- Q3. Does Foundry IQ require a dedicated Azure AI Search tier, and what is its minimum monthly cost?
- Q4. Is the buyer the bank or its agency when creative is outsourced? Could agencies resell JagaRupa?
- Q5. Liability model: who is accountable if a Guardian-passed asset is later found non-compliant (contract language, human sign-off evidence)?
- Q6. Should pricing include a "regulatory update" SLA when OJK issues new rules?
