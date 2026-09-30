"""Tenant context token (feature 011, FR-010, FR-012, contracts/campaign-library/
tenant-context-token.v1.schema.json).

The api signs a short-lived ES256 compact JWS with the non-exportable Key Vault key
`mcp-tenant-context-signer` for a `TenantContext` it already holds (a campaign run); the MCP
server verifies it and takes the tenant only from it; the api re-verifies it on the internal tool
route. Tokens live in api memory only (cached per tenant and run until 60 s before expiry) and
are never sent to the browser or to a model.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

import jwt

from app.core.errors import JrError

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

ISSUER = "jr-api"
AUDIENCE = "jr-mcp"
TOKEN_TYPE = "jr-tct+jwt"
CALLER_CLASS = "workflow"
MAX_LIFETIME = 300
SKEW_SECONDS = 30


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


class Signer(Protocol):
    async def key_id(self) -> str:
        """Key id including the version (the `kid` header)."""

    async def sign(self, digest: bytes) -> bytes:
        """Raw ES256 signature (r || s, 64 bytes) of a SHA-256 digest."""


class KeyVaultSigner:
    """Signs with `CryptographyClient.sign(ES256)` through the api's managed identity. The key
    version is resolved once per hour so rotation is picked up without a restart."""

    VERSION_TTL = 3600.0

    def __init__(self, key_id: str, credential: Any = None) -> None:
        if not key_id:
            raise RuntimeError("MCP_SIGNER_KEY_ID is not configured")
        self._key_id = key_id.rstrip("/")
        self._credential = credential
        self._versioned: str | None = None
        self._crypto: Any = None
        self._resolved_at = 0.0
        self._lock = asyncio.Lock()

    def _cred(self) -> Any:
        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        return self._credential

    async def key_id(self) -> str:
        async with self._lock:
            if self._versioned and time.monotonic() - self._resolved_at < self.VERSION_TTL:
                return self._versioned
            from azure.keyvault.keys.aio import KeyClient
            from azure.keyvault.keys.crypto.aio import CryptographyClient

            vault, _, name = self._key_id.partition("/keys/")
            name = name.split("/")[0]
            async with KeyClient(vault_url=vault, credential=self._cred()) as client:
                key = await client.get_key(name)
            self._versioned = str(key.id)
            if self._crypto is not None:
                await self._crypto.close()
            self._crypto = CryptographyClient(self._versioned, credential=self._cred())
            self._resolved_at = time.monotonic()
            return self._versioned

    async def sign(self, digest: bytes) -> bytes:
        from azure.keyvault.keys.crypto import SignatureAlgorithm

        await self.key_id()
        result = await self._crypto.sign(SignatureAlgorithm.es256, digest)
        return bytes(result.signature)

    async def close(self) -> None:
        if self._crypto is not None:
            await self._crypto.close()
        if self._credential is not None and hasattr(self._credential, "close"):
            await self._credential.close()


@dataclass
class _Cached:
    token: str
    exp: int


class TenantTokenIssuer:
    def __init__(
        self,
        signer: Signer,
        *,
        lifetime: int = MAX_LIFETIME,
        refresh_before: int = 60,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.signer = signer
        self.lifetime = max(30, min(int(lifetime), MAX_LIFETIME))
        self.refresh_before = refresh_before
        self.clock = clock
        self._cache: dict[tuple[str, str], _Cached] = {}
        self.signed = 0

    async def token(self, ctx: TenantContext, run_id: str | None = None) -> str:
        from app.tenancy.context import TenantContext

        if not isinstance(ctx, TenantContext):
            raise TypeError("tenant context tokens are issued only for a TenantContext")
        now = int(self.clock())
        key = (ctx.tenant_id, run_id or "")
        cached = self._cache.get(key)
        if cached is not None and cached.exp - self.refresh_before > now:
            return cached.token
        header = {"alg": "ES256", "kid": await self.signer.key_id(), "typ": TOKEN_TYPE}
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "cls": CALLER_CLASS,
            "tid": ctx.tenant_id,
            "iat": now,
            "nbf": now,
            "exp": now + self.lifetime,
            "jti": uuid.uuid4().hex,
        }
        if run_id:
            claims["run"] = run_id
        signing_input = (
            b64url(json.dumps(header, separators=(",", ":")).encode())
            + "."
            + b64url(json.dumps(claims, separators=(",", ":")).encode())
        )
        signature = await self.signer.sign(hashlib.sha256(signing_input.encode("ascii")).digest())
        token = f"{signing_input}.{b64url(signature)}"
        self._cache = {k: v for k, v in self._cache.items() if v.exp > now}
        self._cache[key] = _Cached(token=token, exp=claims["exp"])
        self.signed += 1
        return token


class PublicKeys(Protocol):
    async def get(self, kid: str) -> Any:
        """Public key object for a versioned key id, or None when unknown."""


class KeyVaultPublicKeys:
    """Fetches the JWK of a key version by `kid` (current and previous versions accepted);
    only kids under the configured versionless key id are trusted."""

    def __init__(self, key_id: str, credential: Any = None) -> None:
        self._prefix = key_id.rstrip("/") + "/"
        self._credential = credential
        self._keys: dict[str, Any] = {}

    async def get(self, kid: str) -> Any:
        if not kid.startswith(self._prefix):
            return None
        if kid in self._keys:
            return self._keys[kid]
        from azure.core.exceptions import ResourceNotFoundError
        from azure.keyvault.keys.aio import KeyClient

        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        vault, _, rest = kid.partition("/keys/")
        name, _, version = rest.partition("/")
        try:
            async with KeyClient(vault_url=vault, credential=self._credential) as client:
                key = await client.get_key(name, version or None)
        except ResourceNotFoundError:
            return None
        jwk = {
            "kty": "EC",
            "crv": "P-256",
            "x": b64url(bytes(key.key.x)),
            "y": b64url(bytes(key.key.y)),
        }
        public = jwt.algorithms.ECAlgorithm.from_jwk(json.dumps(jwk))
        # Keep the two most recent versions (rotation window).
        if len(self._keys) >= 2:
            self._keys.pop(next(iter(self._keys)))
        self._keys[kid] = public
        return public


@dataclass(frozen=True)
class VerifiedToken:
    tenant_id: str
    run_id: str | None
    jti: str


async def verify_token(token: str, keys: PublicKeys, *, now: float | None = None) -> VerifiedToken:
    """Raise `TENANT_CONTEXT_INVALID` unless the token is a valid workflow token."""
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "ES256" or header.get("typ") != TOKEN_TYPE:
            raise ValueError("bad header")
        public = await keys.get(str(header.get("kid") or ""))
        if public is None:
            raise ValueError("unknown kid")
        options: dict[str, Any] = {"require": ["exp", "iat", "nbf", "iss", "aud"]}
        if now is not None:
            options["verify_exp"] = False
            options["verify_nbf"] = False
            options["verify_iat"] = False
        claims = jwt.decode(
            token,
            public,
            algorithms=["ES256"],
            audience=AUDIENCE,
            issuer=ISSUER,
            leeway=SKEW_SECONDS,
            options=options,
        )
        if now is not None:
            if claims["nbf"] - SKEW_SECONDS > now or claims["exp"] + SKEW_SECONDS < now:
                raise ValueError("expired or not yet valid")
        if claims.get("cls") != CALLER_CLASS:
            raise ValueError("wrong class")
        if int(claims["exp"]) - int(claims["iat"]) > MAX_LIFETIME:
            raise ValueError("lifetime too long")
        tid = str(claims.get("tid") or "")
        from app.core.caller_auth import TENANT_ID_RE

        if not TENANT_ID_RE.match(tid):
            raise ValueError("bad tenant")
    except JrError:
        raise
    except Exception as exc:  # noqa: BLE001 - any failure is an invalid token
        logger.info("tenant context token rejected: %s", type(exc).__name__)
        raise JrError("TENANT_CONTEXT_INVALID") from exc
    return VerifiedToken(tenant_id=tid, run_id=claims.get("run"), jti=str(claims.get("jti", "")))
