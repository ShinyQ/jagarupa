"""Tenant context token verification (ES256 compact JWS signed by the api, research R3)."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlparse

import anyio
import jwt
from cryptography.hazmat.primitives.asymmetric import ec

logger = logging.getLogger(__name__)

ALGORITHM = "ES256"
TOKEN_TYPE = "jr-tct+jwt"
ISSUER = "jr-api"
AUDIENCE = "jr-mcp"
CALLER_CLASS = "workflow"
SKEW_SECONDS = 30
MAX_LIFETIME_SECONDS = 300
MAX_TOKEN_LENGTH = 2048
MIN_REFRESH_INTERVAL_SECONDS = 10.0

TENANT_RE = re.compile(r"^t-[a-z0-9-]{3,60}$")
RUN_RE = re.compile(r"^r-[0-9A-Za-z]{10,40}$")


class TokenError(Exception):
    """The token is missing, malformed, expired, foreign or not for this server."""


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    run_id: str
    jti: str


class SignerKeySource(Protocol):
    def load(self) -> dict[str, ec.EllipticCurvePublicKey]:
        """Return key version -> public key for the current and the previous version."""
        ...


def split_key_id(key_id: str) -> tuple[str, str]:
    """`https://<vault>/keys/<name>` -> (vault url, key name)."""
    parsed = urlparse(key_id)
    parts = [part for part in parsed.path.split("/") if part]
    if parsed.scheme != "https" or len(parts) < 2 or parts[0] != "keys":
        raise ValueError("MCP_SIGNER_KEY_ID must be https://<vault>/keys/<name>")
    return f"{parsed.scheme}://{parsed.netloc}", parts[1]


def public_key_from_jwk(key: Any) -> ec.EllipticCurvePublicKey:
    """Key Vault JsonWebKey (EC P-256) -> cryptography public key."""
    if str(getattr(key, "crv", "")) not in {"P-256", "KeyCurveName.p_256"}:
        raise ValueError("signer key must be EC P-256")
    x = int.from_bytes(key.x, "big")
    y = int.from_bytes(key.y, "big")
    return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()


class KeyVaultSignerKeySource:
    """Fetches the current and previous enabled versions of the signer key (get_key only)."""

    def __init__(self, key_id: str, credential: Any) -> None:
        from azure.keyvault.keys import KeyClient

        vault_url, self._name = split_key_id(key_id)
        self._client = KeyClient(vault_url=vault_url, credential=credential)

    def load(self) -> dict[str, ec.EllipticCurvePublicKey]:
        current = self._client.get_key(self._name)
        keys = {current.properties.version: public_key_from_jwk(current.key)}
        versions = sorted(
            (
                props
                for props in self._client.list_properties_of_key_versions(self._name)
                if props.enabled
                and props.version != current.properties.version
                and props.created_on is not None
            ),
            key=lambda props: props.created_on,
            reverse=True,
        )
        if versions:
            previous = self._client.get_key(self._name, versions[0].version)
            keys[previous.properties.version] = public_key_from_jwk(previous.key)
        return keys


class TokenVerifier:
    def __init__(
        self,
        key_id: str,
        source: SignerKeySource,
        *,
        clock: Callable[[], float] = time.monotonic,
        min_refresh_interval: float = MIN_REFRESH_INTERVAL_SECONDS,
    ) -> None:
        self._prefix = key_id.rstrip("/") + "/"
        self._source = source
        self._clock = clock
        self._min_refresh_interval = min_refresh_interval
        self._keys: dict[str, ec.EllipticCurvePublicKey] = {}
        self._refreshed_at: float | None = None
        self._lock = anyio.Lock()

    async def refresh(self) -> None:
        async with self._lock:
            now = self._clock()
            if (
                self._refreshed_at is not None
                and self._keys
                and now - self._refreshed_at < self._min_refresh_interval
            ):
                return
            self._refreshed_at = now
            try:
                self._keys = dict(await anyio.to_thread.run_sync(self._source.load))
            except Exception:  # noqa: BLE001 - keep the cached keys
                logger.exception("Signer key refresh failed; keeping the cached keys")

    def _version(self, kid: Any) -> str:
        if not isinstance(kid, str) or len(kid) > 200 or not kid.startswith(self._prefix):
            raise TokenError("foreign key id")
        version = kid[len(self._prefix) :]
        if not version or "/" in version:
            raise TokenError("foreign key id")
        return version

    async def _key(self, version: str) -> ec.EllipticCurvePublicKey:
        key = self._keys.get(version)
        if key is None:
            # One refresh on an unknown version (a rotation happened since the last load).
            await self.refresh()
            key = self._keys.get(version)
        if key is None:
            raise TokenError("unknown key version")
        return key

    async def verify(self, token: str) -> TenantContext:
        if not token or len(token) > MAX_TOKEN_LENGTH:
            raise TokenError("missing or oversized token")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise TokenError("malformed token") from exc
        if header.get("alg") != ALGORITHM or header.get("typ") != TOKEN_TYPE:
            raise TokenError("wrong algorithm or type")
        key = await self._key(self._version(header.get("kid")))
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=[ALGORITHM],
                audience=AUDIENCE,
                issuer=ISSUER,
                leeway=SKEW_SECONDS,
                options={"require": ["iss", "aud", "exp", "iat", "nbf", "jti"]},
            )
        except jwt.PyJWTError as exc:
            raise TokenError(type(exc).__name__) from exc
        return _check_claims(claims)


def _check_claims(claims: dict[str, Any]) -> TenantContext:
    if claims.get("aud") != AUDIENCE:
        raise TokenError("wrong audience")
    if claims.get("cls") != CALLER_CLASS:
        raise TokenError("wrong caller class")
    tenant_id = claims.get("tid")
    if not isinstance(tenant_id, str) or not TENANT_RE.fullmatch(tenant_id):
        raise TokenError("bad tenant claim")
    iat, exp = claims.get("iat"), claims.get("exp")
    if not isinstance(iat, int) or not isinstance(exp, int) or exp - iat > MAX_LIFETIME_SECONDS:
        raise TokenError("lifetime too long")
    run_id = claims.get("run", "")
    if run_id and (not isinstance(run_id, str) or not RUN_RE.fullmatch(run_id)):
        raise TokenError("bad run claim")
    jti = claims.get("jti")
    if not isinstance(jti, str) or not jti or len(jti) > 40:
        raise TokenError("bad jti claim")
    return TenantContext(tenant_id=tenant_id, run_id=run_id or "", jti=jti)
