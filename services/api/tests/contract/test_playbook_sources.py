"""UMKM playbook sources contract (008 T063, FR-070): tags, catalog coverage, manifest, probes."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[4]
PLAYBOOK = ROOT / "infra/data/playbook"
PACKS = ROOT / "services/api/rules_packs"
CATALOG = ROOT / "specs/008-rules-packs-compliance/contracts/pack-catalog.md"
ADVICE = "Catatan: panduan ini saran, bukan nasihat hukum. / Note: guidance only, not legal advice."
HEADING = re.compile(r"^##\s+(?P<title>.+?)\s+\[(?P<ids>[A-Z0-9, -]+)\]\s*$")
RULE_ID = re.compile(r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")


def _pack_rule_ids() -> set[str]:
    ids: set[str] = set()
    for path in PACKS.rglob("*@*.yaml"):
        pack = yaml.safe_load(path.read_text(encoding="utf-8"))
        ids.update(rule["id"] for rule in pack.get("rules", []))
    return ids


def _expand(cell: str) -> list[str]:
    out: list[str] = []
    for part in (p.strip() for p in cell.split(",")):
        match = re.fullmatch(r"(?P<a>[A-Z0-9-]+?)(?P<n>\d+) to (?P<b>[A-Z0-9-]+?)(?P<m>\d+)", part)
        if match and match["a"] == match["b"]:
            width = len(match["n"])
            first, last = int(match["n"]), int(match["m"])
            out += [f"{match['a']}{i:0{width}d}" for i in range(first, last + 1)]
        elif part:
            out.append(part)
    return out


def _catalog_files() -> dict[str, list[str]]:
    text = CATALOG.read_text(encoding="utf-8")
    section = text.split("## UMKM playbook coverage", 1)[1]
    rows = re.findall(r"^\| `(umkm/[a-z0-9-]+\.md)` \| [^|]+ \| ([^|]+) \|$", section, re.M)
    return {path: _expand(ids) for path, ids in rows}


def _sections(path: Path) -> list[tuple[str, list[str], list[str]]]:
    sections: list[tuple[str, list[str], list[str]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = HEADING.match(line)
        if match:
            ids = [i.strip() for i in match["ids"].split(",")]
            sections.append((match["title"], ids, []))
        elif line.startswith("## "):
            pytest.fail(f"{path.name}: untagged section heading {line!r}")
        elif sections:
            sections[-1][2].append(line)
    return sections


def _manifest_module():
    spec = importlib.util.spec_from_file_location("build_manifest", PLAYBOOK / "build_manifest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_catalog_lists_six_files() -> None:
    files = _catalog_files()
    assert len(files) == 6
    assert all(ids for ids in files.values())


@pytest.mark.parametrize("rel", sorted(_catalog_files()))
def test_catalog_file_present_and_tagged(rel: str) -> None:
    path = PLAYBOOK / rel
    assert path.is_file(), f"missing playbook file {rel}"
    sections = _sections(path)
    assert sections, f"{rel}: no tagged sections"
    rule_ids = _pack_rule_ids()
    tagged: set[str] = set()
    for title, ids, body in sections:
        for rule_id in ids:
            assert RULE_ID.match(rule_id), f"{rel} [{title}]: bad tag {rule_id}"
            assert rule_id in rule_ids, f"{rel} [{title}]: {rule_id} is not a pack rule id"
        tagged.update(ids)
        content = [line for line in body if line.strip()]
        assert content and content[-1].strip() == ADVICE, f"{rel} [{title}]: missing advice label"
    missing = set(_catalog_files()[rel]) - tagged
    assert not missing, f"{rel}: catalog rule ids not tagged: {sorted(missing)}"


def test_every_playbook_file_is_in_catalog() -> None:
    on_disk = {p.relative_to(PLAYBOOK).as_posix() for p in (PLAYBOOK / "umkm").glob("*.md")}
    assert on_disk == set(_catalog_files())


def test_manifest_matches_recomputation() -> None:
    manifest = json.loads((PLAYBOOK / "manifest.json").read_text(encoding="utf-8"))
    module = _manifest_module()
    files = [
        {
            "path": p.relative_to(PLAYBOOK).as_posix(),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        for p in sorted((PLAYBOOK / "umkm").glob("*.md"))
    ]
    assert manifest["files"] == files
    date = manifest["publishedAt"][:10]
    assert manifest == module.build(PLAYBOOK, date)
    assert re.fullmatch(r"pb-\d{8}-[0-9a-f]{8}", manifest["playbookVersion"])
    assert manifest["playbookVersion"].endswith(module.content_hash(files)[:8])


def test_probes_reference_pack_rules() -> None:
    probes = yaml.safe_load((PLAYBOOK / "probes.yaml").read_text(encoding="utf-8"))
    rule_ids = _pack_rule_ids()
    assert len(probes["probes"]) == 6
    assert len(probes["outOfScope"]) == 3
    for probe in probes["probes"]:
        assert probe["expectedRuleIds"]
        assert set(probe["expectedRuleIds"]) <= rule_ids


def test_no_em_dashes_or_bank_content() -> None:
    for path in PLAYBOOK.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".json", ".yaml", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert "\u2014" not in text, f"em dash in {path.name}"
    for path in (PLAYBOOK / "umkm").glob("*.md"):
        text = path.read_text(encoding="utf-8").casefold()
        for word in ("ojk", "lps", "bank", "deposito", "kredit"):
            assert not re.search(rf"\b{word}\b", text), f"bank content {word!r} in {path.name}"
