"""010 audit contracts (T010): chained entry schema, audit action coverage, RFC 8785 vectors
and the immutability lint on the audit container."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from app.audit.canonical import canonical_bytes, entry_hash
from app.audit.record_builder import record_view, stored_document
from app.tenancy.audit import AUDIT_ACTIONS

REPO = Path(__file__).resolve().parents[4]
AUDIT = REPO / "contracts" / "audit"
APP = REPO / "services" / "api" / "app"
VECTORS = Path(__file__).parent / "fixtures" / "audit_hash_vectors.json"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_entry_schema_requires_chain_fields():
    schema = _load(AUDIT / "audit-entry.v1.schema.json")
    patch = _load(AUDIT / "audit-entry.v1.patch.json")
    assert set(patch["requiredAdded"]) <= set(schema["required"])
    Draft202012Validator.check_schema(schema)


def test_every_audit_action_in_code_is_known():
    patch = set(_load(AUDIT / "audit-entry.v1.patch.json")["actionsAdded"])
    assert patch <= AUDIT_ACTIONS
    pattern = re.compile(r'\.(?:record|append)\(\s*ctx,\s*"([a-z_0-9]+\.[a-z_0-9]+)"')
    used = set()
    for path in APP.rglob("*.py"):
        used |= set(pattern.findall(path.read_text(encoding="utf-8")))
    assert used, "no audit calls found"
    assert used <= AUDIT_ACTIONS, sorted(used - AUDIT_ACTIONS)


def test_rfc8785_vectors():
    vectors = _load(VECTORS)
    simple = vectors["simple"]
    assert canonical_bytes(simple["input"]).decode() == simple["canonical"]
    record = _load(AUDIT / "examples" / "asset-audit-record.busari-ig-feed.json")
    assert hashlib.sha256(canonical_bytes(record)).hexdigest() == vectors["canonicalRecordSha256"]
    chain = record["chain"]
    stored = {
        **stored_document(record),
        "seq": chain["seq"],
        "prevHash": chain["prevHash"],
        "retainUntil": chain["retainUntil"],
        "chainVersion": 1,
    }
    assert entry_hash(stored) == vectors["storedSha256"]
    # The API view of the stored entry is the original record (round trip).
    assert record_view({**stored, "hash": chain["hash"]}) == record


def test_audit_examples_validate():
    record_schema = _load(AUDIT / "asset-audit-record.v1.schema.json")
    registry = Registry().with_resource(
        "asset-audit-record.v1.schema.json", Resource.from_contents(record_schema)
    )
    fc = FormatChecker()
    Draft202012Validator(record_schema, format_checker=fc).validate(
        _load(AUDIT / "examples" / "asset-audit-record.busari-ig-feed.json")
    )
    export_schema = _load(AUDIT / "audit-export.v1.schema.json")
    Draft202012Validator(export_schema, registry=registry, format_checker=fc).validate(
        _load(AUDIT / "examples" / "audit-export.busari.json")
    )


def test_immutability_lint():
    """No update or delete path on the audit container outside the chain-head replace."""
    forbidden = re.compile(r"\.(upsert_item|replace_item|patch_item|delete_item)\(")
    repo_file = APP / "audit" / "repository.py"
    text = repo_file.read_text(encoding="utf-8")
    calls = forbidden.findall(text)
    assert calls == ["replace_item"], calls
    impl = text[text.index("class CosmosAuditRepository") :]
    head_fn = impl[impl.index("async def put_head") : impl.index("async def max_seq")]
    assert "replace_item" in head_fn
    for path in APP.rglob("*.py"):
        body = path.read_text(encoding="utf-8")
        if path.name == "services.py":
            continue
        assert 'db["audit"]' not in body, path
    for path in (APP / "audit").rglob("*.py"):
        if path.name != "repository.py":
            assert not forbidden.search(path.read_text(encoding="utf-8")), path
