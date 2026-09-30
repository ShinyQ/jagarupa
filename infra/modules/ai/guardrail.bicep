@description('AIServices account that holds the guardrail (eus2, and eus when image-mai is on)')
param accountName string
@description('Reference the blocklists from the policy. ARM preflight rejects references to blocklists that do not exist yet, so the first provision creates them and post-provision flips this on (JR_GUARDRAIL_BLOCKLISTS_READY).')
param attachBlocklists bool = false

var blocklists = ['jr-id-terms', 'jr-brand-banned']
var harm = [
  { name: 'Hate', level: 'Low' }
  { name: 'Sexual', level: 'Low' }
  { name: 'Selfharm', level: 'Low' }
  { name: 'Violence', level: 'Medium' }
]
var harmFilters = flatten(map(harm, h => [
  { name: h.name, severityThreshold: h.level, blocking: true, enabled: true, source: 'Prompt' }
  { name: h.name, severityThreshold: h.level, blocking: true, enabled: true, source: 'Completion' }
]))

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: accountName
}

// Child writes on one account must be serialized (RequestConflict otherwise).
@batchSize(1)
resource lists 'Microsoft.CognitiveServices/accounts/raiBlocklists@2025-06-01' = [for b in blocklists: {
  parent: account
  name: b
  properties: { description: 'JagaRupa ${b} (items synced by post-provision from infra/data/blocklists)' }
}]

resource policy 'Microsoft.CognitiveServices/accounts/raiPolicies@2025-06-01' = {
  parent: account
  name: 'jr-guardrail'
  dependsOn: [lists]
  properties: {
    basePolicyName: 'Microsoft.DefaultV2'
    mode: 'Blocking'
    contentFilters: concat(harmFilters, [
      { name: 'Jailbreak', blocking: true, enabled: true, source: 'Prompt' }
      { name: 'Indirect Attack', blocking: true, enabled: true, source: 'Prompt' }
      { name: 'Protected Material Text', blocking: true, enabled: true, source: 'Completion' }
      { name: 'Protected Material Code', blocking: false, enabled: true, source: 'Completion' }
    ])
    customBlocklists: !attachBlocklists ? [] : flatten(map(blocklists, b => [
      { blocklistName: b, blocking: true, source: 'Prompt' }
      { blocklistName: b, blocking: true, source: 'Completion' }
    ]))
  }
}

output policyName string = policy.name
