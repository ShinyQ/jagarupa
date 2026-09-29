// Cosmos DB (SQL API) account + database + chat-sync containers.
// Serverless capacity mode keeps cost minimal for a template/demo workload.

@description('Globally-unique Cosmos DB account name.')
param accountName string

@description('Region for the Cosmos account.')
param location string

@description('SQL database name used by the backend (COSMOS_DB_DATABASE).')
param databaseName string = 'ai-me-chat'

@description('Disable key-based (local) auth — required for a Managed-Identity-only deployment.')
param disableLocalAuth bool = false

var containers = [
  { name: 'chat_history', partitionKey: '/conversationId' }
  { name: 'thread_metadata', partitionKey: '/userId' }
  { name: 'thread_file_resources', partitionKey: '/threadId' }
  { name: 'agent_definitions', partitionKey: '/name' }
  { name: 'chat_usage', partitionKey: '/userId' }
  { name: 'user_directory', partitionKey: '/id' }
]

resource account 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' = {
  name: accountName
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    consistencyPolicy: {
      defaultConsistencyLevel: 'Session'
    }
    locations: [
      {
        locationName: location
        failoverPriority: 0
        isZoneRedundant: false
      }
    ]
    capabilities: [
      { name: 'EnableServerless' }
    ]
    disableLocalAuth: disableLocalAuth
    publicNetworkAccess: 'Enabled'
  }
}

resource database 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-11-15' = {
  parent: account
  name: databaseName
  properties: {
    resource: {
      id: databaseName
    }
  }
}

resource sqlContainers 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-11-15' = [
  for c in containers: {
    parent: database
    name: c.name
    properties: {
      resource: {
        id: c.name
        partitionKey: {
          paths: [c.partitionKey]
          kind: 'Hash'
        }
      }
    }
  }
]

output accountName string = account.name
output endpoint string = account.properties.documentEndpoint
output databaseName string = databaseName
