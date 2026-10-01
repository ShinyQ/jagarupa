// Starter alerts (research R18): A1, A4, A5, A6, A7, A15; 011 adds A17 and A18 (MCP).
// 016 adds rules as data from infra/monitoring/alert-rules.yaml (end of this file).
param location string
param envName string
param tags object
param actionGroupId string
param appInsightsId string
param foundryId string
param apiAppId string
@description('016: enabled image engine ids (IMAGE_MODELS_ENABLED); perEngine rules get one alert per engine')
param enabledEngineIds array = []
@description('016: monthly budget in USD (JR_BUDGET_AMOUNT) for the A22 projection')
param budgetAmount int = 150

var actions = { actionGroups: [actionGroupId] }

resource a1 'Microsoft.Insights/scheduledQueryRules@2023-03-15-preview' = {
  name: 'alert-jr-${envName}-a1-image-429'
  location: location
  tags: tags
  properties: {
    displayName: 'A1 image deployment 429s'
    severity: 2
    enabled: true
    scopes: [appInsightsId]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      allOf: [
        {
          query: 'dependencies | where resultCode == "429" and (target has "image-" or name has "image-")'
          timeAggregation: 'Count'
          operator: 'GreaterThan'
          threshold: 3
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    actions: actions
  }
}

resource a15 'Microsoft.Insights/scheduledQueryRules@2023-03-15-preview' = {
  name: 'alert-jr-${envName}-a15-mcp-401'
  location: location
  tags: tags
  properties: {
    displayName: 'A15 mcp unauthorized burst'
    severity: 3
    enabled: true
    scopes: [appInsightsId]
    evaluationFrequency: 'PT15M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'requests | where cloud_RoleName == "jr-mcp" and resultCode == "401"'
          timeAggregation: 'Count'
          operator: 'GreaterThan'
          threshold: 50
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    actions: actions
  }
}

// 011: the api found a tools/list hash that differs from contracts/mcp/tools.sha256 (tool poisoning guard).
resource a17 'Microsoft.Insights/scheduledQueryRules@2023-03-15-preview' = {
  name: 'alert-jr-${envName}-a17-mcp-tool-drift'
  location: location
  tags: tags
  properties: {
    displayName: 'A17 mcp tool list drift'
    severity: 2
    enabled: true
    scopes: [appInsightsId]
    evaluationFrequency: 'PT15M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'union traces, customEvents | where cloud_RoleName == "jr-api" | where name == "jagarupa.mcp.hash_drift" or message has "jagarupa.mcp.hash_drift"'
          timeAggregation: 'Count'
          operator: 'GreaterThan'
          threshold: 0
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    actions: actions
  }
}

// 011 research R8: the workflow fell back to in-process services instead of MCP.
resource a18 'Microsoft.Insights/scheduledQueryRules@2023-03-15-preview' = {
  name: 'alert-jr-${envName}-a18-mcp-fallback'
  location: location
  tags: tags
  properties: {
    displayName: 'A18 mcp fallback burst'
    severity: 3
    enabled: true
    scopes: [appInsightsId]
    evaluationFrequency: 'PT15M'
    windowSize: 'PT15M'
    criteria: {
      allOf: [
        {
          query: 'union requests, dependencies | where cloud_RoleName == "jr-api" | where tostring(customDimensions["jagarupa.mcp.fallback"]) == "true"'
          timeAggregation: 'Count'
          operator: 'GreaterThan'
          threshold: 5
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    actions: actions
  }
}

resource a4 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-jr-${envName}-a4-rai-rejected'
  location: 'global'
  tags: tags
  properties: {
    description: 'A4 guardrail rejections spike'
    severity: 3
    enabled: true
    scopes: [foundryId]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT15M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'rai'
          criterionType: 'StaticThresholdCriterion'
          metricName: 'RAIRejectedRequests'
          metricNamespace: 'Microsoft.CognitiveServices/accounts'
          operator: 'GreaterThan'
          threshold: 10
          timeAggregation: 'Total'
        }
      ]
    }
    actions: [{ actionGroupId: actionGroupId }]
  }
}

var appMetricAlerts = [
  { id: 'a5-api-replicas', desc: 'A5 api has no replica', sev: 1, metric: 'Replicas', op: 'LessThan', threshold: 1, agg: 'Minimum', window: 'PT5M', dims: [] }
  { id: 'a6-api-restarts', desc: 'A6 api restarts', sev: 2, metric: 'RestartCount', op: 'GreaterThan', threshold: 2, agg: 'Maximum', window: 'PT15M', dims: [] }
  { id: 'a7-api-5xx', desc: 'A7 api 5xx', sev: 2, metric: 'Requests', op: 'GreaterThan', threshold: 5, agg: 'Total', window: 'PT5M', dims: [{ name: 'statusCodeCategory', operator: 'Include', values: ['5xx'] }] }
]

resource appAlerts 'Microsoft.Insights/metricAlerts@2018-03-01' = [for a in appMetricAlerts: {
  name: 'alert-jr-${envName}-${a.id}'
  location: 'global'
  tags: tags
  properties: {
    description: a.desc
    severity: a.sev
    enabled: true
    scopes: [apiAppId]
    evaluationFrequency: 'PT1M'
    windowSize: a.window
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'm'
          criterionType: 'StaticThresholdCriterion'
          metricName: a.metric
          metricNamespace: 'Microsoft.App/containerApps'
          operator: a.op
          threshold: a.threshold
          timeAggregation: a.agg
          dimensions: a.dims
        }
      ]
    }
    actions: [{ actionGroupId: actionGroupId }]
  }
}]

// ================= 016: alert rules as data (FR-047, FR-048) =================
// Thresholds, windows and minimum samples live in the YAML; changing them needs no code change.
var ruleCatalog = loadYamlContent('../../monitoring/alert-rules.yaml')
var logRules = filter(ruleCatalog.rules, r => r.kind == 'log' && r.scope == 'appi')
var singleLogRules = map(filter(logRules, r => !r.perEngine), r => {
  rule: r
  suffix: substring(r.name, 3)
  engine: ''
})
var perEngineRules = filter(logRules, r => r.perEngine)
var engineCount = length(enabledEngineIds)
var engineLogRules = [for i in range(0, length(perEngineRules) * engineCount): {
  rule: perEngineRules[i / engineCount]
  suffix: '${substring(perEngineRules[i / engineCount].name, 3)}-${toLower(replace(enabledEngineIds[i % engineCount], '.', '-'))}'
  engine: enabledEngineIds[i % engineCount]
}]
var expandedLogRules = concat(singleLogRules, engineLogRules)

func isoDuration(minutes int) string => minutes == 1440 ? 'P1D' : (minutes % 60 == 0 ? 'PT${minutes / 60}H' : 'PT${minutes}M')

func renderQuery(query string, minSample int, engine string, budget int) string =>
  replace(replace(replace(query, '{minSample}', string(minSample)), '{engine}', engine), '{budgetAmount}', string(budget))

resource dataAlerts 'Microsoft.Insights/scheduledQueryRules@2023-12-01' = [for x in expandedLogRules: {
  name: 'alert-jr-${envName}-${toLower(x.rule.id)}-${x.suffix}'
  location: location
  tags: tags
  properties: {
    displayName: empty(x.engine) ? '${x.rule.id} ${x.rule.name}' : '${x.rule.id} ${x.rule.name} ${x.engine}'
    description: 'Runbook: ${x.rule.runbook}. Minimum sample ${x.rule.minSample}. Source: infra/monitoring/alert-rules.yaml ${ruleCatalog.version}.'
    severity: x.rule.severity
    enabled: x.rule.enabled
    scopes: [appInsightsId]
    evaluationFrequency: isoDuration(x.rule.frequencyMinutes)
    windowSize: isoDuration(x.rule.windowMinutes)
    autoMitigate: true
    criteria: {
      allOf: [
        {
          query: renderQuery(x.rule.query, x.rule.minSample, x.engine, budgetAmount)
          timeAggregation: 'Maximum'
          metricMeasureColumn: 'value'
          operator: x.rule.operator
          threshold: x.rule.threshold
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    actions: actions
  }
}]

output dataAlertNames array = [for (x, i) in expandedLogRules: dataAlerts[i].name]
