# Role matrix (dev)

Role ids from `docs/deployment/04-identity-rbac-config-secrets.md`. Names `guid(scope, principalId, roleId)`; managed identities use `principalType: ServicePrincipal`. Resolved per spec FR-025 and research R6.

| # | Principal | Role | Scope |
|---|---|---|---|
| A1 | id-jr-api | Cognitive Services OpenAI User | ai-jr-eus2-* |
| A2 | id-jr-api | Cognitive Services User | ai-jr-eus2-* (Content Safety, Prompt Shields) |
| A3 | id-jr-api | Cognitive Services OpenAI User | ai-jr-eus-* |
| A4 | id-jr-api | Cognitive Services User | ai-jr-eus-* (Vision, image-mai) |
| A5 | id-jr-api | Foundry User | proj-jr-dev |
| A6 | id-jr-api | Search Index Data Contributor | srch-jr-* |
| A7 | id-jr-api | Search Index Data Reader | srch-jr-* |
| A8 | id-jr-api | Cosmos DB Built-in Data Contributor (SQL role) | /dbs/jr |
| A9 | id-jr-api | Storage Blob Data Contributor | stjr* |
| A10 | id-jr-api | Storage Blob Delegator | stjr* |
| A11 | id-jr-api | Key Vault Secrets User | secret mcp-api-key |
| A12 | id-jr-api | AcrPull | crjr* |
| A13 (015, optional) | id-jr-api | Cognitive Services Speech User | spch-jr-* (only with `JR_DEPLOY_SPEECH_DEDICATED=true`) |
| M1 | id-jr-mcp | Storage Blob Data Contributor | container assets |
| M2 | id-jr-mcp | Storage Blob Data Reader | containers library, cutouts |
| M3 | id-jr-mcp | Storage Blob Delegator | stjr* |
| M4 | id-jr-mcp | Search Index Data Contributor | srch-jr-* |
| M5 | id-jr-mcp | Cosmos DB Built-in Data Contributor (SQL role) | /dbs/jr |
| M6 | id-jr-mcp | Key Vault Secrets User | secret mcp-api-key |
| M7 | id-jr-mcp | AcrPull | crjr* |
| W1 | id-jr-web | AcrPull | crjr* |
| W2 | id-jr-web | Key Vault Secrets User | secret auth-session-secret |
| S1 | Search system identity | Storage Blob Data Reader | container playbooks |
| S2 | Search system identity | Cognitive Services OpenAI User | ai-jr-eus2-* |
| S3 | Search system identity | Cognitive Services User | ai-jr-eus2-* |
| P1 | Project system identity | Search Index Data Reader | srch-jr-* |
| P2 | Project system identity | Foundry User | ai-jr-eus2-* |
| D1..D8 | Operator (`AZURE_PRINCIPAL_ID`) and pipeline (`JR_CI_PRINCIPAL_ID`), each | Search Service Contributor; Search Index Data Contributor; Foundry Project Manager (ai-jr-eus2-*); Cognitive Services Contributor (ai-jr-eus2-*, blocklist items); OpenAI User + Cognitive Services User (both AI accounts); Cosmos Built-in Data Contributor (/); Storage Blob Data Contributor; Key Vault Secrets Officer | as listed |
| G1 | sp-jr-gh-dev | Contributor | RG-RnD-JagaRupa (bootstrap) |
| G2 | sp-jr-gh-dev | Role Based Access Control Administrator, ABAC condition: only role ids above, principal type ServicePrincipal | RG-RnD-JagaRupa (bootstrap) |
| G3 | sp-jr-gh-dev | AcrPush | RG-RnD-JagaRupa (bootstrap) |
| G4 | sp-jr-gh-dev | Cognitive Services Usages Reader | subscription (bootstrap, read-only) |

Graph: `sp-jr-gh-dev` has no directory write permission; app registrations are managed only from the Operator's run (`JR_MANAGE_ENTRA_APPS=true`).
