@description('Sweden Central')
param location string
param envName string
param resourceToken string
param tags object
@description('JR_AUTH_MODE=keys (dev-only, constitution XI): API keys accepted next to Entra ID')
param allowLocalAuth bool = false

resource search 'Microsoft.Search/searchServices@2025-05-01' = {
  name: 'srch-jr-${envName}-${resourceToken}'
  location: location
  tags: tags
  sku: { name: 'basic' }
  identity: { type: 'SystemAssigned' }
  properties: {
    replicaCount: 1
    partitionCount: 1
    hostingMode: 'Default'
    semanticSearch: 'free'
    disableLocalAuth: !allowLocalAuth
    authOptions: allowLocalAuth ? { aadOrApiKey: { aadAuthFailureMode: 'http401WithBearerChallenge' } } : null
    publicNetworkAccess: 'enabled'
  }
}

output id string = search.id
output name string = search.name
output endpoint string = 'https://${search.name}.search.windows.net'
output principalId string = search.identity.principalId
