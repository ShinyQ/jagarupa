param envName string
param amount int
@description('First day of the current month (yyyy-MM-01)')
param startDate string
param ownerEmail string
param actionGroupId string

resource budget 'Microsoft.Consumption/budgets@2023-05-01' = {
  name: 'budget-jr-${envName}'
  properties: {
    category: 'Cost'
    amount: amount
    timeGrain: 'Monthly'
    timePeriod: { startDate: startDate }
    notifications: {
      actual50: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 50, thresholdType: 'Actual', contactEmails: [ownerEmail], contactGroups: [actionGroupId] }
      actual80: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 80, thresholdType: 'Actual', contactEmails: [ownerEmail], contactGroups: [actionGroupId] }
      actual100: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 100, thresholdType: 'Actual', contactEmails: [ownerEmail], contactGroups: [actionGroupId] }
      forecast100: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 100, thresholdType: 'Forecasted', contactEmails: [ownerEmail], contactGroups: [actionGroupId] }
    }
  }
}
