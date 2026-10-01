"""016 T073: rater invites and blinding. Unknown, malformed, expired, revoked, wrong-study and
not-open tokens get the same `STUDY_LINK_INVALID`; session responses never carry the arm, its
label, the engine or a blob path; duplicate ratings are `RATING_DUPLICATE`; more than the per
token limit is `RATE_LIMITED`; only SHA-256 token hashes are stored."""

from __future__ import annotations

import io
import json
from typing import Any

import httpx
import pytest
from PIL import Image

from app.eval.studies import TokenRateLimiter, get_studies, study_doc_id, token_hash
from tests.conftest import USER_B, build_env, make_settings
from tests.doubles import FakeCallerVerifier
from tests.eval.doubles import MemEvalBlobs, eval_stores

OPS = {"X-JR-Platform-Ops": "1"}
EVAL = "t-jr-eval"


class LinkBlobs(MemEvalBlobs):
    """Platform blob double with per-blob read links (no Azure)."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    async def read_link(self, relative: str, minutes: int = 10) -> str:
        from app.eval.blobs import check_platform_path

        self.links.append(check_platform_path(relative))
        return f"https://blob.test/assets/{relative}?se={minutes}m&sig=x"


def png(color: tuple[int, int, int], size: tuple[int, int] = (300, 200)) -> bytes:
    out = io.BytesIO()
    image = Image.new("RGB", size, color)
    image.save(out, "PNG", pnginfo=None)
    return out.getvalue()


def jpeg_with_exif() -> bytes:
    out = io.BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"  # Make
    exif[0x0131] = "Canva"  # Software
    Image.new("RGB", (400, 300), (200, 30, 30)).save(out, "JPEG", exif=exif)
    return out.getvalue()


async def study_env(**settings: Any):
    platform, results, log = eval_stores(EVAL)
    blobs = LinkBlobs()
    env = await build_env(
        make_settings(platform_ops_allowlist=USER_B, **settings),
        eval_platform_store=platform,
        eval_results_store=results,
        eval_blobs=blobs,
    )
    return env, blobs, log


async def open_study(env: Any, briefs: tuple[str, ...] = ("GB-01", "GB-02")) -> str:
    """Draft study with JagaRupa, raw and Canva stimuli, opened for rating."""
    studies = get_studies(env.services)
    study_id = "st-20261001-test0001"
    jr = []
    for i, brief in enumerate(briefs):
        sid, path, digest = await studies._put_stimulus(study_id, png((10 * i, 120, 200)))
        jr.append(
            {
                "briefId": brief,
                "stimuli": [
                    {
                        "stimulusId": sid,
                        "armId": "jagarupa",
                        "blobPath": path,
                        "originalPath": f"assets/{EVAL}/composed/{brief}.png",
                        "sha256": digest,
                    }
                ],
            }
        )
    await studies.repo.create_platform_doc(
        {
            "id": study_doc_id(study_id),
            "type": "preference_study",
            "schemaVersion": "1.0",
            "studyId": study_id,
            "title": "Studi uji",
            "datasetVersion": "v1",
            "sourceEvalRunId": "20261001-0200-full-abc123",
            "state": "draft",
            "arms": [
                {"armId": "jagarupa", "label": "JagaRupa"},
                {"armId": "raw", "label": "raw-gpt-image-2"},
                {"armId": "canva", "label": "Canva"},
            ],
            "briefs": jr,
            "pairs": [],
            "minRaters": 5,
            "results": None,
            "createdBy": USER_B,
        }
    )
    for brief in briefs:
        raw = png((250, 250, 10))
        await studies.attach_raw(
            study_id, brief, raw, f"platform/eval/studies/{study_id}/raw/x.png"
        )
    async with env.client_for(None, USER_B, extra=OPS) as ops:
        res = await ops.put(
            f"/api/v1/ops/studies/{study_id}/canva/{briefs[0]}",
            files={"file": ("canva-export-final.jpg", jpeg_with_exif(), "image/jpeg")},
        )
        assert res.status_code == 200, res.text
        res = await ops.post(f"/api/v1/ops/studies/{study_id}/open")
        assert res.status_code == 200, res.text
    return study_id


async def issue(env: Any, study_id: str, count: int = 1) -> list[dict[str, Any]]:
    async with env.client_for(None, USER_B, extra=OPS) as ops:
        res = await ops.post(f"/api/v1/ops/studies/{study_id}/invites", json={"count": count})
    assert res.status_code == 201, res.text
    return res.json()["invites"]


def token_of(invite: dict[str, Any]) -> str:
    return invite["link"].rsplit("/", 1)[1]


def rater_client(env: Any, token: str | None, auth: bool = True) -> httpx.AsyncClient:
    """The web tier's rater call: caller token plus the study token, no session headers."""
    headers = {"X-JR-Study-Token": token} if token is not None else {}
    if auth:
        headers["Authorization"] = f"Bearer {FakeCallerVerifier.TOKEN}"
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=env.app), base_url="http://api", headers=headers
    )


@pytest.fixture
async def senv():
    env, blobs, log = await study_env()
    yield env, blobs, log
    await env.services.runs.shutdown()


async def test_invalid_tokens_share_one_response(senv):
    env, _, _ = senv
    study_id = await open_study(env)
    good, expired, revoked = (token_of(i) for i in await issue(env, study_id, 3))
    repo = get_studies(env.services).repo
    invites = await repo.list_platform_docs("rater_invite", {"studyId": study_id})
    by_hash = {i["tokenHash"]: i for i in invites}
    doc = by_hash[token_hash(expired)]
    doc.pop("_etag", None)
    await repo.upsert_platform_doc({**doc, "expiresAt": "2020-01-01T00:00:00Z"})
    rater = by_hash[token_hash(revoked)]["raterId"]
    async with env.client_for(None, USER_B, extra=OPS) as ops:
        res = await ops.post(f"/api/v1/ops/studies/{study_id}/invites/{rater}/revoke")
        assert res.status_code == 200
    # A token of another (draft, not open) study.
    other = await get_studies(env.services).repo.get_platform_doc(study_doc_id(study_id))
    other.pop("_etag", None)
    await repo.create_platform_doc(
        {**other, "id": "ps-st-other0001", "studyId": "st-other0001", "state": "draft"}
    )
    await repo.upsert_platform_doc(
        {
            **by_hash[token_hash(good)],
            "id": "ri-r-zzzzzzzz",
            "raterId": "r-zzzzzzzz",
            "studyId": "st-other0001",
            "tokenHash": token_hash("w" * 43),
        }
    )
    bodies = []
    for token in (None, "short", "x" * 43, expired, revoked, "w" * 43):
        async with rater_client(env, token) as client:
            res = await client.get("/api/v1/study/session")
        assert res.status_code == 404, (token, res.text)
        body = res.json()["error"]
        bodies.append((body["code"], body["message"], body.get("details")))
    assert len(set(map(json.dumps, bodies))) == 1
    assert bodies[0][0] == "STUDY_LINK_INVALID"
    async with rater_client(env, good) as client:
        assert (await client.get("/api/v1/study/session")).status_code == 200
    # Closing the study invalidates every link with the same answer.
    async with env.client_for(None, USER_B, extra=OPS) as ops:
        assert (await ops.post(f"/api/v1/ops/studies/{study_id}/close")).status_code == 200
    async with rater_client(env, good) as client:
        res = await client.get("/api/v1/study/session")
    assert res.status_code == 404 and res.json()["error"]["code"] == "STUDY_LINK_INVALID"


async def test_session_is_blind_and_ratings_are_create_only(senv):
    env, blobs, _ = senv
    study_id = await open_study(env)
    (invite,) = await issue(env, study_id)
    token = token_of(invite)
    async with rater_client(env, token) as client:
        res = await client.get("/api/v1/study/session")
        assert res.status_code == 200
        session = res.json()
        text = res.text
        for leaked in ("armId", "label", "jagarupa", "raw", "canva", "gpt-image", "engine"):
            assert leaked not in text.replace(session["studyTitle"], ""), leaked
        assert "platform/eval" not in text.split("https://blob.test/assets/")[0]
        pair = session["pair"]
        assert set(pair) == {"pairId", "left", "right", "askLooksAi"}
        assert set(pair["left"]) == {"stimulusId", "url"}
        assert sorted(pair["askLooksAi"]) == sorted(
            [pair["left"]["stimulusId"], pair["right"]["stimulusId"]]
        )
        body = {
            "pairId": pair["pairId"],
            "choice": "left",
            "looksAi": [{"stimulusId": pair["left"]["stimulusId"], "answer": "ai"}],
            "segment": "umkm_seller",
        }
        first = await client.post("/api/v1/study/ratings", json=body)
        assert first.status_code == 201, first.text
        assert first.json()["progress"]["rated"] == 1
        again = await client.post("/api/v1/study/ratings", json=body)
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "RATING_DUPLICATE"
        unknown = await client.post(
            "/api/v1/study/ratings",
            json={**body, "looksAi": [{"stimulusId": "s-0000000000", "answer": "ai"}]},
        )
        assert unknown.status_code in (409, 422)
    assert all(link.startswith("platform/eval/studies/") for link in blobs.links)
    repo = get_studies(env.services).repo
    invite_doc = (await repo.list_platform_docs("rater_invite", {"studyId": study_id}))[0]
    assert invite_doc["tokenHash"] == token_hash(token)
    assert invite_doc["segment"] == "umkm_seller"
    stored = repr(repo.platform.docs)
    assert token not in stored


async def test_stimuli_are_normalized_without_metadata(senv):
    env, blobs, _ = senv
    study_id = await open_study(env)
    study = await get_studies(env.services).repo.get_platform_doc(study_doc_id(study_id))
    canva = next(s for b in study["briefs"] for s in b["stimuli"] if s["armId"] == "canva")
    data = blobs.blobs[canva["blobPath"]]
    with Image.open(io.BytesIO(data)) as image:
        assert image.format == "JPEG"
        assert image.size == (1080, 1080)
        assert not image.getexif()
        assert "exif" not in image.info and "xmp" not in image.info
    assert b"SecretCam" not in data and b"Canva" not in data
    assert "canva-export" not in canva["blobPath"]
    # The stored original keeps its provenance.
    assert b"SecretCam" in blobs.blobs[canva["originalPath"]]


async def test_rate_limit_per_token(senv):
    env, _, _ = senv
    study_id = await open_study(env)
    token = token_of((await issue(env, study_id))[0])
    get_studies(env.services).limiter = TokenRateLimiter(limit=3)
    async with rater_client(env, token) as client:
        codes = [(await client.get("/api/v1/study/session")).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    async with rater_client(env, "y" * 43) as other:
        res = await other.get("/api/v1/study/session")
    assert res.json()["error"]["code"] == "STUDY_LINK_INVALID"


async def test_study_routes_need_the_web_caller_token(senv):
    env, _, _ = senv
    study_id = await open_study(env)
    token = token_of((await issue(env, study_id))[0])
    async with rater_client(env, token, auth=False) as client:
        res = await client.get("/api/v1/study/session")
    assert res.status_code == 401


async def test_open_requires_raw_and_jagarupa_arms(senv):
    env, _, _ = senv
    studies = get_studies(env.services)
    await studies.repo.create_platform_doc(
        {
            "id": "ps-st-incomplete1",
            "type": "preference_study",
            "studyId": "st-incomplete1",
            "title": "x",
            "datasetVersion": "v1",
            "sourceEvalRunId": "x",
            "state": "draft",
            "arms": [],
            "briefs": [{"briefId": "GB-01", "stimuli": []}],
            "pairs": [],
            "minRaters": 5,
            "results": None,
        }
    )
    async with env.client_for(None, USER_B, extra=OPS) as ops:
        res = await ops.post("/api/v1/ops/studies/st-incomplete1/open")
        assert res.json()["error"]["code"] == "STUDY_INCOMPLETE"
        big = b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 10)
        res = await ops.put(
            "/api/v1/ops/studies/st-incomplete1/canva/GB-01",
            files={"file": ("a.jpg", big, "image/jpeg")},
        )
        assert res.status_code == 413
        assert res.json()["error"]["code"] == "STIMULUS_TOO_LARGE"


class GenerationReader:
    """Campaign storage double: reads raw generations from the image blob double."""

    def __init__(self, env_ref: list[Any]) -> None:
        self.env_ref = env_ref

    async def read_generation(self, ctx, ref: dict[str, str]) -> bytes:
        from app.tenancy.blob_paths import BlobLocation, assert_owned

        assert_owned(ctx, BlobLocation(ref["container"], ref["blob"]))
        return self.env_ref[0].services.images.blobs.blobs[(ref["container"], ref["blob"])]


async def test_eval_baseline_kind_is_server_only_and_feeds_the_raw_arm():
    from app.eval.context import EvalContext
    from app.eval.seed import EvalTenantSeeder
    from tests.conftest import TENANT_A, USER_A, wait_terminal

    platform, results, _ = eval_stores(EVAL)
    blobs = LinkBlobs()
    holder: list[Any] = []
    env = await build_env(
        make_settings(platform_ops_allowlist=USER_B),
        eval_platform_store=platform,
        eval_results_store=results,
        eval_blobs=blobs,
        campaign_storage=GenerationReader(holder),
    )
    holder.append(env)
    try:
        body = {"studyId": "st-20261001-test0001", "briefId": "GB-01", "prompt": "Foto promosi x"}
        async with env.client_for(TENANT_A, USER_A) as seller:
            res = await seller.post("/api/v1/runs", json={"kind": "eval_baseline", "input": body})
        assert res.status_code == 422
        studies = get_studies(env.services)
        await EvalTenantSeeder(env.services, studies.repo, blobs).ensure_tenant()
        study_id = "st-20261001-test0001"
        doc = {
            "id": study_doc_id(study_id),
            "type": "preference_study",
            "studyId": study_id,
            "title": "x",
            "datasetVersion": "v1",
            "sourceEvalRunId": "x",
            "state": "draft",
            "arms": [],
            "briefs": [{"briefId": "GB-01", "stimuli": []}],
            "pairs": [],
            "minRaters": 5,
            "results": None,
        }
        await studies.repo.create_platform_doc(doc)
        ctx = await EvalContext.build(env.services.settings, env.services.tenants)
        accepted = await env.services.runs.start(ctx, "eval_baseline", body)
        run = await wait_terminal(env, EVAL, accepted.runId, timeout=10)
        assert run["state"] == "succeeded", run
        study = await studies.repo.get_platform_doc(study_doc_id(study_id))
        raw = [s for b in study["briefs"] for s in b["stimuli"] if s["armId"] == "raw"]
        assert len(raw) == 1
        assert raw[0]["originalPath"] == f"platform/eval/studies/{study_id}/raw/GB-01.png"
        assert raw[0]["originalPath"] in blobs.blobs and raw[0]["blobPath"] in blobs.blobs
        assert run["image"]["requestedEngine"] == "gpt-image-2"
    finally:
        await env.services.runs.shutdown()


async def test_stored_docs_match_the_contracts(senv):
    from pathlib import Path

    from jsonschema import Draft202012Validator, FormatChecker

    env, _, _ = senv
    study_id = await open_study(env)
    token = token_of((await issue(env, study_id))[0])
    async with rater_client(env, token) as client:
        pair = (await client.get("/api/v1/study/session")).json()["pair"]
        await client.post(
            "/api/v1/study/ratings",
            json={"pairId": pair["pairId"], "choice": "tie", "looksAi": []},
        )
    async with env.client_for(None, USER_B, extra=OPS) as ops:
        closed = await ops.post(f"/api/v1/ops/studies/{study_id}/close")
    assert closed.json()["results"]["sufficient"] is False
    root = Path(__file__).resolve().parents[4] / "contracts" / "eval"
    docs = get_studies(env.services).repo.platform.docs
    by_type = {"preference_study": [], "rater_invite": [], "rating": []}
    for doc, _ in docs.values():
        if doc.get("type") in by_type:
            by_type[doc["type"]].append(doc)
    allowed_extra = {"rater_invite": {"updatedAt"}, "rating": {"createdAt", "updatedAt"}}
    for doc_type, items in by_type.items():
        name = doc_type.replace("_", "-")
        schema = json.loads((root / f"{name}.v1.schema.json").read_text("utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        assert items, doc_type
        for doc in items:
            body = {k: v for k, v in doc.items() if k not in allowed_extra.get(doc_type, set())}
            validator.validate(body)
