// ARM role assignments on an AIServices account or its project.
param accountName string
@description('Role assignment plan entries (see main.bicep roleAssignmentPlan)')
param plan array

var mine = filter(plan, p => p.target == accountName && !empty(p.principalId))
var onAccount = filter(mine, p => p.kind == 'cognitive')
var onProject = filter(mine, p => p.kind == 'project')

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountName
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in onAccount: {
  name: guid(account.id, p.principalId, p.roleId)
  scope: account
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' existing = if (!empty(onProject)) {
  parent: account
  name: empty(onProject) ? 'none' : onProject[0].sub
}

resource raProject 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in onProject: {
  name: guid(project.id, p.principalId, p.roleId)
  scope: project
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]
