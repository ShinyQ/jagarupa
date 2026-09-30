param vaultName string
param plan array

var onVault = filter(plan, p => p.kind == 'kv' && p.target == vaultName && !empty(p.principalId))
var onSecret = filter(plan, p => p.kind == 'secret' && p.target == vaultName && !empty(p.principalId))
var onKey = filter(plan, p => p.kind == 'key' && p.target == vaultName && !empty(p.principalId))

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: vaultName
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in onVault: {
  name: guid(kv.id, p.principalId, p.roleId)
  scope: kv
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]

resource secrets 'Microsoft.KeyVault/vaults/secrets@2023-07-01' existing = [for p in onSecret: {
  parent: kv
  name: p.sub
}]

resource raSecret 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (p, i) in onSecret: {
  name: guid(secrets[i].id, p.principalId, p.roleId)
  scope: secrets[i]
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]

resource keys 'Microsoft.KeyVault/vaults/keys@2023-07-01' existing = [for p in onKey: {
  parent: kv
  name: p.sub
}]

resource raKey 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (p, i) in onKey: {
  name: guid(keys[i].id, p.principalId, p.roleId)
  scope: keys[i]
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]
