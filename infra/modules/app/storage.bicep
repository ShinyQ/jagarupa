param location string
param envName string
param resourceToken string
param tags object
@description('Web origin allowed by blob CORS')
param webOrigin string
@description('JR_AUTH_MODE=keys (dev-only, constitution XI): shared key access on')
param allowSharedKeyAccess bool = false

var containers = ['originals', 'library', 'assets', 'brandkits', 'playbooks', 'raw-generations', 'cutouts']

resource st 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'stjr${envName}${resourceToken}'
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: { name: 'Standard_ZRS' }
  properties: {
    accessTier: 'Hot'
    allowSharedKeyAccess: allowSharedKeyAccess
    defaultToOAuthAuthentication: true
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    publicNetworkAccess: 'Enabled'
  }
}

resource blob 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: st
  name: 'default'
  properties: {
    cors: {
      corsRules: [
        {
          allowedOrigins: [webOrigin]
          allowedMethods: ['GET', 'HEAD']
          allowedHeaders: ['*']
          exposedHeaders: ['*']
          maxAgeInSeconds: 3600
        }
      ]
    }
    deleteRetentionPolicy: { enabled: true, days: 7 }
  }
}

resource cont 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [for c in containers: {
  parent: blob
  name: c
  properties: { publicAccess: 'None' }
}]

// 016 FR-031: eval result files (assets/platform/eval/runs/<evalRunId>/) are kept 365 days at most.
resource lifecycle 'Microsoft.Storage/storageAccounts/managementPolicies@2023-05-01' = {
  parent: st
  name: 'default'
  properties: {
    policy: {
      rules: [
        {
          name: 'jr-eval-runs-365d'
          enabled: true
          type: 'Lifecycle'
          definition: {
            filters: {
              blobTypes: ['blockBlob']
              prefixMatch: ['assets/platform/eval/runs/']
            }
            actions: {
              baseBlob: { delete: { daysAfterModificationGreaterThan: 365 } }
            }
          }
        }
      ]
    }
  }
}

output id string = st.id
output name string = st.name
output blobEndpoint string = st.properties.primaryEndpoints.blob
output blobServiceId string = blob.id
