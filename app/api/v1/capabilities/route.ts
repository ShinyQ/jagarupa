import { internalApiUrl } from "@/lib/config/backend";

/**
 * Proxies runtime feature flags (e.g. multimodal) from the FastAPI backend.
 * Returns `{ multimodal: { enabled, maxSizeMb, allowedMimeTypes } }`.
 */
export async function GET() {
  try {
    const backendRes = await fetch(internalApiUrl("/api/v1/capabilities"), {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        "X-Request-Id": crypto.randomUUID(),
      },
      cache: "no-store",
    });

    if (!backendRes.ok) {
      const errorText = await backendRes.text().catch(() => "Unknown error");
      console.error(
        "[Capabilities API] Backend error:",
        backendRes.status,
        errorText,
      );
      return new Response(JSON.stringify({ error: "Backend unreachable" }), {
        status: 502,
        headers: { "Content-Type": "application/json" },
      });
    }

    const body = await backendRes.text();
    return new Response(body, {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  } catch (error) {
    console.error("[Capabilities API Error]", error);
    return new Response(JSON.stringify({ error: "Backend unreachable" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
}
