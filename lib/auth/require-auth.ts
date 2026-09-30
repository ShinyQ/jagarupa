import { NextResponse } from "next/server";

import { getCurrentUser } from "@/lib/actions/auth/auth.service";
import { getRequestId } from "@/lib/api-client/request-id";
import type { ApiErrorEnvelope } from "@/lib/types/api";
import type { SessionUser } from "@/lib/types/session";

export async function requireAuthenticatedUser(
  request: Request,
): Promise<
  | { user: SessionUser; requestId: string }
  | { response: NextResponse; requestId: string }
> {
  const requestId = getRequestId(request);
  const user = await getCurrentUser();
  if (!user) {
    const body: ApiErrorEnvelope = {
      error: {
        code: "UNAUTHENTICATED",
        message: "Authentication required",
        details: { requestId },
      },
    };
    return { requestId, response: NextResponse.json(body, { status: 401 }) };
  }
  return { user, requestId };
}
