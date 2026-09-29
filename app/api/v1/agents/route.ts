import { internalApiUrl } from "@/lib/config/backend";

/**
 * Proxies agent listing to the FastAPI backend.
 * Returns `[{ name, displayName?, description? }, ...]`.
 */
export async function GET() {
  try {
    const backendRes = await fetch(internalApiUrl("/api/v1/agents"), {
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
        "[Agents API] Backend error:",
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
    console.error("[Agents API Error]", error);
    return new Response(JSON.stringify({ error: "Backend unreachable" }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
}
