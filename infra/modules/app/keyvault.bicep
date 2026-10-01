param location string
param envName string
param resourceToken string
param tags object
param tenantId string
@secure()
param mcpApiKey string
@secure()
param authSessionSecret string
@description('JR_AUTH_MODE=keys (dev-only, constitution XI): a separate access-policy vault kv-jr-{env}-{token5}-k, because a Contributor cannot switch the RBAC vault permission model')
param accessPolicyMode bool = false
@description('Access policies for accessPolicyMode: [{objectId, secrets: [...], keys: [...]}]')
param accessPolicies array = []

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'kv-jr-${envName}-${take(resourceToken, 5)}${accessPolicyMode ? '-k' : ''}'
  location: location
  tags: tags
  properties: {
    tenantId: tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: !accessPolicyMode
    accessPolicies: [for p in (accessPolicyMode ? accessPolicies : []): {
      tenantId: tenantId
      objectId: p.objectId
      permissions: { secrets: p.secrets, keys: p.keys, certificates: [] }
    }]
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
    publicNetworkAccess: 'Enabled'
  }
}

resource mcpKey 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = if (!empty(mcpApiKey)) {
  parent: kv
  name: 'mcp-api-key'
  properties: { value: mcpApiKey, contentType: 'text/plain' }
}

resource sessionSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = if (!empty(authSessionSecret)) {
  parent: kv
  name: 'auth-session-secret'
  properties: { value: authSessionSecret, contentType: 'text/plain' }
}

output id string = kv.id
output name string = kv.name
output uri string = kv.properties.vaultUri
