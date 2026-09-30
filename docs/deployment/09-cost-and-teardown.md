# 09. Cost model and teardown

> Scope: what JagaRupa costs per resource and region for the 2-day hackathon and a monthly pilot, per run and per asset, cross-region egress, cost controls (budgets, alerts, quality settings, per-tenant credits), and a clean teardown. Names, regions and SKUs from [00-conventions](00-conventions.md). Prices are USD retail from the **Azure Retail Prices API** (`https://prices.azure.com/api/retail/prices`), queried 2026-09-29, unless marked **ESTIMATE**. Retail list prices exclude discounts, credits and taxes; the [pricing calculator](https://azure.microsoft.com/pricing/calculator/) is the final word.

> **As built (feature 002, 2026-09-30).** Budget `budget-jr-dev` at RG scope, monthly, amount `JR_BUDGET_AMOUNT` (default USD 150), notifications Actual 50/80/100% and Forecasted 100% to `JR_OWNER` and `ag-jr-dev`; the forecast notification replaces telemetry alert A14. Teardown is `infra/scripts/teardown.sh --env dev` (confirmation unless `--yes`): export with `infra/scripts/export_cosmos.py` plus blobs, delete only resources tagged `azd-env-name=dev` in dependency order, purge soft-deleted AI accounts and the vault, force-delete the workspace, verify. It **keeps `RG-RnD-JagaRupa`**, its tags and role assignments, the app registrations and `sp-jr-gh-dev` (identities only with `--include-identities`); do not use `azd down`, which would try to delete the pre-existing RG. Pilot and bank figures below are research context; the product is UMKM only (constitution v2.0.0).

## TL;DR

- **Hackathon (48 h): about USD 55 to 110.** Models are 75 to 85% of it. The fixed floor (Container Apps idle, AI Search Basic, ACR) is about **USD 4.7/day** whether anyone uses the app or not.
- **Pilot (per month): about USD 440 (UMKM cohort, 1,500 runs) to 705 (UMKM + one bank marketing team).** Models dominate; AI Search Basic (USD 74) and always-on Container Apps (about USD 90) are the fixed base.
- **Per UMKM run (1 hero asset + 3 code-composited channel resizes) with the default image engine `gpt-image-2` (ESTIMATE):** reasoning effort is fixed by the user decision in 00 (`gpt-6-luna` always `xhigh`, `gpt-6-sol` at `high`, never `max`), and reasoning tokens bill as output (about 3K per call, **UNVERIFIED**). **Recommended UMKM default, borderline judge escalation (about 30% of runs reach Sol) with the iteration cap of 2: about USD 0.141 (IDR 2,520)**, at the USD 0.14 (IDR 2,500) target in [07](../research/business/07-umkm-segment.md#62-unit-economics-per-umkm-asset-estimate). Always escalating to Sol: about USD 0.192 (IDR 3,440), 0.173 (IDR 3,100) with cap 2; enterprise tenants always escalate. Text and vision are now about USD 0.047 (borderline) to 0.079 (always) per run including platform costs; the image engine is still the largest line (about 60 to 80%), so the engine the user picks drives cost (section 3.1). Source: [22](../research/technical/22-model-selection.md) sections 2.2 and 3.4, recomputed for the effort settings.
- **Egress is noise:** about USD 1 to 5/month at pilot volume.
- **Teardown:** `infra/scripts/teardown.sh --env dev` exports what you keep, deletes only the `azd-env-name=dev` resources, purges soft-deleted AI accounts and the Key Vault (they hold names and, for AI accounts, quota for up to 48 h) and keeps `RG-RnD-JagaRupa`.

## 1. Unit prices used

| Meter | Region | Price | Source |
|---|---|---|---|
| Container Apps vCPU active / idle | indonesiacentral | 0.000028 / 0.000004 per vCPU-s | Retail API |
| Container Apps memory (active and idle) | indonesiacentral | 0.000004 per GiB-s | Retail API |
| Container Apps requests | indonesiacentral | 0.40 per 1M | Retail API |
| Container Apps free grant (per subscription per month) | all | 180,000 vCPU-s, 360,000 GiB-s, 2M requests | [ACA billing](https://learn.microsoft.com/azure/container-apps/billing) |
| Container Apps Dedicated Plan Management (charged when private endpoints are used, also on Consumption) | indonesiacentral | 0.10 per hour | Retail API, [private endpoint billing](https://learn.microsoft.com/azure/container-apps/private-endpoints-with-dns) |
| Container Registry Basic | indonesiacentral | 0.1666 per day | Retail API |
| Log Analytics Analytics Logs ingestion | indonesiacentral | 2.691 per GB (a free tier meter exists, see [pricing](https://azure.microsoft.com/pricing/details/monitor/)) | Retail API |
| Log Analytics retention beyond included | indonesiacentral | 0.117 per GB-month | Retail API |
| Blob Hot ZRS storage / writes / reads | indonesiacentral | 0.0225 per GB-month / 0.05625 per 10K / 0.0036 per 10K | Retail API |
| Cosmos DB serverless | indonesiacentral | 0.2565 per 1M RU | Retail API |
| Cosmos DB storage | indonesiacentral | 0.25 per GB-month | Retail API |
| Cosmos DB continuous backup 7 days / 30 days | indonesiacentral | 0.00 / 0.20 per GB-month | Retail API |
| Key Vault Standard operations | indonesiacentral | 0.03 per 10K | Retail API |
| Inter-region data transfer out | indonesiacentral | 0.072 per GB | Retail API ("Standard Inter-Region Data Transfer") |
| Inter-region data transfer out | eastus2 | 0.02 per GB | Retail API; **UNVERIFIED** whether US to Asia is billed at this rate or an intercontinental rate, check the [bandwidth page](https://azure.microsoft.com/pricing/details/bandwidth/) |
| Internet egress | indonesiacentral | first tier 0.00, then 0.08 to 0.12 per GB | Retail API (tiered) |
| AI Search Basic / S1 | southeastasia | 0.101 / 0.336 per hour | Retail API |
| Semantic ranker (Standard plan, beyond free) | southeastasia | 1.00 per 1K queries | Retail API; Free plan in 00 = 1,000 queries/month |
| Agentic retrieval tokens, low / medium effort | southeastasia | 0.022 / 0.10 per 1M | Retail API; free allowance meters exist |
| `gpt-6-luna` Global input / output (`chat`) | eastus2 | 0.10 / 0.50 per 1M tokens (cached input 0.01) | Retail API (Data Zone: 0.11 / 0.55) |
| `gpt-6-sol` Global input / output (`vision-judge`, `chat-fallback`) | eastus2 | 2.00 / 10.00 per 1M tokens (cached input 0.20) | Retail API (Data Zone: 2.20 / 11.00) |
| `gpt-6-astra` | eastus2 | Excluded by user decision (2026-09-29, too pricey): no deployment, not in any total | n/a |
| `gpt-5.6-luna` Global input / output (`kb-model`) | eastus2 | 0.20 / 1.20 per 1M tokens | Retail API |
| `text-embedding-3-large` Data Zone | eastus2 | 0.143 per 1M tokens | Retail API; Global about 0.13 (**ESTIMATE**) |
| `gpt-image-1` Global (reference only) | eastus2 | text in 5.00, image in 10.00, image out 40.00 per 1M tokens | Retail API |
| `gpt-image-2` Global (`image-gpt2`, default) | eastus2 | text in 5.00, image in 8.00, image out 30.00 per 1M tokens; per image about 0.005 low / 0.053 medium / 0.211 high per 1024x1024 (**ESTIMATE** token counts; portrait about 1.5x) | Retail API; measure in spike S1 |
| `gpt-image-2.5-flare` (`image-flare`) | eastus2 | Same meters as `gpt-image-2`; tokens per quality level **UNVERIFIED**, plan as `gpt-image-2`; `xhigh` / `max` cost more | Retail API |
| `gpt-image-1.5` (`image-gpt15`, optional, ACCESS) | eastus2 | image out 32.00 per 1M tokens; about 0.009 low / 0.034 medium / 0.13 high (**ESTIMATE**) | Retail API |
| `gpt-image-1-mini` (`image-mini`, optional, ACCESS) | eastus2 | image out 8.00 per 1M tokens; about 0.002 low / 0.0085 medium / 0.033 high (**ESTIMATE**) | Retail API |
| `FLUX.2-pro` (`image-flux`) | eastus2 | 0.03 first MP + 0.015 per extra MP (reference images 0.015 per MP); about 0.045 at 1088x1088, 0.06 at 1088x1920 (**ESTIMATE**) | Retail API |
| `FLUX.1-Kontext-pro` (`image-kontext`, optional) | eastus2 | 0.04 per image flat (Data Zone 0.044) | Retail API |
| `MAI-Image-2.6-Flash` (`image-mai`, **PREVIEW**) | eastus | image out 19.00 per 1M tokens (text in 1.75, image in 2.50); tokens per image **UNVERIFIED** | Retail API |
| Content Safety images / text records | eastus2 | 0.75 / 0.375 per 1K | Retail API |
| Vision Read (OCR) / multimodal embeddings | eastus | **ESTIMATE** about 1.50 / 0.10 per 1K | Retail API throttled our queries; confirm on the [Vision pricing page](https://azure.microsoft.com/pricing/details/cognitive-services/computer-vision/) |

Reasoning tokens are billed as output tokens at the output rate of each model. Planning value: about 3K reasoning tokens per call for `gpt-6-luna` at `xhigh` and `gpt-6-sol` at `high` (**UNVERIFIED**; measure with [08 Q14](08-observability-and-operations.md#3-kql-queries-app-insights-appi-jr-env)).

FX for IDR figures: USD 1 = IDR 17,900 ([07](../research/business/07-umkm-segment.md)).

## 2. Cost model per resource and region

### 2.1 Hackathon (48 hours, `dev` + `demo` traffic)

Assumptions: about 250 runs in total (spikes, development, 5 golden-set passes of 10 briefs, rehearsals, demo), three Container Apps always on at their 00 sizes, 1 to 3 GB of telemetry.

| Region | Resource | Assumption | USD (48 h) |
|---|---|---|---|
| indonesiacentral | `ca-jr-api`, `ca-jr-web`, `ca-jr-mcp` | 2 vCPU / 4 GiB total; idle floor 4.15, all-active 12.40; free grant worth about 6.50 if unused elsewhere | 0 to 6 |
| indonesiacentral | `crjr{env}{token}` Basic | 2 days | 0.33 |
| indonesiacentral | `log-jr-{env}` + `appi-jr-{env}` | 1 to 3 GB ingest, 30 days retention included | 0 to 8 |
| indonesiacentral | `stjr{env}{token}` ZRS | under 5 GB, few thousand ops | < 0.20 |
| indonesiacentral | `cosmos-jr-{env}` serverless (7 containers incl. `events`) | about 5M RU; `events` TTL 7 days keeps storage flat | 1.30 |
| indonesiacentral | `kv-jr-{env}-{token5}` | few thousand ops | < 0.05 |
| eastus2 | `ai-jr-eus2-*` model usage | 250 runs at about 0.141 (UMKM borderline, cap 2) to 0.192 (always escalate, default engine) + spikes S1/S3 (about 5) + per-engine golden-set evals and red-team scan with the Sol `high` eval judge (about 7 to 20; FLUX runs about 0.23 to 0.26) | 45 to 70 |
| eastus2 | Content Safety (same account) | included in per-run cost | (in runs) |
| eastus | `ai-jr-eus-*` Vision | about 750 calls | 0.50 |
| southeastasia | `srch-jr-{env}-*` Basic | 48 h; semantic ranker Free plan; agentic retrieval inside free allowance | 4.85 |
| cross-region | Egress | about 2 GB | < 0.50 |
| **Total** | | | **about 53 to 92, plan for 110** |

Difference from [17 section 7](../research/technical/17-platform-and-deploy.md#7-cost-estimates) (USD 25 to 45): a larger run count, golden-set evals per enabled image engine, and the reasoning effort settings (Luna `xhigh`, Sol `high`), which add about USD 10 to 15 over the 48 h versus the earlier `low` / `medium` plan. If the event runs a week, add the fixed floor below.

**Fixed floor while provisioned (no traffic):** Container Apps idle about 2.10/day (before free grant) + Search Basic 2.42/day + ACR 0.17/day = **about USD 4.70/day, USD 142/month**. This is the cost of forgetting `azd down`.

### 2.2 Monthly pilot

Two scenarios. **P-UMKM:** 150 active UMKM x 10 runs = 1,500 runs. **P-Mixed:** P-UMKM + one bank marketing team, 300 enterprise runs at about USD 0.83 (portrait, high-quality finals, more loops, always escalate to Sol `high`; upper bound USD 1.80 per hero, [07](../research/business/07-umkm-segment.md)). Pilot hardening items from [11](11-security-hardening-for-pilot.md) are listed separately.

| Region | Resource | Assumption | P-UMKM | P-Mixed |
|---|---|---|---|---|
| indonesiacentral | Container Apps (3 apps, min 1) | 730 h; `api` active about 30% of the time (open SSE streams count as active), `mcp` 20%; minus free grant | 90 | 95 |
| indonesiacentral | ACR Basic | | 5 | 5 |
| indonesiacentral | Log Analytics / App Insights | 8 to 12 GB ingest | 10 to 20 | 15 to 25 |
| indonesiacentral | Blob ZRS (7 containers) | 100 GB + ops; `raw-generations` (C2PA originals) and `cutouts` roughly double image storage vs `assets` alone; soft delete and versioning overhead | 4 | 5 |
| indonesiacentral | Cosmos serverless | about 20K RU per run (about half is `events` writes and SSE replays), 2 GB (`events` TTL 7 days), continuous 7-day backup | 9 | 11 |
| indonesiacentral | Key Vault | | < 1 | < 1 |
| eastus2 | Models (`image-gpt2` and other enabled image engines, `chat`, `vision-judge`, `kb-model`, `embed`) | 0.141 per UMKM run (borderline escalation, cap 2), 0.83 per enterprise run (always escalate), default engine | 212 | 461 |
| eastus2 | Content Safety | 3 images + 4 text records per run | 6 | 7 |
| eastus2 | Foundry evaluations | weekly golden set + judge tokens (Sol `high`) | 12 | 12 |
| eastus | Vision (Read + embeddings) | 3 calls per run (**ESTIMATE**) | 3 | 4 |
| southeastasia | AI Search Basic | 730 h | 74 | 74 |
| southeastasia | Semantic ranker, agentic retrieval | about 3 queries per run; above 1,000/month needs the Standard semantic plan (00 says Free: change 00 for pilot) | 4 | 6 |
| cross-region | Egress | section 4 | 2 | 3 |
| **Total** | | | **about 440** | **about 705** |
| Pilot hardening add-ons ([11](11-security-hardening-for-pilot.md)) | Front Door Premium, private endpoints (about 7 to 8 per endpoint per month each), ACA Dedicated Plan Management (about 73), Defender plans | **ESTIMATE**, not in totals | +250 to 450 | +250 to 450 |

Switching UMKM tenants to always-escalate adds about USD 48/month at P-UMKM volume (0.173 instead of 0.141 per run). Budget recommendation (unchanged, headroom still sufficient): **USD 700/month for P-UMKM** (matches [01 section 5](01-overview.md#5-environments)), **USD 900 for P-Mixed**, plus the hardening add-ons if adopted.

## 3. Per-run and per-asset cost

### 3.1 Default UMKM run (1 hero + 3 channel resizes by the Composer)

All figures **ESTIMATE**. Effort per 00: `chat` (`gpt-6-luna`) `xhigh` on every call, `vision-judge` (`gpt-6-sol`) `high`; about 3K reasoning tokens per call billed as output (**UNVERIFIED**). "Always" sends every run to the Sol verdict (worst case for comparison only; there is no escalation mode setting); "Borderline" escalates only runs whose first-pass score is within `JUDGE_BORDERLINE_MARGIN` (8 rubric points) of the threshold, about 30% of runs (UMKM default).

| Component | Assumption | Always | Borderline |
|---|---|---|---|
| `chat` (`gpt-6-luna`, `xhigh`): brief, brand kit lookup, copy ID/EN, captions | 5 calls x 2.5K in / 0.8K visible out + about 3K reasoning out | 0.011 | 0.011 |
| `chat` (`gpt-6-luna`, `xhigh`): Brand Guardian + Slop Detector first pass | 3.6 calls (1.8 iterations x 2) x 3K in / 0.5K visible out + about 3K reasoning out | 0.007 | 0.007 |
| `vision-judge` (`gpt-6-sol`, `high`): final Guardian verdict (and Slop escalation) | 1 call x 3K in / 1K visible out + about 3K reasoning out = 0.046 per call; borderline: 0.3 calls per run | 0.046 | 0.014 |
| `image-gpt2` (`gpt-image-2`) drafts | 2 x low 1024x1024 | 0.010 | 0.010 |
| `image-gpt2` final | 1 x medium | 0.053 | 0.053 |
| `image-gpt2` refine edits | 0.8 x medium edit + input image tokens | 0.050 | 0.050 |
| `kb-model` (`gpt-5.6-luna`) | Foundry IQ query planning, retrieval effort `low` | < 0.001 | < 0.001 |
| Platform: `embed`, Content Safety (3 images + 4 text records), Vision (Read + 2 embeddings), Search + Foundry IQ, Cosmos (about 20K RU incl. `events`), Blob + egress | Unchanged from the earlier plan | 0.014 | 0.014 |
| **Total per run** | | **about 0.192 (IDR 3,440)** | **about 0.160 (IDR 2,860)** |
| **With the UMKM iteration cap of 2** (expected refines 0.5 instead of 0.8, image refine 0.031) | | **about 0.173 (IDR 3,100)** | **about 0.141 (IDR 2,520)** |

Recommended UMKM default: borderline escalation with the cap of 2, **about USD 0.141 (IDR 2,520)**, which meets the USD 0.14 target. Enterprise: always escalate. Range: **about 0.10** (pass at iteration 1, no refine, no escalation) to **about 0.43** (3 iterations, 2 refines, `high` final, always escalate). If every Guardian and Slop call ran on `gpt-6-sol` at `high` (no Luna first pass): about 0.29. Per deliverable (4 channel images from one run, recommended default): about **USD 0.035 (IDR 630)**. Fully loaded at P-UMKM volume (fixed costs about USD 180 / 1,500 runs): about **USD 0.26 per run**. Effort is not a cost lever: `xhigh` on Luna and `high` on Sol are fixed by the user decision in 00, and `max` effort is never used. Base numbers from [22 section 2.2](../research/technical/22-model-selection.md#22-cost-per-umkm-run-1-hero--3-code-composited-channel-resizes), recomputed for the effort settings.

**Per image engine** (same UMKM pattern: 2 low drafts, 1 medium final, 0.8 refine edits, no iteration cap; run cost = image cost + 0.079 with always escalate, or + about 0.047 with borderline escalation; image costs from [22 section 3.4](../research/technical/22-model-selection.md#34-per-run-cost-by-image-engine-umkm-default-pattern-2-low-drafts-1-medium-final-08-refine-edits-run-usd--image--0079-with-judge_escalation_modealways-image--about-0047-with-borderline)). The UI shows this estimate in IDR next to each engine before the run, using borderline escalation.

| Engine (deployment) | Image USD per run | Run USD, always (IDR) | Run USD, borderline (IDR) | vs 0.14 target |
|---|---|---|---|---|
| `gpt-image-2` (`image-gpt2`, default) | 0.113 | **0.192** (3,440) | **0.160** (2,860) | Above without the cap; 0.141 with borderline + cap 2 |
| `gpt-image-2.5-flare` (`image-flare`) | about 0.113 (**UNVERIFIED** tokens) | about 0.192 (3,440) | about 0.160 (2,860) | Same as `gpt-image-2` until measured |
| `gpt-image-1.5` (`image-gpt15`) | about 0.089 | about 0.168 (3,010) | about 0.136 (2,430) | Under with borderline, but ACCESS and retires 2026-12-16 |
| `gpt-image-1-mini` (`image-mini`) | about 0.023 | about 0.102 (1,830) | about 0.070 (1,250) | Well under, but ACCESS and fixed sizes |
| `FLUX.2-pro` (`image-flux`) | about 0.185 (no `low` tier for drafts, plus Content Safety on every draft) | about 0.264 (4,730) | about 0.232 (4,150) | Above; use for style, not economy |
| `FLUX.1-Kontext-pro` (`image-kontext`) | about 0.152 | about 0.231 (4,130) | about 0.199 (3,560) | Above |
| `MAI-Image-2.6-Flash` (`image-mai`) | **UNVERIFIED** | **UNVERIFIED** | **UNVERIFIED** | Measure in spike |

Telemetry reports the same number per run as `jagarupa.cost_usd_est_total` ([08 Q6](08-observability-and-operations.md#3-kql-queries-app-insights-appi-jr-env)), per engine as `image.cost_usd_est` (08 Q12) and reasoning tokens by effort in 08 Q14; the actual escalation rate per tier is 08 Q15. Reconcile against Cost Management weekly and update the static price table once S1 measures real per-engine usage and reasoning token counts.

### 3.2 Enterprise run (bank)

Portrait or wide formats at `high` quality for approved finals, up to 3 channels regenerated rather than resized, Guardian at every iteration with every verdict escalated (Sol `high` verdict each iteration, about 0.046 per call; Luna `xhigh` for text): about **USD 0.68 to 1.80** per run (**ESTIMATE**, [07](../research/business/07-umkm-segment.md) upper bound plus the effort settings), planning value 0.83.

### 3.3 Margin check against the UMKM plans

Variable COGS per run: **0.141 (IDR 2,520)** for the recommended UMKM default (borderline escalation, cap 2) and **0.173 (IDR 3,100)** if UMKM tenants always escalated (cap 2). Earlier plan figure (0.148, `low` / `medium` effort) is superseded.

| Plan ([07 section 6.3](../research/business/07-umkm-segment.md#63-price-points-umkm-tolerate)) | Allowance | Revenue (IDR) | COGS borderline, 100% / 50% use (IDR) | COGS always, 100% / 50% use (IDR) | Break-even use (borderline / always) |
|---|---|---|---|---|---|
| Gratis | 5 runs | 0 | 12,600 / 6,300 | 15,500 / 7,750 | Acquisition cost |
| Paket Hemat | 15 runs | 29,000 | 37,800 / 18,900 | 46,500 / 23,250 | 77% / 62% |
| Juragan | 30 runs | 59,000 | 75,600 / 37,800 | 93,000 / 46,500 | 78% / 63% |
| Bank bundle | 10 runs per MAU | 20,000 per MAU | 25,200 / 12,600 | 31,000 / 15,500 | 79% / 65% |

Reading: with borderline escalation every paid plan is positive up to about 77% use and negative only near full use; always-escalate for UMKM would cut break-even to about 62 to 65% use, so UMKM plans stay on `borderline` and only enterprise tenants use `always`. Paket Hemat and Juragan at 100% use remain negative in both modes, so the plan allowances or prices still need a decision in [07](../research/business/07-umkm-segment.md) (for example Paket Hemat 11 runs or IDR 38,000; Juragan 23 runs or IDR 76,000 would reach break-even at full use in borderline mode). If Q15 in [08](08-observability-and-operations.md#3-kql-queries-app-insights-appi-jr-env) shows a UMKM escalation rate well above 30%, lower `JUDGE_BORDERLINE_MARGIN` before touching plan prices.

Levers to reach the IDR 1,500 to 2,500 target (in order of impact): (1) two-stage Guardian with **borderline** escalation for UMKM: first pass on `chat` (`gpt-6-luna`, `xhigh`), `vision-judge` (`gpt-6-sol`, `high`) only for about 30% of runs (**adopted**; saves about 0.032 per run versus always); (2) cap UMKM iterations at 2 (saves about 0.019; adopted in section 5.3); (3) a cheaper image engine as the UMKM "Hemat" default, for example `gpt-image-1-mini` at about 0.070 per run (borderline) if access is granted; (4) `low` drafts, `medium` finals only; (5) masked edits instead of regenerations; (6) Batch API for overnight catalog jobs (**UNVERIFIED** for `gpt-image-2`). Lowering reasoning effort is not a lever (fixed in 00).

## 4. Cross-region egress

| Flow ([21 section 5](../research/technical/21-region-placement.md#5-cross-region-data-flows)) | Per run | Rate | Pilot (1,800 runs) |
|---|---|---|---|
| F1/F3 `indonesiacentral` to `eastus2`: photos, refs (base64 +33%), prompts, Content Safety payloads | about 4 MB | 0.072 per GB | 0.52 |
| F2 `eastus2` to `indonesiacentral`: generated images (base64) and JSON | about 6 MB | 0.02 per GB (**UNVERIFIED** intercontinental) | 0.22 (up to about 1.70 at intercontinental rates) |
| F4 `indonesiacentral` to `eastus`: pixels for Vision | about 2 MB | 0.072 per GB | 0.26 |
| F5 `indonesiacentral` to `southeastasia`: index docs and queries (no image bytes) | under 0.1 MB | 0.072 per GB | < 0.02 |
| F6/F7 `southeastasia` to `eastus2` / `indonesiacentral`: KB planning, indexer reads of brand books | small | | < 0.10 |
| Internet egress to users (web, SAS downloads) | about 10 MB | first tier free, then about 0.08 to 0.12 | 0 at pilot size |
| **Total** | | | **about 1 to 3** |

Keep it that way: downscale uploads to 1536 px long edge before model calls ([21 F1](../research/technical/21-region-placement.md#5-cross-region-data-flows)), send SAS URLs over SSE instead of base64, never put image bytes in the Search index.

## 5. Cost controls

### 5.1 Budgets and alerts

Budgets evaluate once a day on data that lags 8 to 24 hours (up to 72 hours on pay-as-you-go), so pair them with a faster signal. The research plan was telemetry alert A14 in [08](08-observability-and-operations.md#4-azure-monitor-alerts) (estimated spend per day > USD 30); as built, A14 is replaced by the budget's Forecasted 100% notification ([budgets tutorial](https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets), [data freshness](https://learn.microsoft.com/azure/cost-management-billing/costs/understand-cost-mgt-data#cost-and-usage-data-updates-and-retention)). Budget time grains are monthly, quarterly or annually; there is no daily budget, so the "USD 30/day" row in [01](01-overview.md#5-environments) is implemented as A14 plus a monthly budget.

| Env | Budget name (**PROPOSED**) | Amount | Notifications |
|---|---|---|---|
| `dev`, `demo` | `budget-jr-{env}` on `RG-RnD-JagaRupa` | USD 150 / month | Actual 50, 80, 100%; Forecast 100%; to owner + `ag-jr-{env}` |
| `pilot` | `budget-jr-pilot` on `rg-jr-pilot` | USD 700 (P-UMKM) or 900 (P-Mixed) | Actual 50, 80, 100%; Forecast 90, 110% |

Bicep (in `monitoring.bicep`, resource group scope; AVM alternative `br/public:avm/res/consumption/budget/rg-scope`):

```bicep
param budgetAmount int = 150
param ownerEmail string
param actionGroupId string
param budgetStartDate string = utcNow('yyyy-MM-01')   // must be the first day of a month

resource budget 'Microsoft.Consumption/budgets@2024-08-01' = {
  name: 'budget-jr-${environmentName}'
  properties: {
    category: 'Cost'
    amount: budgetAmount
    timeGrain: 'Monthly'
    timePeriod: { startDate: budgetStartDate }
    notifications: {
      actual50:    { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 50,  thresholdType: 'Actual',     contactEmails: [ ownerEmail ], contactGroups: [ actionGroupId ] }
      actual80:    { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 80,  thresholdType: 'Actual',     contactEmails: [ ownerEmail ], contactGroups: [ actionGroupId ] }
      actual100:   { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 100, thresholdType: 'Actual',     contactEmails: [ ownerEmail ], contactGroups: [ actionGroupId ] }
      forecast100: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 100, thresholdType: 'Forecasted', contactEmails: [ ownerEmail ], contactGroups: [ actionGroupId ] }
    }
  }
}
```

CLI (preview command group, illustrative):

```bash
cat > budget-notifications.json <<'EOF'
{ "actual80":  { "enabled": true, "operator": "GreaterThanOrEqualTo", "threshold": 80,
                 "thresholdType": "Actual", "contactEmails": ["owner@example.com"] },
  "forecast100": { "enabled": true, "operator": "GreaterThanOrEqualTo", "threshold": 100,
                 "thresholdType": "Forecasted", "contactEmails": ["owner@example.com"] } }
EOF
az consumption budget create-with-rg -g RG-RnD-JagaRupa --budget-name budget-jr-demo \
  --amount 150 --category Cost --time-grain Monthly \
  --time-period "{start-date:2026-09-01,end-date:2026-12-31}" \
  --notifications @budget-notifications.json
```

([az consumption budget](https://learn.microsoft.com/cli/azure/consumption/budget); the `--time-period` shorthand keys are **UNVERIFIED**, run with `"??"` to see the schema.) Budgets do not stop spending. Hard stop options: event subscriptions with a spending cap, or an Action Group that calls an Azure Function to scale deployments down (not built for the hackathon).

### 5.2 Scale-to-zero, where safe

| Resource | Scale to zero? | Why |
|---|---|---|
| `ca-jr-api` | **No** (00: min 1, max 1) | In-memory run registry; scale-in kills runs ([17 R](../research/technical/17-platform-and-deploy.md#risks)) |
| `ca-jr-mcp` | **No** (00: min 1) | Cold start eats into Foundry's 100 s MCP tool timeout |
| `ca-jr-web` | Only in `dev`, outside working hours (deviation from 00 min 1; revert before demos) | Saves about USD 0.35/day idle |
| AI Search Basic | Cannot pause | Biggest idle cost (USD 2.42/day); tear down idle `dev` with `infra/scripts/teardown.sh` instead |
| Models, Cosmos serverless, Content Safety, Vision | Already pay per use | |
| Whole `dev` env on idle days | `infra/scripts/teardown.sh --env dev`, re-provision in about 60 to 90 min ([05](05-deployment-runbook.md)) | Removes the USD 4.70/day floor |

### 5.3 Quality settings (the real lever)

| Setting | UMKM default | Enterprise | Effect |
|---|---|---|---|
| Draft quality | `low` | `medium` | Drafts 10x cheaper than `medium` (**ESTIMATE**) |
| Final quality | `medium` | `high` only after human approval of a draft | `high` is 4x `medium` |
| Size | 1024x1024; channel crops by Composer | native aspect per channel | Non-square sizes cost more tokens |
| Max iterations | 2 | 3 ([13](../research/technical/13-guardrails-and-safety.md) loop cap) | Each iteration adds a first-pass check (and in `always` mode a Sol verdict) and often an edit |
| Judge escalation (fixed borderline, `JUDGE_BORDERLINE_MARGIN`) | `borderline`, margin 8 rubric points (about 30% of runs) | `always` (no longer a setting) | Each Sol `high` verdict is about 0.046; `always` adds about 0.032 per UMKM run |
| Reasoning effort | Luna `xhigh`, Sol `high` (fixed, 00) | Same | Not tunable per tenant; the api rejects Sol above `high` |
| Refine strategy | Masked edit | Masked edit | Cheaper and keeps unmasked pixels |
| Streaming partial images | 1 | 2 | Partials add output tokens (**UNVERIFIED** amount for `gpt-image-2`) |
| Image concurrency | 2 | 2 | Protects quota (default 5 to 9 requests/min, plan for 5; 00) |
| Image engine | `gpt-image-2` default; allowlist `gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro` (`IMAGE_MODELS_ALLOWED_UMKM`) | All enabled engines | Per-run cost ranges from about 0.07 (`gpt-image-1-mini`, borderline) to 0.26 (`FLUX.2-pro`, always), section 3.1; auto fallback (`IMAGE_MODEL_FALLBACK_ORDER`) can move a run to a pricier engine, so log `image.model` and `image.fallback_from` to see the mix |

### 5.4 Per-tenant credits

- Store balance and plan on the tenant document in Cosmos `tenants` (`plan`, `creditsRemaining`, `periodEnd`); record `costUsdEst` and `creditsCharged` on each `runs` document (containers from 00; no new container).
- `POST /api/runs` checks credits before accepting (HTTP 402 with a friendly message, not a queue); charge 1 credit per finished run at the end, 0 for runs blocked by safety or failed by platform errors.
- Hard caps per tenant per day (for example 20 runs for Gratis) stop scripted abuse; cap `high` quality to enterprise tenants.
- Weekly job: Q6 in [08](08-observability-and-operations.md) per tenant vs plan revenue, flag tenants with negative margin.

## 6. Teardown

### 6.1 Before deleting: export what you keep

| Keep | How |
|---|---|
| Approved assets, C2PA raw originals, brand kits | `azcopy login` (Entra) then `azcopy copy "https://stjr{env}{token}.blob.core.windows.net/assets/*" ./export/assets --recursive`; repeat for `raw-generations` (C2PA originals), `cutouts`, `brandkits`, `playbooks` (and `originals`/`library` only if the owners consented to keep them). Needs **Storage Blob Data Reader** for your user (shared key is off per 00) |
| Cosmos data (runs, approvals, audit; skip `events`, it expires after 7 days) | Small script with `azure-cosmos` + `DefaultAzureCredential` dumping each container to JSONL (local auth is disabled, so grant your user the Cosmos **Built-in Data Reader** SQL role first) |
| Eval evidence | `results.jsonl`, Foundry eval `report_url`s, red-team scorecard |
| Config you want to recreate | `az rest` GET of `kb-umkm-playbook`, `ks-playbooks`, `assets-idx` definitions; guardrail `jr-guardrail` and blocklists; workbook JSON |
| Cost evidence | Cost analysis CSV for `RG-RnD-JagaRupa` (hackathon write-up) |

### 6.2 Delete

```bash
infra/scripts/teardown.sh --env dev          # confirmation unless --yes; keeps RG-RnD-JagaRupa
```

As built, the script exports (Cosmos via `infra/scripts/export_cosmos.py`, blobs), deletes only resources tagged `azd-env-name=dev` in dependency order, purges soft-deleted AI accounts and the vault, force-deletes the Log Analytics workspace and verifies. It keeps the RG, its tags and role assignments, the app registrations and `sp-jr-gh-dev` (identities only with `--include-identities`). Do not run `azd down`: it deletes the resource group, which is pre-existing and shared. The note below about `--purge` explains why the script purges.

`--purge` permanently deletes resources that are soft-deleted by default ([azd reference](https://learn.microsoft.com/azure/developer/azure-developer-cli/reference#azd-down)). Without it, deleted AIServices accounts can hold model quota for up to 48 hours and block the custom subdomain name ([Foundry clean-up note](https://learn.microsoft.com/azure/developer/ai/how-to/deploy-claude-foundry#clean-up-resources)).

**Pilot with purge protection on (00):** the Key Vault cannot be purged until its retention period (7 to 90 days, set at creation) ends; nobody can override it ([Key Vault recovery](https://learn.microsoft.com/azure/key-vault/general/key-vault-recovery)). Plan a new `token5` suffix if you redeploy sooner.

### 6.3 Manual purge (if the teardown script failed)

```bash
# Soft-deleted AI accounts (Foundry and Vision)
az cognitiveservices account list-deleted -o table
az cognitiveservices account purge -l eastus2 -g RG-RnD-JagaRupa -n ai-jr-eus2-<token>
az cognitiveservices account purge -l eastus  -g RG-RnD-JagaRupa -n ai-jr-eus-<token>

# Soft-deleted Key Vault (fails by design if purge protection is on)
az keyvault list-deleted -o table
az keyvault purge -n kv-jr-dev-<token5> -l indonesiacentral

# Log Analytics keeps a deleted workspace recoverable for 14 days; to reuse the name immediately
# delete it with --force before the resource group goes (or recover it and delete with --force)
az monitor log-analytics workspace delete -g RG-RnD-JagaRupa -n log-jr-dev --force true --yes
```

([az cognitiveservices account purge](https://learn.microsoft.com/cli/azure/cognitiveservices/account#az-cognitiveservices-account-purge); Log Analytics soft delete behavior per [workspace delete docs](https://learn.microsoft.com/azure/azure-monitor/logs/delete-workspace).)

### 6.4 Verify nothing is left

| Check | Command | Expected |
|---|---|---|
| Resource group kept | `az group exists -n RG-RnD-JagaRupa` | `true` (tags and role assignments unchanged) |
| No tagged leftovers anywhere | `az resource list --tag azd-env-name=dev -o table` | empty |
| No soft-deleted AI accounts | `az cognitiveservices account list-deleted -o table` | no `ai-jr-*` |
| No soft-deleted vaults (except purge-protected pilot) | `az keyvault list-deleted -o table` | no `kv-jr-dev-*` |
| Quota released | `az cognitiveservices usage list -l eastus2 -o table` (and `-l eastus` if `image-mai` was deployed) | GPT-6, `gpt-5.6-luna` and image engine usage back to 0 |
| Budget removed (RG-scoped budgets go with the RG) | `az consumption budget list -o table` | no `budget-jr-dev` |
| Orphaned role assignments (principals deleted) | `az role assignment list --all --query "[?principalName==''].{id:id,scope:scope}" -o table` | review and delete any on the subscription scope |
| CI identity `sp-jr-gh-dev` (GitHub OIDC, [06](06-cicd-github-actions.md)) | `az ad app list --display-name sp-jr-gh-dev -o table` | kept by the teardown script (delete by hand only when retiring the project) |
| Local secrets | delete `.azure/dev/.env` (holds `JR_MCP_API_KEY`) | removed |
| Cost stops | Cost analysis for `RG-RnD-JagaRupa` two days later | no new charges |

## 7. Open issues and inconsistencies

- `gpt-image-2`, `gpt-image-2.5-*`, FLUX and MAI meters are now in the Retail Prices API ([22](../research/technical/22-model-selection.md) section 3.3), but tokens per image remain **ESTIMATES** for every token-billed engine (MAI and `gpt-image-2.5-*` **UNVERIFIED**); Vision prices are **ESTIMATES**. Update after spike S1.
- Reasoning effort decision (00, 2026-09-29: Luna `xhigh`, Sol `high`, no `max`) raised text cost: a default UMKM run is about USD 0.192 with always escalation (0.173 with cap 2) and about USD 0.141 with the recommended borderline escalation and cap 2, which meets the USD 0.14 target. The about 3K reasoning tokens per call and the 30% escalation rate are **UNVERIFIED** planning values; re-measure with 08 Q14 and Q15 after spike S1. Remaining decision: plan allowances or prices, since Paket Hemat and Juragan are still negative at 100% use (section 3.3).
- GPT-6 was released in September 2026 and prices may shift; pin versions and re-query the Retail API before the pilot.
- 00 sets the semantic ranker to the **Free plan** (1,000 queries/month); the pilot volume needs the Standard plan.
- [01](01-overview.md) "USD 30/day" budget: budgets have no daily grain; as built (feature 002), a monthly `budget-jr-dev` with a Forecasted 100% notification replaces telemetry alert A14.
- **PROPOSED** names not in 00: `budget-jr-{env}`, `ag-jr-{env}`.
- Inter-region egress from `eastus2` to Asia: rate **UNVERIFIED** (0.02 per GB meter may be intra-continent).

## Sources

- Azure Retail Prices API: https://prices.azure.com/api/retail/prices (queried 2026-09-29: Container Apps, Container Registry, Log Analytics, Storage, Cosmos DB, Key Vault, Bandwidth for `indonesiacentral`/`eastus2`; AI Search for `swedencentral` and `southeastasia` (same Basic, S1, semantic ranker and agentic retrieval prices, rechecked 2026-09-30); Foundry Models and Content Safety for `eastus2`)
- Container Apps billing: https://learn.microsoft.com/azure/container-apps/billing
- Container Apps private endpoint billing: https://learn.microsoft.com/azure/container-apps/private-endpoints-with-dns
- Create and manage budgets: https://learn.microsoft.com/azure/cost-management-billing/costs/tutorial-acm-create-budgets
- Cost Management data freshness: https://learn.microsoft.com/azure/cost-management-billing/costs/understand-cost-mgt-data
- Budgets Bicep reference: https://learn.microsoft.com/azure/templates/microsoft.consumption/2024-08-01/budgets
- az consumption budget: https://learn.microsoft.com/cli/azure/consumption/budget
- azd down: https://learn.microsoft.com/azure/developer/azure-developer-cli/reference#azd-down
- Purge soft-deleted AI accounts, quota held up to 48 h: https://learn.microsoft.com/azure/developer/ai/how-to/deploy-claude-foundry#clean-up-resources
- az cognitiveservices account: https://learn.microsoft.com/cli/azure/cognitiveservices/account
- Key Vault soft delete and purge protection: https://learn.microsoft.com/azure/key-vault/general/soft-delete-overview
- Pricing pages: Azure OpenAI https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/ ; AI Search https://azure.microsoft.com/pricing/details/search/ ; Bandwidth https://azure.microsoft.com/pricing/details/bandwidth/ ; Azure Monitor https://azure.microsoft.com/pricing/details/monitor/
