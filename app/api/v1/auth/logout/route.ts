import { logout } from "@/lib/actions/auth/auth.service";
import { seeOther } from "@/lib/auth/redirects";
import { enforceSameOrigin } from "@/lib/auth/request-security";

/** Clear `jr_session` and return to the sign-in page (FR-012). */
export async function POST(request: Request) {
  const blockedByOrigin = enforceSameOrigin(request);
  if (blockedByOrigin) return blockedByOrigin;
  await logout();
  return seeOther(request, "/login");
}
