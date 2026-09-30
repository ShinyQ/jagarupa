"""Shared helpers for post-provision steps."""

from __future__ import annotations

import json
import time
from pathlib import Path

from jrhooks import DATA_DIR, RESOURCE_GROUP, SUBSCRIPTION_ID
from jrhooks.postprovision import result

SEARCH_SCOPE = "https://search.azure.com/.default"
COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"
COSMOS_SCOPE_TMPL = "{endpoint}.default"
RG_PATH = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"

__all__ = ["result", "render", "load_json", "now", "RG_PATH", "SEARCH_SCOPE", "COGNITIVE_SCOPE"]


def now() -> float:
    return time.monotonic()


def render(obj, replacements: dict[str, str]):
    """Replace `{{NAME}}` placeholders anywhere in a JSON-like structure."""
    text = json.dumps(obj)
    for key, value in replacements.items():
        text = text.replace("{{" + key + "}}", json.dumps(value)[1:-1])
    return json.loads(text)


def load_json(rel: str) -> dict:
    return json.loads((Path(DATA_DIR) / rel).read_text(encoding="utf-8"))
