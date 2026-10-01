param location string
param envName string
param tags object
@description('[{principalId, scope: db | account}] Cosmos DB Built-in Data Contributor (SQL role)')
param dataContributors array
@description('[{principalId, scope: db | account}] Cosmos DB Built-in Data Reader (SQL role), 016')
param dataReaders array = []

var hpk = { paths: ['/tenantId', '/id'], kind: 'MultiHash', version: 2 }
var containers = [
  { name: 'tenants', pk: { paths: ['/tenantId'], kind: 'Hash', version: 2 }, ttl: -2, excludeData: false }
  { name: 'users', pk: { paths: ['/userId'], kind: 'Hash', version: 2 }, ttl: -2, excludeData: false }
  { name: 'runs', pk: hpk, ttl: -2, excludeData: false }
  { name: 'events', pk: { paths: ['/runId'], kind: 'Hash', version: 2 }, ttl: 604800, excludeData: true }
  { name: 'usage_ledger', pk: hpk, ttl: -2, excludeData: false }
  { name: 'audit', pk: hpk, ttl: -2, excludeData: false }
  { name: 'brands', pk: hpk, ttl: -2, excludeData: false }
  { name: 'assets', pk: hpk, ttl: -2, excludeData: false }
  { name: 'approvals', pk: hpk, ttl: -2, excludeData: false }
  { name: 'rules_packs', pk: hpk, ttl: -2, excludeData: false }
]

resource account 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' = {
  name: 'cosmos-jr-${envName}'
  location: location
  tags: tags
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    locations: [{ locationName: location, failoverPriority: 0, isZoneRedundant: false }]
    capabilities: [{ name: 'EnableServerless' }]
    consistencyPolicy: { defaultConsistencyLevel: 'Session' }
    disableLocalAuth: true
    disableKeyBasedMetadataWriteAccess: true
    minimalTlsVersion: 'Tls12'
    publicNetworkAccess: 'Enabled'
  }
}

resource db 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-11-15' = {
  parent: account
  name: 'jr'
  properties: { resource: { id: 'jr' } }
}

resource cont 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-11-15' = [for c in containers: {
  parent: db
  name: c.name
  properties: {
    resource: union({
      id: c.name
      partitionKey: c.pk
      indexingPolicy: {
        indexingMode: 'consistent'
        automatic: true
        includedPaths: [{ path: '/*' }]
        excludedPaths: c.excludeData ? [{ path: '/data/*' }, { path: '/"_etag"/?' }] : [{ path: '/"_etag"/?' }]
      }
    }, c.ttl == -2 ? {} : { defaultTtl: c.ttl })
  }
}]

// Cosmos DB Built-in Data Contributor (data-plane RBAC; not an ARM role assignment).
var dataContributorRoleId = '${account.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000002'

var members = filter(dataContributors, c => !empty(c.principalId))

resource sqlRoles 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = [for c in members: {
  parent: account
  name: guid(account.id, c.principalId, dataContributorRoleId, c.scope)
  dependsOn: [db]
  properties: {
    principalId: c.principalId
    roleDefinitionId: dataContributorRoleId
    scope: c.scope == 'db' ? '${account.id}/dbs/jr' : account.id
  }
}]

// 016: Cosmos DB Built-in Data Reader for the CI identity (post-deploy eval gate wait).
var dataReaderRoleId = '${account.id}/sqlRoleDefinitions/00000000-0000-0000-0000-000000000001'

var readers = filter(dataReaders, c => !empty(c.principalId))

resource sqlReaderRoles 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = [for c in readers: {
  parent: account
  name: guid(account.id, c.principalId, dataReaderRoleId, c.scope)
  dependsOn: [db]
  properties: {
    principalId: c.principalId
    roleDefinitionId: dataReaderRoleId
    scope: c.scope == 'db' ? '${account.id}/dbs/jr' : account.id
  }
}]

output id string = account.id
output name string = account.name
output endpoint string = account.properties.documentEndpoint
