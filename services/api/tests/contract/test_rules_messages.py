"""T058 (FR-002, FR-063, FR-072): every rule of every pack explains itself to the seller in
Bahasa Indonesia and English, explanation placeholders are only finding params the rule's evaluator
produces (`app.rules.findings.fill` leaves unknown ones as raw `{name}` text), and the advice label
and playbook labels, severities, warnings and confirm reasons exist in `messages/{id,en}.json`."""

from __future__ import annotations

import json
import string
from pathlib import Path

import pytest

from app.rules.store import local_pack_bodies

REPO = Path(__file__).resolve().parents[4]
LOCALES = ("id", "en")
# Finding params and string evidence fields each evaluator fills (see app/rules/evaluators/*),
# plus `suggestion` added by `make_finding`.
COMMON = {"suggestion", "quote", "expected", "found", "missingField"}
EVALUATOR_PARAMS: dict[str, set[str]] = {
    "lexicon": {"term", "field"},
    "llm_text": {"term", "field"},
    "brief_compare": set(),
    "profile_halal": {"status", "term", "validUntil", "days"},
    "profile_halal_mandatory": {"status", "category", "effectiveFrom", "days"},
    "profile_registration": {"type"},
    "required_disclaimer": {"disclaimerId"},
    "vision": {"term", "field"},
    "delegated": set(),
}
ADVICE_KEYS = (
    "rules.advice",
    "rules.adviceHint",
    "rules.verified",
    "rules.unverified",
    "playbook.title",
    "playbook.guide",
    "playbook.uncited",
    "playbook.notStored",
)
WARNING_CODES = (
    "pack_unresolved",
    "reference_lagging",
    "weakening_ignored",
    "reference_ignored",
    "severity_conflict",
)


def messages(locale: str) -> dict:
    return json.loads((REPO / "messages" / f"{locale}.json").read_text(encoding="utf-8"))


def lookup(tree: dict, key: str):
    node = tree
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def rules() -> list[tuple[str, dict]]:
    return [
        (body["packId"], rule)
        for body in local_pack_bodies()
        if body.get("kind", "rules") == "rules"
        for rule in body.get("rules") or []
    ]


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_packs_have_rules():
    assert len(rules()) >= 20


@pytest.mark.parametrize(
    ("pack_id", "rule"), rules(), ids=lambda v: v if isinstance(v, str) else v["id"]
)
def test_rule_explains_in_both_languages_with_known_placeholders(pack_id, rule):
    seller = (rule.get("explain") or {}).get("seller") or {}
    allowed = COMMON | EVALUATOR_PARAMS[rule["evaluator"]]
    names = {}
    for locale in LOCALES:
        text = seller.get(locale)
        assert isinstance(text, str) and text.strip(), f"{rule['id']} explain.seller.{locale}"
        names[locale] = placeholders(text)
        unknown = names[locale] - allowed
        assert not unknown, f"{pack_id} {rule['id']} {locale}: unknown placeholders {unknown}"
    assert names["id"] == names["en"], f"{rule['id']}: placeholders differ between id and en"
    for locale in LOCALES:
        assert rule["title"][locale].strip() and rule["fixHint"][locale].strip()


@pytest.mark.parametrize("locale", LOCALES)
def test_advice_and_rules_labels_exist(locale):
    tree = messages(locale)
    for key in ADVICE_KEYS:
        assert isinstance(lookup(tree, key), str) and lookup(tree, key).strip(), f"{locale} {key}"
    for severity in ("BLOCKER", "MAJOR", "MINOR", "INFO"):
        assert lookup(tree, f"rules.severity.{severity}") or lookup(
            tree, f"rules.groups.{severity}"
        ), f"{locale} severity {severity}"
    for code in WARNING_CODES:
        assert lookup(tree, f"rules.warnings.{code}"), f"{locale} rules.warnings.{code}"


@pytest.mark.parametrize("locale", LOCALES)
def test_rules_and_playbook_keys_have_parity(locale):
    other = messages("en" if locale == "id" else "id")
    tree = messages(locale)

    def keys(node, prefix=""):
        if isinstance(node, dict):
            for k, v in node.items():
                yield from keys(v, f"{prefix}{k}.")
        else:
            yield prefix[:-1]

    for section in ("rules", "playbook"):
        mine = set(keys(tree.get(section) or {}))
        theirs = set(keys(other.get(section) or {}))
        assert mine == theirs, f"{section}: {sorted(mine ^ theirs)[:10]}"
