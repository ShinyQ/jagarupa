param location string
param envName string
param tags object
param workspaceId string

resource wb 'Microsoft.Insights/workbooks@2023-06-01' = {
  name: guid(resourceGroup().id, 'wb-jr-${envName}')
  location: location
  tags: tags
  kind: 'shared'
  properties: {
    displayName: 'wb-jr-${envName}'
    category: 'workbook'
    sourceId: workspaceId
    serializedData: loadTextContent('../../monitoring/wb-jr.workbook.json')
  }
}

output id string = wb.id
