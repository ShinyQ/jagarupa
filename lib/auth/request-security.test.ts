import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { enforceSameOrigin, isSameOriginRequest } from "./request-security";

const PUBLIC = "https://ca-jr-web.example.azurecontainerapps.io";
const INTERNAL = "http://10.0.0.12:3000/api/v1/auth/password";

function req(headers: Record<string, string>, method = "POST", url = INTERNAL): Request {
  return new Request(url, { method, headers });
}

describe("isSameOriginRequest", () => {
  test("allows the proxied public origin when TRUST_PROXY is true", () => {
    const request = req({
      origin: PUBLIC,
      host: "10.0.0.12:3000",
      "x-forwarded-proto": "https",
      "x-forwarded-host": "ca-jr-web.example.azurecontainerapps.io, internal",
    });
    assert.equal(isSameOriginRequest(request, { TRUST_PROXY: "true" }), true);
  });

  test("allows the public origin from the Host header behind TLS ingress", () => {
    const request = req({
      origin: PUBLIC,
      host: "ca-jr-web.example.azurecontainerapps.io",
      "x-forwarded-proto": "https",
    });
    assert.equal(isSameOriginRequest(request, { TRUST_PROXY: "true" }), true);
  });

  test("blocks a mismatched origin", () => {
    const request = req({
      origin: "https://evil.example",
      host: "ca-jr-web.example.azurecontainerapps.io",
      "x-forwarded-proto": "https",
    });
    assert.equal(isSameOriginRequest(request, { TRUST_PROXY: "true", APP_ORIGINS: PUBLIC }), false);
  });

  test("blocks a scheme or port mismatch", () => {
    const env = { APP_ORIGINS: PUBLIC };
    assert.equal(isSameOriginRequest(req({ origin: "http://ca-jr-web.example.azurecontainerapps.io" }), env), false);
    assert.equal(isSameOriginRequest(req({ origin: `${PUBLIC}:8443` }), env), false);
  });

  test("ignores a spoofed x-forwarded-host when TRUST_PROXY is false", () => {
    const request = req({
      origin: "https://evil.example",
      host: "10.0.0.12:3000",
      "x-forwarded-proto": "https",
      "x-forwarded-host": "evil.example",
    });
    assert.equal(isSameOriginRequest(request, {}), false);
    assert.equal(isSameOriginRequest(request, { TRUST_PROXY: "true" }), true);
  });

  test("allows origins from the APP_ORIGINS allowlist", () => {
    const env = { APP_ORIGINS: "http://localhost:3000, http://127.0.0.1:3000" };
    const url = "http://localhost:3000/api/v1/auth/password";
    assert.equal(isSameOriginRequest(req({ origin: "http://127.0.0.1:3000" }, "POST", url), env), true);
    assert.equal(isSameOriginRequest(req({ origin: "http://127.0.0.1:3001" }, "POST", url), env), false);
  });

  test("allows APP_URL and NEXT_PUBLIC_APP_URL", () => {
    assert.equal(isSameOriginRequest(req({ origin: PUBLIC }), { APP_URL: `${PUBLIC}/` }), true);
    assert.equal(isSameOriginRequest(req({ origin: PUBLIC }), { NEXT_PUBLIC_APP_URL: PUBLIC }), true);
  });

  test("keeps the direct request origin for plain local dev", () => {
    const url = "http://localhost:3000/api/v1/auth/logout";
    assert.equal(isSameOriginRequest(req({ origin: "http://localhost:3000" }, "POST", url), {}), true);
  });

  test("blocks the opaque null origin", () => {
    assert.equal(isSameOriginRequest(req({ origin: "null" }), { APP_ORIGINS: PUBLIC }), false);
  });

  test("allows safe methods without Origin", () => {
    assert.equal(isSameOriginRequest(req({}, "GET"), {}), true);
  });

  test("unsafe methods without Origin need Sec-Fetch-Site or an allowed Referer", () => {
    const env = { APP_ORIGINS: PUBLIC };
    assert.equal(isSameOriginRequest(req({}), env), false);
    assert.equal(isSameOriginRequest(req({ "sec-fetch-site": "same-origin" }), env), true);
    assert.equal(isSameOriginRequest(req({ "sec-fetch-site": "cross-site", referer: `${PUBLIC}/login` }), env), false);
    assert.equal(isSameOriginRequest(req({ referer: `${PUBLIC}/login` }), env), true);
    assert.equal(isSameOriginRequest(req({ referer: "https://evil.example/x" }), env), false);
  });
});

describe("enforceSameOrigin", () => {
  test("returns a 403 FORBIDDEN response for cross-site requests", async () => {
    const response = enforceSameOrigin(req({ origin: "https://evil.example" }));
    assert.ok(response);
    assert.equal(response.status, 403);
    const body = await response.json();
    assert.equal(body.error.code, "FORBIDDEN");
  });
});
