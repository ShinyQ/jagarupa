# 00: Event Brief, Agentic AI Hackathon

Project: **JagaRupa**, an agentic on-brand marketing campaign image studio.
Builder: solo full-stack engineer, Mitra Integrasi Informatika (MII), Microsoft partner in Indonesia.
Demo brand: fictional Indonesian bank **Bank Nusantara Prima**.

## 1. Event summary

Source: [event page](https://events.technofocus.ai/event/74bc2349-f6e2-459b-a8e7-9ed53828b98f/summary) (fetched 2026-09-29).

- Format: hands-on, **two days**, "building enterprise-grade AI applications".
- Stack named by organizer: **Microsoft Foundry, Azure OpenAI, Microsoft Agent Framework, GitHub, Visual Studio Code**.
- Learning arc (verbatim themes): Foundry foundations (deploy, consume, generate with GPT and image models), Foundry IQ knowledge agent, multi-tool agents with MCP and AI guardrails, multimodal RAG, multi-agent orchestration.
- Skills emphasized: model deployment, RAG, knowledge grounding, multi-agent orchestration.
- **Not stated on the public page (unverified):** judging criteria, prize, team size rules, submission format, venue/timezone. Ask organizers on day 1.

## 2. Curriculum modules mapped to JagaRupa

| # | Module (from event page) | What judges will expect to see | JagaRupa component that proves it |
|---|---|---|---|
| 1 | Foundry foundations: deploy and consume GPT + image models | Models deployed in a Foundry project, called from app code | GPT model (Brief, Copywriter, Guardian) + **gpt-image-1** (Art Director) deployed in one Foundry project |
| 2 | Foundry IQ knowledge agent | Agent grounded on enterprise knowledge with citations | **Brand Knowledge agent** over the Bank Nusantara Prima brand book PDF, returns cited rules (colors, tone, logo clear space, forbidden imagery) |
| 3 | Multi-tool agents with MCP and AI guardrails | Tool calling via MCP, Content Safety or prompt shields in the loop | Custom **MCP tool** `save_asset` (and optionally `search_past_assets`); **Azure AI Content Safety** on brief input, generated copy, and generated image |
| 4 | Multimodal RAG | Retrieval over images plus text, not only documents | **Azure AI Search** index of past approved campaign assets (image embeddings + captions) used as style references by Art Director and Guardian |
| 5 | Multi-agent orchestration (Agent Framework) | Several specialized agents with a visible handoff or loop | Brief → Brand Knowledge → Art Director ⇄ **Brand Guardian** (rubric critique, max 3 refine loops) → Copywriter (ID/EN + OJK disclaimer) → Composer |
| + | GitHub + VS Code | Repo, commits, possibly Copilot usage | Public or shareable GitHub repo, README with architecture diagram, Copilot-assisted dev |

Coverage: every module maps to at least one visible feature. Module 5 (the Guardian loop) is the strongest "agentic" moment and should be the demo centerpiece.

## 3. Likely judging signals

The event page does not publish criteria (as of fetch date). Signals below are inferred from comparable Microsoft hackathons; **weights are illustrative, not confirmed for this event**.

| Signal | What it usually means | Evidence from comparable events | JagaRupa angle |
|---|---|---|---|
| Innovation / originality | Novel use of agents, not a chatbot wrapper | Microsoft [AI Agents Hackathon 2025](https://microsoft.github.io/AI_Agents_Hackathon/winners/) judged on innovation and creativity | Self-critiquing visual loop: a vision agent grades images against a cited brand rubric and forces regeneration |
| Use of Microsoft tech | Depth and correctness of Azure/Foundry usage | Same event judged "effective use of Azure / Microsoft AI technologies" ([source](https://microsoft.github.io/AI_Agents_Hackathon/winners/)) | Foundry models + Foundry IQ + Agent Framework + AI Search + Content Safety + Container Apps, all in one flow |
| Business impact | Real problem, measurable value, clear user | Commonly weighted about 25% in Microsoft-run hackathons (**unverified for this event**) | Cuts creative turnaround from days to minutes; enforces brand and OJK rules for regulated banks (see [01-problem-and-market](business/01-problem-and-market.md)) |
| Responsible AI | Safety, transparency, human oversight, privacy | Microsoft [Responsible AI principles](https://www.microsoft.com/en-us/ai/responsible-ai); [Foundry responsible AI overview](https://learn.microsoft.com/en-us/azure/foundry/responsible-use-of-ai-overview) | Content Safety gates, exact text rendered in code (no hallucinated disclaimer), Guardian scores with citations, human approve step, audit trail |
| Demo / technical quality | It works live, UX is clear, architecture is sound | Typical "technical quality and usability" criterion | Live run on Container Apps, visible agent trace, before/after refine images, score deltas |

## 4. Constraints

- **Time:** 2 days including learning modules. Realistic build time is roughly 8 to 12 focused hours (estimate).
- **Team:** solo. No parallel frontend/backend owners, so scope must be ruthless.
- **Cost/quotas:** gpt-image-1 latency and quota can bottleneck the refine loop (assumption, verify quota in the event subscription). Cap at 3 loops and 1 image size.
- **Environment:** event-provided Azure subscription may restrict regions or models (unverified). Confirm gpt-image-1 regional availability early.
- **Data:** fictional brand only. No real bank logos, customer data, or real OJK license numbers.
- **Risk ordering:** build the happy path end to end first, then add loops, RAG, MCP, polish.

## 5. Must-show demo checklist

- [ ] Brief entered in the UI (Bahasa Indonesia or English), e.g. "Promo KPR suku bunga spesial, target milenial, Instagram 1:1".
- [ ] Content Safety check on the brief (show one blocked or flagged example).
- [ ] Brand Knowledge agent answers with **citations to brand book pages** (Foundry IQ).
- [ ] Multimodal RAG: 2 to 3 past approved assets retrieved as references (AI Search).
- [ ] Art Director generates image with gpt-image-1.
- [ ] Brand Guardian scores against rubric (color, logo safe zone, imagery, tone, legibility), shows failing criteria, triggers refine; show **iteration 1 vs final** with score improvement (max 3 loops).
- [ ] Copywriter outputs ID and EN copy plus mandatory OJK disclaimer text.
- [ ] Composer overlays exact headline, disclaimer, and logo in code (pixel-perfect, no model-rendered text).
- [ ] MCP tool call saves final asset plus metadata (brief, scores, citations).
- [ ] Agent trace / timeline visible (which agent, what tool, what decision).
- [ ] Human approval button (human in the loop) before "publish".
- [ ] Architecture slide: Foundry, Agent Framework, AI Search, Content Safety, MCP, Container Apps.
- [ ] One-line business case: time and cost saved per asset, compliance risk reduced.
- [ ] Fallback: pre-recorded video or cached run in case of quota or network issues.

## Sources

- Event page: https://events.technofocus.ai/event/74bc2349-f6e2-459b-a8e7-9ed53828b98f/summary
- Microsoft AI Agents Hackathon 2025, winners and criteria: https://microsoft.github.io/AI_Agents_Hackathon/winners/
- Microsoft Responsible AI: https://www.microsoft.com/en-us/ai/responsible-ai
- Responsible AI for Microsoft Foundry: https://learn.microsoft.com/en-us/azure/foundry/responsible-use-of-ai-overview
- Azure responsible AI solutions: https://azure.microsoft.com/en-us/solutions/ai/responsible-ai-with-azure/

## Decisions and open questions

**Decisions**
- Demo centerpiece is the Brand Guardian refine loop (maps to Modules 2, 4, 5 at once).
- All text and logo are composited in code, never rendered by the image model.
- Scope cap: 1 brand, 1 channel format (1:1), max 3 refine loops.

**Open questions**
- What are the official judging criteria and weights? (not on public page)
- Submission format: live demo, video, repo link, slide deck, time limit?
- Is gpt-image-1 available in the provided subscription and region? Quota per minute?
- Is Foundry IQ generally available in the event tenant, or preview only?
- Are solo participants judged in the same pool as teams?
