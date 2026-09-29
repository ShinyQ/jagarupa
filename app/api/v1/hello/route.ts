import { NextResponse } from "next/server";

import { internalJson } from "@/lib/api-client";
import { requireAuthenticatedUser } from "@/lib/auth/require-auth";
import type { ApiDataEnvelope, ApiErrorEnvelope } from "@/lib/types/api";

type HelloData = { message: string };

export async function GET(request: Request) {
  const auth = await requireAuthenticatedUser(request);
  if ("response" in auth) return auth.response;

  const requestId = auth.requestId;

  try {
    const { res, json } = await internalJson<
      ApiDataEnvelope<HelloData> | ApiErrorEnvelope
    >("/api/v1/hello", { requestId });

    if (!res.ok && "error" in json) {
      return NextResponse.json(json, { status: res.status });
    }

    return NextResponse.json(json, { status: res.status });
  } catch {
    const err: ApiErrorEnvelope = {
      error: {
        code: "INTERNAL",
        message: "Backend unreachable",
        requestId,
      },
    };
    return NextResponse.json(err, { status: 502 });
  }
}
