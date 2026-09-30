// Reads the image azd deployed so re-provisioning keeps it (separate deployment avoids a
// circular reference with the container app of the same name).
param name string
param exists bool

resource existingApp 'Microsoft.App/containerApps@2024-03-01' existing = if (exists) {
  name: name
}

output image string = exists ? existingApp!.properties.template.containers[0].image : ''
