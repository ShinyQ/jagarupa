using './main.bicep'

// Regions: apps + Cosmos in Indonesia Central; Azure OpenAI in Southeast Asia
// (Azure OpenAI is not offered in indonesiacentral).
param location = 'indonesiacentral'
param openAiLocation = 'southeastasia'

param resourceGroupName = 'RG-MII-Dashboard-AI'
param frontendAppName = 'mii-dashboard-ai'
param backendAppName = 'mii-dashboard-ai-be'
param appServicePlanName = 'asp-mii-dashboard-ai'
param cosmosAccountName = 'cosmos-mii-dashboard-ai'
param openAiAccountName = 'oai-mii-dashboard-ai'

param appDisplayName = 'MII Template Dashboard'
param cosmosDatabaseName = 'ai-me-chat'

// gpt-6-luna (GlobalStandard, 2026-09-22) is a reasoning model; the backend
// sends MODEL_REASONING_EFFORT with every call.
param openAiDeploymentName = 'gpt-6-luna'
param openAiModelName = 'gpt-6-luna'
param openAiModelVersion = '2026-09-22'
param openAiDeploymentSku = 'GlobalStandard'
param openAiCapacity = 10
param modelReasoningEffort = 'high'
