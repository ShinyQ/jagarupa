// Next.js server startup hook: Azure Monitor OpenTelemetry export for the
// Node.js server only (never the edge runtime or the browser bundle).
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const connectionString = process.env.APPLICATIONINSIGHTS_CONNECTION_STRING;
  if (!connectionString) return;

  process.env.OTEL_SERVICE_NAME ||= "jr-web";
  const { useAzureMonitor } = await import("@azure/monitor-opentelemetry");
  useAzureMonitor({ azureMonitorExporterOptions: { connectionString } });
}
