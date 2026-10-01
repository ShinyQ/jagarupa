"""001 FR-005a post-provision step 63 (seed password users): no Azure access."""

from __future__ import annotations

import importlib.util
import json
import subprocess

import jsonschema
import pytest

from jrhooks import CONTRACTS_DIR, INFRA_DIR

STEP_FILE = INFRA_DIR / "hooks" / "postprovision.d" / "63-seed-password-users.py"
SCHEMA = json.loads((CONTRACTS_DIR / "postprovision-step.schema.json").read_text())
SELLER = "seller@jagarupa.dev: created; userId=u-x tenant=t-umkm-busari password[generated]"
OPS = "ops@jagarupa.dev: created; userId=u-y tenant=- password[generated]"


def _step():
    spec = importlib.util.spec_from_file_location("t_63_seed_password_users", STEP_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _valid(result: dict) -> None:
    assert not list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(result)), result
    assert result["step"] == "63_seed_password_users"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("JR_PASSWORD_LOGIN_ENABLED", "AZURE_ENV_NAME", "AZURE_COSMOS_ENDPOINT"):
        monkeypatch.delenv(key, raising=False)


def _fake_run(stdout: str, code: int = 0, stderr: str = ""):
    def run(*_args, **_kwargs):
        return subprocess.CompletedProcess([], code, stdout=stdout, stderr=stderr)

    return run


def test_file_name_is_picked_up_by_the_runner():
    from jrhooks import postprovision

    assert STEP_FILE.name in {p.name for p in postprovision.EXTENSION_DIR.glob("[0-9][0-9]-*.py")}


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({}, True),
        ({"AZURE_ENV_NAME": "dev"}, True),
        ({"AZURE_ENV_NAME": "pilot"}, False),
        ({"AZURE_ENV_NAME": "pilot", "JR_PASSWORD_LOGIN_ENABLED": "true"}, True),
        ({"AZURE_ENV_NAME": "dev", "JR_PASSWORD_LOGIN_ENABLED": "false"}, False),
    ],
)
def test_enabled_follows_flag_then_env_name(env, expected):
    assert _step().enabled(env) is expected


def test_skips_when_password_login_is_off():
    result = _step().run({"AZURE_ENV_NAME": "pilot", "AZURE_COSMOS_ENDPOINT": "https://x"})
    _valid(result)
    assert result["status"] == "skip"


def test_pass_when_passwords_are_in_key_vault(monkeypatch):
    step = _step()
    out = f"{SELLER} -> Key Vault secret seed-password-seller\n{OPS} -> Key Vault secret seed-password-ops\n"
    monkeypatch.setattr(step.subprocess, "run", _fake_run(out))
    result = step.run({"AZURE_COSMOS_ENDPOINT": "https://cosmos-jr-dev"})
    _valid(result)
    assert result["status"] == "pass"
    assert "seller@jagarupa.dev" in result["summary"]


def test_warn_never_forwards_a_printed_password(monkeypatch):
    step = _step()
    out = (
        f"{SELLER} -> not stored (Key Vault write denied (403))\n"
        "  password for seller@jagarupa.dev: Sup3r-Secret-Value\n"
        f"{OPS} -> not stored (Key Vault write denied (403))\n"
        "  password for ops@jagarupa.dev: An0ther-Secret-Value\n"
    )
    monkeypatch.setattr(step.subprocess, "run", _fake_run(out))
    result = step.run({"AZURE_COSMOS_ENDPOINT": "https://cosmos-jr-dev"})
    _valid(result)
    assert result["status"] == "warn"
    assert "Secret-Value" not in json.dumps(result)


def test_fail_reports_missing_cosmos_role(monkeypatch):
    step = _step()
    monkeypatch.setattr(step.subprocess, "run", _fake_run("", 1, "Forbidden (403)"))
    result = step.run({"AZURE_COSMOS_ENDPOINT": "https://cosmos-jr-dev"})
    _valid(result)
    assert result["status"] == "fail"
    assert result["missingRole"] == "Cosmos DB Built-in Data Contributor"


def test_pass_reports_kept_passwords(monkeypatch):
    step = _step()
    out = (
        "seller@jagarupa.dev: kept; userId=u-x tenant=t-umkm-busari password[existing] -> unchanged "
        "(Key Vault read denied (403); use --rotate to reset)\n"
    )
    monkeypatch.setattr(step.subprocess, "run", _fake_run(out))
    result = step.run({"AZURE_COSMOS_ENDPOINT": "https://cosmos-jr-dev"})
    _valid(result)
    assert result["status"] == "pass"
    assert "kept" in result["summary"]
