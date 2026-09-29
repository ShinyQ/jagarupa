"""Seed the Cosmos DB containers with realistic dummy data for local demos.

Populates every user-facing container so the dashboards (logs, analytics, users,
models) and the chat thread list all show data out of the box:

    chat_usage         -> logs / analytics / users / models
    thread_metadata    -> chat thread list
    chat_history       -> chat transcripts
    agent_definitions  -> custom agents (Agents admin page)

Every seeded document carries ``"seed": "dummy"`` so ``--clear`` can remove it
without touching real data.

Usage:
    cd services/api
    uv run python -m scripts.seed_dummy_data                 # add dummy data
    uv run python -m scripts.seed_dummy_data --usage 250     # more usage rows
    uv run python -m scripts.seed_dummy_data --clear         # remove seeded data
"""

from __future__ import annotations

import argparse
import random
import sys
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.config import get_settings
from app.db.cosmos import cosmos_configured, get_cosmos_gateway
from scripts.sync_cosmos import sync_cosmos

SEED_MARKER = "dummy"
_rng = random.Random(1337)

# (userId, email, role-hint) — role is derived by the users API (entra: -> admin).
USERS: list[tuple[str, str]] = [
    ("entra:5f3a1c20-0001-4a11-9b01-a1b2c3d4e5f6", "sarah.chen@contoso.com"),
    ("entra:5f3a1c20-0002-4a11-9b01-a1b2c3d4e5f6", "marcus.rivera@contoso.com"),
    ("user:emily.watson@contoso.com", "emily.watson@contoso.com"),
    ("entra:5f3a1c20-0004-4a11-9b01-a1b2c3d4e5f6", "aisha.patel@contoso.com"),
    ("user:jake.thompson@contoso.com", "jake.thompson@contoso.com"),
    ("user:lisa.park@contoso.com", "lisa.park@contoso.com"),
]

MODELS = [
    "gpt-6-luna",
    "gpt-6-sol",
    "claude-sonnet-4-20250514",
    "claude-haiku-4-5",
    "gemini-2.5-pro",
]

# (prompt, assistant response) pairs used for both transcripts and log previews.
CONVERSATIONS: list[tuple[str, str]] = [
    (
        "Summarize our Q4 revenue and call out the top 3 growth drivers.",
        "Q4 revenue was $4.2M (+18% QoQ). Top drivers: 1) Enterprise seats +34% YoY, "
        "2) usage-based overages +22%, 3) a new EMEA region contributing $310K.",
    ),
    (
        "Review this function for bugs and suggest improvements.",
        "Two issues: the fetch isn't wrapped in try/catch, and the loop mutates the "
        "input array. Prefer an immutable map and add error handling with a retry.",
    ),
    (
        "Draft a friendly follow-up email to a customer whose trial is ending.",
        "Subject: Your trial ends Friday — let's keep the momentum. Hi Sam, it's been "
        "great seeing your team adopt the workspace...",
    ),
    (
        "Explain tokens, context window, and temperature in simple terms.",
        "Tokens are word-pieces the model reads/writes. The context window is how many "
        "it can consider at once. Temperature controls randomness (0 = precise).",
    ),
    (
        "Turn these quarterly targets into a mermaid gantt chart.",
        "```mermaid\ngantt\n  title Q3 Plan\n  dateFormat YYYY-MM-DD\n  section Plan\n"
        "  Discovery :t0, 2026-01-01, 10d\n  Build :t1, after t0, 20d\n```",
    ),
    (
        "Classify this support ticket and suggest a priority.",
        '{"category": "billing", "priority": "high", "sentiment": "negative", '
        '"suggested_action": "refund_review"}',
    ),
    (
        "What are the trade-offs between server components and client components?",
        "Server components reduce client JS and keep data access server-side; client "
        "components enable interactivity/state. Push interactivity to the leaves.",
    ),
    (
        "Give me a SWOT analysis for launching a mobile app.",
        "| Strengths | Weaknesses |\n| --- | --- |\n| Existing user base | Limited mobile "
        "expertise |\n\n| Opportunities | Threats |\n| --- | --- |\n"
        "| App-store reach | Platform fees |",
    ),
]

AGENTS: list[dict[str, Any]] = [
    {
        "name": "code-assistant",
        "displayName": "Code Assistant",
        "description": "Reviews code and generates diagrams for engineering work.",
        "instructions": "You are a senior engineer. Review code and produce diagrams when useful.",
        "tools": ["calculator", "get_datetime", "generate_mermaid_flowchart"],
        "provider": None,
        "model": None,
    },
    {
        "name": "analyst",
        "displayName": "Business Analyst",
        "description": "Explains business metrics with formulas and tables.",
        "instructions": "You are a business analyst. Use formulas and tables to explain metrics.",
        "tools": ["explain_with_math", "generate_swot", "generate_decision_matrix"],
        "provider": None,
        "model": None,
    },
    {
        "name": "pm-helper",
        "displayName": "Product Helper",
        "description": "Drafts user stories, estimates effort, and builds RACI matrices.",
        "instructions": "You are a product manager. Draft stories and plans.",
        "tools": ["generate_user_stories", "estimate_effort", "generate_raci_matrix"],
        "provider": None,
        "model": None,
    },
]


# Authoritative user directory — a realistic mix of roles and statuses.
# (id, name, email, role, status, joined_days_ago, last_active_days_ago)
# The first six ids match USERS so directory + chat activity line up.
USER_DIRECTORY: list[tuple[str, str, str, str, str, int, int]] = [
    (USERS[0][0], "Sarah Chen", USERS[0][1], "admin", "active", 540, 0),
    (USERS[1][0], "Marcus Rivera", USERS[1][1], "editor", "active", 480, 1),
    (USERS[2][0], "Emily Watson", USERS[2][1], "editor", "active", 360, 1),
    (USERS[3][0], "Aisha Patel", USERS[3][1], "admin", "active", 300, 2),
    (USERS[4][0], "Jake Thompson", USERS[4][1], "viewer", "active", 220, 3),
    (USERS[5][0], "Lisa Park", USERS[5][1], "editor", "active", 120, 0),
    ("user:david.kim@contoso.com", "David Kim", "david.kim@contoso.com",
     "viewer", "inactive", 200, 45),
    ("user:tom.bradley@contoso.com", "Tom Bradley", "tom.bradley@contoso.com",
     "viewer", "inactive", 410, 96),
    ("entra:5f3a1c20-0007-4a11-9b01-a1b2c3d4e5f6", "Nina Sharma",
     "nina.sharma@contoso.com", "admin", "active", 90, 5),
    ("user:omar.farouk@contoso.com", "Omar Farouk", "omar.farouk@contoso.com",
     "editor", "inactive", 260, 62),
    ("user:rachel.green@contoso.com", "Rachel Green", "rachel.green@contoso.com",
     "viewer", "active", 60, 2),
    ("user:carlos.mendez@contoso.com", "Carlos Mendez", "carlos.mendez@contoso.com",
     "viewer", "active", 150, 7),
]


def _now() -> datetime:
    return datetime.now(UTC)


def _ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _usage_doc(
    *,
    user: tuple[str, str],
    conversation_id: str,
    prompt: str,
    response: str,
    when: datetime,
    agent: str = "default",
) -> dict[str, Any]:
    user_id, email = user
    status = "success" if _rng.random() > 0.08 else "error"
    in_tok = _rng.randint(40, 4200)
    out_tok = 0 if status == "error" else _rng.randint(30, 1600)
    return {
        "id": str(uuid.uuid4()),
        "seed": SEED_MARKER,
        "userId": user_id,
        "userEmail": email,
        "conversationId": conversation_id,
        "model": _rng.choice(MODELS),
        "agent": agent,
        "status": status,
        "inputTokens": in_tok,
        "outputTokens": out_tok,
        "totalTokens": in_tok + out_tok,
        "latencyMs": _rng.randint(140, 6200) if status == "success" else _rng.randint(80, 900),
        "timestamp": _iso(when),
        "input": prompt[:500],
        "output": (response if status == "success" else "Error: the model request failed.")[:2000],
    }


def _message_doc(
    *,
    conversation_id: str,
    user_id: str,
    role: str,
    text: str,
    when: datetime,
) -> dict[str, Any]:
    return {
        "id": str(uuid.uuid4()),
        "seed": SEED_MARKER,
        "conversationId": conversation_id,
        "userId": user_id,
        "role": role,
        "message": text,
        "timestamp": _iso(when),
        "parentId": None,
        "headId": None,
        "content": [{"type": "text", "text": text}],
        "metadata": None,
        "status": {"type": "complete", "reason": "stop"} if role == "assistant" else None,
        "attachments": [],
    }


def seed_agents(gateway) -> int:
    container = gateway.container(get_settings().cosmos_agents_container)
    now = _iso(_now())
    for spec in AGENTS:
        doc = {**spec, "id": spec["name"], "seed": SEED_MARKER, "createdAt": now, "updatedAt": now}
        container.upsert_item(doc)
    return len(AGENTS)


def seed_user_directory(gateway) -> int:
    container = gateway.container(get_settings().cosmos_users_container)
    now = _now()
    for uid, name, email, role, status, joined_days, active_days in USER_DIRECTORY:
        container.upsert_item(
            {
                "id": uid,
                "seed": SEED_MARKER,
                "name": name,
                "email": email,
                "role": role,
                "status": status,
                "joined": _iso(now - timedelta(days=joined_days)),
                "lastActive": _iso(now - timedelta(days=active_days)),
            }
        )
    return len(USER_DIRECTORY)


def seed_conversations(gateway) -> tuple[int, int, list[dict[str, Any]]]:
    """Create threads + transcripts, and return the usage docs tied to them."""
    settings = get_settings()
    threads_c = gateway.container(settings.cosmos_threads_container)
    history_c = gateway.container(settings.cosmos_chat_container)

    thread_count = 0
    message_count = 0
    usage_docs: list[dict[str, Any]] = []
    now = _now()

    for user in USERS:
        user_id, _ = user
        for _ in range(_rng.randint(2, 3)):
            conversation_id = str(uuid.uuid4())
            turns = _rng.sample(CONVERSATIONS, _rng.randint(2, 4))
            created = now - timedelta(days=_rng.uniform(1, 80))
            cursor = created
            first_prompt = turns[0][0]

            for prompt, response in turns:
                cursor = cursor + timedelta(minutes=_rng.uniform(1, 90))
                history_c.upsert_item(
                    _message_doc(
                        conversation_id=conversation_id,
                        user_id=user_id,
                        role="user",
                        text=prompt,
                        when=cursor,
                    )
                )
                cursor = cursor + timedelta(seconds=_rng.uniform(2, 30))
                history_c.upsert_item(
                    _message_doc(
                        conversation_id=conversation_id,
                        user_id=user_id,
                        role="assistant",
                        text=response,
                        when=cursor,
                    )
                )
                message_count += 2
                usage_docs.append(
                    _usage_doc(
                        user=user,
                        conversation_id=conversation_id,
                        prompt=prompt,
                        response=response,
                        when=cursor,
                    )
                )

            threads_c.upsert_item(
                {
                    "id": conversation_id,
                    "seed": SEED_MARKER,
                    "userId": user_id,
                    "title": first_prompt[:60],
                    "createdAt": _ms(created),
                    "updatedAt": _ms(cursor),
                    "isPinned": _rng.random() < 0.2,
                    "pinnedAt": None,
                    "isDeleted": False,
                }
            )
            thread_count += 1

    return thread_count, message_count, usage_docs


def seed_usage(gateway, extra: int, tied: list[dict[str, Any]]) -> int:
    """Write the conversation-tied usage rows plus `extra` standalone rows."""
    container = gateway.container(get_settings().cosmos_usage_container)
    for doc in tied:
        container.upsert_item(doc)

    now = _now()
    for _ in range(extra):
        prompt, response = _rng.choice(CONVERSATIONS)
        when = now - timedelta(days=_rng.uniform(0, 89), hours=_rng.uniform(0, 24))
        container.upsert_item(
            _usage_doc(
                user=_rng.choice(USERS),
                conversation_id=str(uuid.uuid4()),
                prompt=prompt,
                response=response,
                when=when,
            )
        )
    return len(tied) + extra


def clear(gateway) -> None:
    settings = get_settings()
    targets = [
        (settings.cosmos_usage_container, "userId"),
        (settings.cosmos_threads_container, "userId"),
        (settings.cosmos_chat_container, "conversationId"),
        (settings.cosmos_agents_container, "name"),
        (settings.cosmos_users_container, "id"),
    ]
    for name, pk_field in targets:
        container = gateway.container(name)
        try:
            rows = list(
                container.query_items(
                    query="SELECT * FROM c WHERE c.seed = @s",
                    parameters=[{"name": "@s", "value": SEED_MARKER}],
                    enable_cross_partition_query=True,
                )
            )
        except Exception as exc:  # container may not exist yet
            print(f"  · {name}: skipped ({type(exc).__name__})")
            continue
        for row in rows:
            try:
                container.delete_item(item=row["id"], partition_key=row[pk_field])
            except Exception:
                pass
        print(f"  · {name}: removed {len(rows)} seeded doc(s)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed Cosmos DB with dummy demo data.")
    parser.add_argument("--usage", type=int, default=180, help="Extra standalone usage rows.")
    parser.add_argument("--clear", action="store_true", help="Remove previously seeded dummy data.")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    settings = get_settings()
    if not cosmos_configured(settings):
        print(
            "ERROR: Cosmos is not configured (set COSMOS_DB_URL and a key, and "
            "SKIP_DATABASE=false).",
            file=sys.stderr,
        )
        return 2

    gateway = get_cosmos_gateway(settings)

    if args.clear:
        print("Clearing seeded dummy data...")
        clear(gateway)
        print("Done.")
        return 0

    print("Ensuring containers exist...")
    sync_cosmos(dry_run=False, apply_policy=True, verbose=False)

    print("Seeding agents...")
    n_agents = seed_agents(gateway)
    print("Seeding user directory...")
    n_users = seed_user_directory(gateway)
    print("Seeding threads + transcripts...")
    n_threads, n_messages, tied_usage = seed_conversations(gateway)
    print("Seeding usage/analytics rows...")
    n_usage = seed_usage(gateway, args.usage, tied_usage)

    print(
        f"Done: {n_agents} agents, {n_users} directory users, {n_threads} threads, "
        f"{n_messages} messages, {n_usage} usage rows."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
