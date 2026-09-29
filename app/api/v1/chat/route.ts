import { internalFetch } from "@/lib/api-client";
import { requireAuthenticatedUser } from "@/lib/auth/require-auth";

/**
 * Proxies chat requests to the FastAPI backend (Agent Framework SDK).
 * All AI logic, credentials, and agent orchestration live in Python.
 * This route is a thin pass-through that streams SSE back to the browser.
 */
export async function POST(req: Request) {
  const auth = await requireAuthenticatedUser(req);
  if ("response" in auth) return auth.response;

  const { requestId, user } = auth;

  try {
    const url = new URL(req.url);
    const queryModel = url.searchParams.get("model") ?? undefined;

    const body = await req.json();
    const {
      messages,
      model: bodyModel,
      threadId,
      agent,
    } = body as {
      messages: Array<unknown>;
      model?: string;
      threadId?: string;
      agent?: string | null;
    };

    const model = queryModel ?? bodyModel;

    const forwardedBody: Record<string, unknown> = { messages, model };
    if (threadId !== undefined) forwardedBody.threadId = threadId;
    if (agent) forwardedBody.agent = agent;

    const backendRes = await internalFetch("/api/v1/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-Id": user.id,
        "X-User-Email": user.email ?? "",
      },
      requestId,
      body: JSON.stringify(forwardedBody),
    });

    if (!backendRes.ok || !backendRes.body) {
      const errorText = await backendRes.text().catch(() => "Unknown error");
      console.error("[Chat API] Backend error:", backendRes.status, errorText);
      return new Response(
        JSON.stringify({
          error:
            "Sorry, I am having trouble connecting to my AI Provider right now. Please try again later.",
        }),
        { status: 502, headers: { "Content-Type": "application/json" } },
      );
    }

    return new Response(backendRes.body, {
      status: 200,
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
        "X-Model-Requested": model ?? "model-router",
      },
    });
  } catch (error) {
    console.error("[Chat API Error]", error);
    return new Response(
      JSON.stringify({
        error:
          "Sorry, I am having trouble connecting to my AI Provider right now. Please try again later.",
      }),
      { status: 500, headers: { "Content-Type": "application/json" } },
    );
  }
}
