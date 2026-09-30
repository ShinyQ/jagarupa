import { NextResponse } from "next/server";

import { getRequestId } from "@/lib/api-client/request-id";
import { internalApiUrl } from "@/lib/config/backend";

export const dynamic = "force-dynamic";

/** Web liveness plus api reachability (the api `/health` needs no caller token). */
export async function GET(request: Request) {
  const requestId = getRequestId(request);
  let apiReachable = false;
  try {
    const res = await fetch(internalApiUrl("/health"), {
      headers: { "X-Request-Id": requestId },
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    apiReachable = res.ok;
  } catch {
    apiReachable = false;
  }
  return NextResponse.json({ status: "ok", apiReachable, requestId });
}
