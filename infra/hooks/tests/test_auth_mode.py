"""JR_AUTH_MODE=keys in the hooks (dev-only exception, constitution XI v2.2.0, issue #30)."""

from __future__ import annotations

import pytest

from jrhooks import azure, context
from jrhooks import preprovision as pre


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    azure._keys.clear()
    monkeypatch.setattr(azure, "token", lambda scope: f"tok-{scope}")
    calls: list[tuple[str, ...]] = []

    def fake_az(*args, **_):
        calls.append(args)
        return f"key-of-{args[args.index('-n') + 1] if '-n' in args else args[args.index('--service-name') + 1]}"

    monkeypatch.setattr(azure, "az", fake_az)
    yield calls
    azure._keys.clear()


def test_identity_mode_uses_bearer_tokens(monkeypatch):
    monkeypatch.delenv("JR_AUTH_MODE", raising=False)
    url = "https://srch-jr-dev-abc.search.windows.net/indexes"
    assert azure.auth_headers(url, azure.SEARCH_SCOPE) == {"Authorization": f"Bearer tok-{azure.SEARCH_SCOPE}"}
    assert azure.keys_env({"AZURE_AI_ACCOUNT_NAME": "ai-jr-eus2-abc"}) == {}


def test_keys_mode_headers_and_cache(monkeypatch, _clean):
    monkeypatch.setenv("JR_AUTH_MODE", "keys")
    search = azure.auth_headers("https://srch-jr-dev-abc.search.windows.net/x", azure.SEARCH_SCOPE)
    assert search == {"api-key": "key-of-srch-jr-dev-abc"}
    cog_url = "https://ai-jr-eus2-abc.cognitiveservices.azure.com/contentsafety/text/blocklists/x"
    cog = azure.auth_headers(cog_url, azure.COGNITIVE_SCOPE)
    assert cog == {"api-key": "key-of-ai-jr-eus2-abc", "Ocp-Apim-Subscription-Key": "key-of-ai-jr-eus2-abc"}
    azure.auth_headers(cog_url, azure.COGNITIVE_SCOPE)
    assert len(_clean) == 2  # keys are fetched once per account
    # Key Vault, ARM and Storage stay Entra ID even in keys mode.
    vault = azure.auth_headers("https://kv-jr-dev-abc-k.vault.azure.net/secrets/x", "https://vault.azure.net/.default")
    assert vault["Authorization"].startswith("Bearer ")


def test_keys_env_is_process_only(monkeypatch):
    monkeypatch.setenv("JR_AUTH_MODE", "keys")
    env = azure.keys_env(
        {
            "AZURE_AI_ACCOUNT_NAME": "ai-jr-eus2-abc",
            "AZURE_VISION_ACCOUNT_NAME": "ai-jr-eus-abc",
            "AZURE_SEARCH_NAME": "srch-jr-dev-abc",
            "AZURE_STORAGE_ACCOUNT_NAME": "stjrdevabc",
        }
    )
    assert env == {
        "JR_AUTH_MODE": "keys",
        "AZURE_AI_API_KEY": "key-of-ai-jr-eus2-abc",
        "AZURE_VISION_API_KEY": "key-of-ai-jr-eus-abc",
        "AZURE_SEARCH_API_KEY": "key-of-srch-jr-dev-abc",
        "AZURE_STORAGE_ACCOUNT_KEY": "key-of-stjrdevabc",
    }


def test_context_keys_mode_only_in_dev():
    assert context.Context({"JR_AUTH_MODE": "keys", "AZURE_ENV_NAME": "dev"}).keys_mode
    assert not context.Context({"JR_AUTH_MODE": "keys", "AZURE_ENV_NAME": "pilot"}).keys_mode
    assert not context.Context({"AZURE_ENV_NAME": "dev"}).keys_mode


def test_preflight_auth_mode_check():
    assert pre.check_auth_mode(context.Context({"AZURE_ENV_NAME": "dev"})).status == "pass"
    keys = pre.check_auth_mode(context.Context({"JR_AUTH_MODE": "keys", "AZURE_ENV_NAME": "dev"}))
    assert keys.status == "warn" and "issue #30" in keys.detail
    other = pre.check_auth_mode(context.Context({"JR_AUTH_MODE": "keys", "AZURE_ENV_NAME": "pilot"}))
    assert other.status == "fail"


def test_vault_preference(monkeypatch):
    monkeypatch.setattr(pre, "az", lambda *a, **k: ["kv-jr-dev-abcde", "kv-jr-dev-abcde-k"])
    assert pre._vault_name(keys_mode=True) == "kv-jr-dev-abcde-k"
    assert pre._vault_name(keys_mode=False) == "kv-jr-dev-abcde"


def test_vectorizer_key_only_in_keys_mode(monkeypatch):
    def params_of(body):
        return body["vectorSearch"]["vectorizers"][0]["azureOpenAIParameters"]

    vectorizer = {"kind": "azureOpenAI", "azureOpenAIParameters": {"deploymentId": "embed"}}
    body = {"vectorSearch": {"vectorizers": [vectorizer]}}
    monkeypatch.delenv("JR_AUTH_MODE", raising=False)
    assert "apiKey" not in params_of(azure.with_vectorizer_key(body, "ai-jr-eus2-abc"))
    monkeypatch.setenv("JR_AUTH_MODE", "keys")
    assert params_of(azure.with_vectorizer_key(body, "ai-jr-eus2-abc"))["apiKey"] == "key-of-ai-jr-eus2-abc"
