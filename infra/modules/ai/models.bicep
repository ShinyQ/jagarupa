@description('Account that receives the deployments')
param accountName string
@description('[{name, model, version, format, sku, capacity, raiPolicy}] filtered upstream')
param deployments array

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountName
}

// Deployments on one account must be serialized.
@batchSize(1)
resource deps 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [for d in deployments: {
  parent: account
  name: d.name
  sku: { name: d.sku, capacity: d.capacity }
  properties: {
    model: { format: d.format, name: d.model, version: d.version }
    versionUpgradeOption: 'OnceNewDefaultVersionAvailable'
    raiPolicyName: d.raiPolicy
  }
}]

output names array = [for (d, i) in deployments: deps[i].name]
