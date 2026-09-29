// Linux App Service plans hosting two web apps on SEPARATE plans so the
// streaming FastAPI backend and the Next.js frontend scale independently
// (no noisy-neighbour contention):
//   - frontend: Next.js (standalone) on Node 20
//   - backend:  FastAPI on Python 3.11
//
// With useManagedIdentity=true (default) the backend authenticates to Cosmos DB
// and Azure OpenAI via a system-assigned identity + RBAC role assignments — no
// account keys are placed in app settings. Set it false to fall back to key auth.

@description('Region for the plans and both web apps.')
param location string

@description('Frontend App Service plan name.')
param planName string

@description('Backend App Service plan name.')
param backendPlanName string

@description('Frontend (Next.js) web app name.')
param frontendAppName string

@description('Backend (FastAPI) web app name.')
param backendAppName string

@description('Human-readable app name (NEXT_PUBLIC_APP_NAME).')
param appDisplayName string

@description('Existing Cosmos DB account name.')
param cosmosAccountName string

@description('Cosmos SQL database name.')
param cosmosDatabaseName string

@description('Existing Azure OpenAI account name.')
param openAiAccountName string

@description('Azure OpenAI model deployment name.')
param openAiDeploymentName string

@description('Reasoning effort for reasoning models (MODEL_REASONING_EFFORT). Empty string disables it.')
param modelReasoningEffort string = 'high'

@description('Authenticate to Cosmos DB / Azure OpenAI via Managed Identity instead of account keys.')
param useManagedIdentity bool = true

// Built-in role ids.
var cosmosDataContributorRoleId = '00000000-0000-0000-0000-000000000002' // Cosmos DB Built-in Data Contributor
var openAiUserRoleId = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd' // Cognitive Services OpenAI User

resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' existing = {
  name: cosmosAccountName
}

resource openai 'Microsoft.CognitiveServices/accounts@2024-10-01' existing = {
  name: openAiAccountName
}

resource frontendPlan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  kind: 'linux'
  sku: {
    name: 'B2'
    tier: 'Basic'
  }
  properties: {
    reserved: true
  }
}

resource backendPlan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: backendPlanName
  location: location
  kind: 'linux'
  sku: {
    name: 'B2'
    tier: 'Basic'
  }
  properties: {
    reserved: true
  }
}

// Base backend settings, then optionally append account keys (key-auth mode only).
var backendBaseSettings = [
  { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'true' }
  { name: 'ENABLE_ORYX_BUILD', value: 'true' }
  { name: 'APP_ENV', value: 'production' }
  { name: 'APP_PORT', value: '8000' }
  { name: 'WEBSITES_PORT', value: '8000' }
  { name: 'CORS_ORIGINS', value: 'https://${frontendAppName}.azurewebsites.net' }
  { name: 'DEFAULT_PROVIDER', value: 'azure-openai' }
  { name: 'DEFAULT_MODEL', value: openAiDeploymentName }
  { name: 'AZURE_OPENAI_ENDPOINT', value: openai.properties.endpoint }
  { name: 'AZURE_OPENAI_MODEL', value: openAiDeploymentName }
  { name: 'MODEL_REASONING_EFFORT', value: modelReasoningEffort }
  { name: 'SKIP_DATABASE', value: 'false' }
  { name: 'COSMOS_DB_URL', value: cosmos.properties.documentEndpoint }
  { name: 'COSMOS_DB_DATABASE', value: cosmosDatabaseName }
  { name: 'COSMOS_CHAT_CONTAINER', value: 'chat_history' }
  { name: 'COSMOS_THREADS_CONTAINER', value: 'thread_metadata' }
  { name: 'COSMOS_THREAD_FILES_CONTAINER', value: 'thread_file_resources' }
  { name: 'COSMOS_AGENTS_CONTAINER', value: 'agent_definitions' }
  { name: 'COSMOS_USAGE_CONTAINER', value: 'chat_usage' }
  { name: 'COSMOS_USERS_CONTAINER', value: 'user_directory' }
  { name: 'COSMOS_PARTITION_KEY_PATH', value: '/conversationId' }
  { name: 'MULTIMODAL_ENABLED', value: 'true' }
  { name: 'FILE_SEARCH_ENABLED', value: 'false' }
]
var backendKeySettings = useManagedIdentity ? [] : [
  { name: 'AZURE_OPENAI_API_KEY', value: openai.listKeys().key1 }
  { name: 'COSMOS_DB_KEY', value: cosmos.listKeys().primaryMasterKey }
]

resource backend 'Microsoft.Web/sites@2023-12-01' = {
  name: backendAppName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: backendPlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'python -m uvicorn main:app --host 0.0.0.0 --port 8000'
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appSettings: concat(backendBaseSettings, backendKeySettings)
    }
  }
}

// ── Managed Identity role assignments (only when useManagedIdentity) ──────────

resource cosmosDataRole 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = if (useManagedIdentity) {
  parent: cosmos
  name: guid(cosmos.id, backend.id, cosmosDataContributorRoleId)
  properties: {
    roleDefinitionId: '${cosmos.id}/sqlRoleDefinitions/${cosmosDataContributorRoleId}'
    principalId: backend.identity.principalId
    scope: cosmos.id
  }
}

resource openAiUserRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (useManagedIdentity) {
  scope: openai
  name: guid(openai.id, backend.id, openAiUserRoleId)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', openAiUserRoleId)
    principalId: backend.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource frontend 'Microsoft.Web/sites@2023-12-01' = {
  name: frontendAppName
  location: location
  properties: {
    serverFarmId: frontendPlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'NODE|20-lts'
      appCommandLine: 'node server.js'
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appSettings: [
        { name: 'WEBSITES_PORT', value: '8080' }
        { name: 'PORT', value: '8080' }
        { name: 'NODE_ENV', value: 'production' }
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'false' }
        { name: 'WEBSITE_NODE_DEFAULT_VERSION', value: '~20' }
        { name: 'NEXT_PUBLIC_APP_NAME', value: appDisplayName }
        { name: 'NEXT_PUBLIC_APP_URL', value: 'https://${frontendAppName}.azurewebsites.net' }
        { name: 'APP_URL', value: 'https://${frontendAppName}.azurewebsites.net' }
        { name: 'ENTRA_REDIRECT_URI', value: 'https://${frontendAppName}.azurewebsites.net/api/auth/callback/azure-ad' }
        { name: 'INTERNAL_API_URL', value: 'https://${backend.properties.defaultHostName}' }
      ]
    }
  }
}

output frontendUrl string = 'https://${frontend.properties.defaultHostName}'
output backendUrl string = 'https://${backend.properties.defaultHostName}'
