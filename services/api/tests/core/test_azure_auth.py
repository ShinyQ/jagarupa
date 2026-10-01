"""JR_AUTH_MODE (issue #30): `keys` is a dev-only exception; `identity` (default) is unchanged."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qs

import httpx
import pytest
from azure.identity.aio import DefaultAzureCredential
from pydantic import ValidationError

from app.core import azure_auth
from app.core.azure_auth import (
    ApiKey,
    KeysModeError,
    auth_headers,
    blob_credential,
    close_credential,
    cognitive_credential,
    key_for_endpoint,
    openai_auth,
    search_credential,
)
from app.images.providers.aoai import AoaiImagesProvider
from app.images.providers.bfl import BflProvider
from app.images.providers.mai import MaiProvider
from app.images.providers.registry import ProviderRegistry
from app.images.safety import ImageSafety
from app.library.storage import _CachedKeyProvider, sas_key_provider
from app.tenancy.blob_paths import SharedKeySigner, issue_read_sas, resolve
from tests.conftest import TENANT_A, make_settings
from tests.images.helpers import catalog

AI_KEY = "ai-secret-key-0001"
VISION_KEY = "vision-secret-key-0002"
SEARCH_KEY = "search-secret-key-0003"
STORAGE_KEY = "c3RvcmFnZS1hY2NvdW50LWtleS1mb3ItdGVzdHM="
FOUNDRY = "https://ai-jr-dev.cognitiveservices.azure.com"
VISION = "https://cv-jr-dev.cognitiveservices.azure.com"


def keys_settings(**overrides: Any):
    base: dict[str, Any] = {
        "JR_AUTH_MODE": "keys",
        "app_env": "development",
        "azure_ai_api_key": AI_KEY,
        "azure_vision_api_key": VISION_KEY,
        "azure_search_api_key": SEARCH_KEY,
        "azure_storage_account_key": STORAGE_KEY,
        "azure_openai_endpoint": FOUNDRY,
        "azure_vision_endpoint": VISION,
        "azure_storage_blob_endpoint": "https://stjrdev.blob.core.windows.net",
    }
    base.update(overrides)
    return make_settings(**base)


class FakeToken:
    def __init__(self) -> None:
        self.scopes: list[str] = []

    async def get_token(self, scope: str):
        self.scopes.append(scope)

        class _T:
            token = "entra-token"

        return _T()


# Settings ------------------------------------------------------------------------------------


def test_default_mode_is_identity():
    settings = make_settings()
    assert settings.jr_auth_mode == "identity"
    assert settings.keys_mode is False


def test_keys_mode_accepted_in_dev():
    assert keys_settings().keys_mode is True
    assert keys_settings(JR_AUTH_MODE=" KEYS ", app_env="local").jr_auth_mode == "keys"


@pytest.mark.parametrize("env", ["production", "prod", "staging"])
def test_keys_mode_refused_outside_dev(env):
    with pytest.raises(ValidationError):
        keys_settings(app_env=env)


def test_invalid_mode_refused():
    with pytest.raises(ValidationError):
        make_settings(JR_AUTH_MODE="sas")


def test_keys_not_in_settings_repr():
    text = repr(keys_settings())
    for secret in (AI_KEY, VISION_KEY, SEARCH_KEY, STORAGE_KEY):
        assert secret not in text


# Credential factory --------------------------------------------------------------------------


async def test_identity_mode_builds_entra_credentials():
    settings = make_settings()
    for credential in (
        cognitive_credential(settings, "ai"),
        cognitive_credential(settings, "vision"),
        search_credential(settings),
        blob_credential(settings),
    ):
        assert isinstance(credential, DefaultAzureCredential)
        await close_credential(credential)
    auth = openai_auth(settings)
    assert set(auth) == {"azure_ad_token_provider"}
    assert key_for_endpoint(settings, FOUNDRY) is None


async def test_keys_mode_builds_api_keys():
    settings = keys_settings()
    ai = cognitive_credential(settings, "ai")
    vision = cognitive_credential(settings, "vision")
    search = search_credential(settings)
    assert isinstance(ai, ApiKey) and ai.key == AI_KEY
    assert isinstance(vision, ApiKey) and vision.key == VISION_KEY
    assert isinstance(search, ApiKey) and search.key == SEARCH_KEY
    assert AI_KEY not in repr(ai)
    await ai.close()
    assert openai_auth(settings) == {"api_key": AI_KEY}
    assert blob_credential(settings) == {"account_name": "stjrdev", "account_key": STORAGE_KEY}
    await close_credential(blob_credential(settings))


@pytest.mark.parametrize(
    ("field", "build"),
    [
        ("azure_ai_api_key", lambda s: cognitive_credential(s, "ai")),
        ("azure_vision_api_key", lambda s: cognitive_credential(s, "vision")),
        ("azure_search_api_key", search_credential),
        ("azure_storage_account_key", blob_credential),
    ],
)
def test_missing_key_raises_without_value(field, build):
    settings = keys_settings(**{field: None})
    with pytest.raises(KeysModeError) as err:
        build(settings)
    message = str(err.value)
    assert field.upper() in message
    for secret in (AI_KEY, VISION_KEY, SEARCH_KEY, STORAGE_KEY):
        assert secret not in message


async def test_auth_headers_for_key_and_token():
    assert await auth_headers(ApiKey(AI_KEY)) == {
        "api-key": AI_KEY,
        "Ocp-Apim-Subscription-Key": AI_KEY,
    }
    fake = FakeToken()
    assert await auth_headers(fake) == {"Authorization": "Bearer entra-token"}
    assert fake.scopes == [azure_auth.COGNITIVE_SCOPE]


def test_key_for_endpoint_picks_account():
    settings = keys_settings()
    assert key_for_endpoint(settings, f"{VISION}/mai/v1") == VISION_KEY
    assert key_for_endpoint(settings, f"{FOUNDRY}/openai/v1") == AI_KEY
    assert key_for_endpoint(settings, "https://ai-jr-dev.services.ai.azure.com/x") == AI_KEY


# Blob SAS ------------------------------------------------------------------------------------


async def test_shared_key_sas_is_per_blob_read_only(env):
    signer = SharedKeySigner(STORAGE_KEY)
    assert STORAGE_KEY not in repr(signer)
    loc = resolve(env.ctx(TENANT_A), "originals", "products/sambal.jpg")
    sas = await issue_read_sas(env.ctx(TENANT_A), loc, account_name="stjrdev", key_provider=signer)
    query = parse_qs(sas)
    assert query["sp"] == ["r"]
    assert query["sr"] == ["b"]
    assert "sig" in query
    assert "skoid" not in query


def test_sas_key_provider_by_mode():
    assert isinstance(sas_key_provider(keys_settings(), object()), SharedKeySigner)
    assert isinstance(sas_key_provider(make_settings(), object()), _CachedKeyProvider)


# Image engines -------------------------------------------------------------------------------


async def _token() -> str:
    return "entra-token"


def _adapter(cls, kind: str, api_key: str | None, **extra: Any):
    cat = catalog()
    engine = next(e for e in cat.engines if cat.config(e).endpoint_kind == kind)
    kwargs: dict[str, Any] = {} if api_key is None else {"api_key": api_key}
    return cls(
        cat.capabilities(engine),
        endpoint=FOUNDRY,
        model="m",
        request_style=cat.config(engine).request_style,
        token=_token,
        timeout=5.0,
        **kwargs,
        **extra,
    )


async def test_bfl_headers_by_mode():
    keyed = await _adapter(BflProvider, "bfl", AI_KEY)._headers()
    assert keyed == {"api-key": AI_KEY, "Content-Type": "application/json"}
    bearer = await _adapter(BflProvider, "bfl", None)._headers()
    assert bearer == {"Authorization": "Bearer entra-token", "Content-Type": "application/json"}


@pytest.mark.parametrize(
    ("api_key", "expected"),
    [(VISION_KEY, {"api-key": VISION_KEY}), (None, {"authorization": "Bearer entra-token"})],
)
async def test_mai_headers_by_mode(api_key, expected):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": [{"b64_json": "aGk="}]})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = _adapter(MaiProvider, "mai", api_key, http=http)
    await adapter._post(f"{FOUNDRY}/mai/v1/images/generations", json={"prompt": "x"})
    headers = {k.lower(): v for k, v in seen[0].headers.items()}
    for name, value in expected.items():
        assert headers[name] == value
    if api_key:
        assert "authorization" not in headers
    else:
        assert "api-key" not in headers
    await http.aclose()


async def test_aoai_client_by_mode():
    keyed = _adapter(AoaiImagesProvider, "aoai", AI_KEY).client()
    assert keyed.api_key == AI_KEY
    assert keyed.default_headers["api-key"] == AI_KEY
    bearer = _adapter(AoaiImagesProvider, "aoai", None).client()
    assert "api-key" not in bearer.default_headers
    assert bearer.api_key != AI_KEY
    await keyed.close()
    await bearer.close()


class _Recorder:
    kwargs: list[dict[str, Any]] = []

    def __init__(self, caps, **kwargs: Any) -> None:
        _Recorder.kwargs.append(kwargs)
        self.engine_id = caps.engine_id

    async def close(self) -> None:
        return None


def _registry(**options: Any) -> ProviderRegistry:
    endpoints = {"mai-image-2.6-flash": VISION, "flux-2-pro": FOUNDRY}
    return ProviderRegistry(
        catalog(image_endpoints=json.dumps(endpoints)),
        ImageSafety(None, []),
        token=_token,
        adapters={k: _Recorder for k in ("aoai", "bfl", "mai")},
        **options,
    )


def test_registry_passes_keys_only_in_keys_mode():
    settings = keys_settings()
    _Recorder.kwargs = []
    registry = _registry(api_key_for=lambda ep: key_for_endpoint(settings, ep))
    registry.build("mai-image-2.6-flash")
    registry.build("flux-2-pro")
    assert [k["api_key"] for k in _Recorder.kwargs] == [VISION_KEY, AI_KEY]

    _Recorder.kwargs = []
    _registry().build("flux-2-pro")
    assert "api_key" not in _Recorder.kwargs[0]


# Campaign agents and playbook ----------------------------------------------------------------


def test_campaign_agents_use_openai_v1_with_key():
    from agent_framework_openai import OpenAIChatClient

    from app.campaign.agents import build_agents

    agents = build_agents(keys_settings(azure_ai_project_endpoint=""))
    client = agents.chat._client("chat")
    assert isinstance(client, OpenAIChatClient)
    assert str(client.client.base_url) == f"{FOUNDRY}/openai/v1/"


def test_playbook_off_in_keys_mode(caplog):
    from app.rules.playbook import build_ask_service, build_playbook

    settings = keys_settings(azure_search_endpoint="https://srch-jr-dev.search.windows.net")
    with caplog.at_level("WARNING"):
        assert build_playbook(settings, kb_client=object(), manifest_reader=object()) is None
    assert "JR_AUTH_MODE=keys" in caplog.text
    assert build_ask_service(settings, None, object(), None, agent=object()) is None


def test_playbook_unchanged_in_identity_mode():
    from app.rules.playbook import build_ask_service, build_playbook

    settings = make_settings()
    retriever = build_playbook(settings, kb_client=object(), manifest_reader=object())
    assert retriever is not None
    assert build_ask_service(settings, retriever, object(), None, agent=object()) is not None
