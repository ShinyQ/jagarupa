// 016: Log Analytics Reader on log-jr-{env} for id-jr-api (operator trace view, plan kind 'workspace').
param workspaceName string
param plan array

var mine = filter(plan, p => p.kind == 'workspace' && p.target == workspaceName && !empty(p.principalId))

resource workspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' existing = {
  name: workspaceName
}

resource ra 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for p in mine: {
  name: guid(workspace.id, p.principalId, p.roleId)
  scope: workspace
  properties: {
    principalId: p.principalId
    principalType: p.principalType
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', p.roleId)
    description: 'jr ${p.ref}'
  }
}]
