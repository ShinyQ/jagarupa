param registryName string
param plan array

var mine = filter(plan, p => p.kind == 'acr' && p.target == registryName && !empty(p.principalId))

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in mine: {
  name: guid(acr.id, p.principalId, p.roleId)
  scope: acr
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]
