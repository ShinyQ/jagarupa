import { proxyToBackend } from "@/lib/bff";

type Params = { params: Promise<{ threadId: string }> };

export async function GET(req: Request, { params }: Params) {
  const { threadId } = await params;
  return proxyToBackend(req, `/api/v1/threads/${threadId}/messages`, {
    label: "Thread Messages GET",
  });
}

export async function POST(req: Request, { params }: Params) {
  const { threadId } = await params;
  const body = await req.text();
  return proxyToBackend(req, `/api/v1/threads/${threadId}/messages`, {
    method: "POST",
    body,
    headers: { "Content-Type": "application/json" },
    label: "Thread Message POST",
  });
}

export async function DELETE(req: Request, { params }: Params) {
  const { threadId } = await params;
  return proxyToBackend(req, `/api/v1/threads/${threadId}`, {
    method: "DELETE",
    responseMode: "empty",
    label: "Threads DELETE",
  });
}
