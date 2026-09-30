param envName string
param tags object
param ownerEmail string
@description('Optional Teams incoming webhook URL')
param teamsWebhook string = ''

resource ag 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: 'ag-jr-${envName}'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'jr${envName}'
    enabled: true
    emailReceivers: [{ name: 'owner', emailAddress: ownerEmail, useCommonAlertSchema: true }]
    webhookReceivers: empty(teamsWebhook) ? [] : [{ name: 'teams', serviceUri: teamsWebhook, useCommonAlertSchema: true }]
  }
}

output id string = ag.id
