@description('East US')
param location string
param resourceToken string
param tags object
@description('JR_AUTH_MODE=keys (dev-only, constitution XI): local (key) auth on')
param allowLocalAuth bool = false

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: 'ai-jr-eus-${resourceToken}'
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  properties: {
    customSubDomainName: 'ai-jr-eus-${resourceToken}'
    disableLocalAuth: !allowLocalAuth
    publicNetworkAccess: 'Enabled'
    networkAcls: { defaultAction: 'Allow' }
  }
}

output id string = account.id
output name string = account.name
output endpoint string = account.properties.endpoint
output servicesEndpoint string = 'https://${account.properties.customSubDomainName}.services.ai.azure.com/'
