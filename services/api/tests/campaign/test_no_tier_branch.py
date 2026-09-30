"""Constitution III (plan.md): one campaign profile for every tenant. No `tier` identifier may
appear in the campaign engine code or its profile config, so no tenant-type branch can exist."""

from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

import yaml

API = Path(__file__).resolve().parents[2]
CAMPAIGN_DIR = API / "app" / "campaign"
CONFIGS = [API / "config" / "campaign_profile.yaml", API / "config" / "brief_catalog.yaml"]
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _has_tier_segment(name: str) -> bool:
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower().split("_")
    return "tier" in parts or "tiers" in parts


def _python_hits(path: Path) -> list[str]:
    hits = []
    source = path.read_text(encoding="utf-8")
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        value = token.string
        if token.type == tokenize.STRING:
            value = value.strip("rbuRBUfF").strip("'\"")
            if not _IDENTIFIER.match(value):
                continue
        elif token.type != tokenize.NAME:
            continue
        if _has_tier_segment(value):
            hits.append(f"{path.relative_to(API)}:{token.start[0]}: {value}")
    return hits


def _yaml_keys(node, out: list[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            out.append(str(key))
            _yaml_keys(value, out)
    elif isinstance(node, list):
        for item in node:
            _yaml_keys(item, out)


def test_detector_catches_tier_identifiers():
    assert _has_tier_segment("tier")
    assert _has_tier_segment("tenant_tier")
    assert _has_tier_segment("planTier")
    assert _has_tier_segment("TIERS")
    assert not _has_tier_segment("frontier")


def test_no_tier_identifier_in_campaign_code():
    files = sorted(CAMPAIGN_DIR.rglob("*.py"))
    assert files
    hits = [hit for path in files for hit in _python_hits(path)]
    assert not hits, "tier identifiers found:\n" + "\n".join(hits)


def test_no_tier_key_in_campaign_config():
    for path in CONFIGS:
        keys: list[str] = []
        _yaml_keys(yaml.safe_load(path.read_text(encoding="utf-8")), keys)
        assert not [k for k in keys if _has_tier_segment(k)], path.name
