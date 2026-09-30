param location string
param envName string
param resourceToken string
param tags object
param tenantId string
@secure()
param mcpApiKey string
@secure()
param authSessionSecret string

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'kv-jr-${envName}-${take(resourceToken, 5)}'
  location: location
  tags: tags
  properties: {
    tenantId: tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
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
