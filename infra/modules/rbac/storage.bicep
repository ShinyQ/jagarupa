param storageName string
param plan array

var onAccount = filter(plan, p => p.kind == 'storage' && p.target == storageName && !empty(p.principalId))
var onContainer = filter(plan, p => p.kind == 'container' && p.target == storageName && !empty(p.principalId))

resource st 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageName
}

resource blob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' existing = {
  parent: st
  name: 'default'
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in onAccount: {
  name: guid(st.id, p.principalId, p.roleId)
  scope: st
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]

resource containers 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' existing = [for p in onContainer: {
  parent: blob
  name: p.sub
}]

resource raContainer 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (p, i) in onContainer: {
  name: guid(containers[i].id, p.principalId, p.roleId)
  scope: containers[i]
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]
