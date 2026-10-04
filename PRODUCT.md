# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary: Indonesian UMKM sellers** running a small shop from a phone. Hero persona Bu Sari (home F&B, sambal and keripik, sells on WhatsApp + Shopee, prepares 11.11 / 12.12 and Lebaran promos). Also Mas Dimas (batik, IG + TikTok Shop) and Pak Wayan (craft exporter, bilingual catalog).
- Job: turn their own product photos and a short brief into marketplace and social images that look like their brand and pass Indonesian rules, without design or prompt skills. Low skill, low patience, often outdoors on 4G.
- **Secondary: platform operators (MII)** using the `/ops` console for cross-tenant brand health, evaluation, labeling, studies, calibration, audit and traces on desktop.

## Product Purpose

JagaRupa is an agentic, on-brand campaign image studio on Microsoft Foundry. It composes channel-ready visuals from the seller's real product photos, checks them with an explainable Brand Guardian (code checks, then text, then vision) against the shop's Brand Kit and Indonesian rules (BPOM claims, BPJPH halal, marketplace rules, UU PK, UU PDP), typesets exact text in code, and exports listing packs for Shopee, Tokopedia/TikTok Shop, Instagram and WhatsApp. Success: a seller goes from photo to approved, shareable listing pack in 3 taps and under about 1 minute on 4G.

## Positioning

Not another background swapper. Library-first composition from the seller's own typed asset library, with product pixels locked, an Auto Brand Kit, a rules-aware Guardian that explains every verdict, and anti-slop by construction (no free prompt box, shot specs and brand presets, grain and LUT in post).

## Operating Context

- Mobile-first PWA (bottom nav, at most 5 destinations, thumb reach), also used on desktop.
- Core seller flow: library upload, Auto Brand Kit, Studio brief (form or voice), live run timeline, results, approve, listing pack export, share to WhatsApp (Web Share). Supporting: Promo Planner (moments calendar), campaign library, brand health, rules list, engine settings, credits, audit records.
- Operator flow: desktop dashboards, tables, label queues, trace views.

## Capabilities and Constraints

- English default UI, Bahasa Indonesia fully supported via toggle; all copy in `messages/{en,id}.json`. Generated seller copy is Bahasa-first.
- Next.js 16 App Router, React 19, Tailwind v4, Radix/shadcn primitives; BFF boundary; no backend credentials client-side.
- No em dashes anywhere. No free prompt box for UMKM.
- Light and dark themes.
- Out of scope: banks, enterprise tier, OJK rules, multi-step approval chains.

## Brand Commitments

- Product name JagaRupa ("guard the look"). Builder MII (Microsoft partner in Indonesia); the MII logo is a builder credit, not the product identity.
- UI must stay anti-slop: pure flat (no shadows, blur, gradients, glows), no purple gradients, no sparkle or AI-magic icons, no emoji-as-icons.
- User decision 2026-10-03: replace the Fluent 2 / MII-blue identity with a JagaRupa-owned design language, premium yet UMKM-friendly, simplified flows; amend constitution VII and XII.

## Evidence on Hand

- Seeded demo tenant "Keripik Bu Sari" and seeded runs, assets and health data (`services/api/scripts`).
- Brand-kit fonts under `public/fonts` (for generated images, not the UI).
- No real customer testimonials, metrics or logos; do not fabricate them.

## Product Principles

1. Three taps to a result: every screen has one obvious next action.
2. Show the proof: Guardian verdicts and rule checks are visible and explained in plain language, never hidden.
3. The seller's real product is the hero; UI recedes around their photos.
4. Speak like a helpful neighbour, not a bank: casual, concrete, bilingual.
5. Operators get density and precision; sellers get focus and reassurance.

## Accessibility & Inclusion

WCAG 2.2 AA contrast, 44px minimum touch targets, keyboard focus visible, reduced-motion respected, readable outdoors on low-end Android.
