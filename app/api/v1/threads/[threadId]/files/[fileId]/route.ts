import { proxyToBackend } from "@/lib/bff";

type Params = { params: Promise<{ threadId: string; fileId: string }> };

export async function DELETE(req: Request, { params }: Params) {
  const { threadId, fileId } = await params;
  return proxyToBackend(req, `/api/v1/threads/${threadId}/files/${fileId}`, {
    method: "DELETE",
    responseMode: "empty",
    timeoutMs: 30_000,
    label: "Thread Files DELETE",
  });
}
