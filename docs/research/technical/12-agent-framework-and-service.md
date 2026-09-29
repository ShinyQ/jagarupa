# 12. Microsoft Agent Framework and Foundry Agent Service for JagaRupa

> Scope: Agent Framework (Python) status and concepts, Workflows, orchestration patterns, how to build our generate-critique loop with a hard cap, streaming workflow events to FastAPI SSE, structured outputs, tracing, DevUI, and where Foundry Agent Service fits. Researched 2026-09-29 against Microsoft Learn, `github.com/microsoft/agent-framework` (tag `python-1.19.0`), and PyPI. The loop snippet below was **executed locally against `agent-framework-core==1.19.0`** with stub executors.

> **Update 2026-09-29:** models are now **GPT-6**. Agents use `FoundryChatClient` with deployment `chat` (`gpt-6-luna`, reasoning effort `low`) for Brief, Copywriter, Brand Kit and the first-pass Guardian/Slop check; the final Guardian verdict uses `vision-judge` (`gpt-6-sol`, `medium`); `chat-fallback` is `gpt-6-sol`. GPT-6 support in Foundry Agent Service for the prompt agent `jr-brand-agent` is **UNVERIFIED**; if rejected, the agent uses `kb-model` (`gpt-5.6-luna`). The Art Director calls the **user-selected image engine** through the provider abstraction (default `gpt-image-2`). The snippet and the Guardian model question below are updated. See [22-model-selection](22-model-selection.md).

## TL;DR

- **Agent Framework Python is GA and moving fast.** `agent-framework` / `agent-framework-core` **1.19.0** (2026-09-18, "Production/Stable"), `agent-framework-foundry` 1.13.1, `agent-framework-orchestrations` 1.2.0. DevUI, Foundry hosting and Azure AI Search integrations are **beta**; functional workflows (`@workflow`/`@step`) are **experimental**. Successor to Semantic Kernel and AutoGen. ([overview](https://learn.microsoft.com/agent-framework/overview/))
- **Use a graph `WorkflowBuilder` workflow inside our FastAPI app**, with agents built on `FoundryChatClient` (Responses API on the Foundry project endpoint). Loop = conditional edges from Guardian back to Art Director, capped by an `attempt` counter carried in the message (business cap 3) plus `max_iterations` as a safety net.
- **Progress to the UI:** executors call `ctx.yield_output(Progress(...))`; build with `output_from=[composer]` and `intermediate_output_from="all_other"` so progress arrives as `event.type == "intermediate"` and the final asset as `"output"`. Map those to SSE.
- **Build a new workflow per run.** A workflow instance refuses concurrent runs (`WorkflowException: Workflow is already running; concurrent runs are not allowed on the same instance`, verified).
- **Do not use Foundry portal workflows:** **PREVIEW** and **retiring 2026-12-01**; Microsoft points new work to Agent Framework. ([Foundry workflows](https://learn.microsoft.com/azure/foundry/agents/concepts/workflow))
- **Blocker to design around:** Azure Container Apps HTTP ingress has a **240 s request timeout**. Three `gpt-image` generations plus critiques can exceed it. Run the workflow as a background task and stream from a separate, resumable SSE endpoint.

## Status (as of 2026-09-29)

| Package / feature | Version | Status |
|---|---|---|
| `agent-framework` (meta) / `agent-framework-core` | 1.19.0 | GA (Production/Stable). Graph workflows, agents, MCP client, middleware, OTel |
| `agent-framework-foundry` (`FoundryChatClient`, `FoundryAgent`) | 1.13.1 | GA |
| `agent-framework-orchestrations` (Sequential, Concurrent, Handoff, GroupChat, Magentic builders) | 1.2.0 | GA |
| `agent-framework-ag-ui` (FastAPI AG-UI endpoint) | 1.4.0 | GA |
| `agent-framework-devui` | 1.0.0b260918 | **Beta**, sample app, "not intended for production" |
| `agent-framework-foundry-hosting` | 1.0.0b260918 | **Beta** |
| `agent-framework-azure-ai-search` (KB context provider) | 1.0.0b260910 | **Beta** |
| Functional workflows (`@workflow`, `@step`) | in core | **Experimental** (`ExperimentalFeature.FUNCTIONAL_WORKFLOWS`) |
| Foundry prompt agents | service | GA |
| Foundry hosted agents | service | GA, **REGION-LIMITED** (31 regions incl. Southeast Asia, Japan East, Korea Central; **no Indonesia Central**) |
| Foundry workflows (portal designer) | service | **PREVIEW, retiring 2026-12-01** |

Dependency note: `agent-framework-core[all]` pins **`mcp>=1.24,<2`**, while the MCP Python SDK is now **v2.2.0**. Keep our MCP server (doc 15) in its own container/env.

## Core concepts (Python)

| Concept | API (1.19.0) | Notes |
|---|---|---|
| Agent | `Agent(client=..., name=..., instructions=..., tools=[...], default_options={...})`; `await agent.run(msg)` or `agent.run(msg, stream=True)` | Returns `AgentResponse` (`.text`, `.value` for structured output) |
| Chat clients | `agent_framework.foundry.FoundryChatClient(project_endpoint, model, credential)`; also OpenAI, Azure OpenAI, Anthropic, Ollama, etc. | `FoundryChatClient` = Responses API against the Foundry project, no server-side agent resource |
| Server-side Foundry agent | `agent_framework.foundry.FoundryAgent(agent_name=..., agent_version=...)` | Wraps an existing prompt or hosted agent in Foundry |
| Tools | Python functions (`@tool` or plain typed functions), `MCPStreamableHTTPTool`, `MCPStdioTool`, hosted tools via `client.get_mcp_tool(...)`, `get_image_generation_tool(...)`, `get_web_search_tool(...)` | Approval modes on function and MCP tools |
| Sessions (formerly threads) | `AgentSession` | Conversation state across runs |
| Context providers | `ContextProvider`, e.g. `AzureAISearchContextProvider(mode="agentic", knowledge_base_name=...)` | Auto-inject retrieval context (Foundry IQ) |
| Middleware | `agent_middleware`, `function_middleware`, `chat_middleware` decorators; `ToolApprovalMiddleware` | Logging, guardrails, redaction, approvals |
| Multimodal input | `Message(role="user", contents=[Content.from_text(text=...), Content.from_uri(uri=..., media_type="image/png")])` | Data URIs or URLs; `Content.from_data(...)` for bytes |

Sources: [overview](https://learn.microsoft.com/agent-framework/overview/), [samples/02-agents](https://github.com/microsoft/agent-framework/tree/main/python/samples/02-agents), [multimodal sample](https://github.com/microsoft/agent-framework/blob/main/python/samples/02-agents/multimodal_input/azure_responses_multimodal.py).

### Structured outputs

```python
resp = await guardian.run(msg, options={"response_format": GuardianVerdict})   # Pydantic model or JSON schema dict
verdict: GuardianVerdict | None = resp.value
```

Can also be set once via `default_options={"response_format": ...}`. With `stream=True`, call `await stream.get_final_response()` and read `.value`. ([structured outputs](https://learn.microsoft.com/agent-framework/agents/structured-outputs))

## Workflows

| Building block | API | What it gives us |
|---|---|---|
| Executor | subclass `Executor` with `@handler` methods, or `@executor` on a function; agents can be nodes directly (wrapped as `AgentExecutor`) | Typed message handlers; type-based routing between handlers |
| Context | `WorkflowContext[OutMsgT, WorkflowOutT]`: `send_message`, `yield_output`, `set_state`/`get_state`, `request_info`, `add_event` | Messages, outputs, shared state, HITL |
| Edges | `add_edge(a, b, condition=fn)`, `add_chain([...])`, `add_fan_out_edges`, `add_fan_in_edges`, `add_switch_case_edge_group`, `add_multi_selection_edge_group` | Sequential, conditional, loops, fan-out/fan-in |
| Builder | `WorkflowBuilder(start_executor=..., max_iterations=100, name=..., checkpoint_storage=..., output_from=..., intermediate_output_from=...)` | `max_iterations` caps supersteps (default 100) |
| Run | `await wf.run(input)` -> `WorkflowRunResult`; `wf.run(input, stream=True)` -> async stream of `WorkflowEvent` | Streaming events |
| Events | `event.type` in `started`, `status`, `failed`, `output`, `intermediate`, `request_info`, `warning`, `error`, `superstep_started/completed`, `executor_invoked/completed/failed/bypassed`, plus orchestration types | Drive SSE and traces |
| Checkpointing | `InMemoryCheckpointStorage`, `FileCheckpointStorage`, `CosmosCheckpointStorage`; resume with `wf.run(checkpoint_id=...)` | Resume after crash or HITL |
| Human in the loop | `await ctx.request_info(payload, ResponseType)` + `@response_handler`; resume with `wf.run(stream=True, responses={request_id: reply})` | "Approve final asset" button |
| As agent | `wf.as_agent()` | Expose the whole pipeline as one agent (A2A, hosted agent, AG-UI) |
| Visualization | `WorkflowViz` (needs `graphviz`) | Diagram for the pitch deck |

Sources: [workflows samples README](https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/README.md), [simple_loop.py](https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/control-flow/simple_loop.py), [edge_condition.py](https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/control-flow/edge_condition.py), [_events.py](https://github.com/microsoft/agent-framework/blob/python-1.19.0/python/packages/core/agent_framework/_workflows/_events.py), [workflow capabilities](https://learn.microsoft.com/agent-framework/workflows/).

### Orchestration patterns (`agent_framework.orchestrations`)

| Pattern | Builder | Fit for JagaRupa |
|---|---|---|
| Sequential | `SequentialBuilder` | Brief -> Knowledge -> ... works, but no loop |
| Concurrent | `ConcurrentBuilder` | Stretch: generate ID and EN copy, or 2 image variants, in parallel |
| Handoff | `HandoffBuilder` | Not needed (no dynamic routing between peers) |
| Group chat | `GroupChatBuilder` | Could model Art Director + Guardian debate, but less deterministic |
| Magentic | `MagenticBuilder` | Planner-led open-ended tasks; overkill and harder to cap |

Our flow has a fixed shape with one bounded loop, so a **custom graph** is simpler and more controllable than any prebuilt orchestration.

## JagaRupa workflow graph

```
  BriefIn (user brief JSON)
      |
      v
+-----------+   CampaignBrief   +----------------+   BrandContext   +---------------+
|  brief    | ----------------> | brand_knowledge| ---------------> | art_director  |<------------------+
| (agent,   |                   | (KB retrieve,  |                  | (prompt agent |                   |
| structured|                   |  cache, no LLM)|                  |  + gpt-image) |                   |
+-----------+                   +----------------+                  +---------------+                   |
                                                                          | ImageDraft(attempt=n)      |
                                                                          v                            |
                                                                  +----------------+                   |
                                                                  | brand_guardian |  not passed and   |
                                                                  | (vision agent, | ------------------+
                                                                  |  JSON rubric)  |  attempt < 3
                                                                  +----------------+
                                                                          | passed or attempt >= 3
                                                                          v
                                                                  +----------------+   CopyPack   +-------------+
                                                                  |  copywriter    | -----------> |  composer   | --> output: FinalAsset
                                                                  | (agent, ID/EN) |              | (Pillow +   |     (+ MCP save_asset)
                                                                  +----------------+              |  MCP tools) |
                                                                                                  +-------------+
Every node: ctx.yield_output(Progress(...))  ->  event.type == "intermediate"  ->  SSE "progress"
```

If the cap is hit without a pass, Copywriter still runs but `FinalAsset.status = "needs_review"` and the UI shows the Guardian issues (honest failure, good demo moment).

### Loop pattern (executed against 1.19.0 with stub executors)

```python
from dataclasses import dataclass, field
from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler

MAX_ATTEMPTS = 3

@dataclass
class ImageDraft:  brief: "CampaignBrief"; attempt: int; image_url: str = ""; feedback: list[str] = field(default_factory=list)
@dataclass
class Verdict:     draft: ImageDraft; passed: bool; score: float; issues: list[str]
@dataclass
class Progress:    stage: str; detail: str; attempt: int = 0

class ArtDirector(Executor):
    def __init__(self, agent, images, id="art_director"): super().__init__(id=id); self.agent, self.images = agent, images

    @handler
    async def first(self, ctx_in: "BrandContext", ctx: WorkflowContext[ImageDraft, Progress]) -> None:
        await self._generate(ctx_in.brief, 1, [], ctx)

    @handler
    async def refine(self, v: Verdict, ctx: WorkflowContext[ImageDraft, Progress]) -> None:
        await self._generate(v.draft.brief, v.draft.attempt + 1, v.issues, ctx)

    async def _generate(self, brief, n, issues, ctx):
        await ctx.yield_output(Progress("art_director", "writing image prompt", n))
        brand = ctx.get_state("brand_context")                       # set by brand_knowledge
        prompt = (await self.agent.run(render_prompt(brief, brand, issues))).text
        url = await self.images.generate(prompt, refs=brand.logo_refs)   # gpt-image via openai client
        await ctx.send_message(ImageDraft(brief, n, url, issues))

class BrandGuardian(Executor):
    def __init__(self, agent, id="brand_guardian"): super().__init__(id=id); self.agent = agent

    @handler
    async def critique(self, d: ImageDraft, ctx: WorkflowContext[Verdict, Progress]) -> None:
        await ctx.yield_output(Progress("brand_guardian", "reviewing", d.attempt))
        msg = Message(role="user", contents=[Content.from_text(text=rubric_prompt(ctx.get_state("brand_context"))),
                                             Content.from_uri(uri=d.image_url, media_type="image/png")])
        r = (await self.agent.run(msg, options={"response_format": GuardianVerdict})).value
        await ctx.send_message(Verdict(d, r.passed, r.score, r.fix_instructions))

def needs_refine(m) -> bool: return isinstance(m, Verdict) and not m.passed and m.draft.attempt < MAX_ATTEMPTS
def finished(m) -> bool:     return isinstance(m, Verdict) and (m.passed or m.draft.attempt >= MAX_ATTEMPTS)

def build_workflow(deps) -> "Workflow":                               # new instance per run
    brief, know = BriefExec(deps.brief_agent), BrandKnowledge(deps.kb)
    art, guard = ArtDirector(deps.art_agent, deps.images), BrandGuardian(deps.guardian_agent)
    copy, comp = Copywriter(deps.copy_agent), Composer(deps.mcp)
    return (WorkflowBuilder(start_executor=brief, name="jagarupa", max_iterations=30,
                            output_from=[comp], intermediate_output_from="all_other")
            .add_chain([brief, know, art, guard])
            .add_edge(guard, art,  condition=needs_refine)
            .add_edge(guard, copy, condition=finished)
            .add_edge(copy, comp)
            .build())
```

Notes:
- Edge conditions receive the message only, so the **attempt counter travels in the message**. Conditions must be mutually exclusive; both edges are evaluated.
- `ArtDirector` has two `@handler`s; routing picks the handler by input type (`BrandContext` vs `Verdict`).
- `max_iterations` counts supersteps (default 100), not our loops; keep it as a runaway guard.
- Executors that `yield_output` must declare the output type as the second generic, `WorkflowContext[Out, WorkflowOut]`. If they don't (for example `WorkflowContext[str]`), their progress events are **silently dropped** when output selection is on (verified on 1.19.0).
- Test locally with stubs: the verified run emitted 6 `intermediate` events (3 attempts x 2 nodes) and one `output` after the cap.

### Agents used by the graph

```python
from agent_framework import Agent, Content, Message
from agent_framework.foundry import FoundryChatClient
from azure.identity.aio import DefaultAzureCredential

client = FoundryChatClient(project_endpoint=FOUNDRY_PROJECT_ENDPOINT, model="vision-judge", credential=DefaultAzureCredential())  # gpt-6-sol
guardian_agent = Agent(client=client, name="brand_guardian",
                       instructions="You are a strict brand compliance reviewer. Score each rubric criterion 0-1, "
                                    "cite the brand rule ref_id, and give concrete fix instructions for the art director.",
                       default_options={"response_format": GuardianVerdict})
```

Image generation is not a chat call: call the Images API (`client.images.generate/edit` from the project's OpenAI client) inside `ArtDirector` (see doc 14 for gpt-image model access). `FoundryChatClient.get_image_generation_tool()` exists as a hosted tool, but a direct call keeps control over size, references and retries.

## Streaming workflow events to FastAPI SSE

Constraint: **ACA ingress times out HTTP requests at 240 s** ([ingress overview](https://learn.microsoft.com/azure/container-apps/ingress-overview)). A full run with 3 image attempts can take longer. Pattern:

1. `POST /api/runs` validates the brief, creates `run_id`, starts `asyncio.create_task(execute(run_id, brief))`, returns `202 {run_id}`.
2. `execute` builds a fresh workflow, iterates `wf.run(brief, stream=True)`, and appends normalized events to a per-run buffer (in-memory `list` + `asyncio.Condition`; Redis Streams or Cosmos if we scale beyond 1 replica).
3. `GET /api/runs/{run_id}/events` is SSE. It replays from `Last-Event-ID` and then tails. If ACA cuts the connection, the browser `EventSource` reconnects and resumes.

```python
from fastapi.responses import StreamingResponse

async def execute(run_id: str, brief: BriefIn):
    wf, seq = build_workflow(deps), 0
    try:
        async for ev in wf.run(brief, stream=True):
            if ev.type == "intermediate":            payload = ("progress", asdict(ev.data))
            elif ev.type == "output":                payload = ("final", ev.data.model_dump())
            elif ev.type == "executor_invoked":      payload = ("node_start", {"node": ev.executor_id})
            elif ev.type == "executor_completed":    payload = ("node_end", {"node": ev.executor_id})
            elif ev.type in ("executor_failed", "failed"): payload = ("error", {"node": ev.executor_id, "detail": str(ev.details)})
            else: continue
            seq += 1; await runs.append(run_id, seq, *payload)
    finally:
        await runs.close(run_id)

@app.get("/api/runs/{run_id}/events")
async def events(run_id: str, request: Request):
    last = int(request.headers.get("last-event-id", 0))
    async def gen():
        async for seq, name, data in runs.tail(run_id, after=last):
            yield f"id: {seq}\nevent: {name}\ndata: {json.dumps(data)}\n\n"
        # send ": keepalive\n\n" every ~15 s inside runs.tail to keep proxies open
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```

- Pin the ACA app to **1 replica** (or sticky sessions) for the in-memory buffer during the hackathon.
- Next.js: consume with `EventSource` in a client component, or proxy through a Route Handler with `export const dynamic = "force-dynamic"` and no response buffering.
- Alternative: `agent_framework.ag_ui.add_agent_framework_fastapi_endpoint(app, workflow_or_agent, "/")` (GA 1.4.0) speaks the AG-UI protocol with a `workflow_factory` option for per-thread workflow instances. Attractive if we adopt CopilotKit on the frontend, but our custom progress UI is simpler with raw SSE.

## Tracing and OpenTelemetry

- `from agent_framework.observability import configure_otel_providers, enable_instrumentation`. Instrumentation is on by default; exporters are not. Spans follow the **OpenTelemetry GenAI semantic conventions**; workflows add spans for build, run, executor processing, message send, and edge-group delivery (`edge_group.delivery_status`). ([observability](https://learn.microsoft.com/agent-framework/agents/observability), [workflow observability](https://learn.microsoft.com/agent-framework/workflows/observability))
- For Azure: configure `azure-monitor-opentelemetry` (`configure_azure_monitor(connection_string=APPLICATIONINSIGHTS_CONNECTION_STRING)`) first, then call `enable_instrumentation(enable_sensitive_data=False)`. Traces then show up in Application Insights and the Foundry project tracing view if the same App Insights resource is connected to the project.
- `ENABLE_SENSITIVE_DATA=true` records prompts, tool args and results. Use only in dev.
- Add custom spans with `get_tracer()` around image generation and Pillow composition, and attributes like `jagarupa.attempt`, `jagarupa.guardian.score` (see doc 16).

## DevUI

- `pip install agent-framework-devui --pre`; `from agent_framework.devui import serve; serve(entities=[workflow], auto_open=True)` or `devui ./entities --port 8080`. Shows agent and workflow runs, events, and an OpenAI-compatible API under `/v1/*`. Auth token on by default.
- **Beta, sample app, not for production.** Use it on day 1 to debug the loop before the Next.js UI exists. Do not use `async with` for MCP tools under DevUI (connections close early). ([DevUI README](https://github.com/microsoft/agent-framework/tree/main/python/packages/devui))

## Where should orchestration live?

| Option | What it is | Pros | Cons | Verdict |
|---|---|---|---|---|
| **A. Agent Framework workflow in our FastAPI app (ACA)** | Graph workflow in-process; agents via `FoundryChatClient` | Full control of loop cap, custom SSE, Pillow in-process, easy local debug, DevUI, OTel to App Insights, GA packages | We own hosting, scaling and state; ACA 240 s ingress limit to work around | **Recommended** |
| B. Foundry Agent Service prompt agents, called from our workflow | Guardian, Copywriter etc. defined as server-side prompt agents; workflow calls them with `FoundryAgent` | Agents visible, versioned and testable in the Foundry portal; KB and MCP tools attached server-side | Extra round trips, agent CRUD to manage, harder to unit test | Use selectively: one "Brand Knowledge" prompt agent with the Foundry IQ MCP tool for the demo |
| C. Foundry hosted agent (our workflow wrapped with `wf.as_agent()`) | Container deployed to Agent Service via `azd ai agent` | Managed endpoint, per-session sandbox, Entra agent identity, GA | Region list excludes Indonesia; `foundry-hosting` package beta; our UI needs custom SSE + Pillow + MCP anyway; more moving parts in 2 days | Stretch only, post-hackathon story |
| D. Foundry workflows (portal) | Visual declarative workflows | Low code | **PREVIEW, retiring 2026-12-01**, hosted agents not supported in designer, loops and image steps awkward | **Avoid** |

Recommendation: **A as the backbone, plus one B agent** to showcase Foundry IQ in the portal. Mention C as the production path ("the same workflow can be deployed as a Foundry hosted agent via `as_agent()`").

## Decisions and open questions

Decisions (proposed):
- Pin `agent-framework==1.19.0` and `agent-framework-foundry==1.13.1`; avoid experimental functional workflows.
- Graph workflow with conditional loop edges; attempt counter in the message; `MAX_ATTEMPTS = 3`; `max_iterations=30`.
- Progress via `intermediate` outputs; final asset via `output`; new workflow instance per run.
- Background task + resumable SSE endpoint; ACA min replicas 1, max 1 during the event.
- `FoundryChatClient` for all chat agents; Guardian uses a vision-capable model and `response_format=GuardianVerdict`.
- Azure Monitor OTel + `enable_instrumentation()`; DevUI for day-1 debugging only.

Open questions:
- Guardian model: resolved 2026-09-29 as two-stage (first pass `chat` = `gpt-6-luna`, final verdict `vision-judge` = `gpt-6-sol`). Open: the escalation margin and Luna vs Sol agreement, measured on 5 sample images in spike S3.
- Do we need HITL "approve before save" (`request_info`) in the demo, or is a UI button calling a separate endpoint enough? Simpler: separate endpoint.
- Checkpointing: worth adding `FileCheckpointStorage` so a crashed run can resume? Probably not for a 2-day build.
- Should Copywriter run concurrently with the critique loop (fan-out after Brand Knowledge) to cut latency? Only if copy does not depend on the final image.

## Risks

- **API churn:** Agent Framework ships weekly (1.13 to 1.19 in weeks); names like `output_from`, `intermediate_output_from` are recent. Pin versions; re-run the stub loop test after any upgrade.
- **ACA 240 s timeout** on long synchronous requests; mitigated by background task + reconnecting SSE.
- **Workflow instance reuse** raises on concurrent runs; always build per run.
- **Edge-condition bugs** (both true or both false) silently stall the workflow at idle. Unit test `needs_refine`/`finished` truth table.
- **Silent progress loss:** an executor typed `WorkflowContext[X]` (no second generic) has its `yield_output` hidden under output selection, so the UI just goes quiet. Keep a stub-executor test that asserts progress events per node.
- **Structured output failures** (model returns invalid JSON or refuses). Treat `resp.value is None` as a failed critique, count it as an attempt, and surface it.
- **MCP SDK version split** (`mcp<2` in Agent Framework vs server on v2). Keep them in separate images; test the handshake early.
- **Preview dependencies** in the demo path (Foundry IQ planning, RemoteTool connections, DevUI beta) can break without notice.

## Sources

- Agent Framework overview: https://learn.microsoft.com/agent-framework/overview/
- Workflow capabilities: https://learn.microsoft.com/agent-framework/workflows/
- Workflow observability: https://learn.microsoft.com/agent-framework/workflows/observability
- Agent observability: https://learn.microsoft.com/agent-framework/agents/observability
- Structured outputs: https://learn.microsoft.com/agent-framework/agents/structured-outputs
- Foundry hosted agents with Agent Framework: https://learn.microsoft.com/agent-framework/hosting/foundry-hosted-agent
- Hosted agents concepts and regions: https://learn.microsoft.com/azure/foundry/agents/concepts/hosted-agents
- Agents in Microsoft Foundry (agent types): https://learn.microsoft.com/azure/foundry/agents/overview
- Build a workflow in Microsoft Foundry (preview, retirement): https://learn.microsoft.com/azure/foundry/agents/concepts/workflow
- Container Apps ingress (240 s timeout): https://learn.microsoft.com/azure/container-apps/ingress-overview
- GitHub repo: https://github.com/microsoft/agent-framework (tag `python-1.19.0`)
  - Workflow samples: https://github.com/microsoft/agent-framework/tree/main/python/samples/03-workflows
  - Simple loop: https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/control-flow/simple_loop.py
  - Edge condition + structured output: https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/control-flow/edge_condition.py
  - Streaming: https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/_start-here/step3_streaming.py
  - HITL: https://github.com/microsoft/agent-framework/blob/main/python/samples/03-workflows/human-in-the-loop/guessing_game_with_human_input.py
  - DevUI: https://github.com/microsoft/agent-framework/tree/main/python/packages/devui
  - AG-UI: https://github.com/microsoft/agent-framework/tree/main/python/packages/ag-ui
- PyPI: https://pypi.org/project/agent-framework/ (1.19.0, 2026-09-18)
