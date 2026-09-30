"""013 post-provision extension step 70 (OPS_WORKBOOK_URL): no Azure access."""

from __future__ import annotations

import importlib.util
import json

import jsonschema
import pytest

from jrhooks import CONTRACTS_DIR, INFRA_DIR

STEP_FILE = INFRA_DIR / "hooks" / "postprovision.d" / "70-ops-workbook-url.py"
SCHEMA = json.loads((CONTRACTS_DIR / "postprovision-step.schema.json").read_text())
TENANT = "11111111-2222-3333-4444-555555555555"
SUB = "c0f8e8db-df85-4636-89a4-6f7f749a9791"
WB_ID = (
    f"/subscriptions/{SUB}/resourceGroups/RG-RnD-JagaRupa/providers/Microsoft.Insights/workbooks/"
    "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
)
URL = f"https://portal.azure.com/#@{TENANT}/resource{WB_ID}/workbook"


def _step():
    spec = importlib.util.spec_from_file_location("t_70_ops_workbook_url", STEP_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _valid(result: dict) -> None:
    assert not list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(result)), result
    assert result["step"] == "70_ops_workbook_url" and result["owner"] == "013-brand-health-dashboard"


class FakeResponse:
    def __init__(self, status: int):
        self.status_code = status


class Recorder:
    def __init__(self, status: int = 200):
        self.status = status
        self.calls: list[tuple[str, str]] = []

    def __call__(self, method, url, scope, **_):
        self.calls.append((method, url))
        return FakeResponse(self.status)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("AZURE_WORKBOOK_ID", "AZURE_TENANT_ID", "OPS_WORKBOOK_URL"):
        monkeypatch.delenv(key, raising=False)


def test_file_name_is_picked_up_by_the_runner():
    from jrhooks import postprovision

    assert STEP_FILE.name in {p.name for p in postprovision.EXTENSION_DIR.glob("[0-9][0-9]-*.py")}


def test_writes_url_when_missing():
    written: dict[str, str] = {}
    req = Recorder(200)
    res = _step().run({"AZURE_WORKBOOK_ID": WB_ID, "AZURE_TENANT_ID": TENANT}, request=req, env_set=written.__setitem__)
    _valid(res)
    assert res["status"] == "pass" and res["changes"] == 1
    assert written == {"OPS_WORKBOOK_URL": URL}
    assert req.calls == [("GET", f"https://management.azure.com{WB_ID}?api-version=2023-06-01")]


def test_idempotent_when_url_is_current():
    written: dict[str, str] = {}
    env = {"AZURE_WORKBOOK_ID": WB_ID, "AZURE_TENANT_ID": TENANT, "OPS_WORKBOOK_URL": URL}
    res = _step().run(env, request=Recorder(200), env_set=written.__setitem__)
    _valid(res)
    assert res["status"] == "pass" and res["changes"] == 0 and written == {}


def test_skip_without_workbook_id():
    res = _step().run({"AZURE_TENANT_ID": TENANT}, request=Recorder(200), env_set=lambda *_: None)
    _valid(res)
    assert res["status"] == "skip"


def test_fail_when_workbook_missing():
    written: dict[str, str] = {}
    res = _step().run(
        {"AZURE_WORKBOOK_ID": WB_ID, "AZURE_TENANT_ID": TENANT}, request=Recorder(404), env_set=written.__setitem__
    )
    _valid(res)
    assert res["status"] == "fail" and "404" in res["summary"] and written == {}


@pytest.mark.parametrize(
    "env",
    [
        {
            "AZURE_WORKBOOK_ID": "/subscriptions/x/resourceGroups/rg/providers/Microsoft.Web/sites/a",
            "AZURE_TENANT_ID": TENANT,
        },
        {"AZURE_WORKBOOK_ID": WB_ID, "AZURE_TENANT_ID": "not-a-tenant"},
    ],
)
def test_rejects_malformed_ids(env):
    req = Recorder(200)
    res = _step().run(env, request=req, env_set=lambda *_: None)
    _valid(res)
    assert res["status"] == "fail" and req.calls == []


def test_write_failure_is_a_warning():
    def boom(*_):
        raise RuntimeError("azd missing")

    res = _step().run({"AZURE_WORKBOOK_ID": WB_ID, "AZURE_TENANT_ID": TENANT}, request=Recorder(200), env_set=boom)
    _valid(res)
    assert res["status"] == "warn"
