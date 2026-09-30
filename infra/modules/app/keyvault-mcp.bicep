// 011 campaign library + MCP: non-exportable signer for the tenant context token (research R3).
// The api signs with it (CryptographyClient.sign, ES256); the MCP server only reads the public key.
// ARM creates the first key version when absent and never rotates it on re-deploy.
param vaultName string
param tags object

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: vaultName
}

resource signer 'Microsoft.KeyVault/vaults/keys@2023-07-01' = {
  parent: kv
  name: 'mcp-tenant-context-signer'
  tags: tags
  properties: {
    kty: 'EC'
    curveName: 'P-256'
    keyOps: ['sign', 'verify']
    attributes: { enabled: true, exportable: false }
  }
}

output name string = signer.name
@description('Versionless key id (MCP_SIGNER_KEY_ID)')
output keyId string = '${kv.properties.vaultUri}keys/${signer.name}'
