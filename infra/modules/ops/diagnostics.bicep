// allLogs + AllMetrics to log-jr-{env} for AI accounts, Search, Cosmos, Storage blob service, Key Vault.
param workspaceId string
param foundryName string
param visionName string
param searchName string
param cosmosName string
param storageName string
param vaultName string

var settings = {
  workspaceId: workspaceId
  logs: [{ categoryGroup: 'allLogs', enabled: true }]
  metrics: [{ category: 'AllMetrics', enabled: true }]
}

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: foundryName }
resource vision 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: visionName }
resource search 'Microsoft.Search/searchServices@2025-05-01' existing = { name: searchName }
resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' existing = { name: cosmosName }
resource st 'Microsoft.Storage/storageAccounts@2023-05-01' existing = { name: storageName }
resource blob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' existing = { parent: st, name: 'default' }
resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = { name: vaultName }

resource dFoundry 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { name: 'to-log-jr', scope: foundry, properties: settings }
resource dVision 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { name: 'to-log-jr', scope: vision, properties: settings }
resource dSearch 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { name: 'to-log-jr', scope: search, properties: settings }
resource dCosmos 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { name: 'to-log-jr', scope: cosmos, properties: settings }
resource dBlob 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { name: 'to-log-jr', scope: blob, properties: settings }
resource dKv 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { name: 'to-log-jr', scope: kv, properties: settings }
