"""Idempotently seed the dev / hackathon email + password accounts (constitution v2.1.0, FR-005a).

Accounts:
- `seller@jagarupa.dev`: owner of `t-umkm-busari` (Bu Sari), full non-demo rights.
- `ops@jagarupa.dev`: platform operator, no seller tenant; add the printed user id to
  `PLATFORM_OPS_ALLOWLIST` (web and api) to open `/ops`.

Passwords come from `JR_SEED_PASSWORD_SELLER` / `JR_SEED_PASSWORD_OPS` when set. Otherwise the
current value of Key Vault secret `seed-password-seller` / `seed-password-ops` is reused. Without
either, an existing account keeps its hash (no silent reset, even when Key Vault is unreadable);
only a new account, or `--rotate`, gets a random 20 character password written to Key Vault.
When Key Vault is not reachable (no endpoint, or RBAC denied) the generated password is printed
once to stdout. Passwords are never
logged otherwise and never committed. Only the argon2id hash reaches Cosmos.

Usage: `uv run python -m scripts.seed_password_users [--no-keyvault] [--rotate]`
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from dataclasses import dataclass

from app.core.config import DEMO_TENANT_ID, get_settings
from app.services import Services
from app.tenancy.password import generate_password, password_user_id

VAULT_ENV = ("AZURE_KEY_VAULT_ENDPOINT", "AZURE_KEY_VAULT_NAME")


@dataclass(frozen=True)
class Account:
    key: str
    email: str
    display_name: str
    tenant_id: str | None
    env: str
    secret: str


ACCOUNTS = (
    Account(
        "seller",
        "seller@jagarupa.dev",
        "Bu Sari",
        DEMO_TENANT_ID,
        "JR_SEED_PASSWORD_SELLER",
        "seed-password-seller",
    ),
    Account(
        "ops",
        "ops@jagarupa.dev",
        "JagaRupa Ops",
        None,
        "JR_SEED_PASSWORD_OPS",
        "seed-password-ops",
    ),
)


def vault_url() -> str | None:
    endpoint = os.environ.get("AZURE_KEY_VAULT_ENDPOINT", "").strip()
    if endpoint:
        return endpoint.rstrip("/")
    name = os.environ.get("AZURE_KEY_VAULT_NAME", "").strip()
    return f"https://{name}.vault.azure.net" if name else None


class Vault:
    """Best-effort Key Vault access; every failure downgrades to "print once"."""

    def __init__(self, url: str | None) -> None:
        self.url = url
        self.client = None
        self.read_ok = False
        self.write_ok = False
        self.note = "no Key Vault configured" if not url else ""

    async def __aenter__(self) -> Vault:
        if self.url:
            from azure.identity.aio import DefaultAzureCredential
            from azure.keyvault.secrets.aio import SecretClient

            self._cred = DefaultAzureCredential()
            self.client = SecretClient(vault_url=self.url, credential=self._cred)
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self.client is not None:
            await self.client.close()
            await self._cred.close()

    async def get(self, name: str) -> str | None:
        if self.client is None:
            return None
        from azure.core.exceptions import HttpResponseError, ResourceNotFoundError

        try:
            secret = await self.client.get_secret(name)
            self.read_ok = True
            return secret.value
        except ResourceNotFoundError:
            self.read_ok = True
            return None
        except HttpResponseError as exc:
            self.note = f"Key Vault read denied ({exc.status_code})"
            return None
        except Exception as exc:  # noqa: BLE001 - unreachable vault means print once
            self.note = f"Key Vault unreachable ({type(exc).__name__})"
            return None

    async def put(self, name: str, value: str) -> bool:
        if self.client is None:
            return False
        try:
            await self.client.set_secret(
                name, value, content_type="text/plain", tags={"owner": "001-password-login"}
            )
            self.write_ok = True
            return True
        except Exception as exc:  # noqa: BLE001 - RBAC pending means print once
            status = getattr(exc, "status_code", None)
            self.note = f"Key Vault write denied ({status or type(exc).__name__})"
            return False


def build_services(settings) -> Services:
    """Only the Cosmos repositories seeding needs (no AI, Search or Blob settings required)."""
    from app.audit.repository import CosmosAuditRepository
    from app.core.caller_auth import EntraCallerVerifier
    from app.credits.repository import CosmosLedgerRepository
    from app.db.cosmos import CosmosDb
    from app.runs.repository import CosmosEventRepository, CosmosRunRepository
    from app.tenancy.repository import CosmosTenantRepository, CosmosUserRepository

    if not settings.azure_cosmos_endpoint:
        raise RuntimeError("AZURE_COSMOS_ENDPOINT is required (azd env get-values).")
    db = CosmosDb.connect(settings)
    return Services(
        settings=settings,
        tenants=CosmosTenantRepository(db["tenants"]),
        users=CosmosUserRepository(db["users"]),
        run_repo=CosmosRunRepository(db["runs"]),
        event_repo=CosmosEventRepository(db["events"]),
        ledger_repo=CosmosLedgerRepository(db["usage_ledger"]),
        audit_repo=CosmosAuditRepository(db["audit"]),
        caller_verifier=EntraCallerVerifier(settings),
        closer=db,
    )


async def seed(use_vault: bool, rotate: bool) -> int:
    settings = get_settings()
    services = build_services(settings)
    vault_target = vault_url() if use_vault else None
    try:
        # The seller account joins Bu Sari; make sure the tenant exists (idempotent).
        await services.tenancy.ensure_demo_tenant()
        async with Vault(vault_target) as vault:
            for account in ACCOUNTS:
                source = "env"
                password = os.environ.get(account.env, "").strip()
                if not password and not rotate:
                    password = (await vault.get(account.secret)) or ""
                    source = "keyvault"
                if not password and not rotate:
                    # No pinned or stored value (absent, or Key Vault unreadable): never reset a
                    # working account; keep its hash and only refresh tenant and membership.
                    found = await services.users.system_get(password_user_id(account.email))
                    if found is not None and found[0].password_hash:
                        await services.password_auth.ensure_membership(
                            email=account.email, tenant_id=account.tenant_id
                        )
                        print(
                            f"{account.email}: kept; userId={found[0].user_id} "
                            f"tenant={account.tenant_id or '-'} password[existing] -> unchanged "
                            f"({vault.note or 'no stored value'}; use --rotate to reset)"
                        )
                        continue
                if not password:
                    password = generate_password(20)
                    source = "generated"
                outcome = await services.password_auth.seed_user(
                    email=account.email,
                    password=password,
                    display_name=account.display_name,
                    tenant_id=account.tenant_id,
                )
                stored = source == "keyvault"
                if source != "keyvault":
                    stored = await vault.put(account.secret, password)
                state = "created" if outcome.created else "updated"
                where = (
                    f"Key Vault secret {account.secret}"
                    if stored
                    else f"not stored ({vault.note or 'Key Vault disabled'})"
                )
                print(
                    f"{account.email}: {state}; userId={outcome.user_id} "
                    f"tenant={outcome.tenant_id or '-'} password[{source}] -> {where}"
                )
                if not stored and source == "generated":
                    # Printed once so the operator can sign in; rerun with the env var to keep it.
                    print(f"  password for {account.email}: {password}")
            ops = next(a for a in ACCOUNTS if a.key == "ops")
            print(
                "PLATFORM_OPS_ALLOWLIST must include "
                f"{password_user_id(ops.email)} (web and api) for {ops.email}"
            )
    finally:
        await services.close()
    print("password users: seeded")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-keyvault", action="store_true", help="never read or write Key Vault")
    parser.add_argument(
        "--rotate", action="store_true", help="ignore stored Key Vault values and generate new ones"
    )
    args = parser.parse_args(argv)
    return asyncio.run(seed(use_vault=not args.no_keyvault, rotate=args.rotate))


if __name__ == "__main__":
    sys.exit(main())
