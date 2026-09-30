from __future__ import annotations

from tests.conftest import TENANT_A, wait_terminal


async def start_probe(env, client, engine="gpt-image-2", scene="meja-kayu-pagi", ratio="1:1", **kw):
    body = {
        "kind": "image_probe",
        "input": {"engineId": engine, "sceneId": scene, "ratio": ratio, **kw},
    }
    return await client.post("/api/v1/runs", json=body)


async def run_probe(env, client, tenant=TENANT_A, **kw) -> tuple[str, dict]:
    res = await start_probe(env, client, **kw)
    assert res.status_code == 202, res.text
    run_id = res.json()["runId"]
    return run_id, await wait_terminal(env, tenant, run_id)


def events_of(env, run_id: str) -> list[dict]:
    bucket = env.events.events.get(run_id, {})
    return [bucket[s] for s in sorted(bucket)]
