import { proxyToBackend } from "@/lib/bff";

/** List all user-managed agent definitions. */
export async function GET(req: Request) {
  return proxyToBackend(req, "/api/v1/admin/agents", {
    label: "Admin Agents GET",
  });
}

/** Create a new agent definition. */
export async function POST(req: Request) {
  const body = await req.text();
  return proxyToBackend(req, "/api/v1/admin/agents", {
    method: "POST",
    body,
    headers: { "Content-Type": "application/json" },
    label: "Admin Agents POST",
  });
}
