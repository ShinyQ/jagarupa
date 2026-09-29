import { proxyToBackend } from "@/lib/bff";

type Params = { params: Promise<{ name: string }> };

/** Fetch a single agent definition. */
export async function GET(req: Request, { params }: Params) {
  const { name } = await params;
  return proxyToBackend(
    req,
    `/api/v1/admin/agents/${encodeURIComponent(name)}`,
    { label: "Admin Agent GET" },
  );
}

/** Update an existing agent definition. */
export async function PUT(req: Request, { params }: Params) {
  const { name } = await params;
  const body = await req.text();
  return proxyToBackend(
    req,
    `/api/v1/admin/agents/${encodeURIComponent(name)}`,
    {
      method: "PUT",
      body,
      headers: { "Content-Type": "application/json" },
      label: "Admin Agent PUT",
    },
  );
}

/** Delete an agent definition. */
export async function DELETE(req: Request, { params }: Params) {
  const { name } = await params;
  return proxyToBackend(
    req,
    `/api/v1/admin/agents/${encodeURIComponent(name)}`,
    { method: "DELETE", responseMode: "empty", label: "Admin Agent DELETE" },
  );
}
