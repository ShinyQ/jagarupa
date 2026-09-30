# 03. Personas and Jobs-to-be-Done

> **Descoped 2026-09-30:** banking/enterprise removed, see [constitution v2.0.0](../../../.specify/memory/constitution.md). The bank personas are historical and out of scope. Do not implement bank, enterprise-tier or OJK features from this document.

Project: **JagaRupa**, agentic on-brand campaign image studio
Demo client: **Bank Nusantara Prima (BNP)**, fictional Indonesian bank
Scope: marketing content for a regulated Indonesian bank (OJK-supervised PUJK)

---

## 1. Why these personas

Bank marketing in Indonesia is a four-way handshake between **marketing, creative, compliance, and channel owners**. Every public ad must be "jelas, akurat, jujur, mudah diakses, dan tidak berpotensi menyesatkan" (POJK 22/2023 Pasal 29 and 32) and, since 2 Dec 2025, follow the detailed ad rules in [PADK 37/PADK.08/2025](https://www.ojk.go.id/id/regulasi/Pages/PADK-37-PADK08-2025-Penyediaan-Informasi-dan-Penyampaian-Informasi-untuk-Pemasaran-Produk-dan-Layanan-Jasa-Keuangan.aspx). Banks must also **document** their marketing materials ([POJK 22/2023 Pasal 32 ayat 3](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023)). Meanwhile content demand keeps rising: roughly two thirds of marketers expect content demand to grow 5x or more ([Adobe](https://business.adobe.com/blog/71-percent-of-marketers-say-content-demand-to-increase-5x)). The friction sits exactly where JagaRupa acts: draft generation, brand checks, and compliance pre-checks.

| # | Persona | Role in JagaRupa | Primary buyer / user / approver |
|---|---|---|---|
| P1 | Rina, Head of Marketing Communication | Submits briefs, final approver | Economic buyer + power user |
| P2 | Dimas, Designer (in-house or agency) | Refines and finalizes outputs | Daily user |
| P3 | Sari, Compliance and Legal Reviewer | Reviews Brand Guardian report, signs off | Approver, veto holder |
| P4 | Fajar, Social Media Officer | Requests channel variants, publishes | High-frequency user |

---

## 2. Persona cards

### P1. Rina Wulandari, Head of Marketing Communication (VP level)

| Attribute | Detail |
|---|---|
| Context | 12 years in BFSI marketing, reports to Director of Consumer Banking. Team: 6 in-house staff, 1 retained creative agency, 1 digital agency. |
| Goals | Launch campaigns faster than competitors; keep one consistent brand across 30+ regional branches and channels; zero OJK findings on ads. |
| Pains | Campaign idea to live takes weeks; agency rounds are slow and costly; regional teams make "off-brand" local posts; compliance rejections late in the cycle; no single audit trail of who approved what. |
| Jobs-to-be-done | "When a product team asks for a promo, help me get **compliant, on-brand visuals in both ID and EN within a day**, so I can hit the launch window without risking a regulatory finding." |
| Current workflow | Writes brief (Word/PPT) → agency concept (3 to 5 days) → internal brand review (1 to 2 rounds) → compliance and legal review → revisions → her sign-off → handover to channels. |
| Approval cycle | 5 to 15 business days per asset set is typical in regulated finance; a median of about 13 days for first approval without tooling is reported in industry benchmarks ([Wolf Financial](https://wolf.financial/blog/ad-compliance-review-process-financial-marketing), [Haast](https://haast.io/blog/reduce-marketing-compliance-review-time)). Indonesian figure not verified; validate in pilot. |
| Success metrics | Brief-to-approved lead time; % assets approved first pass by compliance; cost per asset; brand consistency score; number of OJK/EPI issues (target 0). |
| Quote | "I don't need more images. I need images I can publish." |

### P2. Dimas Pratama, Senior Graphic Designer (in-house or agency)

| Attribute | Detail |
|---|---|
| Context | Adobe Creative Cloud power user; handles 15 to 30 deliverables per week, most are resizes and variants. Jakarta designer salaries range roughly IDR 5 to 12 million per month depending on seniority and agency vs in-house ([Jobstreet](https://id.jobstreet.com/id/career-advice/role/graphic-designer/salary)). |
| Goals | Spend time on hero concepts, not on resizing and legal footers; fewer revision rounds; clear, stable feedback. |
| Pains | Vague briefs; conflicting feedback from marketing and compliance; re-typesetting disclaimers for every format; hunting for the latest logo file and footer text; generic stock imagery that does not look Indonesian. |
| Jobs-to-be-done | "When I receive a brief, give me **on-brand first drafts in every channel size with correct logo and legal text already placed**, so I only polish and approve." |
| Current workflow | Reads brief → moodboard → 2 to 3 concepts → feedback → final → manual resize to 4 to 6 formats → manual footer and logo placement → export. |
| Approval cycle | Average 2 to 3 revision rounds per asset (assumption, validate in pilot). |
| Success metrics | Hours per asset; revision rounds; % of drafts usable with only minor edits; time spent on resizing. |
| Quote | "Half my week is moving the OJK line so it doesn't cover someone's face." |

### P3. Sari Hasibuan, Compliance and Legal Reviewer (Divisi Kepatuhan / Hukum)

| Attribute | Detail |
|---|---|
| Context | Reviews every public-facing material for OJK market conduct rules, LPS mentions, EPI, UU PDP. Also reviews brochures, RIPLAY, scripts. Always a bottleneck at campaign peaks. |
| Goals | No sanctioned ads (POJK 22/2023 fines up to IDR 15 billion per violation category, e.g. Pasal 32 ayat 6); a defensible audit trail; consistent application of rules across reviewers. |
| Pains | Receives assets late and in bulk; has to catch the same mistakes repeatedly ("gratis" with conditions, superlatives without source, missing "berizin dan diawasi" statement, T&C without a specific reference link); no structured evidence of what was checked. |
| Jobs-to-be-done | "When an asset reaches me, show me **a rule-by-rule compliance report with evidence** so I can approve or reject in minutes and prove it later." |
| Current workflow | Email or DMS ticket → manual checklist → comments in PDF → back to marketing → re-review. |
| Approval cycle | 1 to 3 business days per round, often 2 rounds (assumption). |
| Success metrics | Review minutes per asset; % assets passing first time; defects found post-publication (target 0); audit completeness (100% of published assets have stored evidence). |
| Quote | "I'm not against speed. I'm against surprises." |

### P4. Fajar Nugroho, Social Media Officer

| Attribute | Detail |
|---|---|
| Context | Runs Instagram, TikTok, Facebook, X, LinkedIn; posts 2 to 4 times per day plus stories; manages regional and event-based content. |
| Goals | Always have fresh, relevant content; react to moments (Ramadan, Harbolnas, 17 Agustus, payday) within hours; keep engagement up. |
| Pains | Waits days for design queue; ad hoc posts skip compliance; has to rewrite captions in ID and EN; unclear which statements must go in the image vs caption (PADK 37/2025 allows the "berizin dan diawasi" statement in the caption for social media). |
| Jobs-to-be-done | "When a timely moment appears, let me **generate a compliant post and story in both languages in under an hour**, so we don't miss the conversation." |
| Current workflow | Request via chat to designer → wait → write caption → quick check with Head → sometimes compliance → publish. |
| Approval cycle | Same day for evergreen templates; 3 to 7 days for anything with a product claim (assumption). |
| Success metrics | Time from idea to post; posts per week; engagement rate; number of compliance escalations. |
| Quote | "By the time it's approved, the trend is dead." |

---

## 3. Jobs-to-be-done summary

| Job (functional) | Emotional job | Social job | JagaRupa agent(s) |
|---|---|---|---|
| Turn a loose request into a complete, structured brief | Feel in control | Look prepared to management | Brief Agent |
| Retrieve correct brand rules, logos, footers, past approved assets | Confidence it is the latest version | Avoid "who changed the logo?" | Brand Knowledge (Foundry IQ), multimodal RAG |
| Produce on-brand visuals quickly | Relief from grunt work | Be seen as creative, not a resizer | Art Director (gpt-image-1) |
| Catch brand and regulatory errors before humans see them | Less anxiety | Protect personal reputation with regulator | Brand Guardian (vision critic, rubric, max 3 loops), Azure AI Content Safety |
| Write bilingual copy with correct disclaimers | Trust in wording | Consistent voice across teams | Copywriter (ID/EN, OJK/LPS footer) |
| Place exact text and logo, pixel perfect | No typos in legal text | Professional output | Composer (code overlay) |
| Keep an audit trail | Peace of mind | Defensible to auditors / OJK | MCP save-asset tool (asset + report + metadata) |

---

## 4. End-to-end journey: today vs with JagaRupa

Scenario: "Tabungan Prima Muda" savings promo, 1 key visual in 4 formats (IG feed, IG story, web banner, billboard), ID + EN.

| Stage | Today (typical) | Time today | With JagaRupa | Time with JagaRupa | Who benefits |
|---|---|---|---|---|---|
| 1. Brief | Rina writes Word brief, emails agency, clarifications over 1 to 2 days | 1 to 2 days | Rina types or pastes request; Brief Agent asks missing fields (product, rate, period, T&C link, audience, channels) | 10 to 15 min | P1 |
| 2. Brand lookup | Designer searches shared drive for latest logo, palette, footer wording | 0.5 to 1 h | Brand Knowledge agent retrieves rules from brand book PDF via Foundry IQ, plus similar approved assets via multimodal RAG | Seconds | P2 |
| 3. Concept and visual | Agency or designer produces 2 to 3 concepts | 2 to 5 days | Art Director generates candidates (no text in image, text added later) | 2 to 5 min | P1, P2 |
| 4. Brand check | Rina and brand team review, 1 to 2 rounds of comments | 1 to 3 days | Brand Guardian scores each candidate with the rubric, auto-refines up to 3 loops, explains failures | 1 to 3 min | P1, P2 |
| 5. Copy ID/EN | Copywriter drafts, translator checks EN | 0.5 to 1 day | Copywriter agent drafts ID (mandatory) + EN (supplementary), inserts required statements | 1 min | P4 |
| 6. Legal text and logo | Designer typesets footer per format by hand | 1 to 2 h | Composer overlays exact footer, logo, QR/URL in code per channel template | Seconds | P2 |
| 7. Resize to formats | Manual per format | 1 to 2 h | Channel templates render all formats | Seconds | P2, P4 |
| 8. Compliance review | Sari reviews PDFs, comments, 1 to 2 rounds | 2 to 6 days | Sari reviews pre-checked asset with rule-by-rule Guardian report and evidence; human sign-off remains mandatory | 10 to 20 min per set | P3 |
| 9. Final approval and archive | Email chain, files scattered | 0.5 day | One-click approve; MCP tool saves asset, prompt, report, approver, timestamp | Minutes | P1, P3 |
| 10. Publish | Social officer uploads, writes caption | 0.5 h | Caption with "berizin dan diawasi" statement ready; publish | 5 min | P4 |
| **Total** | | **5 to 15 business days** | | **Same day (under 1 hour of active human time plus review queue)** | |

Notes:
- "Today" durations are assumptions triangulated from global regulated-finance benchmarks ([Wolf Financial](https://wolf.financial/blog/ad-compliance-review-process-financial-marketing), [IntelligenceBank](https://intelligencebank.com/insights/how-fin-services-compliance-marketing-wrestle-reviews-and-approvals-data-examples-trends/)); they are **not verified for Indonesian banks** and must be measured in the pilot.
- Human-in-the-loop is a design principle, not a feature toggle: OJK's AI governance guide for banks stresses human oversight and accountability ([OJK Tata Kelola Kecerdasan Artifisial Perbankan Indonesia, 2025, via Antara](https://www.antaranews.com/berita/4802757/ojk-terbitkan-panduan-tata-kelola-ai-untuk-industri-perbankan)).

---

## 5. Design implications for the demo

1. **Brief form must capture regulated fields**: product type (savings, credit card, loan, KPR), interest rate and whether it exceeds the LPS guarantee rate, promo period, T&C URL, reward mechanics. These drive mandatory disclaimers (see doc 04).
2. **Guardian report is a first-class output** for P3, not a debug log: rule id, pass/fail, evidence (bounding box or quote), severity.
3. **ID first, EN second**: Bahasa Indonesia is mandatory, EN is optional supplement (POJK 22/2023 Pasal 29 ayat 5 and 6).
4. **Never let the image model render legal text or logo**: Composer does it in code, so wording is exact.
5. **Show "today vs JagaRupa" clock** in the demo for P1 (lead time is the headline benefit).

---

## Sources

- OJK, POJK 22/2023 Pelindungan Konsumen dan Masyarakat di Sektor Jasa Keuangan: [OJK PDF](https://www.ojk.go.id/id/regulasi/Documents/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan/POJK%2022%20Tahun%202023%20Pelindungan%20Konsumen%20dan%20Masyarakat%20di%20Sektor%20Jasa%20Keuangan.pdf), article text via [pasal.id](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023)
- OJK, PADK 37/PADK.08/2025 Penyediaan Informasi dan Penyampaian Informasi untuk Pemasaran Produk dan Layanan Jasa Keuangan: [OJK page](https://www.ojk.go.id/id/regulasi/Pages/PADK-37-PADK08-2025-Penyediaan-Informasi-dan-Penyampaian-Informasi-untuk-Pemasaran-Produk-dan-Layanan-Jasa-Keuangan.aspx), [full text PDF](https://docs.paralegal.id/LAIN/POJK/PADK-OJK/2025/PADK-OJK-37-PADK-08-2025.pdf)
- OJK AI governance guide for banking (2025): [Antara](https://www.antaranews.com/berita/4802757/ojk-terbitkan-panduan-tata-kelola-ai-untuk-industri-perbankan), [Kontan](https://keuangan.kontan.co.id/news/ojk-rilis-panduan-tata-kelola-kecerdasan-artifisial-dorong-bank-membentuk-komite-ai)
- Adobe, content demand research: [Adobe blog](https://business.adobe.com/blog/71-percent-of-marketers-say-content-demand-to-increase-5x)
- Compliance review cycle benchmarks (non-Indonesian): [Wolf Financial](https://wolf.financial/blog/ad-compliance-review-process-financial-marketing), [Haast](https://haast.io/blog/reduce-marketing-compliance-review-time), [IntelligenceBank](https://intelligencebank.com/insights/how-fin-services-compliance-marketing-wrestle-reviews-and-approvals-data-examples-trends/)
- Designer salary reference: [Jobstreet Indonesia](https://id.jobstreet.com/id/career-advice/role/graphic-designer/salary)

---

## Decisions and open questions

**Decisions**
- D1. Primary demo persona is **P1 (Head of MarComm)**; P3 (Compliance) is the key secondary persona because the Guardian report is our differentiator.
- D2. Human sign-off by P3 stays mandatory in every flow; JagaRupa pre-checks, it never auto-publishes.
- D3. Demo scenario: "Tabungan Prima Muda" savings promo in 4 formats, ID + EN.
- D4. Journey metric shown in demo: lead time (days to minutes) and first-pass compliance rate.

**Open questions**
- Q1. What are real Indonesian bank baselines for lead time, revision rounds, and compliance review time? Needs 2 to 3 MII client interviews.
- Q2. Is the agency or the bank the buyer when creative is outsourced? (Affects pricing, see doc 05.)
- Q3. Do compliance teams accept an AI-generated checklist as supporting evidence in their internal audit, or only as a triage aid?
- Q4. Should regional branch staff get a restricted "template-only" persona in a later phase?
