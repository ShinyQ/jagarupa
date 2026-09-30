import { describe, expect, test } from "bun:test";

import { isDemoRequestAllowed } from "@/lib/demo/demo.config";

const VB = "vb-01JAGARUPAVOICE00001";

describe("015 demo allowlist (FR-047)", () => {
  test("voice operations needed by the demo are allowed", () => {
    for (const [method, path] of [
      ["GET", "/api/v1/voice/options"],
      ["POST", "/api/v1/voice/consent"],
      ["POST", "/api/v1/voice-briefs"],
      ["POST", `/api/v1/voice-briefs/${VB}/transcript`],
      ["POST", `/api/v1/voice-briefs/${VB}/mapping`],
      ["POST", `/api/v1/voice-briefs/${VB}/confirmations`],
      ["DELETE", `/api/v1/voice-briefs/${VB}`],
    ]) {
      expect(isDemoRequestAllowed(method, path)).toBe(true);
    }
  });

  test("consent withdrawal and malformed ids stay refused", () => {
    expect(isDemoRequestAllowed("DELETE", "/api/v1/voice/consent")).toBe(false);
    expect(isDemoRequestAllowed("POST", "/api/v1/voice-briefs/vb-x/mapping")).toBe(false);
    expect(isDemoRequestAllowed("PATCH", `/api/v1/voice-briefs/${VB}`)).toBe(false);
  });
});
