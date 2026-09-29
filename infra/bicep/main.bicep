// Full-stack infrastructure for the MII Template Dashboard.
// Subscription-scoped so it also creates the resource group.
//
//   Resource group (indonesiacentral)
//   ├── App Service plan (Linux, B2)
//   │   ├── frontend web app (Next.js standalone, Node 20)
//   │   └── backend web app  (FastAPI, Python 3.11)
//   ├── Cosmos DB (serverless) + database + 3 containers
//   └── Azure OpenAI account + gpt-6-luna deployment  (southeastasia)
//
// Azure OpenAI is unavailable in indonesiacentral, so it lands in a separate
// region while the apps + data stay in indonesiacentral.

targetScope = 'subscription'

@description('Primary region for the resource group, App Service, and Cosmos DB.')
param location string = 'indonesiacentral'

@description('Region for Azure OpenAI (must be a region that offers the model).')
param openAiLocation string = 'southeastasia'

@description('Resource group name.')
param resourceGroupName string = 'RG-MII-Dashboard-AI'

@description('Frontend (Next.js) web app name. Must be globally unique.')
param frontendAppName string = 'mii-dashboard-ai'

@description('Backend (FastAPI) web app name. Must be globally unique.')
param backendAppName string = 'mii-dashboard-ai-be'

@description('Frontend App Service plan name.')
param appServicePlanName string = 'asp-mii-dashboard-ai'

@description('Backend App Service plan name.')
param backendPlanName string = 'asp-mii-dashboard-ai-be'

@description('Authenticate the backend to Cosmos/OpenAI via Managed Identity (no keys in app settings).')
param useManagedIdentity bool = true

@description('Cosmos DB account name. Must be globally unique.')
param cosmosAccountName string = 'cosmos-mii-dashboard-ai'

@description('Azure OpenAI account name. Must be globally unique.')
param openAiAccountName string = 'oai-mii-dashboard-ai'

@description('Human-readable app name shown in the UI (NEXT_PUBLIC_APP_NAME).')
param appDisplayName string = 'MII Template Dashboard'

@description('Cosmos SQL database name.')
param cosmosDatabaseName string = 'ai-me-chat'

@description('Azure OpenAI model deployment name.')
param openAiDeploymentName string = 'gpt-6-luna'

@description('Azure OpenAI model name.')
param openAiModelName string = 'gpt-6-luna'

@description('Azure OpenAI model version.')
param openAiModelVersion string = '2026-09-22'

@description('Azure OpenAI deployment SKU (GlobalStandard, DataZoneStandard, Standard).')
param openAiDeploymentSku string = 'GlobalStandard'

@description('Deployment capacity.')
param openAiCapacity int = 10

@description('Reasoning effort sent to reasoning models (MODEL_REASONING_EFFORT). Empty string disables it.')
@allowed(['', 'minimal', 'low', 'medium', 'high'])
param modelReasoningEffort string = 'high'

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
}

module cosmos 'modules/cosmos.bicep' = {
  scope: rg
  name: 'cosmos-deploy'
  params: {
    accountName: cosmosAccountName
    location: location
    databaseName: cosmosDatabaseName
    disableLocalAuth: useManagedIdentity
  }
}

module openai 'modules/openai.bicep' = {
  scope: rg
  name: 'openai-deploy'
  params: {
    accountName: openAiAccountName
    location: openAiLocation
    deploymentName: openAiDeploymentName
    modelName: openAiModelName
    modelVersion: openAiModelVersion
    deploymentSku: openAiDeploymentSku
    skuCapacity: openAiCapacity
  }
}

module apps 'modules/appservice.bicep' = {
  scope: rg
  name: 'apps-deploy'
  params: {
    location: location
    planName: appServicePlanName
    backendPlanName: backendPlanName
    frontendAppName: frontendAppName
    backendAppName: backendAppName
    appDisplayName: appDisplayName
    cosmosAccountName: cosmosAccountName
    cosmosDatabaseName: cosmosDatabaseName
    openAiAccountName: openAiAccountName
    openAiDeploymentName: openAiDeploymentName
    modelReasoningEffort: modelReasoningEffort
    useManagedIdentity: useManagedIdentity
  }
  // Ensure the data/AI accounts exist before the apps read their keys.
  dependsOn: [
    cosmos
    openai
  ]
}

output resourceGroup string = rg.name
output frontendUrl string = apps.outputs.frontendUrl
output backendUrl string = apps.outputs.backendUrl
