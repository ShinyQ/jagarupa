import { proxyToBackend } from "@/lib/bff";

/** List the tool keys an agent can be granted, with descriptions. */
export async function GET(req: Request) {
  return proxyToBackend(req, "/api/v1/admin/agents/available-tools", {
    label: "Admin Agents Tools GET",
  });
}
