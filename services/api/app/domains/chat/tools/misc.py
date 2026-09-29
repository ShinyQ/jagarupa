"""Miscellaneous agent tools: weather stub, datetime, JSON rendering."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from agent_framework import tool
from pydantic import Field


@tool
def get_weather(
    location: Annotated[str, Field(description="The city or location name")],
) -> str:
    """Get the current weather at a specific location."""
    # Replace with a real weather API call in production
    return f"The weather in {location} is sunny, 72°F."


@tool
def get_datetime(
    timezone: Annotated[
        str,
        Field(
            description="IANA timezone string, e.g. 'America/New_York'. Defaults to UTC."
        ),
    ] = "UTC",
) -> str:
    """Get the current date and time in a specific timezone."""
    tz = ZoneInfo(timezone)
    now = datetime.now(tz)
    return f"Current date and time: {now.strftime('%A, %B %d, %Y at %I:%M:%S %p %Z')}"


@tool
def render_json(
    title: Annotated[str, Field(description="Heading shown above the JSON block")],
    data: Annotated[
        dict | list,
        Field(description="JSON-serializable dict or list to pretty-print"),
    ],
) -> str:
    """Render a titled, pretty-printed JSON fenced code block."""
    body = json.dumps(data, indent=2, ensure_ascii=False)
    return f"### {title}\n\n```json\n{body}\n```"
