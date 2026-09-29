// Azure OpenAI (Cognitive Services) account + a single model deployment.
// NOTE: Azure OpenAI is not offered in indonesiacentral, so this module is
// deployed to a fallback region (southeastasia) independent of the apps.

@description('Globally-unique Azure OpenAI account name.')
param accountName string

@description('Region for the Azure OpenAI account (e.g. southeastasia).')
param location string

@description('Model deployment name (used as AZURE_OPENAI_MODEL / DEFAULT_MODEL).')
param deploymentName string = 'gpt-6-luna'

@description('Underlying model name.')
param modelName string = 'gpt-6-luna'

@description('Model version.')
param modelVersion string = '2026-09-22'

@description('Deployment SKU name (e.g. GlobalStandard, DataZoneStandard, Standard).')
param deploymentSku string = 'GlobalStandard'

@description('Deployment capacity (thousands of TPM).')
param skuCapacity int = 10

resource account 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: accountName
  location: location
  kind: 'OpenAI'
  sku: {
    name: 'S0'
  }
  properties: {
    customSubDomainName: accountName
    publicNetworkAccess: 'Enabled'
  }
}

resource deployment 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: account
  name: deploymentName
  sku: {
    name: deploymentSku
    capacity: skuCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: modelName
      version: modelVersion
    }
    versionUpgradeOption: 'OnceCurrentVersionExpired'
  }
}

output accountName string = account.name
output endpoint string = account.properties.endpoint
output deploymentName string = deployment.name
