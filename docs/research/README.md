# JagaRupa: agentic on-brand campaign image studio for UMKM

**Product name:** JagaRupa ("guard the look"), chosen 2026-09-29. Professional trademark check (PDKI, WIPO, USPTO) still pending ([06](business/06-naming.md)).

**One-liner:** An agentic studio on Microsoft Foundry that turns an Indonesian seller's own photos (or a bank's brand book) into on-brand, rule-checked campaign visuals composed from real products, with one engine serving two tiers: UMKM sellers and the banks that serve them.

**Status:** research phase complete, deployment docs written, 2026-09-29. Next phase: design spec.

Built for the Microsoft Agentic AI Hackathon by Mitra Integrasi Informatika (MII). Demo brands are fictional (bank "Nusantara Prima" and a UMKM food seller).

## How to read

Start with the synthesis, then dip into any doc by area.

| # | Doc | Description |
|---|---|---|
| 1 | [99-synthesis.md](99-synthesis.md) | Consolidated position: strategy, reconciled contradictions, locked decisions, scope, architecture, demo, timeline, open questions |
| 2 | [docs/architecture/overall-flow.md](../architecture/overall-flow.md) | Overall flow diagrams (Mermaid + SVG/PNG): big picture, UMKM journey, agent workflow, Guardian decision, run lifecycle, enterprise tier, Azure topology |
| 3 | [00-event-brief.md](00-event-brief.md) | Hackathon format, curriculum modules mapped to features, likely judging signals, must-show checklist |
| 4 | [01-problem-and-market.md](business/01-problem-and-market.md) | Brand enforcement gap, content demand, market size, Indonesian banking beachhead |
| 5 | [02-competitors.md](business/02-competitors.md) | Enterprise competitors (Adobe GenStudio, Canva, Jasper, Typeface, Bynder, M365 Copilot) and gaps |
| 6 | [03-personas-and-jtbd.md](business/03-personas-and-jtbd.md) | Bank personas (MarComm, designer, Compliance, social) and jobs to be done |
| 7 | [04-regulatory-and-brand-rules.md](business/04-regulatory-and-brand-rules.md) | OJK/LPS/EPI/PDP rules for bank ads and 33 machine-checkable REG rules |
| 8 | [05-business-model-and-value.md](business/05-business-model-and-value.md) | Enterprise value proposition, ROI model, pricing and go-to-market |
| 9 | [06-naming.md](business/06-naming.md) | Why the working name BrandForge was dropped, candidates, desk conflict check, shortlist (JagaRupa chosen) |
| 10 | [07-umkm-segment.md](business/07-umkm-segment.md) | UMKM market, personas, competitors, UMKM rules pack, pricing and unit economics, one engine two tiers |
| 11 | [08-differentiation.md](business/08-differentiation.md) | Commerce competitor feature matrix, 20 differentiation ideas, unfair advantages, demo killer moments |
| 12 | [09-channel-image-specs.md](business/09-channel-image-specs.md) | Image specs and ratios per channel (marketplaces, social, WhatsApp, food delivery, Google), generation plan, machine-readable channel packs, CH-xxx checks |
| 13 | [10-foundry-image-models.md](technical/10-foundry-image-models.md) | Foundry image models (`gpt-image-2`), generate vs edit, sizes, quotas, cost |
| 14 | [11-foundry-iq.md](technical/11-foundry-iq.md) | Foundry IQ knowledge base over the brand book, retrieval modes, prompt agent |
| 15 | [12-agent-framework-and-service.md](technical/12-agent-framework-and-service.md) | Agent Framework workflows, capped critique loop, SSE streaming, Foundry Agent Service role |
| 16 | [13-guardrails-and-safety.md](technical/13-guardrails-and-safety.md) | Content Safety, Prompt Shields, guardrail layering, graceful degradation |
| 17 | [14-multimodal-rag.md](technical/14-multimodal-rag.md) | Past-asset index on AI Search, verbalization and embeddings, style references |
| 18 | [15-mcp-tools.md](technical/15-mcp-tools.md) | Custom MCP server, hosting, auth, tool contracts |
| 19 | [16-eval-and-observability.md](technical/16-eval-and-observability.md) | Golden set, evaluators, tracing, dashboard, red teaming |
| 20 | [17-platform-and-deploy.md](technical/17-platform-and-deploy.md) | Container Apps, job + resumable SSE, identity, azd template, cost |
| 21 | [18-risks-and-spikes.md](technical/18-risks-and-spikes.md) | Original region analysis (superseded by 21), risk register, day-0 spikes |
| 22 | [19-auto-brand-kit-and-umkm-flow.md](technical/19-auto-brand-kit-and-umkm-flow.md) | Auto Brand Kit, product-preserving generation, channel packs, PWA UX, cost controls, multi-tenancy |
| 23 | [20-anti-ai-slop.md](technical/20-anti-ai-slop.md) | AI slop taxonomy, prevention pipeline, Slop Detector rubric, A/B eval, UI guidance |
| 24 | [21-region-placement.md](technical/21-region-placement.md) | Per-service region placement (Indonesia Central > East US/East US 2 > Sweden Central), topology, data residency, Bicep parameters |
| 25 | [22-model-selection.md](technical/22-model-selection.md) | Model selection (2026-09-29): GPT-6 for chat, reasoning and vision (`gpt-5.6-luna` KB model exception), user-selectable image engine with provider abstraction, per-run cost, required deployment changes |
| 26 | [brand-book-spec.md](assets/brand-book-spec.md) | Fictional Nusantara Prima brand book with machine-readable Guardian rubric |
| 27 | [docs/deployment/README.md](../deployment/README.md) | Deployment documentation set (00 conventions to 11 pilot hardening): topology, IaC, RBAC, runbook, CI/CD, verification, ops, cost, troubleshooting |

## Conventions

- **No em dashes** in any doc, UI copy, code comment or commit message; use commas, colons, parentheses or "to".
- **Product name:** JagaRupa (chosen 2026-09-29; professional trademark check pending). "BrandForge" was the earlier working name and remains only in the naming research ([06](business/06-naming.md)).
- **Evidence tags used in docs:**
  - Business docs: **[Verified]**, **[Secondary]**, **[Estimate]** (01, 07); ✅ verified, ⚠️ secondary or partial, ❓ unverified (04, 07); Yes / Partial / No / Unverified (02); Y / P / N / ? in matrices (08); "Hypothesis" for untested claims (05, 07).
  - Technical docs: **PREVIEW**, **REGION-LIMITED**, **ACCESS APPROVAL**, **RETIRING**, **UNVERIFIED**, **CONFLICT** (10 to 22).
  - Rule severities: **BLOCKER**, **MAJOR**, **MINOR** (04, 07, brand book, 19, 20).
- **Not legal advice.** Regulatory content is engineering research to design automated pre-checks; it must be validated by Compliance, Legal and relevant experts (halal, BPOM) before production use.
- Brands, people and license numbers in the demo are fictional.

## Next steps

1. Start a professional trademark check for JagaRupa (PDKI, WIPO, USPTO) and secure domains (.com, .ai, .id).
2. Answer the open questions in [99-synthesis.md section 11](99-synthesis.md#11-open-questions-for-the-user).
3. Run the day-0 spikes from [18](technical/18-risks-and-spikes.md) plus the UMKM additions, and freeze the contracts.
4. Write the design spec (inputs listed in [99-synthesis.md section 12](99-synthesis.md#12-inputs-for-the-design-spec-next-phase)).
5. Write the implementation plan, split into workstreams for parallel Copilot coding agents.
