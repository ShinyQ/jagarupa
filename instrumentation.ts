// Next.js server startup hook: Azure Monitor OpenTelemetry export for the
// Node.js server only (never the edge runtime or the browser bundle). The
// Azure Monitor distro registers the W3C trace context propagator, so
// `internalFetch` spans (`jr.web.internal_fetch`) and the api share one trace
// id per run (016 FR-040). Query strings (SAS) and the rater invite token in
// the `/rate/<token>` path are scrubbed from HTTP span attributes and the span
// name before export (016 FR-039).
const URL_ATTRIBUTES = [
  "url.full",
  "url.query",
  "url.path",
  "http.url",
  "http.target",
  "http.route",
  "next.route",
];
const RATE_TOKEN = /\/rate\/[^/?#]+/g;

type Writable = {
  name?: string;
  attributes?: Record<string, unknown>;
  setAttribute(key: string, value: string): unknown;
  updateName?(name: string): unknown;
};

function scrubPath(value: string): string {
  return value.replace(RATE_TOKEN, "/rate/[token]");
}

function scrubQuery(value: string): string {
  const index = value.indexOf("?");
  const path = scrubPath(index === -1 ? value : value.slice(0, index));
  return index === -1 ? path : `${path}?[redacted]`;
}

function scrub(span: Writable) {
  for (const key of URL_ATTRIBUTES) {
    const value = span.attributes?.[key];
    if (typeof value !== "string") continue;
    const next = key === "url.query" ? "[redacted]" : scrubQuery(value);
    if (next !== value) span.setAttribute(key, next);
  }
  if (span.name && span.updateName) {
    const name = scrubPath(span.name);
    if (name !== span.name) span.updateName(name);
  }
}

const scrubUrlQuery = {
  onStart(span: Writable) {
    scrub(span);
  },
  // Attributes set after start (route resolution) are scrubbed again on end:
  // the exporter reads the same attribute map.
  onEnd(span: Writable) {
    const attributes = span.attributes;
    if (!attributes) return;
    for (const key of URL_ATTRIBUTES) {
      const value = attributes[key];
      if (typeof value === "string") {
        attributes[key] = key === "url.query" ? "[redacted]" : scrubQuery(value);
      }
    }
  },
  forceFlush: () => Promise.resolve(),
  shutdown: () => Promise.resolve(),
};

export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const connectionString = process.env.APPLICATIONINSIGHTS_CONNECTION_STRING;
  if (!connectionString) return;

  process.env.OTEL_SERVICE_NAME ||= "jr-web";
  const { useAzureMonitor } = await import("@azure/monitor-opentelemetry");
  type Options = NonNullable<Parameters<typeof useAzureMonitor>[0]>;
  useAzureMonitor({
    azureMonitorExporterOptions: { connectionString },
    spanProcessors: [
      scrubUrlQuery as unknown as NonNullable<
        Options["spanProcessors"]
      >[number],
    ],
  });
}
