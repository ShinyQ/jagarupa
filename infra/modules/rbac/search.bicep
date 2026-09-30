param searchName string
param plan array

var mine = filter(plan, p => p.kind == 'search' && p.target == searchName && !empty(p.principalId))

resource search 'Microsoft.Search/searchServices@2025-05-01' existing = {
  name: searchName
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in mine: {
  name: guid(search.id, p.principalId, p.roleId)
  scope: search
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]
