@description('East US 2')
param location string
param envName string
param resourceToken string
param tags object
@description('JR_AUTH_MODE=keys (dev-only, constitution XI): local (key) auth on')
param allowLocalAuth bool = false

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: 'ai-jr-eus2-${resourceToken}'
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: 'ai-jr-eus2-${resourceToken}'
    disableLocalAuth: !allowLocalAuth
    allowProjectManagement: true
    publicNetworkAccess: 'Enabled'
    networkAcls: { defaultAction: 'Allow' }
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: account
  name: 'proj-jr-${envName}'
  location: location
  tags: tags
  identity: { type: 'SystemAssigned' }
  properties: {
    displayName: 'JagaRupa ${envName}'
    description: 'JagaRupa Foundry project (${envName})'
  }
}

output id string = account.id
output name string = account.name
output principalId string = account.identity.principalId
output endpoint string = account.properties.endpoint
output openAiEndpoint string = 'https://${account.properties.customSubDomainName}.openai.azure.com/'
output servicesEndpoint string = 'https://${account.properties.customSubDomainName}.services.ai.azure.com/'
output projectId string = project.id
output projectName string = project.name
output projectPrincipalId string = project.identity.principalId
output projectEndpoint string = 'https://${account.properties.customSubDomainName}.services.ai.azure.com/api/projects/${project.name}'
