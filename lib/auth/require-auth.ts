import { NextResponse } from "next/server";

import { getCurrentUser } from "@/lib/actions/auth/auth.service";
import { getRequestId } from "@/lib/api-client/request-id";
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
    return {
      requestId,
      response: NextResponse.json(
        {
          error: {
            code: "UNAUTHORIZED",
            message: "Authentication required",
            requestId,
          },
        },
        { status: 401 },
      ),
    };
  }
  return { user, requestId };
}
