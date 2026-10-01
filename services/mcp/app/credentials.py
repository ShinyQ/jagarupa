"""The one credential factory of the MCP server.

Every Azure call of the MCP server is Entra ID with id-jr-mcp: the caller token for the api
(`API_AUDIENCE`) and Key Vault (tenant connection keys, signer public key). `JR_AUTH_MODE=keys`
(dev-only exception, constitution XI v2.2.0, issue #30) changes nothing here: the keys-mode vault
`kv-jr-{env}-{token5}-k` grants id-jr-mcp an access policy, so the same credential works, and the
MCP server never holds an account key.
"""

from __future__ import annotations

from typing import Any


def azure_credential(client_id: str = "") -> Any:
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential(managed_identity_client_id=client_id or None)
