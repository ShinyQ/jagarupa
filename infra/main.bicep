// JagaRupa dev environment. Deploys into the existing resource group RG-RnD-JagaRupa
// (docs/deployment/00-conventions.md). One location parameter per regional module.
targetScope = 'resourceGroup'

// ---------- Target and placement ----------
@description('azd environment name')
@allowed(['dev'])
param environmentName string = 'dev'
@description('Tier 1: app and data')
param locationApp string = 'indonesiacentral'
@description('Tier 2: Foundry, models, guardrail, Content Safety')
param locationAi string = 'eastus2'
@description('Tier 2: Vision multimodal embeddings, Read OCR, optional image-mai')
param locationVision string = 'eastus'
@description('Tier 3: AI Search and Foundry IQ (southeastasia since 2026-09-30: swedencentral had no Basic capacity)')
param locationSearch string = 'southeastasia'
@description('Resource name prefix (change only on a product rename)')
param namePrefix string = 'jr'
@description('Owner email: tags, action group, budget')
param owner string

// ---------- Access ----------
@description('Operator object id (azd AZURE_PRINCIPAL_ID)')
param principalId string = ''
@allowed(['User', 'ServicePrincipal'])
param principalType string = 'User'
@description('Pipeline identity sp-jr-gh-dev object id')
param ciPrincipalId string = ''
@description('Comma list of developer object ids trusted as api callers in dev')
param operatorOids string = ''
@description('ARM role assignments. Needs Microsoft.Authorization/roleAssignments/write on the RG; Cosmos SQL role assignments are always created.')
param deployRoleAssignments bool = false
@description('Role assignments already exist (an Owner ran infra/scripts/grant-rbac.sh): attach Key Vault references without creating assignments')
param rbacReady bool = false
@description('Data-plane auth (azd JR_AUTH_MODE). identity: keyless (constitution XI). keys: dev-only exception (v2.3.0) while the Owner RBAC grant is pending (issue #30): ACR admin user, storage shared key, local auth on Foundry, Vision and Search, and an access-policy vault kv-jr-{env}-{token5}-k. Keys go straight from the ARM list functions into Container App secrets, never into outputs. Cosmos stays Entra ID.')
@allowed(['identity', 'keys'])
param authMode string = 'identity'

// ---------- Entra registrations ----------
@description('Declare jr-api-dev and jr-web-dev with the Graph extension (Operator runs); CD passes false')
param manageEntraApps bool = true
param apiAppId string = ''
param webAppClientId string = ''
param sellerAllowlist string = ''
param demoLoginEnabled bool = true
@description('001 FR-005a: seeded email sign-in accounts (dev and hackathon only); becomes PASSWORD_LOGIN_ENABLED. Empty = on only when environmentName is dev; set false for pilot')
@allowed(['', 'true', 'false'])
param seededLoginEnabled string = ''
@description('013 allowlist, 016 guard: comma list of JagaRupa user ids (u-...) allowed into the operator area (/ops: health, eval, audit, traces); empty disables it; not a secret')
param platformOpsAllowlist string = ''
@description('013: portal link to wb-jr-{env} for the operator view; empty derives it from the workbook (post-provision step 70 writes the verified value)')
param opsWorkbookUrl string = ''

// ---------- Models ----------
@allowed(['GlobalStandard', 'DataZoneStandard'])
param textModelSku string = 'GlobalStandard'
param chatCapacity int = 200
param judgeCapacity int = 150
param fallbackCapacity int = 100
param kbCapacity int = 50
param embedCapacity int = 100
@description('gpt-6-luna always runs at xhigh')
@allowed(['xhigh'])
param chatReasoningEffort string = 'xhigh'
@description('gpt-6-sol ceiling is high; never max')
@allowed(['low', 'medium', 'high'])
param judgeReasoningEffort string = 'high'
@allowed(['low', 'medium', 'high'])
param fallbackReasoningEffort string = 'high'
param judgeBorderlineMargin int = 8

// ---------- Image engines ----------
@allowed(['gpt-image-2', 'gpt-image-2.5-flare', 'FLUX.2-pro', 'FLUX.1-Kontext-pro', 'gpt-image-1-mini', 'gpt-image-1.5', 'MAI-Image-2.6-Flash'])
param imageModelDefault string = 'gpt-image-2'
param imageGpt2Capacity int = 5
param deployImageFlare bool = true
param deployImageFlux bool = true
param deployImageKontext bool = false
param deployImageMini bool = false
param deployImageGpt15 bool = false
param deployImageMai bool = false
param imageAllowPreview bool = false
@description('Deployment names that must stay on Microsoft.DefaultV2 because the service rejects jr-guardrail for them')
param raiPolicyOverrides array = []
@description('Set true by post-provision once the guardrail blocklists exist (see modules/ai/guardrail.bicep)')
param guardrailBlocklistsReady bool = false

// ---------- Apps ----------
param webExists bool = false
param apiExists bool = false
param mcpExists bool = false
param runGlobalConcurrency int = 2
@description('011: comma list of tenant ids with an MCP connection key (Key Vault secret mcp-key-<tenantId>)')
param mcpKeyTenants string = 't-umkm-busari'
@description('011: set true by post-provision once every mcp-key-<tenantId> secret exists (per-secret role assignments need the secret)')
param mcpTenantKeysReady bool = false

// ---------- Secrets (generated by the pre-provision hook, stored in Key Vault) ----------
@secure()
param mcpApiKey string = ''
@secure()
param authSessionSecret string = ''

// ---------- Ops ----------
param budgetAmount int = 150
@description('Budget start (yyyy-MM-dd). Budgets reject start date changes, so azd pins JR_BUDGET_START_DATE after the first run; empty = first day of this month')
param budgetStartDate string = ''
param budgetStartNow string = utcNow('yyyy-MM-01')
param alertTeamsWebhook string = ''

var resourceToken = toLower(uniqueString(subscription().id, environmentName))
// Constitution XI v2.3.0: keys mode only in env dev (environmentName is @allowed dev only today).
var keysMode = authMode == 'keys' && environmentName == 'dev'
// CD runs as the pipeline identity, which is then both principalId and ciPrincipalId.
var ciPrincipalDistinct = ciPrincipalId == principalId ? '' : ciPrincipalId
var tenantId = subscription().tenantId
var tags = {
  'azd-env-name': environmentName
  app: namePrefix
  owner: owner
  costCenter: 'hackathon'
}

var roles = {
  openAiUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  cognitiveUser: 'a97b65f3-24c7-4388-baec-2e87135dc908'
  cognitiveContributor: '25fbc0a9-bd7c-42a3-aa1a-3b75d497ee68'
  foundryUser: '53ca6127-db72-4b80-b1b0-d745d6d5456d'
  foundryProjectManager: 'eadc314b-1a2d-4efa-be10-5d325db5065e'
  searchIndexContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  searchIndexReader: '1407120a-92aa-4202-b7e9-c0e197c71c8f'
  searchServiceContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  blobContributor: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
  blobReader: '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
  blobDelegator: 'db58b8e5-c6ad-4a2a-8342-4190687cbf4a'
  kvSecretsUser: '4633458b-17de-408a-b874-0445c86b69e6'
  kvSecretsOfficer: 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7'
  kvCryptoUser: '12338af0-0e69-4776-bea7-57ae8d297424'
  acrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  logAnalyticsReader: '73c42c96-874c-492b-b04d-ab87d138a893'
}

// ================= Tier 1: app and data (Indonesia Central) =================
module monitoring 'modules/app/monitoring.bicep' = {
  name: 'jr-monitoring'
  params: { location: locationApp, envName: environmentName, tags: tags }
}

module identities 'modules/app/identities.bicep' = {
  name: 'jr-identities'
  params: { location: locationApp, tags: tags }
}

module registry 'modules/app/registry.bicep' = {
  name: 'jr-registry'
  params: {
    location: locationApp
    envName: environmentName
    resourceToken: resourceToken
    tags: tags
    adminUserEnabled: keysMode
  }
}

// Keys mode: access policies replace the RBAC rows W2, A11, A13, M6, M8, M9, D8, D9.
var kvPolicyDeployer = {
  secrets: ['get', 'list', 'set', 'delete', 'recover']
  keys: ['get', 'list', 'create', 'update', 'sign', 'verify']
}
var kvAccessPolicies = concat(
  [
    { objectId: identities.outputs.apiPrincipalId, secrets: ['get', 'list'], keys: ['get', 'list', 'sign', 'verify'] }
    { objectId: identities.outputs.mcpPrincipalId, secrets: ['get', 'list'], keys: ['get', 'verify'] }
    { objectId: identities.outputs.webPrincipalId, secrets: ['get'], keys: [] }
  ],
  map(filter([principalId, ciPrincipalDistinct], id => !empty(id)), id => union({ objectId: id }, kvPolicyDeployer))
)

module keyvault 'modules/app/keyvault.bicep' = {
  name: 'jr-keyvault'
  params: {
    location: locationApp
    envName: environmentName
    resourceToken: resourceToken
    tags: tags
    tenantId: tenantId
    mcpApiKey: mcpApiKey
    authSessionSecret: authSessionSecret
    accessPolicyMode: keysMode
    accessPolicies: kvAccessPolicies
  }
}

module keyvaultMcp 'modules/app/keyvault-mcp.bicep' = {
  name: 'jr-keyvault-mcp'
  params: { vaultName: keyvault.outputs.name, tags: tags }
}

module cae 'modules/app/containerapps-env.bicep' = {
  name: 'jr-cae'
  params: { location: locationApp, envName: environmentName, tags: tags, workspaceId: monitoring.outputs.workspaceId }
}

var webOrigin = 'https://ca-jr-web.${cae.outputs.defaultDomain}'
var apiInternalUrl = 'https://ca-jr-api.internal.${cae.outputs.defaultDomain}'
var mcpOrigin = 'https://ca-jr-mcp.${cae.outputs.defaultDomain}'

module storage 'modules/app/storage.bicep' = {
  name: 'jr-storage'
  params: {
    location: locationApp
    envName: environmentName
    resourceToken: resourceToken
    tags: tags
    webOrigin: webOrigin
    allowSharedKeyAccess: keysMode
  }
}

module cosmos 'modules/app/cosmos.bicep' = {
  name: 'jr-cosmos'
  params: {
    location: locationApp
    envName: environmentName
    tags: tags
    dataContributors: [
      { principalId: identities.outputs.apiPrincipalId, scope: 'db' }
      { principalId: principalId, scope: 'account' }
      { principalId: ciPrincipalDistinct, scope: 'account' }
    ]
    // 016 (G5): sp-jr-gh-dev reads eval_gate docs for the post-deploy gate wait (scripts.eval_gate_wait).
    dataReaders: [
      { principalId: ciPrincipalId, scope: 'db' }
    ]
  }
}

// ================= Tier 2: AI (East US 2, East US) =================
module foundry 'modules/ai/foundry.bicep' = {
  name: 'jr-foundry'
  params: { location: locationAi, envName: environmentName, resourceToken: resourceToken, tags: tags, allowLocalAuth: keysMode }
}

module guardrail 'modules/ai/guardrail.bicep' = {
  name: 'jr-guardrail-eus2'
  params: { accountName: foundry.outputs.name, attachBlocklists: guardrailBlocklistsReady }
}

var catalog = loadJsonContent('contracts/image-engines.json')
var engineFlags = {
  always: true
  JR_DEPLOY_IMAGE_FLARE: deployImageFlare
  JR_DEPLOY_IMAGE_FLUX: deployImageFlux
  JR_DEPLOY_IMAGE_KONTEXT: deployImageKontext
  JR_DEPLOY_IMAGE_MINI: deployImageMini
  JR_DEPLOY_IMAGE_GPT15: deployImageGpt15
  JR_DEPLOY_IMAGE_MAI: deployImageMai
}
var capacityOverrides = { JR_IMAGE_GPT2_CAPACITY: imageGpt2Capacity }
var enabledEngines = filter(catalog.engines, e => engineFlags[e.flag])
var enabledEngineIds = map(enabledEngines, e => e.engineId)
var usableEngineIds = map(filter(enabledEngines, e => imageAllowPreview || !e.preview), e => e.engineId)

var textDeployments = [
  { name: 'chat', model: 'gpt-6-luna', version: '2026-09-22', format: 'OpenAI', sku: textModelSku, capacity: chatCapacity }
  { name: 'vision-judge', model: 'gpt-6-sol', version: '2026-09-22', format: 'OpenAI', sku: textModelSku, capacity: judgeCapacity }
  { name: 'chat-fallback', model: 'gpt-6-sol', version: '2026-09-22', format: 'OpenAI', sku: textModelSku, capacity: fallbackCapacity }
  { name: 'kb-model', model: 'gpt-5.6-luna', version: '2026-07-09', format: 'OpenAI', sku: 'GlobalStandard', capacity: kbCapacity }
  { name: 'embed', model: 'text-embedding-3-large', version: '1', format: 'OpenAI', sku: textModelSku, capacity: embedCapacity }
]
var imageDeploymentsFor = map(enabledEngines, e => {
  name: e.deployment
  model: e.model
  version: e.version
  format: e.format
  sku: 'GlobalStandard'
  capacity: capacityOverrides[?e.capacityParam] ?? e.capacity
  account: e.account
})
var eus2Deployments = map(
  concat(textDeployments, filter(imageDeploymentsFor, d => d.account == 'eus2')),
  d => {
    name: d.name
    model: d.model
    version: d.version
    format: d.format
    sku: d.sku
    capacity: d.capacity
    raiPolicy: contains(raiPolicyOverrides, d.name) ? 'Microsoft.DefaultV2' : 'jr-guardrail'
  }
)
var eusDeployments = map(filter(imageDeploymentsFor, d => d.account == 'eus'), d => {
  name: d.name
  model: d.model
  version: d.version
  format: d.format
  sku: d.sku
  capacity: d.capacity
  raiPolicy: contains(raiPolicyOverrides, d.name) ? 'Microsoft.DefaultV2' : 'jr-guardrail'
})

module models 'modules/ai/models.bicep' = {
  name: 'jr-models-eus2'
  dependsOn: [guardrail]
  params: { accountName: foundry.outputs.name, deployments: eus2Deployments }
}

module vision 'modules/ai/vision.bicep' = {
  name: 'jr-vision'
  params: { location: locationVision, resourceToken: resourceToken, tags: tags, allowLocalAuth: keysMode }
}

module guardrailVision 'modules/ai/guardrail.bicep' = if (deployImageMai) {
  name: 'jr-guardrail-eus'
  params: { accountName: vision.outputs.name, attachBlocklists: guardrailBlocklistsReady }
}

module modelsVision 'modules/ai/models.bicep' = if (deployImageMai) {
  name: 'jr-models-eus'
  dependsOn: [guardrailVision]
  params: { accountName: vision.outputs.name, deployments: eusDeployments }
}

// ================= Tier 3: Search (Sweden Central) =================
module search 'modules/search/search.bicep' = {
  name: 'jr-search'
  params: { location: locationSearch, envName: environmentName, resourceToken: resourceToken, tags: tags, allowLocalAuth: keysMode }
}

// ================= Engine settings (mirrored by infra/hooks/jrhooks/engines.py) =================
var endpointByKind = {
  aoai: '${foundry.outputs.openAiEndpoint}openai/v1/'
  bfl: foundry.outputs.endpoint
  mai: vision.outputs.servicesEndpoint
}
var imageModelsEnabled = join(enabledEngineIds, ',')
var imageDeploymentsJson = string(toObject(enabledEngines, e => e.engineId, e => e.deployment))
var imageEndpointsJson = string(toObject(enabledEngines, e => e.engineId, e => endpointByKind[e.endpointKind]))
var imageRateLimitsJson = string(toObject(enabledEngines, e => e.engineId, e => e.rpm))
var imageFallbackOrder = join(filter(catalog.fallbackOrder, id => contains(usableEngineIds, id)), ',')
var imageAllowedUmkm = join(filter(catalog.allowedUmkm, id => contains(usableEngineIds, id)), ',')

// ================= Entra app registrations (Graph extension) =================
module entra 'modules/entra/apps.bicep' = if (manageEntraApps) {
  name: 'jr-entra-apps'
  params: {
    envName: environmentName
    tenantId: tenantId
    webIdentityPrincipalId: identities.outputs.webPrincipalId
    webOrigin: webOrigin
  }
}

var resolvedApiAppId = manageEntraApps ? entra.?outputs.apiAppId ?? '' : apiAppId
var resolvedWebClientId = manageEntraApps ? entra.?outputs.webAppClientId ?? '' : webAppClientId
var apiAudience = 'api://jr-api-${environmentName}'
var seededLoginOn = empty(seededLoginEnabled) ? environmentName == 'dev' : seededLoginEnabled == 'true'
var apiAudiencesForApi = empty(resolvedApiAppId) ? apiAudience : '${apiAudience},${resolvedApiAppId}'
var trustedCallerOids = join(
  filter(concat([identities.outputs.webPrincipalId], split(operatorOids, ',')), o => !empty(trim(o))),
  ','
)

// ================= Role assignment plan (contracts/role-matrix.md) =================
// kind: cognitive | project | search | storage | container | kv | secret | key | acr | workspace
var accountNames = {
  eus2: 'ai-jr-eus2-${resourceToken}'
  eus: 'ai-jr-eus-${resourceToken}'
}
var storageName = 'stjr${environmentName}${resourceToken}'
var vaultName = 'kv-jr-${environmentName}-${take(resourceToken, 5)}'
var registryName = 'crjr${environmentName}${resourceToken}'
var workspaceName = 'log-jr-${environmentName}'
var searchName = 'srch-jr-${environmentName}-${resourceToken}'
var projectName = 'proj-jr-${environmentName}'
var signerKeyName = 'mcp-tenant-context-signer'
var sp = 'ServicePrincipal'
var apiP = identities.outputs.apiPrincipalId
var mcpP = identities.outputs.mcpPrincipalId
var webP = identities.outputs.webPrincipalId
var appPlan = [
  { ref: 'A1', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: apiP, principalType: sp, roleId: roles.openAiUser }
  { ref: 'A2', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: apiP, principalType: sp, roleId: roles.cognitiveUser }
  { ref: 'A3', kind: 'cognitive', target: accountNames.eus, sub: '', principalId: apiP, principalType: sp, roleId: roles.openAiUser }
  { ref: 'A4', kind: 'cognitive', target: accountNames.eus, sub: '', principalId: apiP, principalType: sp, roleId: roles.cognitiveUser }
  { ref: 'A5', kind: 'project', target: accountNames.eus2, sub: projectName, principalId: apiP, principalType: sp, roleId: roles.foundryUser }
  { ref: 'A6', kind: 'search', target: searchName, sub: '', principalId: apiP, principalType: sp, roleId: roles.searchIndexContributor }
  { ref: 'A7', kind: 'search', target: searchName, sub: '', principalId: apiP, principalType: sp, roleId: roles.searchIndexReader }
  { ref: 'A9', kind: 'storage', target: storageName, sub: '', principalId: apiP, principalType: sp, roleId: roles.blobContributor }
  { ref: 'A10', kind: 'storage', target: storageName, sub: '', principalId: apiP, principalType: sp, roleId: roles.blobDelegator }
  { ref: 'A11', kind: 'secret', target: vaultName, sub: 'mcp-api-key', principalId: apiP, principalType: sp, roleId: roles.kvSecretsUser }
  { ref: 'A12', kind: 'acr', target: registryName, sub: '', principalId: apiP, principalType: sp, roleId: roles.acrPull }
  // 011: the api signs tenant context tokens; the MCP server reads the public key only.
  { ref: 'A13', kind: 'key', target: vaultName, sub: signerKeyName, principalId: apiP, principalType: sp, roleId: roles.kvCryptoUser }
  // 016: the operator trace view queries log-jr-{env} by operation id (app/eval/traces.py).
  { ref: 'A14', kind: 'workspace', target: workspaceName, sub: '', principalId: apiP, principalType: sp, roleId: roles.logAnalyticsReader }
  // 011 removed M1 to M5 (Blob, Search, Cosmos): the MCP server reaches data only through the api internal tool routes.
  { ref: 'M6', kind: 'secret', target: vaultName, sub: 'mcp-api-key', principalId: mcpP, principalType: sp, roleId: roles.kvSecretsUser }
  { ref: 'M7', kind: 'acr', target: registryName, sub: '', principalId: mcpP, principalType: sp, roleId: roles.acrPull }
  { ref: 'M8', kind: 'key', target: vaultName, sub: signerKeyName, principalId: mcpP, principalType: sp, roleId: roles.kvCryptoUser }
  { ref: 'W1', kind: 'acr', target: registryName, sub: '', principalId: webP, principalType: sp, roleId: roles.acrPull }
  { ref: 'W2', kind: 'secret', target: vaultName, sub: 'auth-session-secret', principalId: webP, principalType: sp, roleId: roles.kvSecretsUser }
  { ref: 'S1', kind: 'container', target: storageName, sub: 'playbooks', principalId: search.outputs.principalId, principalType: sp, roleId: roles.blobReader }
  { ref: 'S2', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: search.outputs.principalId, principalType: sp, roleId: roles.openAiUser }
  { ref: 'S3', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: search.outputs.principalId, principalType: sp, roleId: roles.cognitiveUser }
  { ref: 'P1', kind: 'search', target: searchName, sub: '', principalId: foundry.outputs.projectPrincipalId, principalType: sp, roleId: roles.searchIndexReader }
  { ref: 'P2', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: foundry.outputs.projectPrincipalId, principalType: sp, roleId: roles.foundryUser }
]
var deployers = filter([
  { id: principalId, type: principalType }
  { id: ciPrincipalDistinct, type: sp }
], d => !empty(d.id))
var deployerPlan = flatten(map(deployers, d => [
  { ref: 'D1', kind: 'search', target: searchName, sub: '', principalId: d.id, principalType: d.type, roleId: roles.searchServiceContributor }
  { ref: 'D2', kind: 'search', target: searchName, sub: '', principalId: d.id, principalType: d.type, roleId: roles.searchIndexContributor }
  { ref: 'D3', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: d.id, principalType: d.type, roleId: roles.foundryProjectManager }
  { ref: 'D4', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: d.id, principalType: d.type, roleId: roles.cognitiveContributor }
  { ref: 'D5', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: d.id, principalType: d.type, roleId: roles.openAiUser }
  { ref: 'D5', kind: 'cognitive', target: accountNames.eus2, sub: '', principalId: d.id, principalType: d.type, roleId: roles.cognitiveUser }
  { ref: 'D5', kind: 'cognitive', target: accountNames.eus, sub: '', principalId: d.id, principalType: d.type, roleId: roles.openAiUser }
  { ref: 'D5', kind: 'cognitive', target: accountNames.eus, sub: '', principalId: d.id, principalType: d.type, roleId: roles.cognitiveUser }
  { ref: 'D7', kind: 'storage', target: storageName, sub: '', principalId: d.id, principalType: d.type, roleId: roles.blobContributor }
  { ref: 'D8', kind: 'kv', target: vaultName, sub: '', principalId: d.id, principalType: d.type, roleId: roles.kvSecretsOfficer }
]))
// 011: M9 is scoped to each mcp-key-<tenantId> secret, which post-provision step 34 creates after the
// first deployment; Bicep adds it once JR_MCP_TENANT_KEYS_READY=true, grant-rbac.sh as soon as it exists.
var mcpTenantIds = filter(map(split(mcpKeyTenants, ','), t => trim(t)), t => !empty(t))
var mcpTenantSecretPlan = map(mcpTenantIds, t => {
  ref: 'M9'
  kind: 'secret'
  target: vaultName
  sub: 'mcp-key-${t}'
  principalId: mcpP
  principalType: sp
  roleId: roles.kvSecretsUser
})
// 011: deployers sign test tokens for scripts.mcp_live_check (dev only).
var deployerKeyPlan = environmentName == 'dev'
  ? map(deployers, d => {
      ref: 'D9'
      kind: 'key'
      target: vaultName
      sub: signerKeyName
      principalId: d.id
      principalType: d.type
      roleId: roles.kvCryptoUser
    })
  : []
var roleAssignmentPlan = concat(appPlan, mcpTenantKeysReady ? mcpTenantSecretPlan : [], deployerPlan, deployerKeyPlan)
var roleAssignmentPlanAll = concat(appPlan, mcpTenantSecretPlan, deployerPlan, deployerKeyPlan)

module rbacRegistry 'modules/rbac/registry.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-registry'
  params: { registryName: registry.outputs.name, plan: roleAssignmentPlan }
}

module rbacKeyVault 'modules/rbac/keyvault.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-keyvault'
  dependsOn: [keyvaultMcp]
  params: { vaultName: keyvault.outputs.name, plan: roleAssignmentPlan }
}

module rbacStorage 'modules/rbac/storage.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-storage'
  dependsOn: [storage]
  params: { storageName: storageName, plan: roleAssignmentPlan }
}

module rbacFoundry 'modules/rbac/cognitive.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-foundry'
  params: { accountName: foundry.outputs.name, plan: roleAssignmentPlan }
}

module rbacVision 'modules/rbac/cognitive.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-vision'
  params: { accountName: vision.outputs.name, plan: roleAssignmentPlan }
}

module rbacSearch 'modules/rbac/search.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-search'
  params: { searchName: search.outputs.name, plan: roleAssignmentPlan }
}

module rbacLogAnalytics 'modules/rbac/loganalytics.bicep' = if (deployRoleAssignments) {
  name: 'jr-rbac-loganalytics'
  params: { workspaceName: monitoring.outputs.workspaceName, plan: roleAssignmentPlan }
}

// ================= Container apps =================
var kvUri = keyvault.outputs.uri
var mcpSignerKeyId = '${kvUri}keys/${signerKeyName}'
var apiToolCallerOids = identities.outputs.mcpPrincipalId
var telemetry = [
  { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: monitoring.outputs.appInsightsConnectionString }
  { name: 'OTEL_RESOURCE_ATTRIBUTES', value: 'deployment.environment=${environmentName}' }
]

// Key Vault references resolve with the app identity, so they need role assignments W2/A11/M6
// (identity mode) or the access policies of the keys-mode vault.
var rbacInPlace = deployRoleAssignments || rbacReady
var appsReady = rbacInPlace || keysMode
var registryServer = appsReady ? registry.outputs.loginServer : ''
var registryUsername = keysMode ? registryName : ''

// ---------- Keys mode (dev-only, constitution XI v2.3.0): read keys, never output them ----------
resource acrRef 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}
resource storageRef 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageName
}
resource aiRef 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountNames.eus2
}
resource visionRef 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountNames.eus
}
resource searchRef 'Microsoft.Search/searchServices@2025-05-01' existing = {
  name: searchName
}

var webSecrets = appsReady ? [{ name: 'auth-session-secret', keyVaultUrl: '${kvUri}secrets/auth-session-secret', envName: 'AUTH_SESSION_SECRET' }] : []
var apiSecrets = appsReady ? [{ name: 'mcp-api-key', keyVaultUrl: '${kvUri}secrets/mcp-api-key', envName: 'MCP_API_KEY' }] : []
var mcpSecrets = appsReady ? [{ name: 'mcp-api-key', keyVaultUrl: '${kvUri}secrets/mcp-api-key', envName: 'MCP_API_KEYS' }] : []

module web 'modules/app/containerapp.bicep' = {
  name: 'jr-app-web'
  // Keys mode: the key reads in the params need local auth switched on first.
  #disable-next-line no-unnecessary-dependson
  dependsOn: [rbacRegistry, rbacKeyVault, registry, keyvault]
  params: {
    location: locationApp
    tags: tags
    name: 'ca-jr-web'
    serviceName: 'web'
    environmentId: cae.outputs.id
    identityId: identities.outputs.webId
    registryServer: registryServer
    registryUsername: registryUsername
    registryPassword: keysMode ? acrRef.listCredentials().passwords[0].value : ''
    exists: webExists
    external: true
    targetPort: 3000
    cpu: '0.5'
    memory: '1Gi'
    minReplicas: 1
    maxReplicas: 3
    probePath: '/api/v1/health'
    kvSecrets: webSecrets
    env: concat(telemetry, [
      { name: 'AZURE_CLIENT_ID', value: identities.outputs.webClientId }
      { name: 'APP_URL', value: webOrigin }
      { name: 'NEXT_PUBLIC_APP_URL', value: webOrigin }
      // Same-origin CSRF check behind TLS terminating ingress (lib/auth/request-security.ts).
      // APP_ORIGINS covers the public origin; ACA passes client-supplied X-Forwarded-Host through,
      // so forwarded headers stay untrusted.
      { name: 'APP_ORIGINS', value: webOrigin }
      { name: 'TRUST_PROXY', value: 'false' }
      { name: 'INTERNAL_API_URL', value: apiInternalUrl }
      { name: 'API_AUDIENCE', value: apiAudience }
      { name: 'DEMO_LOGIN_ENABLED', value: string(demoLoginEnabled) }
      { name: 'PASSWORD_LOGIN_ENABLED', value: string(seededLoginOn) }
      { name: 'OPS_WORKBOOK_URL', value: empty(opsWorkbookUrl) ? workbook.outputs.portalUrl : opsWorkbookUrl }
      { name: 'ENTRA_CLIENT_ID', value: resolvedWebClientId }
      { name: 'ENTRA_TENANT_ID', value: 'organizations' }
      { name: 'ENTRA_REDIRECT_URI', value: '${webOrigin}/api/auth/callback/azure-ad' }
      { name: 'ENTRA_ASSERTION_IDENTITY_CLIENT_ID', value: identities.outputs.webClientId }
      { name: 'OTEL_SERVICE_NAME', value: 'jr-web' }
      // 016: operator area allowlist (the web sets the session flag only for Entra or password sign-ins on this list).
      { name: 'PLATFORM_OPS_ALLOWLIST', value: platformOpsAllowlist }
      { name: 'NODE_ENV', value: 'production' }
    ])
  }
}

module api 'modules/app/containerapp.bicep' = {
  name: 'jr-app-api'
  #disable-next-line no-unnecessary-dependson
  dependsOn: [rbacRegistry, rbacKeyVault, rbacStorage, rbacFoundry, rbacVision, rbacSearch, rbacLogAnalytics, models, registry, keyvault, storage, foundry, vision, search]
  params: {
    location: locationApp
    tags: tags
    name: 'ca-jr-api'
    serviceName: 'api'
    environmentId: cae.outputs.id
    identityId: identities.outputs.apiId
    registryServer: registryServer
    registryUsername: registryUsername
    registryPassword: keysMode ? acrRef.listCredentials().passwords[0].value : ''
    exists: apiExists
    external: false
    targetPort: 8000
    // isnet segmentation peaks above 1.8 GiB per photo (issue #25); 2 GiB OOM-killed ingest on dev.
    cpu: '2.0'
    memory: '4Gi'
    minReplicas: 1
    maxReplicas: 1
    probePath: '/health'
    kvSecrets: apiSecrets
    keySecrets: keysMode
      ? {
          items: [
            { name: 'azure-ai-api-key', envName: 'AZURE_AI_API_KEY', value: aiRef.listKeys().key1 }
            { name: 'azure-vision-api-key', envName: 'AZURE_VISION_API_KEY', value: visionRef.listKeys().key1 }
            { name: 'azure-search-api-key', envName: 'AZURE_SEARCH_API_KEY', value: searchRef.listAdminKeys().primaryKey }
            { name: 'azure-storage-account-key', envName: 'AZURE_STORAGE_ACCOUNT_KEY', value: storageRef.listKeys().keys[0].value }
          ]
        }
      : {}
    env: concat(telemetry, [
      { name: 'AZURE_CLIENT_ID', value: identities.outputs.apiClientId }
      { name: 'AZURE_TENANT_ID', value: tenantId }
      { name: 'APP_ENV', value: environmentName }
      { name: 'JR_AUTH_MODE', value: keysMode ? 'keys' : 'identity' }
      // v2 access tokens carry the app id as `aud`, so the api accepts the URI and the app id.
      { name: 'API_AUDIENCE', value: apiAudiencesForApi }
      { name: 'API_TRUSTED_CALLER_OIDS', value: trustedCallerOids }
      { name: 'SELLER_ALLOWLIST', value: sellerAllowlist }
      { name: 'DEMO_LOGIN_ENABLED', value: string(demoLoginEnabled) }
      { name: 'PASSWORD_LOGIN_ENABLED', value: string(seededLoginOn) }
      { name: 'RUN_GLOBAL_CONCURRENCY', value: string(runGlobalConcurrency) }
      { name: 'RUN_STREAM_MAX_SECONDS', value: '200' }
      { name: 'RUN_REGISTRY', value: 'memory' }
      { name: 'AZURE_AI_ENDPOINT', value: foundry.outputs.endpoint }
      { name: 'AZURE_OPENAI_ENDPOINT', value: foundry.outputs.openAiEndpoint }
      { name: 'AZURE_AI_PROJECT_ENDPOINT', value: foundry.outputs.projectEndpoint }
      { name: 'AZURE_CONTENT_SAFETY_ENDPOINT', value: foundry.outputs.endpoint }
      { name: 'AZURE_VISION_ENDPOINT', value: vision.outputs.endpoint }
      { name: 'AOAI_DEPLOYMENT_CHAT', value: 'chat' }
      { name: 'AOAI_DEPLOYMENT_VISION_JUDGE', value: 'vision-judge' }
      { name: 'AOAI_DEPLOYMENT_CHAT_FALLBACK', value: 'chat-fallback' }
      { name: 'AOAI_DEPLOYMENT_KB_MODEL', value: 'kb-model' }
      { name: 'AOAI_DEPLOYMENT_EMBED', value: 'embed' }
      { name: 'CHAT_REASONING_EFFORT', value: chatReasoningEffort }
      { name: 'JUDGE_REASONING_EFFORT', value: judgeReasoningEffort }
      { name: 'FALLBACK_REASONING_EFFORT', value: fallbackReasoningEffort }
      { name: 'GUARDIAN_FIRST_PASS_DEPLOYMENT', value: 'chat' }
      // 006 campaign engine: per-call timeout before an agent falls back to chat-fallback.
      { name: 'CAMPAIGN_AGENT_TIMEOUT_SECONDS', value: '60' }
      { name: 'JUDGE_BORDERLINE_MARGIN', value: string(judgeBorderlineMargin) }
      // 007 Guardian: calibration file (relative to services/api) and the bounded code-check pool.
      { name: 'GUARDIAN_CALIBRATION_FILE', value: 'config/guardian_calibration.yaml' }
      { name: 'GUARDIAN_CODE_WORKERS', value: '2' }
      { name: 'IMAGE_MODELS_ENABLED', value: imageModelsEnabled }
      { name: 'IMAGE_MODEL_DEFAULT', value: imageModelDefault }
      { name: 'IMAGE_MODELS_ALLOWED_UMKM', value: imageAllowedUmkm }
      { name: 'IMAGE_MODEL_FALLBACK_ORDER', value: imageFallbackOrder }
      { name: 'IMAGE_ALLOW_PREVIEW_MODELS', value: string(imageAllowPreview) }
      { name: 'IMAGE_AUTO_FALLBACK', value: 'true' }
      { name: 'IMAGE_DEPLOYMENTS', value: imageDeploymentsJson }
      { name: 'IMAGE_ENDPOINTS', value: imageEndpointsJson }
      { name: 'IMAGE_RATE_LIMITS_RPM', value: imageRateLimitsJson }
      { name: 'GUARDRAIL_POLICY', value: 'jr-guardrail' }
      { name: 'CONTENT_SAFETY_BLOCKLISTS', value: 'jr-id-terms,jr-brand-banned' }
      { name: 'AZURE_SEARCH_ENDPOINT', value: search.outputs.endpoint }
      { name: 'AZURE_SEARCH_INDEX', value: 'assets-idx' }
      { name: 'AZURE_SEARCH_KNOWLEDGE_BASE', value: 'kb-umkm-playbook' }
      { name: 'AZURE_SEARCH_KNOWLEDGE_SOURCE', value: 'ks-playbooks' }
      { name: 'AZURE_SEARCH_API_VERSION', value: '2026-04-01' }
      { name: 'AZURE_COSMOS_ENDPOINT', value: cosmos.outputs.endpoint }
      { name: 'AZURE_COSMOS_DATABASE', value: 'jr' }
      { name: 'AZURE_COSMOS_EVENTS_CONTAINER', value: 'events' }
      { name: 'AZURE_STORAGE_BLOB_ENDPOINT', value: storage.outputs.blobEndpoint }
      { name: 'AZURE_STORAGE_ACCOUNT_NAME', value: storage.outputs.name }
      { name: 'SEGMENTER_MODEL', value: 'isnet-general-use' }
      { name: 'U2NET_HOME', value: '/opt/models' }
      { name: 'LIBRARY_RECONCILER_ENABLED', value: 'true' }
      { name: 'COSMOS_CONTAINER_BRANDS', value: 'brands' }
      { name: 'BRAND_RECONCILER_ENABLED', value: 'true' }
      { name: 'STORAGE_CONTAINERS', value: 'originals,library,assets,brandkits,playbooks,raw-generations,cutouts' }
      { name: 'MCP_SERVER_URL', value: '${mcpOrigin}/mcp' }
      // 011: internal tool routes accept only id-jr-mcp; tenant context tokens are signed with this key.
      { name: 'API_TOOL_CALLER_OIDS', value: apiToolCallerOids }
      { name: 'MCP_SIGNER_KEY_ID', value: mcpSignerKeyId }
      { name: 'AZURE_KEY_VAULT_ENDPOINT', value: kvUri }
      { name: 'OTEL_SERVICE_NAME', value: 'jr-api' }
      { name: 'ENABLE_INSTRUMENTATION', value: 'true' }
      // 016 FR-039: prompts and responses stay out of spans in dev (EVAL_SENSITIVE_DATA opts the eval tenant in).
      { name: 'ENABLE_SENSITIVE_DATA', value: 'false' }
      { name: 'OTEL_SEMCONV_STABILITY_OPT_IN', value: 'gen_ai_latest_experimental' }
      // 016 eval and observability. CODE_VERSION is baked into the image (azure.yaml buildArgs), not set here,
      // so an api-only azd deploy never leaves a stale value behind.
      { name: 'EVAL_TENANT_ID', value: 't-jr-eval' }
      { name: 'EVAL_SCHEDULE_CRON', value: '0 2 * * 1' }
      { name: 'EVAL_SCHEDULE_TZ', value: 'Asia/Jakarta' }
      { name: 'EVAL_MAX_IMAGE_CALLS', value: '180' }
      { name: 'EVAL_MAX_USD', value: '10' }
      { name: 'EVAL_MAX_DURATION_S', value: '10800' }
      { name: 'EVAL_FOUNDRY_ENABLED', value: 'false' }
      { name: 'EVAL_JUDGE_DEPLOYMENT', value: 'vision-judge' }
      { name: 'EVAL_SENSITIVE_DATA', value: 'false' }
      { name: 'LOG_ANALYTICS_WORKSPACE_ID', value: monitoring.outputs.workspaceCustomerId }
      { name: 'APPLICATIONINSIGHTS_RESOURCE_ID', value: monitoring.outputs.appInsightsId }
      { name: 'PLATFORM_OPS_ALLOWLIST', value: platformOpsAllowlist }
    ])
  }
}

module mcp 'modules/app/containerapp.bicep' = {
  name: 'jr-app-mcp'
  // Keys mode: the key reads in the params need local auth switched on first.
  #disable-next-line no-unnecessary-dependson
  dependsOn: [rbacRegistry, rbacKeyVault, registry, keyvault]
  params: {
    location: locationApp
    tags: tags
    name: 'ca-jr-mcp'
    serviceName: 'mcp'
    environmentId: cae.outputs.id
    identityId: identities.outputs.mcpId
    registryServer: registryServer
    registryUsername: registryUsername
    registryPassword: keysMode ? acrRef.listCredentials().passwords[0].value : ''
    exists: mcpExists
    external: true
    targetPort: 8000
    cpu: '0.5'
    memory: '1Gi'
    minReplicas: 1
    // 011 research R15: one replica on dev (the only environment) so the in-memory rate limits are exact.
    maxReplicas: 1
    probePath: '/healthz'
    kvSecrets: mcpSecrets
    env: concat(telemetry, [
      { name: 'AZURE_CLIENT_ID', value: identities.outputs.mcpClientId }
      { name: 'MCP_REQUIRE_API_KEY', value: 'true' }
      { name: 'MCP_ALLOWED_HOSTS', value: 'ca-jr-mcp.${cae.outputs.defaultDomain}' }
      // 011: no direct data access; tools call the api internal routes with id-jr-mcp.
      { name: 'INTERNAL_API_URL', value: apiInternalUrl }
      { name: 'API_AUDIENCE', value: apiAudience }
      { name: 'MCP_TENANT_KEY_SECRETS', value: join(mcpTenantIds, ',') }
      { name: 'MCP_SIGNER_KEY_ID', value: mcpSignerKeyId }
      { name: 'AZURE_KEY_VAULT_ENDPOINT', value: kvUri }
      { name: 'OTEL_SERVICE_NAME', value: 'jr-mcp' }
    ])
  }
}

// ================= Ops =================
module actionGroup 'modules/ops/action-group.bicep' = {
  name: 'jr-action-group'
  params: { envName: environmentName, tags: tags, ownerEmail: owner, teamsWebhook: alertTeamsWebhook }
}

module alerts 'modules/ops/alerts.bicep' = {
  name: 'jr-alerts'
  params: {
    location: locationApp
    envName: environmentName
    tags: tags
    actionGroupId: actionGroup.outputs.id
    appInsightsId: monitoring.outputs.appInsightsId
    foundryId: foundry.outputs.id
    apiAppId: api.outputs.id
    enabledEngineIds: enabledEngineIds
    budgetAmount: budgetAmount
  }
}

// 013: brand health workbook on appi-jr-{env}. Container app ids are built by name so ca-jr-web can
// take the workbook link (OPS_WORKBOOK_URL) without a dependency cycle.
module workbook 'modules/ops/workbook.bicep' = {
  name: 'jr-workbook'
  params: {
    location: locationApp
    envName: environmentName
    tags: tags
    tenantId: tenantId
    appInsightsId: monitoring.outputs.appInsightsId
    containerAppIds: [
      resourceId('Microsoft.App/containerApps', 'ca-jr-web')
      resourceId('Microsoft.App/containerApps', 'ca-jr-api')
      resourceId('Microsoft.App/containerApps', 'ca-jr-mcp')
    ]
    cosmosId: cosmos.outputs.id
    searchId: search.outputs.id
    foundryId: foundry.outputs.id
  }
}

module budget 'modules/ops/budget.bicep' = {
  name: 'jr-budget'
  params: {
    envName: environmentName
    amount: budgetAmount
    startDate: empty(budgetStartDate) ? budgetStartNow : budgetStartDate
    ownerEmail: owner
    actionGroupId: actionGroup.outputs.id
  }
}

module diagnostics 'modules/ops/diagnostics.bicep' = {
  name: 'jr-diagnostics'
  dependsOn: [storage, models]
  params: {
    workspaceId: monitoring.outputs.workspaceId
    foundryName: foundry.outputs.name
    visionName: vision.outputs.name
    searchName: search.outputs.name
    cosmosName: cosmos.outputs.name
    storageName: storageName
    vaultName: keyvault.outputs.name
  }
}

// ================= Outputs (no secrets) =================
output AZURE_RESOURCE_GROUP string = resourceGroup().name
output AZURE_TENANT_ID string = tenantId
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = registry.outputs.loginServer
output AZURE_CONTAINER_REGISTRY_NAME string = registry.outputs.name
output AZURE_CONTAINER_ENVIRONMENT_NAME string = cae.outputs.name
output AZURE_CONTAINER_ENVIRONMENT_DEFAULT_DOMAIN string = cae.outputs.defaultDomain
output AZURE_AI_ACCOUNT_NAME string = foundry.outputs.name
output AZURE_AI_ENDPOINT string = foundry.outputs.endpoint
output AZURE_OPENAI_ENDPOINT string = foundry.outputs.openAiEndpoint
output AZURE_CONTENT_SAFETY_ENDPOINT string = foundry.outputs.endpoint
output AZURE_AI_PROJECT_NAME string = foundry.outputs.projectName
output AZURE_AI_PROJECT_ENDPOINT string = foundry.outputs.projectEndpoint
output AZURE_AI_PROJECT_ID string = foundry.outputs.projectId
output AZURE_VISION_ACCOUNT_NAME string = vision.outputs.name
output AZURE_VISION_ENDPOINT string = vision.outputs.endpoint
output AZURE_SEARCH_ENDPOINT string = search.outputs.endpoint
output AZURE_SEARCH_NAME string = search.outputs.name
output AZURE_COSMOS_ENDPOINT string = cosmos.outputs.endpoint
output AZURE_COSMOS_ACCOUNT_NAME string = cosmos.outputs.name
output AZURE_STORAGE_BLOB_ENDPOINT string = storage.outputs.blobEndpoint
output AZURE_STORAGE_ACCOUNT_NAME string = storage.outputs.name
output AZURE_KEY_VAULT_ENDPOINT string = keyvault.outputs.uri
output AZURE_KEY_VAULT_NAME string = keyvault.outputs.name
output AZURE_WORKBOOK_ID string = workbook.outputs.id
output AZURE_LOG_ANALYTICS_NAME string = monitoring.outputs.workspaceName
output LOG_ANALYTICS_WORKSPACE_ID string = monitoring.outputs.workspaceCustomerId
output APPLICATIONINSIGHTS_CONNECTION_STRING string = monitoring.outputs.appInsightsConnectionString
output SERVICE_WEB_URI string = web.outputs.uri
output SERVICE_WEB_NAME string = web.outputs.name
output SERVICE_API_URI string = apiInternalUrl
output SERVICE_API_NAME string = api.outputs.name
output SERVICE_MCP_URI string = mcp.outputs.uri
output SERVICE_MCP_NAME string = mcp.outputs.name
output AZURE_WEB_IDENTITY_CLIENT_ID string = identities.outputs.webClientId
output AZURE_WEB_IDENTITY_PRINCIPAL_ID string = identities.outputs.webPrincipalId
output AZURE_API_IDENTITY_CLIENT_ID string = identities.outputs.apiClientId
output AZURE_API_IDENTITY_PRINCIPAL_ID string = identities.outputs.apiPrincipalId
output AZURE_MCP_IDENTITY_CLIENT_ID string = identities.outputs.mcpClientId
output AZURE_MCP_IDENTITY_PRINCIPAL_ID string = identities.outputs.mcpPrincipalId
output AZURE_SEARCH_PRINCIPAL_ID string = search.outputs.principalId
output AZURE_AI_PROJECT_PRINCIPAL_ID string = foundry.outputs.projectPrincipalId
output JR_API_APP_ID string = resolvedApiAppId
output JR_WEB_APP_CLIENT_ID string = resolvedWebClientId
output API_AUDIENCE string = apiAudience
@description('Value for the api API_AUDIENCE (URI and app id; v2 tokens use the app id as aud)')
output API_AUDIENCES_API string = apiAudiencesForApi
output API_TRUSTED_CALLER_OIDS string = trustedCallerOids
output API_TOOL_CALLER_OIDS string = apiToolCallerOids
output MCP_SIGNER_KEY_ID string = mcpSignerKeyId
output MCP_TENANT_KEY_SECRETS string = join(mcpTenantIds, ',')
output IMAGE_MODELS_ENABLED string = imageModelsEnabled
output IMAGE_MODEL_DEFAULT string = imageModelDefault
output IMAGE_MODELS_ALLOWED_UMKM string = imageAllowedUmkm
output IMAGE_MODEL_FALLBACK_ORDER string = imageFallbackOrder
output IMAGE_DEPLOYMENTS string = imageDeploymentsJson
output IMAGE_ENDPOINTS string = imageEndpointsJson
output IMAGE_RATE_LIMITS_RPM string = imageRateLimitsJson
output CHAT_REASONING_EFFORT string = chatReasoningEffort
output JUDGE_REASONING_EFFORT string = judgeReasoningEffort
output FALLBACK_REASONING_EFFORT string = fallbackReasoningEffort
output JR_ROLE_ASSIGNMENTS_IN_PLACE bool = rbacInPlace
@description('Effective data-plane auth mode (identity or keys); never the keys themselves')
output JR_AUTH_MODE_EFFECTIVE string = keysMode ? 'keys' : 'identity'
@description('Every ARM role assignment this template makes when deployRoleAssignments is true (read by infra/scripts/grant-rbac.sh)')
output JR_ROLE_ASSIGNMENT_PLAN array = map(roleAssignmentPlanAll, p => {
  ref: p.ref
  principalId: p.principalId
  principalType: p.principalType
  roleId: p.roleId
  scope: p.kind == 'cognitive'
    ? resourceId('Microsoft.CognitiveServices/accounts', p.target)
    : p.kind == 'project'
        ? '${resourceId('Microsoft.CognitiveServices/accounts', p.target)}/projects/${p.sub}'
        : p.kind == 'search'
            ? resourceId('Microsoft.Search/searchServices', p.target)
            : p.kind == 'storage'
                ? resourceId('Microsoft.Storage/storageAccounts', p.target)
                : p.kind == 'container'
                    ? '${resourceId('Microsoft.Storage/storageAccounts', p.target)}/blobServices/default/containers/${p.sub}'
                    : p.kind == 'kv'
                        ? resourceId('Microsoft.KeyVault/vaults', p.target)
                        : p.kind == 'workspace'
                            ? resourceId('Microsoft.OperationalInsights/workspaces', p.target)
                            : p.kind == 'secret'
                                ? '${resourceId('Microsoft.KeyVault/vaults', p.target)}/secrets/${p.sub}'
                                : p.kind == 'key'
                                    ? '${resourceId('Microsoft.KeyVault/vaults', p.target)}/keys/${p.sub}'
                                    : resourceId('Microsoft.ContainerRegistry/registries', p.target)
})
