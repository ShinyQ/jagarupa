# Agents & Tools Catalog

Last updated: 2026-09-19

This document serves as the definitive reference for the pre-configured AI Agents and the extensible Tool Registry available within the application backend.

## 1. Agents

Agents dictate the persona, system prompt, and authorized capabilities of the AI. There are two sources:

1. **Built-in default (`default` / "AI-ME Assistant")** — the only bundled definition is `services/api/agents/default.yaml`. If it is absent or invalid, `AgentRegistry` constructs the default from code and `AGENT_SYSTEM_PROMPT`. It cannot be created, edited, or deleted at runtime.
2. **User-managed agents** — stored as documents in **Azure Cosmos DB** (`cosmos_agents_container`, default `agent_definitions`, partition key `/name`). These are managed at runtime through the **Agents** menu in the dashboard (`/agents`) with full create / edit / delete.

### Seeding & loading

On startup (`main.py` lifespan), when Cosmos is configured (`SKIP_DATABASE=false` + credentials):

- Only `default.yaml` is loaded from disk as the built-in agent.
- YAML seeding runs against the agents directory, but the built-in default is excluded from Cosmos; with the current repository there are no bundled non-default agents to seed.
- All non-default agents are loaded from Cosmos into the in-memory `AgentRegistry`.

When the database is disabled/unconfigured, the registry loads the YAML files that actually exist in `services/api/agents/` (currently only `default.yaml`). If none load successfully, it creates the code fallback.

### Runtime management (CRUD)

- **API:** `app/api/v1/agents.py` mounts under `/api/v1/admin/agents` — `GET` (list), `POST` (create), `GET/PUT/DELETE /{name}`, and `GET /available-tools` (tool keys + descriptions for the picker). The `default` agent is rejected by all write endpoints.
- **Persistence:** `app/domains/chat/agent_repository.py` (Cosmos helpers + seeding).
- **Live updates:** every write also rebuilds/drops the single agent in the in-memory `AgentRegistry` (`upsert_agent` / `remove_agent`), so the chat picker and runtime reflect changes without a restart.
- **BFF proxy:** `app/api/v1/admin/agents/**` route handlers forward to FastAPI with the authenticated user's identity headers.
- **UI:** list at `app/(authenticated)/agents/page.tsx`, create/edit via the shared `components/agents/agent-form.tsx`. Available to all authenticated users.

### Agent Selection & Showcase in the UI

The frontend retrieves the active list of agents via `GET /api/v1/agents`. There are two primary surfaces for agent discovery and selection:

1. **Chat Header — `AgentPicker`** (`components/chat/agent-picker.tsx`): A dropdown permanently embedded in the header. Displays a color-coded avatar, display name, and description for every agent. Allows switching agents at any point during a conversation.

2. **Welcome Screen — Agent Showcase** (`components/assistant-ui/thread.tsx`): When a thread is empty, the welcome screen renders a responsive grid of `AgentShowcaseCard` components (2 columns mobile / 3 columns sm+). Each card shows the agent's avatar, name, description, and tool count. Clicking a card immediately selects that agent.

3. **Starter Prompts**: Below the agent grid, the welcome screen displays contextual prompts for the active agent (`AgentStarterPrompts`). Clicking a prompt pre-fills the composer input. Static prompt data lives in `AGENT_PROMPTS` inside `thread.tsx`.

## 2. The Tool Registry

Tools are isolated Python functions under `services/api/app/domains/chat/tools/` and are exported by `tools/__init__.py`. `services/api/app/domains/chat/tool_registry.py` is the single name-to-callable registry used by YAML and Cosmos agent definitions.

### Available Tool Categories

**Data & Environment Utilities:**

- `get_datetime`: Returns the current server timestamp to anchor the LLM in real-time.
- `get_weather`: A mock tool demonstrating external API integration for real-time condition reporting.
- `calculator`: Provides deterministic mathematical evaluations, preventing LLM arithmetic hallucinations.
- `explain_with_math`: Returns a structured mathematical explanation.
- `render_json`: Produces validated, formatted JSON output.
- `search_uploaded_thread_files`: Searches resources attached to the active thread.

**Business Strategy Generators:**

- `generate_swot`: Forces the LLM to output a strictly structured Strengths, Weaknesses, Opportunities, and Threats JSON payload.
- `generate_risk_matrix`: Generates probability vs. impact risk assessments.
- `generate_raci_matrix`: Formats project responsibilities into Responsible, Accountable, Consulted, and Informed categories.
- `generate_decision_matrix`: Helps the LLM structure comparative evaluations.
- `generate_user_stories`: Automates Agile Jira-style ticket formatting.
- `estimate_effort`: Produces structured delivery estimates.

**Mermaid Visualization Tools:**
These tools instruct the LLM to generate syntactically correct markup for various diagram types, which the frontend `assistant-ui` engine automatically renders into beautiful graphics:

- `generate_mermaid_erd` (Entity Relationship Diagrams)
- `generate_mermaid_flowchart`
- `generate_mermaid_gantt` (Project Timelines)
- `generate_mermaid_mindmap`
- `generate_mermaid_pie`
- `generate_mermaid_sequence`
- `generate_mermaid_state_diagram`
- `generate_mermaid_xychart`

## 3. Extending the Ecosystem

### Creating a New Tool

1. **Implement:** Add the type-hinted, documented function to the appropriate module in `services/api/app/domains/chat/tools/` (`calc.py`, `mermaid.py`, `misc.py`, `search.py`, or `tables.py`), or add a focused module.
2. **Export:** Re-export it from `tools/__init__.py`.
3. **Register:** Import it and add its public name to `TOOL_REGISTRY` in `tool_registry.py`.
4. **Bind:** Select the registry name in a Cosmos-managed agent or add it to `bindings` in `default.yaml`.
5. **Restart:** Restart FastAPI to reload module-level registrations.

### Creating a New Agent

**Preferred (runtime):** Open the **Agents** menu (`/agents`) in the dashboard, click **New agent**, fill in the identifier, display name, description, instructions, and select tools. It is persisted to Cosmos and becomes selectable in chat immediately — no restart or redeploy.

**Seed data (build-time):** A non-default YAML placed in `services/api/agents/` can be seeded into an empty Cosmos agents container. In local-only mode, only YAML files present on disk are loaded.

> Note: a newly added tool still requires registering it in `tool_registry.py` and restarting the server before it appears in the agent form's tool picker.
