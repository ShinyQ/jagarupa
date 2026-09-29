import { proxyToBackend } from "@/lib/bff";

type Params = { params: Promise<{ threadId: string }> };

// Foundry file ingestion can take longer than ordinary JSON APIs, especially
// for first-time vector-store uploads. Keep the BFF timeout comfortably above
// the provider poll window so successful ingestions are not turned into 502s.
const FILE_TIMEOUT_MS = 180_000;

export async function GET(req: Request, { params }: Params) {
  const { threadId } = await params;
  return proxyToBackend(req, `/api/v1/threads/${threadId}/files`, {
    timeoutMs: FILE_TIMEOUT_MS,
    label: "Thread Files GET",
  });
}

export async function POST(req: Request, { params }: Params) {
  const { threadId } = await params;
  const formData = await req.formData();
  return proxyToBackend(req, `/api/v1/threads/${threadId}/files`, {
    method: "POST",
    body: formData,
    timeoutMs: FILE_TIMEOUT_MS,
    label: "Thread Files POST",
    errorMessage: "Thread file upload timed out or backend was unreachable",
  });
}
