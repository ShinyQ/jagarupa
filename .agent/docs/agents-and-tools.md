# Agents & Tools Catalog

Last updated: 2026-09-30 (features 006, 007, 008 playbook, 011 and 014 planner ports)

The template chat agents were removed in feature 001. Feature 006 (`specs/006-campaign-engine`) adds the campaign engine: one Microsoft Agent Framework `WorkflowBuilder` graph per run, three structured-output agents on Foundry, and hook points that later features (007 to 010) fill without editing the workflow.

## Campaign workflow (`services/api/app/campaign/workflow.py`)

`brief` > `brand_knowledge` > `references` > `art_director` > `image` > `composite` > `pick` > `refine_final` > `guardian` >(loop)> `copywriter` > `composer` > `final_gate` > `save`

- One executor per node in `app/campaign/executors/`; a new graph and a new `CampaignState` per run (`run_campaign`), `max_iterations=40` as the runaway guard.
- Loop edges from `guardian` are mutually exclusive: `needs_refine` (a `regenerate` finding and loops left) to `art_director`, `finished` to `copywriter`. The cap (2) comes from the resolved `CampaignProfile` (rubric may lower it). Content-filter retries count as loops; quota waits and pick waits do not.
- Non-generative channel sets (`real_photo_only`, `cutout_on_white`) route `references` straight to `copywriter` (0 image credits; admission skips engine resolution through `needs_images`).
- Pick 1 of N: `pick` opens an in-process `PickGate` (10 min), releases the fair-queue slot while waiting and re-queues on resume; expiry auto-picks the default-preset candidate; N = 1 skips the pick.
- Every node emits `agent.step` (`timeline.agent.<agent>.<status>`); the run kind maps progress to the frozen event types and ends with `data.result` = `campaign-result.v1`. Deadline: 10 min active time; `needs_review` with a candidate, else `RUN_DEADLINE_EXCEEDED`. Later-step failures end `partial`.

## Agents (`app/campaign/agents.py`)

| Role | Deployment | Effort | Output |
|---|---|---|---|
| Brief | `chat` (gpt-6-luna) | `CHAT_REASONING_EFFORT` (xhigh) | `StructuredBrief` v1 |
| Art Director | `chat` | xhigh | `ShotSpec` v1 per candidate (validated in code, prompt rendered by code) |
| Copywriter | `chat` | xhigh | `CopyPack` (ID native, EN derived) |

Fallback to `chat-fallback` (gpt-6-sol, `FALLBACK_REASONING_EFFORT` at most high) on 429, 5xx or `CAMPAIGN_AGENT_TIMEOUT_SECONDS` (60); one repair turn on invalid output; `degraded` recorded; `text_usage` ledger entries per call. `check_model_policy(settings)` refuses startup with Sol above high, any `max` or any Astra deployment.

## Shared components other features import

| Component | Import | Interface |
|---|---|---|
| Structured agent (FoundryChatClient) | `app.campaign.agents` | `StructuredAgent.run(role, system, user_content, output: type[BaseModel], *, run_id, user) -> AgentResult` (`data`, `deployment`, `effort`, `degraded`, `usage`, `duration_ms`); raises `AgentFailed`; `StructuredChat` protocol for test doubles; `build_agents(settings)` |
| Hook registry | `app.campaign.hooks` | `register(name, impl)`, `get(name)`, `unregister`, `reset`; names `brand_knowledge`, `rules`, `guardian`, `composer`, `final_gate`, `save_approval` |
| Hook protocols | `app.campaign.hooks.base` | `BrandKnowledgeHook.resolve(ctx, sku_cluster_id) -> BrandContext`; `RulesHook.precheck(ctx, brief, brand) -> list[PrecheckFinding]`, `RulesHook.copy_checks(ctx, copy, brief, brand) -> CopyRules`; `GuardianGate.evaluate(ctx, candidate, structured_brief, brand, stage, loop) -> GuardianVerdict`; `ComposerHook.compose(ctx, candidate, copy, brand, channels, post_fixes, *, run: ComposeRun | None = None) -> ComposeResult` (009 added the optional `ComposeRun` and `ComposeResult.missing/channels/catalog`); `FinalGate.evaluate(ctx, composed, brand) -> GuardianVerdict`; `SaveApprovalHook.save(ctx, result, audit) -> SaveResult` |
| G1 input gate | `app.guardrails.input_gate` | `ContentSafetyGate` (Prompt Shields, text analysis with `jr-id-terms` and `jr-brand-banned`, name list `config/g1_names.yaml`, fail closed), `run_gate(gate, GateInput, timeout)` |
| G3 tool-output guard | `app.guardrails.tool_output` | `ToolOutputGuard.screen_documents(ctx, run_id, docs, emit, *, category) -> kept docs`, `function_middleware(allowlist, *, ctx, run_id, emit)`, `delimit(docs)`, `validate_tool_output(model, raw)`; drops attacks, emits non-terminal `guardrail.blocked` (G3), audits `safety.g3_dropped` |
| Content Safety image (005) | `app.guardrails.image_safety` | unchanged |
| Events | `app.campaign.events` | `CampaignEmitter(emit)` with `agent_step`, `progress`, `candidate_ready`, `pick_requested`, `pick_received`, `finding`, `verdict`, `loop_iteration`, `copy_ready`, `g3_blocked` |
| Pick gate | `app.campaign.pick_gate` | `PickGateRegistry.open/get/close`, `PickGate.submit(candidate_id, user_id, chips)`, `await wait(timeout_s, release=, reacquire=)` |
| Code-first helpers | `app.campaign.{shot_spec,composite,copy_checks,plan,weights}` | shot spec validation and prompt rendering, composite-back (product core pixels equal the cutout), copy checks, render plan and `choose_n`, preset weights |
| Studio timeline (web) | `components/campaign/run-timeline/` | renderer registry keyed by event type over `lib/hooks/use-run-events.ts`; `lib/types/campaign.ts` event and api types |

### Feature 009 interfaces (Composer and channel packs)

| Component | Import | Interface |
|---|---|---|
| Channel pack catalog | `app.channels.catalog` | `catalog() -> Catalog` (immutable, `config/channel_packs.yaml`): `get(channelId)` (raises `CHANNEL_UNKNOWN`), `has`, `group_of`, `resolve_group("channel/meta@1") -> {groupId, version, resolved}`, `snapshot() -> {catalogVersion, groupVersions}`, `cap_kb`, `legal_min_px`, `headline_min_px`; models in `app.channels.models` (`ChannelPack`, `CheckDef.active_for/severity_for`, `CheckResult`) |
| Channel checks | `app.channels.checks` | `evaluate(catalog, pack, subject: CheckSubject, *, only_code=False, rule_ids=None) -> list[CheckResult]` (CH-001 to CH-027, vision parts `delegated` with `visionInstruction`) |
| Channel pack provider (008 slot) | `app.channels.provider`, `app.campaign.hooks.channel_provider` | `ChannelPackProviderImpl.channel_checks(ctx, composed, brand, ocr=None)`, `resolve_group(ref)`, `to_rule_result`, `to_finding`; `set_channel_pack_provider` / `get_channel_pack_provider`; `DefaultRules.channel_checks` delegates to the slot |
| validate_channel_spec (for 011 MCP) | `app.channels.validation` | `ChannelValidationService.validate(ctx, request) -> validate-channel-spec.response.v1`; route `POST /api/v1/channel-packs/validate`; tool schema `contracts/mcp/validate_channel_spec.json` |
| Composer hook | `app.composer.hook_impl` | `ComposerHookImpl.compose(...)` (registered as `composer` by `app.composer.wiring.build_composer`), `recompose(ctx, *, candidate, copy, brand, post_fixes, composed_asset_ids, run)` for the 007 `composer_recompose` route (attempt 2, no image call); `ComposeResult.assets` are 007 `composed-asset-input.v1` records |
| Listing pack (for 010 approval and 013 dashboards) | `app.composer.export` | `ListingPackService.view/asset_link/zip_link`; cards of eligible assets are `exportable` (with `needsConfirmation`) while the 006 `campaign_result.approval` is `pending_approval`, `changes_requested` or `approved`; read links and the ZIP deliver only assets the 010 decision service marked approved (the web records `approve_by_export` first); audit actions `listing_pack.download`, `listing_pack.download_zip`, `listing_pack.share_started`, `composer.asset_composed` |
| Composed asset store | `app.composer.repository` | `ComposerRepository.get_asset/run_assets/get_export` (`composed_asset`, `listing_pack_export` in `jr/runs`) |
| Web | `lib/actions/listing-pack/`, `components/listing-pack/` | `getListingPack`, `getAssetLink`, `getZipLink`, `getChannelCatalog`; Studio renderers `composer.asset_ready`, `composer.completed` |

Defaults until later features register: Guardian and FinalGate return `not_evaluated` (never a pass, outcome `needs_review`); Composer returns `composition: pending` when the 009 Composer is not wired (no composer storage); Save stores `campaign_result` with `pending_approval`; Rules blocks the seed must-refuse claims (`config/campaign_rules_seed.yaml`) and brand banned terms.

## Brand Guardian and Slop Detector (feature 007, `services/api/app/guardian/`)

Registered at api startup (`Services._wire_guardian` > `hooks_impl.install`) as the `guardian` (in-loop) and `final_gate` (final stage) hooks; the workflow never imports the slice. One `GuardianEngine.evaluate(ctx, Subject)` per candidate or composed asset:

1. Safety: in-loop the 005 candidate decision, final the composed-asset result or Content Safety analysis (one retry, fail closed). Severity 2 is `needsReview` (never pass), 4+ is a `REG-SAFE-01` BLOCKER.
2. Code: OCR (Read 4.0) and embeddings (multimodal 4.0) in parallel, people presence (YuNet, palm ONNX), then the applicable checks of `config/slop_detector.yaml` in a bounded pool (`GUARDIAN_CODE_WORKERS`): palette, grade, stray text, fidelity, sameness, composition, grounding, layout. A failed regenerate gate (stray text in the base image) short-circuits every later phase.
3. Text: the 006 `RulesHook.copy_checks` (008 packs when installed) on visible text or approved copy, `RulesHook.channel_checks` for CH gates when present, Slop copy checks `SLP-T05`, `SLP-T06`, `SLP-T08`.
4. Vision first pass on `GUARDIAN_FIRST_PASS_DEPLOYMENT` (Luna xhigh) with the strict `vision-judgment.v1` output; unknown rule ids, disallowed routes and code rule ids are dropped into `judgeWarnings`.
5. Final judge on `vision-judge` (Sol at `JUDGE_REASONING_EFFORT`) only when borderline (margin from the calibration file, else 8) or a vision gate failed; both reuse `StructuredAgent` (repair once, `chat-fallback` once); still failed gives `GRD-JUDGE-01` (verdict at most refine).

Aggregation (`aggregate.py`) renormalizes weights over applicable criteria, evaluates the gate catalog (`config/guardian_gates.yaml`: code, rules_hook, vision, delegated), and returns exactly one verdict plus the suggested route (`art_director`, `copywriter_post`, `copywriter`, `best_candidate`, final `composer_recompose` or `finish`). Thresholds live in `config/guardian_calibration.yaml` (engine > check > default; uncalibrated caps non-gate code checks at MINOR). Verdicts are stored in `jr/runs` (`guardian_verdict`, id `gv-<runId>-<subjectId>-<stage>-<attempt>`, idempotent) with both judgments, metrics, usage and versions; evidence crops under `runs/<runId>/guardian/<verdictId>/`; the brand fingerprint ring (30) in `jr/brands`. Report and evidence links: `GET /api/v1/runs/{runId}/guardian[/evidence-link]`.

Interfaces other features use:

| Interface | Where | For |
|---|---|---|
| `SlopDefinitionProvider.get(ctx) -> SlopDefinition`, `register_definition_provider(p)` | `app.guardian.definition` | 008 serves `global/slop-detector` from its pack |
| `RulesHook.channel_checks(ctx, composed_asset: dict, brand) -> list[Finding]` (optional) | consumed by `checks/text/rules_bridge.py` | 008 channel packs: CH gates stay `not_evaluated` without it |
| `composed-asset-input.v1` in `ComposeResult.assets` (assetRef `runs/<runId>/...`) | `contracts/guardian/` | 009 Composer output consumed by the final gate |
| `Recompose` message and `final_route(verdict, count)` | `app.campaign.executors.{state,final_gate}` | one re-compose edge `final_gate > composer` (FR-046) |
| Guardian report `guardian-report.v1`, `getGuardianReport`, `getEvidenceLink` | `app/api/v1/guardian.py`, `lib/actions/guardian/` | 010 approval view, 013 dashboards, 016 exports |
| Metrics `jr_guardian_*` and spans `jr.guardian.*` | `app.guardian.telemetry` | 013 brand health dashboard |
| Calibration script | `services/api/scripts/calibrate_guardian.py` | operators (day-1 thresholds) |

Web: `components/guardian/` (red-pen overlay, finding groups, Detail toggle, fidelity slider) rendered by `components/campaign/result-view.tsx`; timeline narrates `agent.step.phase`.

## Tools and MCP server (feature 011)

## Planner ports (feature 014)

`app.planner.ports`: `register(name, impl)`, `get(name)`, `reset()`; defaults never fake a result.

| Port | Owner | Interface | Default |
|---|---|---|---|
| `notifications` | 010 | `create_if_absent(ctx, notification_id, kind, *, params, plan_id, moment_id, item_id) -> bool` (kinds `moment_upcoming`, `plan_items_waiting`, `plan_item_attention`; deterministic ids) | records nothing |
| `approvals` | 010 | `state(ctx, run_id) -> (approvalId, pending/approved/changes_requested/None)` | 006 `campaign_result.approval` |
| `style_refs` | 011 | `propose(ctx, brand_id, preset_id, limit) -> [assetId]`, `keep_valid(ctx, ids)` | none proposed; own library assets kept |
| `fingerprints` | 007 | `get(ctx, run_id, candidate_id) -> (embedding, phash)` | none (local pHash) |

Other additive interfaces: `RunService.register_terminal_callback(cb(ctx, run))` (001), `CampaignKind.start_linked(runs, ctx, brief, link)` and `revision_resolver` / `admitted_listener` (010 `revisionOf` revisions of plan items), brief `candidateCount` (1, 2, 4) and `occasionLabel` (006), run `campaign.plan` link (013 dashboards, 016 evals).

## Tools

`services/mcp` (container `ca-jr-mcp`, `mcp==2.2.*`, stateless streamable HTTP with JSON responses at `/mcp`, `allowed_hosts`, `x-api-key`) publishes four flat tools frozen in `contracts/mcp/` (hash `contracts/mcp/tools.sha256`, copy in `services/api/config/mcp/`):

| Tool | Callers | Notes |
|---|---|---|
| `find_similar_assets` | workflow, connection | scopes `approved` (default, composed entries), `library` (003 composition eligible), `saved` (own final assets); reason codes from data |
| `list_campaigns` | workflow, connection | approved campaigns, newest approval first, opaque cursor |
| `validate_channel_spec` | workflow, connection | 009 schema unchanged; 009 registers `app.campaign_library.channel_check.register(impl)` |
| `save_asset` | workflow only | final asset + index entry of kind `final`; never approves (`reviewStatus` only) |

Caller classes: **workflow** (shared key `mcp-api-key` held by the api, plus an ES256 tenant context token signed with Key Vault key `mcp-tenant-context-signer`, header `X-JR-Tenant-Context`, at most 5 minutes) and **connection** (per-tenant key `mcp-key-<tenantId>`, never a token; used by the Foundry `jr-mcp` connection attached to `jr-playbook-agent` as `jagarupa_campaigns`, approval `always`, bound to `t-umkm-busari`). The MCP server has no data access: it forwards to the api's internal routes `/internal/v1/tools/*` (only `API_TOOL_CALLER_OIDS` may call them; the MCP identity is refused on public routes) with `X-JR-Tool-Tenant`, `X-JR-Tool-Caller-Class`, `X-JR-Run-Id` and the forwarded token, which the api re-verifies. Connection results are screened with Prompt Shields in the api (`app.campaign_library.screening`).

Shared components (011):

| Component | Import | Interface |
|---|---|---|
| Campaign library | `app.campaign_library.service` | `CampaignLibraryService.find_similar(ctx, args, *, brand_id)`, `list_campaigns(ctx, args)`, `get_campaign`, `validate_pins(ctx, ids, brand_id)`, `base_for(ctx, record)`, `campaign_fields(ctx, composed_asset_id, role, approved_at)` (for 010 `add_approved`), `on_decision(ctx, composed_asset_id, run_id, state)` (010 decision listener), `reconcile(ctx)` |
| Final assets | `app.campaign_library.final_assets` | `FinalAssetService.save(ctx, composed_asset_id, idempotency_key, *, run_id, saved_via)`, `apply_decision(...)`, `derive_review(verdict_doc)` |
| Style memory | `app.campaign_library.style_memory` | `StyleMemory(service).pick(ctx, StyleBrief, n, *, exclude_ids, finder)`: base images only |
| MCP client | `app.mcp_client` | `McpClient.call_tool(ctx, name, args, *, run_id)` (plain JSON-RPC, no `mcp` import), `TenantTokenIssuer`, `verify_token`, `McpBackedServices.save_asset / find_similar` (in-process fallback, span `jagarupa.mcp.fallback`) |
| Channel check port | `app.campaign_library.channel_check` | `register(impl)`; `impl.validate(ctx, request) -> response` (009) |
| Playbook approval gate | `app.campaign_library.playbook_gate` | `approval_decision(request)` denies `jagarupa_campaigns` approvals (008 in-app client) |

Workflow use: `references` fills style slots with pinned base images, then style memory through `find_similar_assets` (MCP, fallback in process), then 003 library photos; emits `campaign.style_refs_selected` and audits `campaign.style_refs_used`. `save` calls `save_asset` for every composed asset before the `save_approval` hook (`agent.step` params `phase: save.mcp`). The optional Art Director MCP tools (FR-024, flag `CAMPAIGN_ART_DIRECTOR_MCP_TOOLS`, default off) are not wired yet. `ToolOutputGuard.function_middleware` enforces per-agent allowlists for any agent tool.
## Foundry prompt agent `jr-playbook-agent` (feature 008, "Tanya aturan")

Created or updated by post-provision step `infra/hooks/postprovision.d/55-umkm-playbook.py` (never by the api at request time).

| Property | Value |
|---|---|
| Instructions | `infra/data/foundry/jr-playbook-agent.instructions.md` (Bahasa first: answer only from the playbook tool, cite `[ref:<ref_id>]`, say when not covered, advice label "Saran, bukan kepastian hukum.", no legal clearance, no asset legal text, no tenant data) |
| Model | `chat` (`gpt-6-luna`); `kb-model` (`gpt-5.6-luna`) when Agent Service rejects GPT-6; the step writes `PLAYBOOK_AGENT_MODEL` |
| Tool | MCP server label `kb_umkm_playbook` over project connection `jr-kb-playbook-mcp` to `kb-umkm-playbook`, `allowed_tools: [knowledge_base_retrieve]`, approval `never` |
| Other tools | kept when other features attach them (011 `jagarupa_campaigns` on `jr-mcp`, approval `always`); the api refuses every approval request for them (`app/rules/playbook/ask/approvals.py`, deny by default, all tenants including demo) |
| Guardrail | `jr-guardrail` with added tool call (`PreToolCall`) and tool response (`PostToolCall`) controls for indirect attacks and harms (`infra/data/foundry/guardrails/jr-guardrail.json`, additive to the 002 Bicep policy) |

Api side (`services/api/app/rules/playbook/`):

| Component | Import | Interface |
|---|---|---|
| Retriever | `app.rules.playbook` | `build_playbook(settings, *, prompt_shield=None, audit=None, usage=None) -> PlaybookRetriever \| None`; `PlaybookRetriever.guidance_for_findings(ctx, findings, stage, *, resolved_rule_ids=None, run_id=None) -> PlaybookGuidance` (effort `minimal`, 5 rule ids, 3 citations each, 24 h cache, 10 s timeout, `ok`/`reused`/`degraded`/`disabled`); `retrieve(query, effort="low", *, ctx=None) -> list[PlaybookCitation]` (`ga_minimal` fallback); aio `KnowledgeBaseRetrievalClient` from `azure-search-documents==12.1.0b2` |
| Ask service | `app.rules.playbook` | `build_ask_service(settings, retriever, input_gate, usage, *, agent=None, composer=None) -> AskService \| None`; `AskService.admit(ctx, PlaybookAskRequest) -> AskPlan` (raises `ASK_INPUT_BLOCKED`, `ASK_RATE_LIMITED`, `ASK_UNAVAILABLE`), `AskService.stream(ctx, plan)` yields `playbook-ask-event.v1`; agent via `azure-ai-projects` `get_openai_client().responses.create(..., stream=True, store=False, extra_body={"agent_reference": ...})`; direct mode on agent failure |
| Route | `app.api.v1.playbook` | `POST /api/v1/playbook/ask` (SSE, not resumable, not stored; on the demo allowlist); reads `services.playbook_ask` |
| G3 | `app.rules.playbook.screening` | `screen_passages(guard, ctx, passages)` over `ToolOutputGuard.screen_documents` (Prompt Shields documents, fail closed) |

