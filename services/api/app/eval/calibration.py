"""Guardian calibration set builder (feature 016 T084, FR-058 to FR-060, research R14).

Versioned `calibration_set` docs in `tenants` / `_platform` (id `cs-<setId>-<version>`). Images
live under `platform/calibration/<setId>/images/` (outside tenant data, Indonesia Central):
operator uploads with a consent attestation (real photos, hard-gate images) and images harvested
from a completed eval run (raw generations per engine from the eval tenant, fidelity pairs of the
golden product photo and the composed asset). Every image carries consent; images with people
need a consent tag. Hard-gate labels need two independent labels; a disagreement is queued for a
third label (majority decides). Any change to an exported set creates a new version (a `ready`
set, all hard gates agreed, is still editable and returns to `labeling` on new hard-gate images).
Export writes `platform/calibration/<setId>/<version>/manifest.json` in the 007 manifest format
(`scripts/calibration_manifest.md`) and audits `eval.calibration_exported`.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import secrets
import string
from collections.abc import Callable
from datetime import date
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.db.errors import Conflict, PreconditionFailed
from app.eval.context import EvalContext, platform_context

if TYPE_CHECKING:
    from app.eval.repository import EvalRepository
    from app.services import Services

logger = logging.getLogger(__name__)

PREFIX = "platform/calibration/"
MAX_IMAGES = 300
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
LINK_MINUTES = 10
LICENSES = frozenset({"team_owned", "written_consent", "public_domain"})
UPLOAD_CLASSES = frozenset({"real", "hard_gate"})
HARVEST_PHOTOGRAPHER = "JagaRupa eval (synthetic)"
_ALPHABET = string.ascii_lowercase + string.digits


def _rand(n: int) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def doc_id(set_id: str, version: int) -> str:
    return f"cs-{set_id}-{version}"


def image_ext(data: bytes) -> tuple[str, str]:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg", "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    raise JrError("VALIDATION_ERROR", details={"fields": {"file": "not an image"}})


# Pure rules (FR-059, FR-060) ------------------------------------------------------------------


def consent_block(
    photographer: str | None,
    consent_date: str | None,
    license_: str | None,
    people_present: bool,
    people_consent_tag: str | None,
) -> dict[str, Any]:
    """Validated consent attestation; `CALIBRATION_CONSENT_MISSING` when incomplete."""
    photographer = (photographer or "").strip()[:80]
    tag = (people_consent_tag or "").strip()[:80] or None
    try:
        day = date.fromisoformat((consent_date or "").strip()).isoformat()
    except ValueError:
        day = ""
    if not photographer or not day or license_ not in LICENSES or (people_present and not tag):
        raise JrError("CALIBRATION_CONSENT_MISSING")
    return {
        "photographer": photographer,
        "date": day,
        "license": license_,
        "peoplePresent": bool(people_present),
        "peopleConsentTag": tag,
    }


def consent_ok(consent: dict[str, Any] | None) -> bool:
    try:
        consent_block(
            (consent or {}).get("photographer"),
            (consent or {}).get("date"),
            (consent or {}).get("license"),
            bool((consent or {}).get("peoplePresent")),
            (consent or {}).get("peopleConsentTag"),
        )
    except JrError:
        return False
    return True


def _gates(label: dict[str, Any]) -> dict[str, str]:
    return {g["gateId"]: g["result"] for g in label.get("gates") or []}


def consensus(labels: list[dict[str, Any]]) -> dict[str, str] | None:
    """Agreed gate results: the first two labels when identical, else a strict per-gate majority
    once a third label exists; None while unlabeled, waiting for a second label or disputed."""
    if len(labels) < 2:
        return None
    first, second = _gates(labels[0]), _gates(labels[1])
    if first == second:
        return first
    if len(labels) < 3:
        return None
    gate_ids = sorted({g for label in labels for g in _gates(label)})
    out: dict[str, str] = {}
    for gate in gate_ids:
        votes = [_gates(label).get(gate) for label in labels]
        fails, passes = votes.count("fail"), votes.count("pass")
        if fails == passes:
            return None
        out[gate] = "fail" if fails > passes else "pass"
    return out


def label_status(labels: list[dict[str, Any]]) -> str:
    if not labels:
        return "unlabeled"
    if len(labels) == 1:
        return "needs_second"
    return "agreed" if consensus(labels) is not None else "disputed"


def counts(images: list[dict[str, Any]]) -> dict[str, int]:
    pairs: dict[str, set[str]] = {}
    for image in images:
        if image["class"] == "fidelity_pair" and image.get("pairId"):
            pairs.setdefault(image["pairId"], set()).add(image.get("pairRole") or "")
    return {
        "real": sum(1 for i in images if i["class"] == "real"),
        "generated": sum(1 for i in images if i["class"] == "generated"),
        "fidelityPairs": sum(1 for roles in pairs.values() if {"original", "composite"} <= roles),
        "hardGate": sum(1 for i in images if i["class"] == "hard_gate"),
    }


def set_state(images: list[dict[str, Any]]) -> str:
    if not images:
        return "building"
    if any(i["class"] == "hard_gate" and i["labelStatus"] != "agreed" for i in images):
        return "labeling"
    return "ready"


def manifest(doc: dict[str, Any], attested_by: str, today: str | None = None) -> dict[str, Any]:
    """007 calibration manifest (`scripts/calibration_manifest.md`): paths are relative to the
    manifest at `platform/calibration/<setId>/<version>/`; `gateLabels[gate]` is true when the
    gate should fail."""
    problems = [
        i["imageId"]
        for i in doc["images"]
        if i["class"] == "hard_gate" and i["labelStatus"] != "agreed"
    ]
    if problems:
        raise JrError("CALIBRATION_INCOMPLETE", details={"imageIds": problems[:20]})
    if any(not consent_ok(i.get("consent")) for i in doc["images"]):
        raise JrError("CALIBRATION_CONSENT_MISSING")
    items = []
    for image in doc["images"]:
        agreed = consensus(image.get("labels") or []) or {}
        relative = image["blobPath"][len(f"{PREFIX}{doc['setId']}/") :]
        items.append(
            {
                "path": f"../{relative}",
                "class": image["class"],
                "engine": image.get("engine"),
                "fidelityPairId": image.get("pairId"),
                "pairRole": image.get("pairRole"),
                "gateLabels": {gate: result == "fail" for gate, result in sorted(agreed.items())},
                "sha256": image["sha256"],
                "consent": dict(image["consent"]),
            }
        )
    return {
        "setId": doc["setId"],
        "version": doc["version"],
        "consent": {
            "attestedBy": attested_by[:80],
            "date": today or utcnow().date().isoformat(),
            "fictionalOnly": True,
        },
        "counts": dict(doc["counts"]),
        "items": items,
    }


# Service ---------------------------------------------------------------------------------------


class CalibrationService:
    def __init__(self, services: Services, repo: EvalRepository, blobs: Any) -> None:
        self.services = services
        self.repo = repo
        self.blobs = blobs
        self._tasks: set[asyncio.Task[None]] = set()

    async def _versions(self, set_id: str) -> list[dict[str, Any]]:
        docs = await self.repo.list_platform_docs("calibration_set", {"setId": set_id}, limit=100)
        return sorted(docs, key=lambda d: int(d.get("version", 0)), reverse=True)

    async def _latest(self, set_id: str) -> dict[str, Any]:
        versions = await self._versions(set_id)
        if not versions:
            raise JrError("NOT_FOUND")
        return versions[0]

    def _fresh(self, set_id: str, version: int, images: list[dict[str, Any]]) -> dict[str, Any]:
        doc = {
            "id": doc_id(set_id, version),
            "type": "calibration_set",
            "schemaVersion": "1.0",
            "setId": set_id,
            "version": version,
            "state": "building",
            "images": images,
            "counts": counts(images),
            "manifestPath": None,
        }
        doc["state"] = set_state(images)
        return doc

    async def create(self, set_id: str, user_id: str) -> dict[str, Any]:
        del user_id
        versions = await self._versions(set_id)
        images = [dict(i) for i in versions[0]["images"]] if versions else []
        doc = self._fresh(set_id, (int(versions[0]["version"]) + 1) if versions else 1, images)
        try:
            await self.repo.create_platform_doc(doc)
        except Conflict as exc:
            raise JrError("VALIDATION_ERROR", details={"fields": {"setId": "exists"}}) from exc
        return self._view(doc)

    async def _mutate(self, set_id: str, change: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
        """Apply `change` to the latest version (a new version when it was exported)."""
        for _ in range(5):
            latest = await self._latest(set_id)
            etag = latest.pop("_etag", None)
            if latest["state"] == "exported":
                doc = self._fresh(
                    set_id, int(latest["version"]) + 1, [dict(i) for i in latest["images"]]
                )
                change(doc)
                doc["counts"], doc["state"] = counts(doc["images"]), set_state(doc["images"])
                try:
                    await self.repo.create_platform_doc(doc)
                except Conflict:
                    continue
                return doc
            change(latest)
            latest["counts"] = counts(latest["images"])
            latest["state"] = set_state(latest["images"])
            try:
                await self.repo.replace_platform_doc(latest, etag)
            except PreconditionFailed:
                continue
            return latest
        raise JrError("VALIDATION_ERROR", details={"reason": "concurrent_update"})

    async def _put(self, set_id: str, image_id: str, data: bytes) -> tuple[str, str]:
        ext, mime = image_ext(data)
        path = f"{PREFIX}{set_id}/images/{image_id}.{ext}"
        await self.blobs.put(path, data, mime)
        return path, hashlib.sha256(data).hexdigest()

    async def add_image(
        self,
        set_id: str,
        data: bytes,
        image_class: str,
        consent: dict[str, Any],
    ) -> dict[str, Any]:
        if len(data) > MAX_UPLOAD_BYTES:
            raise JrError("STIMULUS_TOO_LARGE")
        if image_class not in UPLOAD_CLASSES:
            raise JrError("VALIDATION_ERROR", details={"fields": {"class": "invalid"}})
        block = consent_block(
            consent.get("photographer"),
            consent.get("date"),
            consent.get("license"),
            bool(consent.get("peoplePresent")),
            consent.get("peopleConsentTag"),
        )
        latest = await self._latest(set_id)
        if len(latest["images"]) >= MAX_IMAGES:
            raise JrError("VALIDATION_ERROR", details={"fields": {"images": "max 300"}})
        image_id = f"ci-{_rand(10)}"
        path, digest = await self._put(set_id, image_id, data)
        image = _image(image_id, image_class, None, path, digest, None, None, block)
        await self._mutate(set_id, lambda d: d["images"].append(image))
        return {"setId": set_id, "imageId": image_id}

    async def label(
        self, set_id: str, image_id: str, gates: list[dict[str, str]], user_id: str
    ) -> dict[str, Any]:
        clean = [{"gateId": g["gateId"], "result": g["result"]} for g in gates]
        if len({g["gateId"] for g in clean}) != len(clean):
            raise JrError("VALIDATION_ERROR", details={"fields": {"gates": "duplicate gate"}})
        status: dict[str, str] = {}

        def change(doc: dict[str, Any]) -> None:
            image = next((i for i in doc["images"] if i["imageId"] == image_id), None)
            if image is None:
                raise JrError("NOT_FOUND")
            labels = image.setdefault("labels", [])
            if any(label["labelerId"] == user_id for label in labels):
                raise JrError("CALIBRATION_LABEL_DUPLICATE")
            if image["labelStatus"] == "agreed":
                raise JrError("CALIBRATION_LABEL_DUPLICATE", details={"reason": "agreed"})
            labels.append({"labelerId": user_id[:80], "gates": clean, "at": iso()})
            image["labelStatus"] = label_status(labels)
            status["value"] = image["labelStatus"]

        await self._mutate(set_id, change)
        return {"imageId": image_id, "labelStatus": status.get("value", "unlabeled")}

    async def export(self, set_id: str, user_id: str) -> dict[str, Any]:
        latest = await self._latest(set_id)
        body = manifest(latest, user_id)
        path = f"{PREFIX}{set_id}/{latest['version']}/manifest.json"
        await self.blobs.put(
            path, json.dumps(body, indent=2, sort_keys=False).encode("utf-8"), "application/json"
        )
        etag = latest.pop("_etag", None)
        latest["manifestPath"] = path
        latest["state"] = "exported"
        await self.repo.replace_platform_doc(latest, etag)
        await self.services.audit.record(
            platform_context(user_id),
            "eval.calibration_exported",
            target=f"calibration:{set_id}",
            after={"setId": set_id, "version": latest["version"], "counts": latest["counts"]},
        )
        return {"setId": set_id, "version": latest["version"], "manifestPath": path}

    async def list(self) -> list[dict[str, Any]]:
        docs = await self.repo.list_platform_docs("calibration_set", limit=300)
        latest: dict[str, dict[str, Any]] = {}
        for doc in docs:
            current = latest.get(doc["setId"])
            if current is None or int(doc["version"]) > int(current["version"]):
                latest[doc["setId"]] = doc
        out = []
        for doc in sorted(latest.values(), key=lambda d: d["setId"]):
            view = self._view(doc)
            for image in view["images"]:
                image["url"] = await self._link(image["blobPath"])
            out.append(view)
        return out

    async def _link(self, path: str) -> str | None:
        read_link = getattr(self.blobs, "read_link", None)
        if read_link is None:
            return None
        try:
            return await read_link(path, LINK_MINUTES)
        except JrError:
            return None

    def _view(self, doc: dict[str, Any]) -> dict[str, Any]:
        return {
            "setId": doc["setId"],
            "version": doc["version"],
            "state": doc["state"],
            "counts": doc["counts"],
            "manifestPath": doc.get("manifestPath"),
            "updatedAt": doc.get("updatedAt"),
            "images": [{k: v for k, v in i.items() if k not in ("sha256",)} for i in doc["images"]],
        }

    # Harvest from an eval run (raw generations and fidelity pairs) -----------------------------

    async def start_harvest(
        self, set_id: str, eval_run_id: str, max_generated: int, max_pairs: int
    ) -> dict[str, Any]:
        await self._latest(set_id)
        run = await self.repo.get_run(eval_run_id)
        if run is None:
            raise JrError("EVAL_RUN_NOT_FOUND")
        if run.state not in ("complete", "partial"):
            raise JrError("STUDY_SOURCE_INVALID", details={"reason": "eval_run_not_complete"})
        task = asyncio.create_task(self._harvest(set_id, eval_run_id, max_generated, max_pairs))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return {"setId": set_id, "evalRunId": eval_run_id}

    async def drain(self) -> None:
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def _harvest(
        self, set_id: str, eval_run_id: str, max_generated: int, max_pairs: int
    ) -> None:
        try:
            images = await self._collect(set_id, eval_run_id, max_generated, max_pairs)
        except Exception:  # noqa: BLE001 - harvest is best effort; nothing is half-written
            logger.exception("calibration harvest %s from %s failed", set_id, eval_run_id)
            return
        if not images:
            return

        def change(doc: dict[str, Any]) -> None:
            room = MAX_IMAGES - len(doc["images"])
            doc["images"].extend(images[: max(0, room)])

        await self._mutate(set_id, change)

    async def _collect(
        self, set_id: str, eval_run_id: str, max_generated: int, max_pairs: int
    ) -> list[dict[str, Any]]:
        services = self.services
        ctx = await EvalContext.build(services.settings, services.tenants, "eval-calibration")
        results = await self.repo.list_results(eval_run_id)
        today = utcnow().date().isoformat()
        synthetic = {
            "photographer": HARVEST_PHOTOGRAPHER,
            "date": today,
            "license": "team_owned",
            "peoplePresent": False,
            "peopleConsentTag": None,
        }
        out: list[dict[str, Any]] = []
        images = getattr(services, "images", None)
        storage = getattr(services, "campaign_storage", None)
        taken = 0
        if images is not None and storage is not None:
            for result in results:
                if taken >= max_generated or not result.runId:
                    continue
                for gen in await images.generations.list_for_run(ctx, result.runId):
                    if taken >= max_generated:
                        break
                    if gen.get("status") != "succeeded" or not gen.get("raw"):
                        continue
                    data = await storage.read_generation(ctx, gen["raw"])
                    image_id = f"ci-{_rand(10)}"
                    path, digest = await self._put(set_id, image_id, data)
                    engine = gen.get("engineId")
                    out.append(
                        _image(image_id, "generated", engine, path, digest, None, None, synthetic)
                    )
                    taken += 1
        out.extend(await self._pairs(ctx, set_id, results, max_pairs, synthetic))
        return out

    async def _pairs(
        self,
        ctx: Any,
        set_id: str,
        results: list[Any],
        max_pairs: int,
        consent: dict[str, Any],
    ) -> list[dict[str, Any]]:
        composer = getattr(self.services, "composer_storage", None)
        evals = getattr(self.services, "eval", None)
        if composer is None or evals is None or max_pairs <= 0:
            return []
        out: list[dict[str, Any]] = []
        made = 0
        golden_cache: dict[str, Any] = {}
        for result in results:
            if made >= max_pairs:
                break
            primary = next((o for o in result.outputs if o.primary), None)
            if primary is None:
                continue
            run = await self.repo.get_run(result.evalRunId)
            version = run.datasetVersion if run else "v1"
            golden = golden_cache.get(version) or evals.golden.load(version)
            golden_cache[version] = golden
            product = golden.products.get(golden.brief(result.briefId).get("productRef", ""))
            refs = (product or {}).get("photoRefs") or []
            photo = golden.photos.get(refs[0]) if refs else None
            if photo is None:
                continue
            original = await self.blobs.read(photo["blobPath"])
            prefix = f"assets/{ctx.tenant_id}/"
            if original is None or not primary.assetRef.startswith(prefix):
                continue
            composite = await composer.read(ctx, primary.assetRef[len(prefix) :])
            pair_id = f"fp-{_rand(8)}"
            for role, data in (("original", original), ("composite", composite)):
                image_id = f"ci-{_rand(10)}"
                path, digest = await self._put(set_id, image_id, data)
                engine = result.engineServed if role == "composite" else None
                out.append(
                    _image(image_id, "fidelity_pair", engine, path, digest, pair_id, role, consent)
                )
            made += 1
        return out


def _image(
    image_id: str,
    image_class: str,
    engine: str | None,
    path: str,
    digest: str,
    pair_id: str | None,
    pair_role: str | None,
    consent: dict[str, Any],
) -> dict[str, Any]:
    return {
        "imageId": image_id,
        "class": image_class,
        "engine": engine,
        "blobPath": path,
        "sha256": digest,
        "pairId": pair_id,
        "pairRole": pair_role,
        "consent": dict(consent),
        "labels": [],
        "labelStatus": "unlabeled",
    }


def get_calibration(services: Any) -> CalibrationService:
    cached = getattr(services, "_jr_calibration", None)
    if cached is not None:
        return cached
    service = getattr(services, "eval", None)
    if service is None:
        raise JrError("EVAL_DATASET_NOT_RUNNABLE", details={"reason": "eval_not_configured"})
    calibration = CalibrationService(services, service.repo, services.eval_blobs)
    services._jr_calibration = calibration
    return calibration
