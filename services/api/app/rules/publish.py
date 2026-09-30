"""Pack publishing (T012): validate every pack, diff against the published versions, write new
immutable versions with fingerprint and metadata, bump `_meta.publishSeq`, and generate the
`rules-packs` section of the `jr-id-terms` blocklist from blocklist-flagged lexicons.

Used by `scripts/publish_rules_packs.py` (operator and postprovision step 50-rules-packs) and by
the test doubles. Errors use the publish codes of contracts/error-codes.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.rules.store import (
    DOC_TYPE,
    META_ID,
    PLATFORM,
    pack_fingerprint,
    partition_of,
    version_doc,
)
from app.rules.validate import validate_packs

if TYPE_CHECKING:
    from app.rules.store import PackRepository

REPO_ROOT = Path(__file__).resolve().parents[4]
BLOCKLIST_FILE = REPO_ROOT / "infra" / "data" / "blocklists" / "jr-id-terms.txt"
BLOCKLIST_NAME = "jr-id-terms"
BEGIN = "# BEGIN rules-packs (generated, do not edit)"
END = "# END rules-packs"


@dataclass
class PublishPlan:
    new: list[dict[str, Any]] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def plan_publish(
    bodies: list[dict[str, Any]],
    published: list[dict[str, Any]],
    *,
    published_by: str,
    publish_seq: int,
    now: str | None = None,
) -> PublishPlan:
    plan = PublishPlan(errors=validate_packs(bodies))
    if plan.errors:
        return plan
    existing: dict[tuple[str, str], dict[int, str]] = {}
    for doc in published:
        if doc.get("type") != DOC_TYPE:
            continue
        key = (doc["tenantId"], doc["packId"])
        existing.setdefault(key, {})[int(doc["version"])] = doc.get("fingerprint") or ""
    at = now or datetime.now(UTC).isoformat().replace("+00:00", "Z")
    for body in sorted(bodies, key=lambda b: (b["packId"], b["version"])):
        key = (partition_of(body), body["packId"])
        versions = existing.setdefault(key, {})
        version = int(body["version"])
        fingerprint = pack_fingerprint(body)
        label = f"{body['packId']}@{version}"
        if version in versions:
            if versions[version] != fingerprint:
                plan.errors.append(f"RULES_PACK_VERSION_EXISTS {label}: content differs")
            else:
                plan.unchanged.append(label)
            continue
        if versions and version <= max(versions):
            plan.errors.append(
                f"RULES_PACK_VERSION_NOT_INCREASING {label}: latest is {max(versions)}"
            )
            continue
        versions[version] = fingerprint
        plan.new.append(
            version_doc(body, published_at=at, published_by=published_by, publish_seq=publish_seq)
        )
    return plan


async def publish(
    repo: PackRepository,
    bodies: list[dict[str, Any]],
    *,
    published_by: str,
    dry_run: bool = False,
) -> PublishPlan:
    meta = await repo.get_meta() or {}
    seq = int(meta.get("publishSeq") or 0) + 1
    plan = plan_publish(
        bodies, await repo.list_versions(), published_by=published_by, publish_seq=seq
    )
    if dry_run or not plan.ok or not plan.new:
        return plan
    for doc in plan.new:
        await repo.create_version(doc)
    await repo.put_meta(
        {
            **{k: v for k, v in meta.items() if not k.startswith("_")},
            "tenantId": PLATFORM,
            "id": META_ID,
            "type": "rules_packs_meta",
            "publishSeq": seq,
            "lastPublishedAt": plan.new[0]["publishedAt"],
        }
    )
    return plan


def latest_bodies(bodies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for body in bodies:
        current = latest.get(body["packId"])
        if current is None or body["version"] > current["version"]:
            latest[body["packId"]] = body
    return list(latest.values())


def blocklist_terms(bodies: list[dict[str, Any]], name: str = BLOCKLIST_NAME) -> list[str]:
    """Terms of unconditional must-refuse lexicons flagged for the blocklist (platform packs)."""
    terms: list[str] = []
    for body in latest_bodies(bodies):
        if body["layer"] not in ("global", "category"):
            continue
        for lexicon in body.get("lexicons") or []:
            if lexicon.get("blocklist", "none") == name:
                terms.extend(" ".join(t.split()).lower() for t in lexicon["terms"])
    return sorted(dict.fromkeys(terms))


def generated_section(text: str) -> list[str] | None:
    """Lines between the markers (None when the section is absent)."""
    lines = text.splitlines()
    if BEGIN not in lines or END not in lines:
        return None
    start, end = lines.index(BEGIN), lines.index(END)
    return [line for line in lines[start + 1 : end] if line.strip() and not line.startswith("#")]


def render_blocklist(text: str, terms: list[str]) -> str:
    """The file with the generated section replaced (or appended); curated lines untouched."""
    lines = text.rstrip("\n").splitlines()
    if BEGIN in lines and END in lines:
        start, end = lines.index(BEGIN), lines.index(END)
        lines = lines[:start] + lines[end + 1 :]
        while lines and not lines[-1].strip():
            lines.pop()
    section = [BEGIN, *terms, END]
    return "\n".join([*lines, "", *section]) + "\n"


def blocklist_in_sync(bodies: list[dict[str, Any]], path: Path = BLOCKLIST_FILE) -> bool:
    section = generated_section(path.read_text(encoding="utf-8"))
    return section is not None and section == blocklist_terms(bodies)


_SAFE = re.compile(r"^[^\n]{1,80}$")


def write_blocklist(bodies: list[dict[str, Any]], path: Path = BLOCKLIST_FILE) -> bool:
    """Rewrite the generated section; True when the file changed."""
    terms = [t for t in blocklist_terms(bodies) if _SAFE.match(t)]
    current = path.read_text(encoding="utf-8")
    updated = render_blocklist(current, terms)
    if updated == current:
        return False
    path.write_text(updated, encoding="utf-8")
    return True
