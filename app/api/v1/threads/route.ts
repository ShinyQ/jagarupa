import { proxyToBackend } from "@/lib/bff";

export async function GET(req: Request) {
  return proxyToBackend(req, "/api/v1/threads", { label: "Threads GET" });
}

export async function POST(req: Request) {
  const body = await req.text();
  return proxyToBackend(req, "/api/v1/threads", {
    method: "POST",
    body,
    headers: { "Content-Type": "application/json" },
    label: "Threads POST",
  });
}
