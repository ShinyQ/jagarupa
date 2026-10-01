"""016 T054: the sealed asset audit record copies the run trace id when the run has one."""

from __future__ import annotations

from tests.approval.conftest import aenv, approve  # noqa: F401 - fixture
from tests.conftest import TENANT_A

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"


async def _records(aenv, trace_id: str | None):  # noqa: F811
    seeded = await aenv.seed()
    run_key = (TENANT_A, seeded["runId"])
    aenv.env.runs.runs[run_key] = {**aenv.env.runs.runs[run_key], "traceId": trace_id}
    await approve(aenv, seeded)
    async with aenv.env.client_for(TENANT_A) as client:
        res = await client.get(f"/api/v1/approvals/{seeded['approvalId']}/audit-export")
    assert res.status_code == 200, res.text
    return res.json()["records"]


async def test_record_carries_run_trace_id(aenv):  # noqa: F811
    records = await _records(aenv, TRACE_ID)
    assert records and all(r["run"]["traceId"] == TRACE_ID for r in records)


async def test_record_without_trace_id_omits_it(aenv):  # noqa: F811
    records = await _records(aenv, None)
    assert records and all("traceId" not in r["run"] for r in records)
