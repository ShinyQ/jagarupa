extension microsoftGraphV1

param envName string
param tenantId string
@description('id-jr-web principal id (federated credential subject)')
param webIdentityPrincipalId string
@description('https://ca-jr-web.<defaultDomain>')
param webOrigin string

var azureCliAppId = '04b07795-8ddb-461a-bbee-02f9e1bf7b46'
var apiIdentifierUri = 'api://jr-api-${envName}'
var scopeId = guid(tenantId, 'jr-api-${envName}', 'user_impersonation')

resource apiApp 'Microsoft.Graph/applications@v1.0' = {
  uniqueName: 'jr-api-${envName}'
  displayName: 'jr-api-${envName}'
  signInAudience: 'AzureADMyOrg'
  identifierUris: [apiIdentifierUri]
  api: {
    requestedAccessTokenVersion: 2
    oauth2PermissionScopes: [
      {
        id: scopeId
        value: 'user_impersonation'
        type: 'User'
        isEnabled: true
        adminConsentDisplayName: 'Access the JagaRupa api (${envName})'
        adminConsentDescription: 'Local development access to the JagaRupa api.'
        userConsentDisplayName: 'Access the JagaRupa api (${envName})'
        userConsentDescription: 'Local development access to the JagaRupa api.'
      }
    ]
    preAuthorizedApplications: [
      { appId: azureCliAppId, delegatedPermissionIds: [scopeId] }
    ]
  }
}

resource apiSp 'Microsoft.Graph/servicePrincipals@v1.0' = {
  appId: apiApp.appId
}

resource webApp 'Microsoft.Graph/applications@v1.0' = {
  uniqueName: 'jr-web-${envName}'
  displayName: 'jr-web-${envName}'
  signInAudience: 'AzureADMultipleOrgs'
  web: {
    redirectUris: [
      '${webOrigin}/api/auth/callback/azure-ad'
      'http://localhost:3000/api/auth/callback/azure-ad'
    ]
    implicitGrantSettings: { enableIdTokenIssuance: false, enableAccessTokenIssuance: false }
  }
  requiredResourceAccess: [
    {
      resourceAppId: '00000003-0000-0000-c000-000000000000'
      resourceAccess: [
        { id: '37f7f235-527c-4136-accd-4a02d197296e', type: 'Scope' } // openid
        { id: '14dad69e-099b-42c9-810b-d002981feec1', type: 'Scope' } // profile
        { id: '64a6cdd6-aab1-4aaf-94b8-3cc8405e90d0', type: 'Scope' } // email
      ]
    }
  ]

  resource fic 'federatedIdentityCredentials@v1.0' = {
    name: '${webApp.uniqueName}/mi-id-jr-web'
    issuer: '${environment().authentication.loginEndpoint}${tenantId}/v2.0'
    subject: webIdentityPrincipalId
    audiences: ['api://AzureADTokenExchange']
    description: 'id-jr-web managed identity signs the web client assertion (no client secret)'
  }
}

resource webSp 'Microsoft.Graph/servicePrincipals@v1.0' = {
  appId: webApp.appId
}

output apiAppId string = apiApp.appId
output apiAudience string = apiIdentifierUri
output webAppClientId string = webApp.appId
output apiSpId string = apiSp.id
output webSpId string = webSp.id
