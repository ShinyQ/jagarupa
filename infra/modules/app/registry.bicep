param location string
@minLength(3)
param envName string
param resourceToken string
param tags object
@description('JR_AUTH_MODE=keys (dev-only, constitution XI): admin user on so apps pull without AcrPull')
param adminUserEnabled bool = false

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'crjr${envName}${resourceToken}'
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: adminUserEnabled
    publicNetworkAccess: 'Enabled'
  }
}

output id string = acr.id
output name string = acr.name
output loginServer string = acr.properties.loginServer
