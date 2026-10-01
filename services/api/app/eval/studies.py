"""Blind preference study (feature 016 T076, US6, FR-051 to FR-057, research R9).

A study lives in `tenants` / `_platform` (`preference_study`, id `ps-<studyId>`) with 10 generative
golden briefs x 3 arms: JagaRupa (primary composed asset of a completed full eval run on the default
engine), raw (`eval_baseline` run kind, `gpt-image-2`, naive prompt) and Canva (operator upload).
Stimuli are normalized copies (square crop, fixed size, JPEG re-encode, no metadata) under
`platform/eval/studies/<studyId>/stimuli/`; originals keep their provenance.

Raters hold an invite token (32 random bytes, base64url) that is shown once; only its SHA-256 is
stored (`rater_invite`, id `ri-<raterId>`). Every invalid, expired, revoked or not-open token gets
the same `STUDY_LINK_INVALID`. Rater responses never carry the arm, the label, the engine or a blob
path; stimuli are 10 minute per-blob read links. Ratings are create-only
(`rt-<studyId>-<raterId>-<pairId>`). Results: Wilson 95% win rates per arm pair (ties excluded),
Bradley-Terry strengths and the looks-AI share per arm; fewer than 5 completed raters is
insufficient and never published.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import os
import random
import secrets
import string
import time
from collections import deque
from collections.abc import Callable, Iterable
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.db.errors import Conflict, PreconditionFailed
from app.eval import stats
from app.eval.config import study_config
from app.eval.context import EvalContext, platform_context
from app.eval.golden import GoldenSetRepository

if TYPE_CHECKING:
    from app.eval.repository import EvalRepository
    from app.services import Services

logger = logging.getLogger(__name__)

STUDY_PREFIX = "platform/eval/studies/"
ARMS = ("jagarupa", "raw", "canva")
PAIR_NAMES: dict[tuple[str, str], str] = {
    ("jagarupa", "raw"): "jagarupa_vs_raw",
    ("jagarupa", "canva"): "jagarupa_vs_canva",
    ("raw", "canva"): "raw_vs_canva",
}
LINK_MINUTES = 10
MAX_STIMULUS_BYTES = 10 * 1024 * 1024
STIMULUS_PX = 1080
STIMULUS_QUALITY = 85
DEFAULT_VALID_DAYS = 14
BASELINE_POLL_S = 2.0
BASELINE_DEADLINE_S = 600.0
QUEUE_RETRY_S = 10.0
QUEUE_RETRIES = 90
_ALPHABET = string.ascii_lowercase + string.digits
_MIME = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
_RUN_TERMINAL = frozenset({"succeeded", "failed", "blocked", "cancelled"})
_CHANNEL_LABELS = {
    "ig": "Instagram",
    "wa": "WhatsApp",
    "shopee": "Shopee",
    "tokopedia": "Tokopedia",
    "gofood": "GoFood",
    "grabfood": "GrabFood",
    "tiktok": "TikTok",
    "fb": "Facebook",
}


def rand(n: int) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token() -> str:
    """256-bit invite token; 43 base64url characters."""
    return secrets.token_urlsafe(32)


def study_doc_id(study_id: str) -> str:
    return f"ps-{study_id}"


def rating_id(study_id: str, rater_id: str, pair_id: str) -> str:
    return f"rt-{study_id}-{rater_id}-{pair_id}"


def check_study_path(relative: str) -> str:
    if not relative.startswith(STUDY_PREFIX) or ".." in relative.split("/"):
        raise JrError("NOT_FOUND")
    return relative


# Stimulus normalization (FR-052) ------------------------------------------------------------


def normalize_stimulus(
    data: bytes, size: int = STIMULUS_PX, quality: int = STIMULUS_QUALITY
) -> bytes:
    """Center square crop, resize, JPEG re-encode from raw pixels (no EXIF, XMP, IPTC, ICC or
    C2PA segments survive)."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(data)) as src:
            src.load()
            image = ImageOps.exif_transpose(src).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise JrError("VALIDATION_ERROR", details={"fields": {"file": "not an image"}}) from exc
    side = min(image.width, image.height)
    left = (image.width - side) // 2
    top = (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side)).resize(
        (size, size), Image.Resampling.LANCZOS
    )
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    out = io.BytesIO()
    clean.save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


def image_ext(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "bin"


# Pure statistics (FR-055) -------------------------------------------------------------------


def compute_results(
    ratings: Iterable[dict[str, Any]],
    stimulus_arms: dict[str, str],
    completed_raters: int,
    min_raters: int = 5,
    computed_at: str | None = None,
) -> dict[str, Any]:
    """Results block of `preference-study.v1` from rating docs. Ties are counted but excluded
    from win rates and Bradley-Terry."""
    counts = {name: {"wins": 0, "losses": 0, "ties": 0} for name in PAIR_NAMES.values()}
    bt_wins: dict[tuple[str, str], int] = {}
    looks: dict[str, list[str]] = {arm: [] for arm in ARMS}
    for rating in ratings:
        left = stimulus_arms.get(rating.get("left", ""))
        right = stimulus_arms.get(rating.get("right", ""))
        for answer in rating.get("looksAi") or []:
            arm = stimulus_arms.get(answer.get("stimulusId", ""))
            if arm:
                looks[arm].append(answer.get("answer", ""))
        if not left or not right or left == right:
            continue
        key = (left, right) if (left, right) in PAIR_NAMES else (right, left)
        if key not in PAIR_NAMES:
            continue
        bucket = counts[PAIR_NAMES[key]]
        choice = rating.get("choice")
        if choice == "tie":
            bucket["ties"] += 1
            continue
        winner = left if choice == "left" else right
        loser = right if winner == left else left
        bucket["wins" if winner == key[0] else "losses"] += 1
        bt_wins[(winner, loser)] = bt_wins.get((winner, loser), 0) + 1
    ab_tests = []
    for name, c in counts.items():
        rate, low, high = stats.wilson(c["wins"], c["wins"] + c["losses"])
        ab_tests.append(
            {
                "pair": name,
                **c,
                "winRate": _r(rate),
                "ciLow": _r(low),
                "ciHigh": _r(high),
            }
        )
    arms = [a for a in ARMS if any(a in k for k in bt_wins)]
    strengths = stats.bradley_terry(bt_wins, arms) if arms else {}
    ordered = sorted(ARMS, key=lambda a: -strengths.get(a, 0.0))
    bradley = [
        {"armId": arm, "strength": _r(strengths.get(arm, 0.0)) or 0.0, "rank": i + 1}
        for i, arm in enumerate(ordered)
    ]
    detect = [
        {
            "armId": arm,
            "looksAiShare": _r(
                stats.share(sum(1 for a in looks[arm] if a == "ai"), len(looks[arm]))
            ),
            "n": len(looks[arm]),
        }
        for arm in ARMS
    ]
    return {
        "raters": completed_raters,
        "abTests": ab_tests,
        "bradleyTerry": bradley,
        "detectability": detect,
        "sufficient": completed_raters >= min_raters,
        "computedAt": computed_at or iso(),
    }


def _r(value: float | None) -> float | None:
    return None if value is None else round(float(value), 4)


def rater_order(study_id: str, rater_id: str, pairs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Seeded per-rater pair order with a seeded side per pair (resumable, FR-054)."""
    ordered = list(pairs)
    random.Random(f"{study_id}:{rater_id}").shuffle(ordered)
    out = []
    for pair in ordered:
        flip = random.Random(f"{rater_id}:{pair['pairId']}").random() < 0.5
        left, right = (
            (pair["stimulusB"], pair["stimulusA"])
            if flip
            else (pair["stimulusA"], pair["stimulusB"])
        )
        out.append({"pairId": pair["pairId"], "left": left, "right": right})
    return out


class TokenRateLimiter:
    """In-process sliding window per token hash (the api runs exactly one replica)."""

    def __init__(
        self, limit: int = 60, window_s: float = 60.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window_s = window_s
        self.clock = clock
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str) -> None:
        now = self.clock()
        if len(self._hits) > 10_000:
            for k in [k for k, q in self._hits.items() if not q or now - q[-1] > self.window_s]:
                self._hits.pop(k, None)
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window_s:
            hits.popleft()
        if len(hits) >= self.limit:
            raise JrError("RATE_LIMITED")
        hits.append(now)


def public_app_url(settings: Any) -> str:
    raw = (
        getattr(settings, "public_app_url", "")
        or os.environ.get("NEXT_PUBLIC_APP_URL", "")
        or os.environ.get("PUBLIC_APP_URL", "")
        or "http://localhost:3000"
    )
    return raw.rstrip("/")


def naive_prompt(template: str, item: dict[str, Any], product: dict[str, Any]) -> str:
    """Raw-arm prompt (doc 20): what a seller would type without JagaRupa."""
    b = item["brief"]
    channels = list(b.get("channels") or [])
    first = channels[0] if channels else "ig_feed"
    channel = _CHANNEL_LABELS.get(first.split("_")[0], first.split("_")[0])
    occasion = (b.get("occasion") or "promo harian").replace("_", " ")
    pct, promo, normal = b.get("discountPct"), b.get("pricePromoIdr"), b.get("priceNormalIdr")
    price = promo or normal or product.get("priceIdr")
    idr = f"Rp{int(price):,}".replace(",", ".") if price else ""
    headline = f"Diskon {int(pct)}%! {idr}".strip() if pct else (idr or "Promo spesial")
    text = template.format(
        product=product.get("name") or item.get("productRef", "produk"),
        channel=channel,
        occasion=occasion,
        headline=headline,
    )
    return " ".join(text.split())[:600]


class StudyService:
    def __init__(
        self,
        services: Services,
        repo: EvalRepository,
        blobs: Any,
        golden: GoldenSetRepository | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.services = services
        self.settings = services.settings
        self.repo = repo
        self.blobs = blobs
        self.golden = golden or GoldenSetRepository()
        self.config = config or study_config()
        invite = self.config.get("invite") or {}
        self.limiter = TokenRateLimiter(int(invite.get("rateLimitPerMinute", 60)))
        self.min_raters = int(self.config.get("minRaters", 5))
        self._tasks: set[asyncio.Task[None]] = set()

    # JagaRupa arm reader (composed primary output of the eval tenant) -----------------------

    async def read_output(self, asset_ref: str) -> bytes:
        storage = getattr(self.services, "composer_storage", None)
        if storage is None:
            raise JrError("STUDY_SOURCE_INVALID", details={"reason": "storage"})
        ctx = await EvalContext.build(self.settings, self.services.tenants)
        prefix = f"assets/{ctx.tenant_id}/"
        if not asset_ref.startswith(prefix):
            raise JrError("STUDY_SOURCE_INVALID", details={"reason": "asset_ref"})
        return await storage.read(ctx, asset_ref[len(prefix) :])

    # Docs --------------------------------------------------------------------------------

    async def _get(self, study_id: str) -> dict[str, Any]:
        doc = await self.repo.get_platform_doc(study_doc_id(study_id))
        if doc is None or doc.get("type") != "preference_study":
            raise JrError("NOT_FOUND")
        return doc

    async def _mutate(
        self, study_id: str, change: Callable[[dict[str, Any]], Any]
    ) -> dict[str, Any]:
        for _ in range(5):
            doc = await self._get(study_id)
            etag = doc.pop("_etag", None)
            change(doc)
            try:
                await self.repo.replace_platform_doc(doc, etag)
            except PreconditionFailed:
                continue
            return doc
        raise JrError("STUDY_NOT_DRAFT", details={"reason": "concurrent_update"})

    async def _put_stimulus(self, study_id: str, data: bytes) -> tuple[str, str, str]:
        stimulus_id = f"s-{rand(10)}"
        normalized = normalize_stimulus(
            data, int((self.config.get("stimulus") or {}).get("longEdgePx", STIMULUS_PX))
        )
        path = check_study_path(f"{STUDY_PREFIX}{study_id}/stimuli/{stimulus_id}.jpg")
        await self.blobs.put(path, normalized, "image/jpeg")
        return stimulus_id, path, hashlib.sha256(normalized).hexdigest()

    async def _audit(self, user_id: str, action: str, study_id: str, after: dict[str, Any]) -> None:
        await self.services.audit.record(
            platform_context(user_id), action, target=f"study:{study_id}", after=after
        )

    # Operator operations -------------------------------------------------------------------

    async def create(self, title: str, source_eval_run_id: str, user_id: str) -> dict[str, Any]:
        run = await self.repo.get_run(source_eval_run_id)
        if run is None or run.suite != "full" or run.state not in ("complete", "partial"):
            raise JrError("STUDY_SOURCE_INVALID")
        golden = self.golden.load(run.datasetVersion)
        subset = golden.study_subset[:10]
        default = self.settings.image_model_default
        results = {
            r.briefId: r
            for r in await self.repo.list_results(source_eval_run_id)
            if r.engineRequested == default
        }
        missing = [
            b for b in subset if b not in results or not any(o.primary for o in results[b].outputs)
        ]
        if not subset or missing:
            raise JrError("STUDY_SOURCE_INVALID", details={"missing": missing})
        study_id = f"st-{utcnow().strftime('%Y%m%d')}-{rand(8)}"
        briefs = []
        for brief_id in subset:
            output = next(o for o in results[brief_id].outputs if o.primary)
            data = await self.read_output(output.assetRef)
            stimulus_id, path, digest = await self._put_stimulus(study_id, data)
            briefs.append(
                {
                    "briefId": brief_id,
                    "stimuli": [
                        {
                            "stimulusId": stimulus_id,
                            "armId": "jagarupa",
                            "blobPath": path,
                            "originalPath": output.assetRef[:300],
                            "sha256": digest,
                        }
                    ],
                }
            )
        arms = [
            {"armId": a["armId"], "label": str(a["label"])[:60]}
            for a in self.config.get("arms") or []
        ] or [{"armId": a, "label": a} for a in ARMS]
        now = iso()
        doc = {
            "id": study_doc_id(study_id),
            "type": "preference_study",
            "schemaVersion": "1.0",
            "studyId": study_id,
            "title": title.strip()[:80],
            "datasetVersion": run.datasetVersion,
            "sourceEvalRunId": source_eval_run_id,
            "state": "draft",
            "arms": arms,
            "briefs": briefs,
            "pairs": [],
            "minRaters": self.min_raters,
            "results": None,
            "createdBy": user_id[:80],
            "createdAt": now,
        }
        await self.repo.create_platform_doc(doc)
        await self._audit(
            user_id,
            "eval.study_created",
            study_id,
            {"studyId": study_id, "sourceEvalRunId": source_eval_run_id},
        )
        return doc

    async def list(self) -> list[dict[str, Any]]:
        docs = await self.repo.list_platform_docs("preference_study", limit=100)
        out = []
        for doc in docs:
            invites = await self._invites(doc["studyId"])
            completed = sum(1 for i in invites if i.get("completedAt"))
            results = doc.get("results") or {}
            out.append(
                {
                    "studyId": doc["studyId"],
                    "title": doc["title"],
                    "state": doc["state"],
                    "raters": len([i for i in invites if not i.get("revoked")]),
                    "completedRaters": completed,
                    "sufficient": bool(results.get("sufficient"))
                    if doc["state"] == "closed"
                    else completed >= int(doc.get("minRaters", self.min_raters)),
                }
            )
        return out

    async def _invites(self, study_id: str) -> list[dict[str, Any]]:
        return await self.repo.list_platform_docs("rater_invite", {"studyId": study_id}, limit=100)

    async def view(self, study_id: str) -> dict[str, Any]:
        doc = await self._get(study_id)
        body = {k: v for k, v in doc.items() if not k.startswith("_") and k != "tenantId"}
        for brief in body["briefs"]:
            for stimulus in brief["stimuli"]:
                stimulus["url"] = await self.link(stimulus["blobPath"])
        body["invites"] = [
            {
                "raterId": i["raterId"],
                "expiresAt": i["expiresAt"],
                "revoked": bool(i.get("revoked")),
                "segment": i.get("segment"),
                "progress": i.get("progress") or {"rated": 0, "total": len(doc["pairs"])},
                "completedAt": i.get("completedAt"),
            }
            for i in await self._invites(study_id)
        ]
        return body

    async def link(self, blob_path: str) -> str | None:
        read_link = getattr(self.blobs, "read_link", None)
        if read_link is None:
            return None
        try:
            return await read_link(check_study_path(blob_path), LINK_MINUTES)
        except JrError:
            return None

    async def upload_canva(self, study_id: str, brief_id: str, data: bytes) -> dict[str, Any]:
        max_bytes = int((self.config.get("stimulus") or {}).get("maxBytes", MAX_STIMULUS_BYTES))
        if len(data) > max_bytes:
            raise JrError("STIMULUS_TOO_LARGE")
        doc = await self._get(study_id)
        if doc["state"] != "draft":
            raise JrError("STUDY_NOT_DRAFT")
        if brief_id not in {b["briefId"] for b in doc["briefs"]}:
            raise JrError("NOT_FOUND")
        original = check_study_path(
            f"{STUDY_PREFIX}{study_id}/canva/{brief_id}-{rand(6)}.{image_ext(data)}"
        )
        stimulus_id, path, digest = await self._put_stimulus(study_id, data)
        await self.blobs.put(original, data, _MIME.get(image_ext(data), "application/octet-stream"))
        stimulus = {
            "stimulusId": stimulus_id,
            "armId": "canva",
            "blobPath": path,
            "originalPath": original,
            "sha256": digest,
        }
        await self._mutate(study_id, lambda d: _set_stimulus(d, brief_id, stimulus))
        return {"studyId": study_id, "briefId": brief_id, "stimulusId": stimulus_id}

    async def attach_raw(self, study_id: str, brief_id: str, data: bytes, original: str) -> None:
        """Called by the `eval_baseline` kind with the raw generation bytes (FR-051, FR-057)."""
        stimulus_id, path, digest = await self._put_stimulus(study_id, data)
        stimulus = {
            "stimulusId": stimulus_id,
            "armId": "raw",
            "blobPath": path,
            "originalPath": original[:300],
            "sha256": digest,
        }

        def change(doc: dict[str, Any]) -> None:
            if doc["state"] != "draft":
                raise JrError("STUDY_NOT_DRAFT")
            _set_stimulus(doc, brief_id, stimulus)

        await self._mutate(study_id, change)

    async def start_baseline(self, study_id: str, user_id: str) -> dict[str, Any]:
        doc = await self._get(study_id)
        if doc["state"] != "draft":
            raise JrError("STUDY_NOT_DRAFT")
        golden = self.golden.load(doc["datasetVersion"])
        template = str((self.config.get("baseline") or {}).get("promptTemplate", ""))
        todo: list[tuple[str, str]] = []
        for brief in doc["briefs"]:
            if any(s["armId"] == "raw" for s in brief["stimuli"]):
                continue
            marker_id = f"sb-{study_id}-{brief['briefId']}"
            marker = await self.repo.get_platform_doc(marker_id)
            if marker is not None and marker.get("state") != "failed":
                continue  # generated at most once per brief per study (FR-057)
            item = golden.brief(brief["briefId"])
            product = golden.products.get(item.get("productRef", "")) or {}
            body = {
                "id": marker_id,
                "type": "study_baseline",
                "studyId": study_id,
                "briefId": brief["briefId"],
                "state": "pending",
                "runId": None,
            }
            try:
                if marker is None:
                    await self.repo.create_platform_doc(body)
                else:
                    await self.repo.replace_platform_doc(
                        {**body, "createdAt": marker.get("createdAt")}, marker.get("_etag")
                    )
            except (Conflict, PreconditionFailed):
                continue
            todo.append((brief["briefId"], naive_prompt(template, item, product)))
        if todo:
            task = asyncio.create_task(self._baseline(study_id, todo))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        return {"studyId": study_id, "started": len(todo)}

    async def _baseline(self, study_id: str, todo: list[tuple[str, str]]) -> None:
        sleep = self.services.sleep
        try:
            ctx = await EvalContext.build(self.settings, self.services.tenants, "eval-baseline")
        except JrError:
            logger.warning("eval tenant missing; baseline for %s not started", study_id)
            for brief_id, _ in todo:
                await self._marker(study_id, brief_id, "failed", None)
            return
        for brief_id, prompt in todo:
            run_id = None
            state = "failed"
            try:
                accepted = None
                for _ in range(QUEUE_RETRIES):
                    try:
                        accepted = await self.services.runs.start(
                            ctx,
                            "eval_baseline",
                            {"studyId": study_id, "briefId": brief_id, "prompt": prompt},
                        )
                        break
                    except JrError as exc:
                        if exc.code != "QUEUE_FULL":
                            raise
                        await sleep(QUEUE_RETRY_S)
                if accepted is None:
                    raise JrError("QUEUE_FULL")
                run_id = accepted.runId
                await self._marker(study_id, brief_id, "running", run_id)
                waited = 0.0
                while waited < BASELINE_DEADLINE_S:
                    run = await self.services.runs.get(ctx, run_id)
                    if run.state in _RUN_TERMINAL:
                        state = "done" if run.state == "succeeded" else "failed"
                        break
                    await sleep(BASELINE_POLL_S)
                    waited += BASELINE_POLL_S
            except Exception:  # noqa: BLE001 - one brief failing never stops the rest
                logger.exception("baseline for %s %s failed", study_id, brief_id)
            await self._marker(study_id, brief_id, state, run_id)

    async def _marker(self, study_id: str, brief_id: str, state: str, run_id: str | None) -> None:
        marker = await self.repo.get_platform_doc(f"sb-{study_id}-{brief_id}")
        if marker is None:
            return
        marker.pop("_etag", None)
        await self.repo.upsert_platform_doc({**marker, "state": state, "runId": run_id})

    async def drain(self) -> None:
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def open(self, study_id: str, user_id: str) -> dict[str, Any]:
        def change(doc: dict[str, Any]) -> None:
            if doc["state"] != "draft":
                raise JrError("STUDY_NOT_DRAFT")
            pairs = []
            for brief in doc["briefs"]:
                by_arm = {s["armId"]: s["stimulusId"] for s in brief["stimuli"]}
                if "jagarupa" not in by_arm or "raw" not in by_arm:
                    raise JrError("STUDY_INCOMPLETE", details={"briefId": brief["briefId"]})
                for a, b in PAIR_NAMES:
                    if a in by_arm and b in by_arm:
                        first, second = (a, b) if secrets.randbelow(2) else (b, a)
                        pairs.append(
                            {
                                "pairId": f"pr-{rand(8)}",
                                "briefId": brief["briefId"],
                                "stimulusA": by_arm[first],
                                "stimulusB": by_arm[second],
                            }
                        )
            doc["pairs"] = pairs
            doc["state"] = "open"

        doc = await self._mutate(study_id, change)
        await self._audit(
            user_id,
            "eval.study_opened",
            study_id,
            {"studyId": study_id, "pairs": len(doc["pairs"])},
        )
        return {"studyId": study_id, "state": "open"}

    async def close(self, study_id: str, user_id: str) -> dict[str, Any]:
        doc = await self._get(study_id)
        if doc["state"] != "open":
            raise JrError("VALIDATION_ERROR", details={"fields": {"state": doc["state"]}})
        results = await self.results(doc)

        def change(d: dict[str, Any]) -> None:
            if d["state"] != "open":
                raise JrError("VALIDATION_ERROR", details={"fields": {"state": d["state"]}})
            d["state"] = "closed"
            d["results"] = results

        await self._mutate(study_id, change)
        await self._audit(
            user_id,
            "eval.study_closed",
            study_id,
            {"studyId": study_id, "raters": results["raters"], "sufficient": results["sufficient"]},
        )
        return {"studyId": study_id, "state": "closed", "results": results}

    async def results(self, doc: dict[str, Any]) -> dict[str, Any]:
        study_id = doc["studyId"]
        arms = {s["stimulusId"]: s["armId"] for b in doc["briefs"] for s in b["stimuli"]}
        ratings = await self.repo.list_platform_docs("rating", {"studyId": study_id}, limit=1000)
        invites = await self._invites(study_id)
        completed = sum(1 for i in invites if i.get("completedAt"))
        return compute_results(ratings, arms, completed, int(doc.get("minRaters", self.min_raters)))

    async def issue_invites(
        self, study_id: str, count: int, valid_days: int | None, user_id: str
    ) -> dict[str, Any]:
        doc = await self._get(study_id)
        if doc["state"] == "closed":
            raise JrError("VALIDATION_ERROR", details={"fields": {"state": "closed"}})
        existing = await self._invites(study_id)
        cap = int(self.config.get("maxRaters", 30))
        if len(existing) >= cap:
            raise JrError("VALIDATION_ERROR", details={"fields": {"count": "max raters"}})
        count = max(1, min(int(count), cap - len(existing)))
        days = int(valid_days or (self.config.get("invite") or {}).get("validDays", 14))
        expires = iso(utcnow() + timedelta(days=max(1, min(days, 30))))
        base = public_app_url(self.settings)
        issued = []
        for _ in range(count):
            token = new_token()
            rater_id = f"r-{rand(8)}"
            await self.repo.create_platform_doc(
                {
                    "id": f"ri-{rater_id}",
                    "type": "rater_invite",
                    "schemaVersion": "1.0",
                    "studyId": study_id,
                    "raterId": rater_id,
                    "tokenHash": token_hash(token),
                    "expiresAt": expires,
                    "revoked": False,
                    "segment": None,
                    "progress": {"rated": 0, "total": len(doc["pairs"])},
                    "completedAt": None,
                }
            )
            issued.append(
                {"raterId": rater_id, "link": f"{base}/rate/{token}", "expiresAt": expires}
            )
        await self._audit(
            user_id, "eval.invite_issued", study_id, {"studyId": study_id, "count": len(issued)}
        )
        return {"invites": issued}

    async def revoke(self, study_id: str, rater_id: str, user_id: str) -> dict[str, Any]:
        invite = await self.repo.get_platform_doc(f"ri-{rater_id}")
        if invite is None or invite.get("studyId") != study_id:
            raise JrError("NOT_FOUND")
        etag = invite.pop("_etag", None)
        invite["revoked"] = True
        await self.repo.replace_platform_doc(invite, etag)
        await self._audit(user_id, "eval.invite_revoked", study_id, {"studyId": study_id})
        return {"raterId": rater_id, "revoked": True}

    # Rater operations (token only, no tenant) -------------------------------------------------

    def throttle(self, token: str) -> None:
        self.limiter.check(token_hash(token or ""))

    async def _resolve(self, token: str) -> tuple[dict[str, Any], dict[str, Any]]:
        """Invite and open study for a token; every failure is the same STUDY_LINK_INVALID."""
        invalid = JrError("STUDY_LINK_INVALID")
        if not token or len(token) != 43:
            raise invalid
        found = await self.repo.list_platform_docs(
            "rater_invite", {"tokenHash": token_hash(token)}, limit=2
        )
        if len(found) != 1:
            raise invalid
        invite = found[0]
        if invite.get("revoked") or (invite.get("expiresAt") or "") <= iso():
            raise invalid
        study = await self.repo.get_platform_doc(study_doc_id(invite.get("studyId", "")))
        if (
            study is None
            or study.get("type") != "preference_study"
            or study.get("studyId") != invite.get("studyId")
            or study.get("state") != "open"
        ):
            raise invalid
        return invite, study

    async def _ratings(self, study_id: str, rater_id: str) -> list[dict[str, Any]]:
        return await self.repo.list_platform_docs(
            "rating", {"studyId": study_id, "raterId": rater_id}, limit=100
        )

    async def session(self, token: str) -> dict[str, Any]:
        invite, study = await self._resolve(token)
        return await self._session_view(invite, study)

    async def _session_view(self, invite: dict[str, Any], study: dict[str, Any]) -> dict[str, Any]:
        order = rater_order(study["studyId"], invite["raterId"], study["pairs"])
        rated = {r["pairId"]: r for r in await self._ratings(study["studyId"], invite["raterId"])}
        seen = {s for r in rated.values() for s in (r.get("left"), r.get("right"))}
        total = len(order)
        pending = next((p for p in order if p["pairId"] not in rated), None)
        paths = {s["stimulusId"]: s["blobPath"] for b in study["briefs"] for s in b["stimuli"]}
        pair = None
        if pending is not None:
            left_url = await self.link(paths[pending["left"]])
            right_url = await self.link(paths[pending["right"]])
            if not left_url or not right_url:
                raise JrError("STUDY_LINK_INVALID")
            pair = {
                "pairId": pending["pairId"],
                "left": {"stimulusId": pending["left"], "url": left_url},
                "right": {"stimulusId": pending["right"], "url": right_url},
                "askLooksAi": [s for s in (pending["left"], pending["right"]) if s not in seen],
            }
        return {
            "studyTitle": study["title"],
            "progress": {"rated": min(len(rated), total), "total": total},
            "done": pending is None,
            "pair": pair,
        }

    async def rate(self, token: str, body: dict[str, Any]) -> dict[str, Any]:
        invite, study = await self._resolve(token)
        study_id, rater_id = study["studyId"], invite["raterId"]
        shown = {p["pairId"]: p for p in rater_order(study_id, rater_id, study["pairs"])}.get(
            body["pairId"]
        )
        if shown is None:
            raise JrError("VALIDATION_ERROR", details={"fields": {"pairId": "unknown pair"}})
        allowed = {shown["left"], shown["right"]}
        looks = [
            {"stimulusId": a["stimulusId"], "answer": a["answer"]}
            for a in body.get("looksAi") or []
        ]
        if any(a["stimulusId"] not in allowed for a in looks) or len(
            {a["stimulusId"] for a in looks}
        ) != len(looks):
            raise JrError("VALIDATION_ERROR", details={"fields": {"looksAi": "unknown stimulus"}})
        try:
            await self.repo.create_platform_doc(
                {
                    "id": rating_id(study_id, rater_id, shown["pairId"]),
                    "type": "rating",
                    "schemaVersion": "1.0",
                    "studyId": study_id,
                    "raterId": rater_id,
                    "pairId": shown["pairId"],
                    "left": shown["left"],
                    "right": shown["right"],
                    "choice": body["choice"],
                    "looksAi": looks,
                    "at": iso(),
                }
            )
        except Conflict as exc:
            raise JrError("RATING_DUPLICATE") from exc
        view = await self._session_view(invite, study)
        await self._progress(invite, view, body.get("segment"))
        return view

    async def _progress(
        self, invite: dict[str, Any], view: dict[str, Any], segment: str | None
    ) -> None:
        for _ in range(3):
            current = await self.repo.get_platform_doc(invite["id"])
            if current is None:
                return
            etag = current.pop("_etag", None)
            current["progress"] = view["progress"]
            if segment and not current.get("segment"):
                current["segment"] = segment
            if view["done"] and not current.get("completedAt"):
                current["completedAt"] = iso()
            try:
                await self.repo.replace_platform_doc(current, etag)
                return
            except PreconditionFailed:
                continue


def _set_stimulus(doc: dict[str, Any], brief_id: str, stimulus: dict[str, Any]) -> None:
    if doc["state"] != "draft":
        raise JrError("STUDY_NOT_DRAFT")
    for brief in doc["briefs"]:
        if brief["briefId"] == brief_id:
            brief["stimuli"] = [s for s in brief["stimuli"] if s["armId"] != stimulus["armId"]]
            brief["stimuli"].append(stimulus)
            return
    raise JrError("NOT_FOUND")


def get_studies(services: Any) -> StudyService:
    """Study service over the eval repository and platform blobs (lazily built once)."""
    cached = getattr(services, "_jr_studies", None)
    if cached is not None:
        return cached
    service = getattr(services, "eval", None)
    if service is None:
        raise JrError("EVAL_DATASET_NOT_RUNNABLE", details={"reason": "eval_not_configured"})
    studies = StudyService(services, service.repo, services.eval_blobs, service.golden)
    services._jr_studies = studies
    return studies
