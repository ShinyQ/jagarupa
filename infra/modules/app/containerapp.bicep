param location string
param tags object
param name string
@description('azd service name (web, api, mcp)')
param serviceName string
param environmentId string
param identityId string
@description('ACR login server; empty until AcrPull exists (ACA exchanges the identity token at every revision, even for public images)')
param registryServer string
@description('True once azd has deployed an image; the current image is kept on re-provision')
param exists bool
param external bool
param targetPort int
param cpu string
param memory string
param minReplicas int
param maxReplicas int
param probePath string
@description('[{name, value}] plain settings (never secrets)')
param env array
@description('[{name, keyVaultUrl, envName}] Key Vault references resolved with the app identity')
param kvSecrets array = []
@description('JR_AUTH_MODE=keys (dev-only): ACR admin user name; empty uses the managed identity')
param registryUsername string = ''
@secure()
@description('JR_AUTH_MODE=keys (dev-only): ACR admin password, stored only as the Container App secret acr-password')
param registryPassword string = ''
@secure()
@description('JR_AUTH_MODE=keys (dev-only): {items: [{name, envName, value}]} account keys stored only as Container App secrets')
param keySecrets object = {}
param allowedOrigins array = []

var placeholderImage = 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'

module fetchImage 'fetch-container-image.bicep' = {
  name: '${name}-image'
  params: { name: name, exists: exists }
}

var currentImage = exists ? fetchImage.outputs.image : placeholderImage
var isPlaceholder = currentImage == placeholderImage
var keySecretItems = keySecrets.?items ?? []
var useRegistryPassword = !empty(registryServer) && !empty(registryUsername)
var secretEnv = concat(
  map(kvSecrets, s => { name: s.envName, secretRef: s.name }),
  map(keySecretItems, s => { name: s.envName, secretRef: s.name })
)
// Health probes only apply to real images (the placeholder listens on port 80).
var probes = !isPlaceholder
  ? [
      { type: 'Liveness', httpGet: { path: probePath, port: targetPort }, periodSeconds: 10, failureThreshold: 3 }
      { type: 'Readiness', httpGet: { path: probePath, port: targetPort }, periodSeconds: 10, failureThreshold: 3 }
      { type: 'Startup', httpGet: { path: probePath, port: targetPort }, periodSeconds: 5, failureThreshold: 30 }
    ]
  : []

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: name
  location: location
  tags: union(tags, { 'azd-service-name': serviceName })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identityId}': {} }
  }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: external
        targetPort: targetPort
        transport: 'http'
        allowInsecure: false
        corsPolicy: empty(allowedOrigins) ? null : { allowedOrigins: allowedOrigins }
      }
      registries: empty(registryServer)
        ? []
        : useRegistryPassword
            ? [{ server: registryServer, username: registryUsername, passwordSecretRef: 'acr-password' }]
            : [{ server: registryServer, identity: identityId }]
      secrets: concat(
        map(kvSecrets, s => { name: s.name, keyVaultUrl: s.keyVaultUrl, identity: identityId }),
        map(keySecretItems, s => { name: s.name, value: s.value }),
        useRegistryPassword ? [{ name: 'acr-password', value: registryPassword }] : []
      )
    }
    template: {
      containers: [
        {
          name: serviceName
          image: currentImage
          resources: { cpu: json(cpu), memory: memory }
          env: concat(env, secretEnv)
          probes: probes
        }
      ]
      scale: { minReplicas: minReplicas, maxReplicas: maxReplicas }
    }
  }
}

output id string = app.id
output name string = app.name
output fqdn string = app.properties.configuration.ingress.fqdn
output uri string = 'https://${app.properties.configuration.ingress.fqdn}'
