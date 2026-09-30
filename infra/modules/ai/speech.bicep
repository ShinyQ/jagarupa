// 015 voice brief: optional dedicated Speech account (JR_DEPLOY_SPEECH_DEDICATED=true), used only if
// spike S12 shows id-ID fast transcription is unavailable or too slow on ai-jr-eus2-*. Keyless.
@description('locationSpeech (default eastus2); named in the voice consent text')
param location string
@description('spch-jr-{env}-{token}')
param name string
param tags object

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: name
  location: location
  tags: tags
  kind: 'SpeechServices'
  sku: { name: 'S0' }
  properties: {
    customSubDomainName: name
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    networkAcls: { defaultAction: 'Allow' }
  }
}

output id string = account.id
output name string = account.name
output endpoint string = 'https://${name}.cognitiveservices.azure.com/'
