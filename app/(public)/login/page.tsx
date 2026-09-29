import { isDemoLoginEnabled } from "@/lib/demo/demo.config";

import LoginClient from "./login-client";

function isEntraConfigured(): boolean {
  return Boolean(
    process.env.ENTRA_TENANT_ID &&
    process.env.ENTRA_CLIENT_ID &&
    process.env.ENTRA_CLIENT_SECRET &&
    process.env.ENTRA_REDIRECT_URI,
  );
}

/** Server component so auth feature flags are read from a single server-side source. */
export default function LoginPage() {
  return (
    <LoginClient
      demoEnabled={isDemoLoginEnabled()}
      entraEnabled={isEntraConfigured()}
    />
  );
}
