// wb-jr-{env}: brand health and operations workbook (feature 013, contracts/workbook.md).
// Data source appi-jr-{env}; row 4 reads Azure Monitor platform metrics of the listed resources.
param location string
param envName string
param tags object
param tenantId string
param appInsightsId string
param containerAppIds array
param cosmosId string
param searchId string
param foundryId string

var template = loadTextContent('../../monitoring/wb-jr.workbook.json')
// Tokens in the JSON: "__CONTAINER_APP_IDS__" (quoted, becomes a JSON array) and __APPI_ID__,
// __COSMOS_ID__, __SEARCH_ID__, __FOUNDRY_ID__ inside string values (resource ids contain no quotes).
var serialized = replace(replace(replace(replace(replace(template,
  '"__CONTAINER_APP_IDS__"', string(containerAppIds)),
  '__APPI_ID__', appInsightsId),
  '__COSMOS_ID__', cosmosId),
  '__SEARCH_ID__', searchId),
  '__FOUNDRY_ID__', foundryId)

resource wb 'Microsoft.Insights/workbooks@2023-06-01' = {
  name: guid(resourceGroup().id, 'wb-jr-${envName}')
  location: location
  tags: tags
  kind: 'shared'
  properties: {
    displayName: 'wb-jr-${envName}'
    category: 'workbook'
    sourceId: appInsightsId
    serializedData: serialized
  }
}

output id string = wb.id
output portalUrl string = 'https://portal.azure.com/#@${tenantId}/resource${wb.id}/workbook'
