"""FR-020: per-tenant blob prefixes, traversal rejected, SAS only after the tenant check."""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import parse_qs

import pytest
from azure.storage.blob import UserDelegationKey

from app.core.errors import JrError
from app.core.ids import utcnow
from app.tenancy.blob_paths import BlobLocation, assert_owned, issue_read_sas, resolve
from tests.conftest import TENANT_A, TENANT_B


class _KeyProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def get_user_delegation_key(self, key_start_time, key_expiry_time):
        self.calls += 1
        key = UserDelegationKey()
        key.signed_oid = "00000000-0000-0000-0000-000000000001"
        key.signed_tid = "00000000-0000-0000-0000-000000000002"
        key.signed_start = key_start_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        key.signed_expiry = key_expiry_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        key.signed_service = "b"
        key.signed_version = "2023-11-03"
        key.value = "c2VjcmV0LWtleS1mb3ItdGVzdHM="
        return key


def test_resolve_prefixes_tenant(env):
    loc = resolve(env.ctx(TENANT_A), "originals", "products/sambal.jpg")
    assert loc == BlobLocation("originals", f"{TENANT_A}/products/sambal.jpg")


@pytest.mark.parametrize(
    "relative", ["../t-umkm-bravo/x.jpg", "/abs.jpg", "a/../../b.jpg", "a//b.jpg", "", "a/./b"]
)
def test_traversal_rejected(env, relative):
    with pytest.raises(JrError):
        resolve(env.ctx(TENANT_A), "originals", relative)


def test_unknown_container_rejected(env):
    with pytest.raises(JrError):
        resolve(env.ctx(TENANT_A), "secrets", "x.jpg")


async def test_tenant_a_cannot_sign_tenant_b_blob(env):
    provider = _KeyProvider()
    foreign = resolve(env.ctx(TENANT_B), "originals", "x.jpg")
    with pytest.raises(JrError) as err:
        await issue_read_sas(
            env.ctx(TENANT_A), foreign, account_name="stjrdev", key_provider=provider
        )
    assert err.value.code == "NOT_FOUND"
    assert provider.calls == 0
    with pytest.raises(JrError):
        assert_owned(env.ctx(TENANT_A), BlobLocation("originals", f"{TENANT_A}/../{TENANT_B}/x"))


async def test_sas_is_read_only_and_short_lived(env):
    provider = _KeyProvider()
    loc = resolve(env.ctx(TENANT_A), "assets", "final/1.png")
    sas = await issue_read_sas(
        env.ctx(TENANT_A), loc, account_name="stjrdev", key_provider=provider, minutes=60
    )
    query = parse_qs(sas)
    assert query["sp"] == ["r"]
    assert query["sr"] == ["b"]
    from datetime import datetime

    expiry = datetime.strptime(query["se"][0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=utcnow().tzinfo)
    assert expiry - utcnow() <= timedelta(minutes=15, seconds=5)
