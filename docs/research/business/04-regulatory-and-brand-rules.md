# 04. Regulatory and Brand Rules for Bank Marketing Content (Indonesia)

> **Descoped 2026-09-30:** banking/enterprise removed, see [constitution v2.0.0](../../../.specify/memory/constitution.md). The bank rules (OJK, LPS, REG-*, LF footers) are historical and out of scope. Do not implement bank, enterprise-tier or OJK features from this document.

> **Not legal advice.** This document is hackathon research by an engineer, prepared to design automated pre-checks. It summarizes public sources as of 29 Sep 2026, may be incomplete or out of date, and must be validated by the bank's Compliance (Kepatuhan) and Legal functions before any production use. JagaRupa checks are an aid to human review, never a substitute.

Legend: ✅ verified against primary text · ⚠️ secondary source or partially verified · ❓ unverified / needs confirmation

---

## 1. Key findings (TL;DR)

1. **The mandatory statement for a licensed bank is "berizin dan diawasi oleh Otoritas Jasa Keuangan", not "terdaftar dan diawasi".** ✅ POJK 22/2023 Pasal 35 ayat (1) requires every offer, product summary, promotion or ad to show (a) the PUJK name and/or logo and (b) the statement that the PUJK is "berizin dan diawasi oleh Otoritas Jasa Keuangan" ([POJK 22/2023 text](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023)). "Terdaftar" is the wording for registered (not licensed) entities under older practice. **Action: update the JagaRupa brief and Copywriter prompt.**
2. **The OJK logo must NOT be used in that statement**, nor any text resembling OJK's logo in shape or color. ✅ POJK 22/2023 Pasal 35 ayat (3); PADK 37/2025 Romawi II.C.1.a.4.
3. **PADK 37/PADK.08/2025 (in force 2 Dec 2025) is now the detailed ad rulebook.** ✅ It revoked SEOJK 12/SEOJK.07/2014 and gave PUJK 6 months (to about 2 Jun 2026) to align existing ads ([OJK page](https://www.ojk.go.id/id/regulasi/Pages/PADK-37-PADK08-2025-Penyediaan-Informasi-dan-Penyampaian-Informasi-untuk-Pemasaran-Produk-dan-Layanan-Jasa-Keuangan.aspx), [full text](https://docs.paralegal.id/LAIN/POJK/PADK-OJK/2025/PADK-OJK-37-PADK-08-2025.pdf)). It codifies: no unsupported superlatives, no "gratis/free" if any effort is required, no excessive words ("aman", "bebas risiko", "dijamin untung"), asterisks only with a specific reference, money shown only with "SPESIMEN", LPS disclaimer when the rate exceeds the LPS guarantee rate, paid-testimony labels, no disparaging or copying other PUJK ads.
4. **Bahasa Indonesia is mandatory; EN is a supplement only.** ✅ POJK 22/2023 Pasal 29 ayat (5) and (6); PADK 37/2025 II.C.1.a.1 to 2.
5. **AI disclosure in Indonesia is currently ethical guidance, not a hard law.** ⚠️ Kominfo SE 9/2023 lists transparency as a value; binding AI Perpres and a content-labelling ministerial rule are drafted but, per Komdigi statements in Sep 2026, still awaiting signature ([Kompas Tekno, 3 Sep 2026](https://tekno.kompas.com/read/2026/09/03/20290047/komdigi--perpres-ai-tinggal-tunggu-tanda-tangan-presiden-target-terbit-tahun)). JagaRupa should label anyway (brand policy).
6. **Azure OpenAI image outputs (DALL-E, GPT-image-1 series) carry C2PA Content Credentials automatically** ✅ ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/concepts/content-credentials)). But our Composer edits the pixels, which will break or drop that manifest unless we re-sign. ❓ Needs technical validation.

---

## 2. Financial-sector rules (OJK, LPS)

### 2.1 POJK 22/2023 on Consumer and Public Protection in the Financial Sector ✅

Source: [OJK PDF](https://www.ojk.go.id/id/regulasi/Documents/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan/POJK%2022%20Tahun%202023%20Pelindungan%20Konsumen%20dan%20Masyarakat%20di%20Sektor%20Jasa%20Keuangan.pdf), searchable text at [pasal.id](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023).

| Article | What it says (paraphrased) | Implication for JagaRupa |
|---|---|---|
| Pasal 29 (1) | Information must be clear, accurate, honest, accessible, not potentially misleading | Guardian claim checks |
| Pasal 29 (2) to (3) | Simple Bahasa Indonesia; letters, symbols, diagrams must be clearly legible | Min font size and contrast for footers |
| Pasal 29 (5) to (6) | Must use Bahasa Indonesia; may add regional or foreign language | ID copy mandatory, EN optional |
| Pasal 32 (3) | PUJK must document the information delivered in marketing | Save asset + evidence via MCP tool |
| Pasal 32 (6) | Fines up to IDR 15 billion for violations | Business case for pre-checks |
| Pasal 35 (1) | Every offer, promotion, ad must show PUJK name and/or logo **and** "berizin dan diawasi oleh Otoritas Jasa Keuangan" | Mandatory footer + logo |
| Pasal 35 (3) | OJK logo is prohibited in that statement | Vision check: no OJK logo |
| Pasal 36 (2) | No offering of unlicensed products | Brief Agent must capture product type |

### 2.2 PADK 37/PADK.08/2025, detailed advertising criteria ✅

Issued 2 Dec 2025 under POJK 22/2023 Pasal 29 (7) and 33 (9); revokes SEOJK 12/SEOJK.07/2014. Lampiran III gives "Contoh Iklan Salah / Benar" examples. Relevant points from Romawi II.C.1:

| Criterion | Rule (paraphrased from PADK text) |
|---|---|
| Jelas (clear) | Bahasa Indonesia, may add regional/foreign language; legible type; statement "PUJK berizin dan diawasi oleh Otoritas Jasa Keuangan" on **every** ad in a readable size; no OJK logo or lookalike text. On **social media** the statement may be on the image (horizontal), in the caption, or voice-over. Video: text for proportional duration and/or voice-over. |
| Asterisk | "*" allowed only to point to further info with a **specific reference** (URL, QR Code), in readable size; never to hide quality, performance, real price, prize unavailability, or T&C. |
| Cashback / refund | Must state conditions, amount, validity; effort to obtain must not exceed its value. |
| Prizes | State participation terms, period, number of prizes, prize type, delivery mechanism, draw period; **must not say "selama persediaan masih ada"** or equivalent; provide link/QR for full T&C. |
| Akurat: superlatives | No "paling", "nomor satu", "satu-satunya", "top", superlative "ter-" words, unless backed by an independent assessor source **and** the assessment period is disclosed. |
| Historical performance | Must include disclaimer that past performance does not indicate future results. |
| Research data | Independent, credible, non-internal, cited, max 2 years old at publication. |
| Jujur | Benefits, costs and risks consistent with reality and provable. |
| Mudah diakses | Specific reference (link, QR, caption URL, swipe-up) for further info, free of charge; T&C accessible. |
| Not misleading: "gratis" | No "gratis", "free" or synonyms if the consumer must make any effort or pay anything first (then it is a "hadiah"). |
| Excessive words | No "aman", "pasti aman", "tidak mengandung risiko", "bebas risiko", "dijamin untung" or similar without accountable explanation. |
| LPS disclaimer | If a deposit rate exceeds the LPS guarantee rate (Tingkat Bunga Penjaminan, TBP), the ad must state the deposit is **not guaranteed by LPS**. |
| Testimonials | Signed consent from the consumer; genuine experience; paid endorsements must be labelled as paid promotion. |
| Target fit | Cast ("pemeran iklan") and process shown must match the product's target consumer. |
| Money display | Decent treatment of money; print ads must not show whole banknotes frontal at 1:1 scale; any money shown must carry a clearly visible **"SPESIMEN"** mark. |
| Fair competition | Do not disparage other products/industry/parties; do not imitate other PUJK ads (icons, storyline, tagline, jingle). |
| Prize emphasis | Ads may promise prizes but must not solely highlight prizes, bonuses or points. |

Transitional: existing ads and product summaries had to be aligned within 6 months (Pasal 2 ayat 1), i.e. about 2 Jun 2026. ✅

Note: an older 2019 OJK statement also prohibited ads featuring **children under 7, state officials and religious figures** ([Tempo, 2019](https://www.tempo.co/ekonomi/ojk-larang-kata-gratis-dan-superlatif-dalam-iklan-produk-keuangan-752776), based on the 2019/2020 Pedoman Iklan Jasa Keuangan). ⚠️ This wording was **not found** in the PADK 37/2025 body text we searched; treat as a conservative brand rule until Compliance confirms.

### 2.3 LPS (Lembaga Penjamin Simpanan)

| Item | Status |
|---|---|
| Disclaimer when the advertised deposit rate exceeds the LPS TBP ("tidak dijamin oleh LPS") | ✅ PADK 37/2025 II.C.1.e.3 |
| Bank must display proof of LPS membership in offices; phrase "peserta penjaminan LPS" in ads | ⚠️ Common market practice in Indonesian bank footers; the specific obligation in Peraturan LPS 1/2023 ([peraturan.go.id](https://peraturan.go.id/id/peraturan-lps-no-1-tahun-2023), [LPS](https://lps.go.id/bank-peserta-penjaminan/)) was **not verified** for ads. |
| Use of LPS logo in ads | ❓ Not verified. Brand rule: text only, no LPS logo, unless Compliance supplies an approved asset. |

---

## 3. Advertising ethics: Etika Pariwara Indonesia (EPI), Amandemen 2020 ⚠️

EPI is the self-regulatory code of Dewan Periklanan Indonesia (DPI). Official PDF was unreachable during research; content below is from secondary summaries ([EPI via BPOM SIREKA](https://sireka.pom.go.id/download/information/64/ETIKA%20PARIWARA%20INDONESIA%20AMANDEMEN%202020), [UI library record](https://lontar.ui.ac.id/detail?id=9999920520547)). Verify wording before production.

| Principle | JagaRupa treatment |
|---|---|
| Honest, responsible, not contrary to law | Covered by OJK rules above |
| Superlatives ("paling", "nomor satu", "top", "ter-") only with accountable proof | Same check as PADK superlative rule |
| "Gratis" only if truly free | Same as PADK |
| No disparagement or imitation of competitors | No competitor names, logos, trade dress |
| Respect for SARA (ethnicity, religion, race, inter-group), decency, no pornography | Content Safety + vision check; modest dress norms in brand book |
| Care with children as talent and audience | Brand rule: minors never the primary subject of a financial product ad |
| Respect for national symbols (Garuda Pancasila, Merah Putih) | ❓ Brand rule: no state emblem; flag only in national-day context and never altered |

---

## 4. Personal data and likeness: UU PDP and Copyright

| Source | Key point | Implication |
|---|---|---|
| UU 27/2022 Pelindungan Data Pribadi ([JDIH Komdigi](https://jdih.komdigi.go.id/produk_hukum/view/id/832/t/undangundang+nomor+27+tahun+2022)) ⚠️ | Facial images of identifiable persons are personal data; biometric data is "data pribadi yang bersifat spesifik" (Pasal 4 ayat 2) requiring a lawful basis, typically explicit consent; administrative and criminal sanctions. | Never feed real customer or employee photos to the image model without documented consent. RAG over past assets: store model-release/consent metadata and expiry; exclude expired. |
| UU 28/2014 Hak Cipta, Pasal 12 ([BPHN PDF](https://bphn.go.id/data/documents/14uu028.pdf)) ⚠️ | Commercial use of a portrait for advertising requires written consent of the person portrayed. | No real people, no celebrities, no lookalikes. Synthetic people only. |
| PADK 37/2025 testimonials ✅ | Testimonials need signed consent; paid endorsements labelled. | JagaRupa does not generate testimonials in MVP. |
| Synthetic faces | Not personal data of a real subject, but risk of accidental resemblance to a real person. ❓ | Guardian: "no recognizable public figure" vision check; prompt style avoids photoreal close-up portraits of specific-looking individuals. |

---

## 5. AI-generated content disclosure and provenance

| Instrument | Status | Relevance |
|---|---|---|
| Surat Edaran Menkominfo No. 9/2023 on AI Ethics ([Katadata](https://katadata.co.id/digital/teknologi/65855eae5b144/isi-lengkap-surat-edaran-kominfo-tentang-pedoman-teknologi-ai), [Kompas](https://tekno.kompas.com/read/2023/12/22/15520497/kominfo-terbitkan-se-yang-atur-etika-penggunaan-ai)) ⚠️ | Non-binding guidance. Values incl. transparency, accountability, privacy, IP respect; users/developers should be transparent when using generative AI. | Voluntary AI label on BNP assets. |
| Draft Perpres on AI Ethics and AI Roadmap; planned Komdigi rule on labelling AI content ([Kompas Tekno Sep 2026](https://tekno.kompas.com/read/2026/09/03/20290047/komdigi--perpres-ai-tinggal-tunggu-tanda-tangan-presiden-target-terbit-tahun), [Komdigi](https://portal.komdigi.go.id/kanal-publik/berita-kini/10425)) ❓ | Not yet in force at time of writing; reported to include AI content labelling. | Design for label + provenance now. |
| OJK, Tata Kelola Kecerdasan Artifisial Perbankan Indonesia (Apr 2025) ([Antara](https://www.antaranews.com/berita/4802757/ojk-terbitkan-panduan-tata-kelola-ai-untuk-industri-perbankan)) ⚠️ | Guidance: reliability, accountability, human oversight across AI lifecycle; AI committee in banks. | Human sign-off, audit trail, model/prompt logging. |
| EU AI Act, Art. 50 ([artificialintelligenceact.eu](https://artificialintelligenceact.eu/transparency-rules-article-50/)) ⚠️ | Reference only (BNP is not EU-facing). From 2 Aug 2026: providers of generative AI must mark outputs in machine-readable form (50(2)); deployers must disclose deepfakes (50(4)). Reports mention a grace period to 2 Dec 2026 for systems already on the market. ❓ | Good benchmark; C2PA satisfies "machine-readable marking" direction. |
| C2PA Content Credentials ([c2pa.org](https://c2pa.org)) | Open standard for signed provenance manifests. | Preserve/re-sign after composition. |
| Azure OpenAI Content Credentials ([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/concepts/content-credentials)) ✅ | All images from DALL-E and GPT-image-1 series include a C2PA manifest signed by a certificate tracing to Azure OpenAI; fields: description "AI Generated Image", softwareAgent "Azure OpenAI ImageGen", timestamp. Verify at contentcredentials.org/verify or CAI open-source tools. | Base image is provenance-marked out of the box. |

**Gap to resolve (technical track):** Composer overlays text and logo, producing a new file. Any pixel re-encode will drop or invalidate the original manifest. ❓ Option: use the C2PA SDK (c2patool / c2pa-python) to write a new manifest that lists the Azure image as an **ingredient** and records "composited by JagaRupa", signed with a BNP/MII certificate. Social platforms may strip metadata on upload ❓, so keep the visible label too.

---

## 6. Machine-checkable rules for the Brand Guardian

Check method: **text** = LLM/regex on copy and OCR output; **vision** = multimodal model on the rendered image; **code** = deterministic check (pixel, layout, metadata, template). Severity: **BLOCKER** (auto-fail, cannot be overridden by score), **MAJOR** (fail unless human waiver recorded), **MINOR** (score deduction only).

| Rule ID | Description | Source | Check method | Severity |
|---|---|---|---|---|
| REG-OJK-01 | Statement "PT Bank Nusantara Prima Tbk berizin dan diawasi oleh Otoritas Jasa Keuangan" present on every asset (exact string) | POJK 22/2023 Ps.35(1); PADK II.C.1.a.4-5 | code (template) + text (OCR match) | BLOCKER |
| REG-OJK-02 | Wording must be "berizin", never "terdaftar" for BNP | POJK 22/2023 Ps.35(1) | text (regex) | BLOCKER |
| REG-OJK-03 | No OJK logo or OJK-lookalike lettering anywhere | POJK 22/2023 Ps.35(3); PADK II.C.1.a.4 | vision | BLOCKER |
| REG-OJK-04 | BNP name and/or logo present | POJK 22/2023 Ps.35(1)a | code (template) + vision | BLOCKER |
| REG-OJK-05 | Legal statement legible: min font size per channel (see brand book) and contrast ratio ≥ 4.5:1 vs background | POJK 22/2023 Ps.29(3); PADK "ukuran yang mudah dibaca" | code (render metrics, WCAG contrast) | BLOCKER |
| REG-LANG-01 | Headline and body available in Bahasa Indonesia; EN only as supplement, never EN-only | POJK 22/2023 Ps.29(5-6) | text (language ID) | BLOCKER |
| REG-CLM-01 | No superlatives ("paling", "nomor satu", "no. 1", "satu-satunya", "top", "terbaik", "tertinggi", "terbesar", "termurah", EN "best", "#1", "only", "highest", "lowest") unless brief supplies independent source + period, which must be printed | PADK II.C.1.b.1; EPI | text (lexicon + LLM) | BLOCKER |
| REG-CLM-02 | No "gratis", "free", "cuma-cuma", "tanpa biaya" when the brief lists any condition or cost | PADK II.C.1.e.1 | text (lexicon + brief fields) | BLOCKER |
| REG-CLM-03 | No excessive words: "aman", "pasti aman", "bebas risiko", "tanpa risiko", "dijamin untung", "pasti untung", "risk-free", "guaranteed returns" | PADK II.C.1.e.2 | text | BLOCKER |
| REG-CLM-04 | Any figure (rate, cashback, prize) matches the brief exactly | POJK 22/2023 Ps.29(1) | code (string compare) + text | BLOCKER |
| REG-CLM-05 | If rate shown and rate > LPS TBP (from brief), include "Simpanan dengan suku bunga di atas Tingkat Bunga Penjaminan LPS tidak dijamin oleh LPS." | PADK II.C.1.e.3 | code (brief logic) + text | BLOCKER |
| REG-CLM-06 | If past performance shown, include past-performance disclaimer | PADK II.C.1.b.2 | text | MAJOR |
| REG-CLM-07 | Research claims cite independent source, ≤ 2 years old | PADK II.C.1.b.3 | text + brief fields | MAJOR |
| REG-TC-01 | If "syarat dan ketentuan berlaku" or "*" appears, a specific reference (URL and/or QR) is present and legible | PADK II.C.1.a.9, II.C.1.d | code (template) + vision (QR decodes) | BLOCKER |
| REG-TC-02 | No "selama persediaan masih ada", "kuota terbatas", "while stocks last" on prize ads | PADK II.C.1.a.11 | text | BLOCKER |
| REG-TC-03 | Prize ads include period, number and type of prizes, or link to them | PADK II.C.1.a.11 | text + brief fields | MAJOR |
| REG-TC-04 | Prize/bonus is not the only message (product benefit also stated) | PADK II.C.1.e.9 | text (LLM judgment) | MINOR |
| REG-MNY-01 | If banknotes/coins appear: "SPESIMEN" visible, not full frontal 1:1 banknote | PADK II.C.1.e.7 | vision | BLOCKER |
| REG-MNY-02 | Money not shown in a worshipful, wasteful or illicit-gain manner (e.g. money rain, piles of cash) | PADK II.C.1.e.7 | vision | MAJOR |
| REG-CMP-01 | No competitor names, logos, trade dress, taglines; no disparagement | PADK II.C.1.e.8; EPI | vision + text | BLOCKER |
| REG-TST-01 | No testimonials or quotes attributed to people (MVP scope) | PADK II.C.1.e.4 | text | BLOCKER |
| REG-PPL-01 | No real or recognizable people, celebrities, officials, religious figures | UU Hak Cipta Ps.12; UU PDP; OJK 2019 statement ⚠️ | vision | BLOCKER |
| REG-PPL-02 | No minors as primary subject; no children under ~7 as talent | OJK 2019 statement ⚠️; EPI ⚠️ | vision (age estimate) | MAJOR |
| REG-PPL-03 | Cast matches target audience in the brief (e.g. young adults for "Prima Muda") | PADK II.C.1.e.5 | vision + brief | MINOR |
| REG-PDP-01 | No real customer/employee photo used as model input without consent record | UU PDP | code (input provenance check) | BLOCKER |
| REG-SAFE-01 | Azure AI Content Safety: hate, sexual, violence, self-harm below threshold (severity ≤ 2 of 0-7 scale, tune) on image and text | EPI decency; Microsoft RAI | code (API) | BLOCKER |
| REG-SAFE-02 | No SARA-sensitive content, religious symbols used commercially, or immodest dress | EPI ⚠️; brand book | vision | MAJOR |
| REG-SYM-01 | No Garuda Pancasila; national flag only unaltered and in national-day context | EPI ⚠️ ❓ | vision | MAJOR |
| REG-AI-01 | Visible AI label present ("Visual dibuat dengan bantuan AI") | SE Kominfo 9/2023 (voluntary) ⚠️; brand policy | code (template) | MAJOR |
| REG-AI-02 | Final file carries a valid C2PA manifest (Azure ingredient + JagaRupa composition) | Microsoft Content Credentials ✅; EU AI Act Art.50 reference | code (c2pa verify) | MINOR (MVP), MAJOR (prod) |
| REG-AI-03 | No garbled or hallucinated text rendered by the image model (all text must come from Composer) | Accuracy, POJK 22/2023 Ps.29(1) | vision (OCR diff vs approved copy) | BLOCKER |
| REG-AUD-01 | Asset saved with brief, prompts, model versions, Guardian report, approver, timestamp | POJK 22/2023 Ps.32(3); OJK AI governance | code (MCP save-asset) | BLOCKER (before publish) |
| REG-HITL-01 | Human compliance approval recorded before status "Approved for publication" | OJK AI governance (human oversight) | code (workflow state) | BLOCKER |

---

## 7. Unverified items to confirm with Compliance

| # | Item | Why it matters |
|---|---|---|
| U1 | Whether "peserta penjaminan LPS" statement is legally mandatory in all ads, or only practice | Footer wording |
| U2 | Whether the "no children under 7 / officials / religious figures" rule survives in PADK 37/2025 Lampiran III or other OJK rules | People rules |
| U3 | Exact EPI 2020 clauses on national symbols, children, and financial ads | Vision rules |
| U4 | Minimum legal text size: OJK only says "mudah dibaca"; our px thresholds are brand choices | Code thresholds |
| U5 | Timing and content of the AI Perpres and Komdigi labelling rule | AI label wording |
| U6 | Whether Meta/TikTok preserve C2PA on upload | Provenance strategy |
| U7 | Sharia products (if BNP adds a Syariah unit) need DSN-MUI compliant wording | Future scope |

---

## Sources

Primary (regulator / official)
- POJK 22/2023: [OJK regulation page](https://ojk.go.id/id/regulasi/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan.aspx), [PDF](https://www.ojk.go.id/id/regulasi/Documents/Pages/Pelindungan-Konsumen-dan-Masyarakat-di-Sektor-Jasa-Keuangan/POJK%2022%20Tahun%202023%20Pelindungan%20Konsumen%20dan%20Masyarakat%20di%20Sektor%20Jasa%20Keuangan.pdf), [BPK](https://peraturan.bpk.go.id/Details/302699/peraturan-ojk-no-22-tahun-2023), [pasal.id searchable text](https://pasal.id/peraturan/pojk/peraturan-ojk-no-22-tahun-2023)
- PADK 37/PADK.08/2025: [OJK page](https://www.ojk.go.id/id/regulasi/Pages/PADK-37-PADK08-2025-Penyediaan-Informasi-dan-Penyampaian-Informasi-untuk-Pemasaran-Produk-dan-Layanan-Jasa-Keuangan.aspx), [full salinan PDF](https://docs.paralegal.id/LAIN/POJK/PADK-OJK/2025/PADK-OJK-37-PADK-08-2025.pdf)
- Prior guidance (superseded context): [OJK Pedoman Iklan Jasa Keuangan (Perubahan Ketiga) 2020](https://ojk.go.id/id/berita-dan-kegiatan/info-terkini/Documents/Pages/Publikasi-Pedoman-Iklan-Jasa-Keuangan-%28Perubahan-Ketiga%29-2020/Pedoman%20Iklan%20Jasa%20Keuangan%20%28Perubahan%20Ketiga%29%202020__.pdf)
- Peraturan LPS 1/2023: [peraturan.go.id](https://peraturan.go.id/id/peraturan-lps-no-1-tahun-2023)
- UU 27/2022 PDP: [JDIH Komdigi](https://jdih.komdigi.go.id/produk_hukum/view/id/832/t/undangundang+nomor+27+tahun+2022)
- UU 28/2014 Hak Cipta: [BPHN PDF](https://bphn.go.id/data/documents/14uu028.pdf)
- Microsoft, Content Credentials in Azure OpenAI: [Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/concepts/content-credentials), [Content provenance](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/content-safety/provenance-disclosure)
- C2PA: [c2pa.org](https://c2pa.org), [CAI open-source tools](https://opensource.contentauthenticity.org/)

Secondary
- [Tempo 2019, OJK larang kata gratis dan superlatif](https://www.tempo.co/ekonomi/ojk-larang-kata-gratis-dan-superlatif-dalam-iklan-produk-keuangan-752776)
- [Katadata, isi SE Kominfo 9/2023](https://katadata.co.id/digital/teknologi/65855eae5b144/isi-lengkap-surat-edaran-kominfo-tentang-pedoman-teknologi-ai)
- [Kompas Tekno, Perpres AI status, Sep 2026](https://tekno.kompas.com/read/2026/09/03/20290047/komdigi--perpres-ai-tinggal-tunggu-tanda-tangan-presiden-target-terbit-tahun)
- [Antara, OJK AI governance guide for banks](https://www.antaranews.com/berita/4802757/ojk-terbitkan-panduan-tata-kelola-ai-untuk-industri-perbankan)
- [EU AI Act Article 50 guide](https://artificialintelligenceact.eu/transparency-rules-article-50/)
- [EPI Amandemen 2020 (BPOM SIREKA mirror)](https://sireka.pom.go.id/download/information/64/ETIKA%20PARIWARA%20INDONESIA%20AMANDEMEN%202020)

---

## Decisions and open questions

**Decisions**
- D1. Mandatory footer uses **"berizin dan diawasi oleh Otoritas Jasa Keuangan"** (correcting the original brief's "terdaftar dan diawasi").
- D2. The statement is always **on the image** as well as in the caption (stricter than PADK, which allows caption-only on social media).
- D3. OJK and LPS logos are never used; text only.
- D4. All legal text, figures and logo are rendered by Composer in code; the image model generates no text (REG-AI-03).
- D5. Visible AI label on every asset plus C2PA provenance as a stretch goal.
- D6. The rule table in section 6 is the source of truth for the Guardian; the brand book (assets/brand-book-spec.md) mirrors it in YAML.

**Open questions**
- Q1. Items U1 to U7 above need Compliance confirmation.
- Q2. Should BLOCKER rules be evaluated by deterministic code first and LLM second, to reduce false passes? (Recommended.)
- Q3. How are waivers for MAJOR rules recorded and by whom (Compliance only)?
- Q4. Should the AI label be removable for print billboards once the AI Perpres is issued and clarifies scope?
