import {
  type Attributes,
  context,
  propagation,
  type Span,
  SpanKind,
  SpanStatusCode,
  trace,
} from "@opentelemetry/api";
import "server-only";

import {
  ATTRIBUTE_TYPES,
  type AttributeName,
  DEPRECATED_ALIASES,
  FORBIDDEN_NAMES,
} from "./attributes";

/**
 * Server-side span helpers (016 FR-039, FR-040). Attribute names come from the
 * generated registry; values are type checked and redacted (no long strings,
 * URLs, SAS, emails or phone numbers). No browser-side telemetry exists.
 */

export type CanonicalValue = string | number | boolean | string[];
export type CanonicalAttributes = Partial<
  Record<AttributeName, CanonicalValue | null | undefined>
>;

const REDACTED = "[redacted]";
const MAX_CHARS = 200;
const UNSAFE = [
  /[a-z][a-z0-9+.-]*:\/\//i,
  /(^|[?&])(sig|se|sv|sp)=/i,
  /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}/,
  /(?:^|[^\w-])(?:(?:\+|00)?62|0)8\d{1,3}[\s.-]?\d{3,4}[\s.-]?\d{3,5}(?!\w)/,
];

function redact(value: string): string {
  if (value.length > MAX_CHARS || UNSAFE.some((re) => re.test(value))) {
    return REDACTED;
  }
  return value;
}

function coerce(
  name: AttributeName,
  value: CanonicalValue,
): CanonicalValue | undefined {
  switch (ATTRIBUTE_TYPES[name]) {
    case "bool":
      return typeof value === "boolean" ? value : undefined;
    case "int":
      return typeof value === "number" && Number.isInteger(value)
        ? value
        : undefined;
    case "double":
      return typeof value === "number" && Number.isFinite(value)
        ? value
        : undefined;
    case "string[]":
      return Array.isArray(value)
        ? value.slice(0, 20).map((v) => redact(String(v)))
        : undefined;
    default:
      return Array.isArray(value) ? undefined : redact(String(value));
  }
}

/** Registry-checked attributes; unknown, deprecated or mistyped ones are dropped. */
export function canonicalAttributes(attrs: CanonicalAttributes): Attributes {
  const out: Attributes = {};
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    if (
      !(key in ATTRIBUTE_TYPES) ||
      key in DEPRECATED_ALIASES ||
      FORBIDDEN_NAMES.includes(key)
    ) {
      continue;
    }
    const safe = coerce(key as AttributeName, value);
    if (safe !== undefined) out[key] = safe;
  }
  return out;
}

export function setCanonical(span: Span, attrs: CanonicalAttributes): void {
  span.setAttributes(canonicalAttributes(attrs));
}

/** Run `fn` inside an active span; errors are recorded and rethrown. */
export async function withSpan<T>(
  name: string,
  attrs: CanonicalAttributes,
  fn: (span: Span) => Promise<T>,
  options: { kind?: SpanKind; extra?: Attributes } = {},
): Promise<T> {
  const tracer = trace.getTracer("jagarupa-web");
  return tracer.startActiveSpan(
    name,
    {
      kind: options.kind ?? SpanKind.INTERNAL,
      attributes: { ...options.extra, ...canonicalAttributes(attrs) },
    },
    async (span) => {
      try {
        return await fn(span);
      } catch (error) {
        span.setStatus({ code: SpanStatusCode.ERROR });
        throw error;
      } finally {
        span.end();
      }
    },
  );
}

/** W3C `traceparent` / `tracestate` of the active context into `headers`. */
export function injectTraceContext(headers: Headers): void {
  propagation.inject(context.active(), headers, {
    set: (carrier, key, value) => carrier.set(key, value),
  });
}
