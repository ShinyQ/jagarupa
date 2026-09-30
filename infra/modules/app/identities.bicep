param location string
param tags object

var names = ['id-jr-web', 'id-jr-api', 'id-jr-mcp']

resource ids 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = [for n in names: {
  name: n
  location: location
  tags: tags
}]

output webId string = ids[0].id
output webClientId string = ids[0].properties.clientId
output webPrincipalId string = ids[0].properties.principalId
output apiId string = ids[1].id
output apiClientId string = ids[1].properties.clientId
output apiPrincipalId string = ids[1].properties.principalId
output mcpId string = ids[2].id
output mcpClientId string = ids[2].properties.clientId
output mcpPrincipalId string = ids[2].properties.principalId
