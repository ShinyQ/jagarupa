# Research: 008 Rules Packs and Compliance Engine

All Technical Context unknowns are resolved below. Each item: Decision, Rationale, Alternatives considered.

## R1. Where packs live and how they are published

- **Decision**: Pack sources are YAML files in `services/api/rules_packs/<namespace>/<name>@<version>.yaml` (platform packs) and `services/api/rules_packs/seed/tenants/*.yaml` (demo tenant pack for `t-umkm-busari`). An operator script `services/api/scripts/publish_rules_packs.py` validates them (schema, evaluator params, messages, tighten-only, id registry) and upserts immutable version documents into a new Cosmos container `rules_packs` (HPK `/tenantId,/id`; platform packs under the reserved partition value `_platform`, tenant and brand packs under their tenant id; `id` = `<packId>@<version>`), plus a `_meta` document with a monotonically increasing `publishSeq`. It runs from the 002 extension point `infra/hooks/postprovision.d/50_rules_packs.py` (every `azd provision` or `azd up`) and manually. The api loads packs at startup and polls `_meta.publishSeq` every 60 s (new versions visible within about 1 minute, SC-006 target 5 minutes).
- **Rationale**: Constitution III (wording changes without code changes or rebuilds), doc 19 section 3 ("versioned YAML in the `rules_packs` container"), synthesis architecture lists `rules_packs` in Cosmos; immutable ids give audit reproducibility; Cosmos point reads are cheap and already used.
- **Alternatives**: packs baked into the container image (a wording change needs a rebuild); Blob files (no transactional version check, extra SAS paths); packs in `brands` container (mixes platform data with tenant brand data).

## R2. Schema design and parameter validation without combinators

- **Decision**: `rules-pack.v1` keeps `params` as an open object; `rules-evaluators.v1` holds one `$def` per evaluator; validators select the `$def` by the rule's `evaluator` name in code. Tenant and brand changes to lower-layer rules use a separate `ruleExtensions` array whose fields can only tighten (raise severity, add terms, remove exceptions, widen conditions).
- **Rationale**: Constitution XIII (flat, no `anyOf`); per-evaluator validation stays strict; tighten-only becomes a static check at publish instead of a diff of arbitrary rule bodies.
- **Alternatives**: `oneOf` discriminated union (forbidden); free-form overrides of whole rules (hard to prove "tighten only").

## R3. Resolution algorithm

- **Decision**: (1) Select packs from `selection.yaml` by the brand's business category (004 mapping), channels (pass-through), tenant pack, brand pack, plus brand references; there is no tier or sector input; (2) for each pack take the latest published version with `effectiveFrom <= date <= effectiveTo`; the brand reference version is a minimum (lagging flagged); (3) merge in order global, category, tenant, brand: rules by id (first definition owns it; later layers only via `ruleExtensions`), lexicons by id (extensions append terms), disclaimers by id (only platform packs define them), parameters by key (later layers may not change platform parameters); (4) apply rule effective dates and notice windows for the evaluation date; (5) compute fingerprint = SHA-256 over sorted `(packId, version, packFingerprint)` plus brand banned-term hash plus evaluation date. Snapshot stored on the run (`run_rules_snapshot` doc) with the full effective rule list for replay.
- **Rationale**: FR-009 to FR-017; clarification Q1 and Q2; constitution v2.0.0 (no tier); deterministic and cacheable (cache key: tenant, brand, kit version, regulated revision, date, publishSeq).
- **Alternatives**: last-writer-wins full override (violates tighten-only); resolve on every check (inconsistent within a run).

## R4. Lexicon matching for Bahasa and English

- **Decision**: Python `re` with Unicode word boundaries on a normalized copy of the text that keeps an offset map to the original; normalization profiles `none`, `basic` (casefold, collapse whitespace, strip zero-width), `slang_id` (basic plus repeated letters collapsed to two, digit-for-letter map 0>o 1>i 3>e 4>a 5>s 7>t, abbreviation table `bkn>bukan`, `bgt>banget`, `yg>yang`, `bkin>bikin` in `services/api/rules_packs/_normalization.yaml`); multiword terms match across single spaces or line breaks; `patterns` are compiled per token for affix families (for example `^ter(baik|murah|besar|tinggi|percaya|depan|lengkap)$`) instead of a generic `ter\w+` that would flag "terima kasih"; exceptions are matched first and mask their spans. OCR text uses the same path.
- **Rationale**: FR-019; doc 13 language gap (Content Safety not trained on Bahasa); deterministic, fast (under 5 ms for a brief), explainable offsets for evidence.
- **Alternatives**: `rapidfuzz` fuzzy matching for all terms (false positives, not explainable); Content Safety blocklists only (no offsets, no context conditions, 1,000-character window).

## R5. Context conditions ("unless") evaluated in code

- **Decision**: A small fixed set: `promo_matches_free_offer` (promo type `free_shipping` and the matched term is "gratis ongkir" or "free shipping", or promo type `bundle` with "gratis" plus the bundled item) and `valid_halal_certificate` (product halal status `valid` or `expiring` on the date). Derived brief flags (`show_halal_mark`, `show_registration`, `ai_generated_pixels`, `has_people`) are computed once per evaluation from typed brief fields and the shot spec.
- **Rationale**: Keeps rule wording in data while the few semantic conditions are code (evaluators are the only code).
- **Alternatives**: expression language in packs (security and test burden).

## R6. (removed by descope 2026-09-30)

The LPS guarantee rate parameter served only bank rules and was removed with them.

## R7. Required disclaimers and composition directives

- **Decision**: The `required_disclaimer` evaluator renders templates with typed placeholders filled only from `brief.*`, `profile.*` and `pack.*` (UMKM: `UL-01` "Dibuat dengan AI" on social channels, excluded on marketplace main images; English "Made with AI" only as a supplement when English is selected); missing values produce a finding on the owning rule with `missingField`. Directives (`halal_mark`, `registration_text`, `ai_label`) are derived from brief toggles, profile data and rules. At the final stage, the same evaluator compares OCR text under the disclaimer's `ocrProfile` (`exact`, `exact_ws`, `exact_ws_punct`) using the 007 OCR lines of the composed asset; registration text is compared the same way against the profile value.
- **Rationale**: FR-023, FR-039 to FR-041; constitution VI; 006 FR-054 (placeholders from data).
- **Alternatives**: model writes disclaimers (forbidden); fuzzy OCR ratio (would accept "Dibuat oleh AI" for "Dibuat dengan AI").

## R8. LLM-assisted pass

- **Decision**: One Agent Framework `FoundryChatClient` call per text subject (copy version) on deployment `chat` (`gpt-6-luna`, effort `xhigh`), strict structured output `rules-llm-judgment.v1`, timeout 45 s, one retry on `chat-fallback` (`gpt-6-sol`, `high`) on deployment error or timeout; the prompt lists only applicable LLM rules (id plus English instruction), the brief's typed facts and the product facts, with the copy inside delimiters marked as data (G3 style, prompt-injection safe); the engine keeps findings only when the rule id was requested and the quote is found verbatim in the named field (offsets computed in code), caps severity at MAJOR unless a deterministic finding on the same rule overlaps the span, and never lets the model set severity. Skipped when a deterministic BLOCKER exists for the subject. Usage to `usage_ledger` under the run's reservation.
- **Rationale**: FR-026 to FR-031; clarification Q5; constitution IX (models and effort ceilings).
- **Alternatives**: LLM at pre-check (latency 5 to 20 s at `xhigh` on every keystroke pause; FR-025 needs 1 s); Content Safety groundedness (English only, preview).

## R9. Findings, fingerprints and explanations

- **Decision**: `fingerprint` = first 16 hex of SHA-256 over `ruleId|field|normalized quote or expected/found`; stable across re-checks of unchanged text, so a confirmation binds to it (FR-050). User-facing rule text lives in the pack: each rule has `explain.seller` in Bahasa and English with `{param}` placeholders; the engine fills it into `finding.explanation` (both languages) and the web picks the locale. `messageKey` (`rules.<ruleId>`) stays the stable key for 006 and 007 shapes and telemetry. Generic UI chrome (advice label `rules.advice`, groups, confirm sheet, views, warnings) lives in `messages/{id,en}.json`. The pack schema makes both languages mandatory; the 007 Guardian report renders `explanation` from `rulesFindings[]` for pack rules.
- **Rationale**: FR-032 to FR-035; constitution III (adding or rewording a rule must not need a code change or web release) and XII (bilingual, Bahasa first); 007 R15 (rules bring their own texts through the hook).
- **Alternatives**: per-rule keys in `messages/*.json` (every new rule or wording change would need a web release, violating III); showing `fixHint` (agent-facing, mixes audiences).

## R10. Confirmation storage

- **Decision**: Cosmos `runs` container (HPK `/tenantId,/id`) doc type `rule_confirmation` (`id` = `rc-<ulid>`); pre-check confirmations from `brief.majorConfirmations` are written by admission right after the run id exists (same transaction scope as the 006 run creation, idempotent by fingerprint); in-run confirmations via `POST /api/v1/runs/{runId}/rules/confirmations`. Audit entry `rules.major_confirmed` (001 audit container) with rule id, pack version, reason id (reason text stored only in the confirmation doc). Only the tenant `owner` confirms and the status is always `final`; there is no countersign and no role branching.
- **Rationale**: FR-046 to FR-051; descope clarification (single-seller tenant); 010 reads one place per run.
- **Alternatives**: `approvals` container (owned by 010); confirmation inside the run doc (etag contention with the workflow).

## R11. Blocklist sync with `jr-id-terms`

- **Decision**: 002 owns blocklist application: its `10_blocklists` postprovision step reads `infra/data/blocklists/jr-id-terms.txt` and makes the service match the file (adds missing, deletes absent). 008 therefore generates, from lexicons flagged `blocklist` (only unconditional must-refuse lexicons: no `unless`, no exceptions, no conditions; initially `cure_core`), a marked section in that file between `# BEGIN rules-packs (generated, do not edit)` and `# END rules-packs`, via `publish_rules_packs.py --write-blocklists`; manually curated lines stay outside the section. The publish script then calls the same `jrhooks.blocklists.sync()` function for immediate effect, so the next `azd provision` is a no-op. The contract test fails if the generated section differs from the packs (drift).
- **Rationale**: FR-057; synthesis L7 (G1 uses `jr-id-terms`); one source of truth and no fight with the 002 step that deletes items absent from the files.
- **Alternatives**: writing items directly to Content Safety (the 002 step would delete them on the next provision); syncing all lexicons (G1 `haltOnBlocklistHit` would refuse legitimate briefs such as "gratis ongkir").

## R12. Integration with 007 gates and vision judges

- **Decision**: 008 returns `ruleResults` for every resolved rule at each stage; 007's gate evaluator catalog maps `rules_hook` gates to them (text and code rules), passes `visionRules` into the first-pass and final-judge prompts as additional rubric items with their ids and severities (findings come back under pack rule ids), and adds `generationConstraints` to the Art Director shot spec constraints (006). `guardian_gates.yaml` gains entries for `HAL-01` (code then vision), `BPOM-FOOD-01`, `BPOM-COS-01` and every UMKM rubric gate now marked `rules_hook` or `vision`; `PDP-01` consent stays delegated to 003, `MKT-ALL-04` and `BRD-UMKM-01` to 007, CH-mapped marketplace rules and `HAL-03` to 009. A contract test resolves the UMKM fixture rubric and asserts no gate lacks an evaluator (FR-044, SC-012).
- **Rationale**: 007 FR-021, R13; closes the `not_evaluated` gaps honestly.
- **Alternatives**: 008 calling vision models itself (duplicate judges, cost, disagreement with 007).

## R13. Slop Detector as a pack

- **Decision**: Pack `global/slop-detector@1` with `kind: slop_definition` and `slopDefinitionRef` to `global/slop-detector.v1.yaml` (content equal to 007 `slop_detector.yaml`), validated against 007 `slop-detector.v1`; 008 registers a pack-backed `SlopDefinitionProvider`; 007's file provider stays as fallback only if the pack store is unreachable at startup (logged).
- **Rationale**: FR-058; 004 references `global/slop-detector`; one versioning mechanism.
- **Alternatives**: leave Slop definition file-only (004 reference would stay unresolved forever).

## R14. Halal lifecycle and dates

- **Decision**: All date logic uses `zoneinfo("Asia/Jakarta")` on the date of each check (pre-check date, copy date, final gate date). Halal status comes from 004 per product (`valid`, `expiring` within 30 days, `expired`, `none`). `HAL-05` uses `effectiveFrom 2026-10-18`, `noticeDays 60`, mandatory categories `makanan_olahan`, `minuman`, `katering`, `kosmetik`, exempt when the brand's `halalAnswer` is `tidak_perlu`. The official halal mark PNG is a platform asset at `assets/platform/marks/halal-bpjph.png` (operator-supplied), referenced by directives and given to the vision judge as the reference for `HAL-01`/`HAL-02`.
- **Rationale**: FR-059 to FR-061; clarification Q3; doc 08 timing.
- **Alternatives**: UTC dates (a certificate expiring at local midnight would be off by 7 hours).

## R15. (removed by descope 2026-09-30)

Enterprise sector selection (`settings.sector`, `bank`) was removed with the bank tier; selection uses the business category only (R3).

## R16. UI

- **Decision**: Reuse and upgrade the 006 Studio pre-check panel into `components/rules/` primitives: `finding-card` (rule id chip, quoted evidence highlighted, fix suggestion, source citation disclosure, advice label, "Panduan JagaRupa" citation chips when present, "Tanya aturan tentang ini" action), `finding-groups` (BLOCKER, MAJOR, MINOR, INFO), `confirm-major-sheet` (bottom Sheet on the PWA, Dialog on wide screens; reason radio group from pack reasons plus "Lainnya" with textarea 10 to 300 characters), `advice-label`, `rules-list` and `rule-detail`, and `playbook-ask-panel` plus `playbook-citation-chip` for "Tanya aturan". Seller page `app/(seller)/app/rules/page.tsx`. Data via Server Actions in `lib/actions/rules/`; the ask stream via the BFF route and `lib/hooks/use-playbook-ask.ts`. Fluent 2 pure flat, no emoji icons, no sparkle icons for the AI panel, severity by text label plus color token.
- **Rationale**: FR-033 to FR-035, FR-063, FR-073, FR-077; constitution I, VII, XII.
- **Alternatives**: separate compliance app (duplicated shell); a console view (removed with the enterprise console).

## R17. Performance

- **Decision**: Packs and resolved sets cached in memory (LRU 256 keys); deterministic pre-check budget: resolve under 20 ms cached, evaluation under 50 ms; debounce 400 ms in the Studio form; Server Action round trip keeps p95 under 1 s. Copy checks: deterministic under 100 ms; LLM pass p95 under 25 s (Luna `xhigh`).
- **Rationale**: FR-025, SC-003.
- **Alternatives**: client-side lexicon matching (would ship lexicons and rules to the browser; rules stay server-side per constitution I).

## R18. UMKM playbook knowledge base (Foundry IQ)

- **Decision**: One shared, platform-only knowledge base. Sources are six Markdown files in `infra/data/playbook/umkm/` (Bahasa first, English after, section headings tagged with rule ids, advice label per section) plus `manifest.json` with `playbookVersion` `pb-YYYYMMDD-<hash>`. Feature 002 owns the Foundry IQ objects: Blob container `playbooks` in the Indonesia Central storage account, knowledge source `ks-playbooks` (Blob, `embed` vectors, image verbalization off because the files are text), project connection `jr-kb-playbook-mcp` and knowledge base `kb-umkm-playbook` on `srch-jr-*` (Sweden Central). 008 only uploads `umkm/` and the manifest and re-synchronizes the knowledge source through `infra/hooks/postprovision.d/55_umkm_playbook.py`, and states the knowledge base settings it relies on: model `kb-model` (`gpt-5.6-luna`), `outputMode: extractiveData`, `retrievalReasoningEffort: low`, retrieval instructions ("prefer passages whose heading names the requested rule id; never paraphrase legal text") and `retrieveDefaults` 30 s / 8 docs / 6,000 tokens. API versions pinned (`2026-08-01-preview`, SDK `azure-search-documents==12.1.0b2`).
- **Rationale**: Descope decision 4; doc 11 (Blob knowledge source, extractive, `low` default, `retrieveDefaults`); doc 22 (`kb-model` is the only non-GPT-6 text model because Foundry IQ does not list GPT-6); Indonesia Central lacks agentic retrieval (doc 11, 21), so Search stays in Sweden Central while files stay in Indonesia Central. Rule-id tags make citations map to pack rules (the 012 `brand-rules.md` idea reused).
- **Alternatives**: per-tenant knowledge bases (removed, no brand books); answer synthesis output mode (loses exact citations and adds model cost); a plain Search index without Foundry IQ (no agent or MCP story, no planning).

## R19. Workflow retrieval for findings and fix hints

- **Decision**: `PlaybookRetriever.guidance_for_findings` runs after deterministic and LLM findings of the `copy`, `in_loop` and `final` stages: one retrieve call at effort `minimal` (no model, lowest latency and cost) whose query lists the distinct rule ids (at most 5) and their pack titles; chunks are parsed from the extractive JSON, filtered to those whose heading tags include a requested rule id that is in the run's resolved set, capped at 3 per rule id, screened by G3, and cached 24 hours per `(ruleId, playbookVersion)`. Findings get `playbookCitations`; the Copywriter's single rewrite receives them as delimited documents beside the pack fix hint; the Guardian report and the run rules view show them. The pre-check never calls it (1 second budget); the seller can open "Tanya aturan" from a pre-check finding instead. A 10-second timeout or any error yields `degraded` and the run continues.
- **Rationale**: FR-072 to FR-076; doc 11 query patterns (direct retrieve for deterministic workflow steps, `minimal` for targeted lookups, caching); 012 design (targeted `minimal` lookups, degraded never passes silently) reused without tenant KBs.
- **Alternatives**: `low` effort per finding (model cost and latency in every loop); letting agents call the MCP tool inside the workflow (unpredictable, doc 11); retrieval at pre-check (breaks FR-025).

## R20. "Tanya aturan": agent, direct mode and streaming

- **Decision**: Foundry prompt agent `jr-playbook-agent` created by the 008 provisioning step with Bahasa-first instructions (`infra/data/foundry/jr-playbook-agent.instructions.md`), one MCP tool through the 002 project connection `jr-kb-playbook-mcp` (`RemoteTool`, `ProjectManagedIdentity`, target `https://<search>/knowledgebases/kb-umkm-playbook/mcp?api-version=2026-08-01-preview`, `allowed_tools: [knowledge_base_retrieve]`, approval `never`) and guardrail `jr-guardrail`. Model `chat` (`gpt-6-luna`, `xhigh`); if creation is rejected (R23, GPT-6 in Agent Service unverified) the step creates it on `kb-model` and writes `PLAYBOOK_AGENT_MODEL`. The api calls it with `azure-ai-projects` Responses streaming (agent reference, no stored conversation where supported), maps output to `playbook-ask-event.v1` (`{{cite:N}}` markers plus `ask.citation` items parsed from the tool results) and streams through `app/api/v1/playbook/ask/route.ts` (transport-only `proxyToBackend` stream). Direct mode on agent failure: one retrieve at `low` (fallback `minimal`), G3 screening, `chat` completion with passages in document delimiters. 90 s cap; not resumable; no text stored.
- **Rationale**: FR-077 to FR-083; descope decision 4 (agent replaces `jr-brand-agent`); constitution I (streaming needs a URL, so one Route Handler), IX (only `chat` or the `kb-model` exception), XI (no stored text); 012 Ask design reused (event schema, direct mode, uncited flag, no transcript).
- **Tool approvals**: 011 attaches `jagarupa_campaigns` (`jr-mcp`, read tools, tenant key bound to `t-umkm-busari`, approval `always`) to the same agent. Because the agent is shared and the tool key is bound to one tenant, the 008 ask client answers every `mcp_approval_request` for that tool, or for any tool other than `knowledge_base_retrieve`, with `approve: false` before execution, for all tenants including Bu Sari and demo sessions (FR-087); a deny-by-default allowlist makes new tools safe until reviewed.
- **Alternatives**: background run with persisted events (would store answer text); approving campaign tools for the bound tenant only (a tenant key shared through one agent is still reachable if the tenant check fails; out of scope); answer synthesis on the knowledge base (weaker control of citations).

## R21. Safety for retrieved content and agent tools

- **Decision**: Api side (workflow and direct mode): every passage passes G3 (schema check plus Prompt Shields document analysis) before a model or user sees it; flagged passages are dropped and counted (`droppedForSafety`, notice `source_ignored_for_safety`). Agent side: `jr-guardrail` gets tool call and tool response controls for indirect attacks and harms (preview, agents only; doc 13 notes spotlighting and groundedness do not run on agents), and the api still screens the streamed answer with the deployment guardrail. Questions pass G1. Retrieved text is never used as a legal string, rule parameter or asset text.
- **Rationale**: FR-074, FR-075; doc 13 (G1, G3, guardrail intervention points, agent-only tool response controls).
- **Alternatives**: trusting platform-authored content without screening (indirect injection via a compromised file is still possible).

## R22. Spike S4 and fallbacks

- **Decision**: Task T067 runs `infra/tools/spike_s4_playbook.py` against `dev`: (a) knowledge base retrieve at `low` (Search in Sweden Central calling `kb-model` in East US 2), (b) retrieve at `minimal`, (c) agent in the East US 2 project calling the knowledge base MCP endpoint in Sweden Central, (d) the 6 plus 3 probe set. Outcomes map to documented fallbacks: `low` failing uses `minimal` (`ga_minimal`, and for a failed preview model connection the GA knowledge base body without a model, doc deployment 05); agent creation failing on `chat` uses `kb-model`; MCP connection failing leaves the panel in direct mode. Results recorded in `.agent/memory` and the risk row of `docs/deployment/01-overview.md`.
- **Rationale**: FR-084; deployment docs 01, 04, 05 and 10 flag cross-region Foundry IQ as unverified (S4); synthesis R23.
- **Alternatives**: co-locating Search with the models (Indonesia Central lacks agentic retrieval; US regions are capacity constrained per doc 11).

## R23. Playbook authoring and versioning

- **Decision**: Playbook files are reviewed like code (PR, em dash check, tag check against the pack catalog, no legal strings intended for assets, no bank content); the manifest version changes whenever content changes; the provisioning step re-uploads and triggers re-indexing, then re-runs the probe set; citations carry the version so audit shows which guidance a seller saw. The api caches the manifest version for 5 minutes and keys its guidance cache by it.
- **Rationale**: FR-070, FR-084; constitution III spirit (content changes without code changes) and X (auditability).
- **Alternatives**: editing files directly in Blob (no review, drift from the repo).

